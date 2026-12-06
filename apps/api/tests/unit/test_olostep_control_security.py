"""Security, fail-closed, RBAC, concurrency, and isolation tests for Olostep Live Web Intelligence."""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ProblemDetailError
from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
from app.core.security_middleware import reset_local_rate_limits
from app.db.session import get_db_session
from app.integrations.crustdata import CrustdataClient
from app.integrations.olostep import OlostepClient
from app.main import create_application
from app.models.entities import (
    OlostepResearchRun,
    OlostepUsageLog,
    Opportunity,
    OpportunityEmbedding,
    OpportunityMonitor,
    OpportunitySource,
    Organization,
    PlatformRuntimeSetting,
    Profile,
)
from app.schemas.common import MonitorCreateRequest, OlostepManualRunRequest
from app.services.intelligence import IntelligenceService
from app.services.olostep_control import (
    OLOSTEP_REDIS_LOCK_KEY,
    OLOSTEP_SETTING_KEY,
    OlostepControlService,
    sanitize_failure_reason,
)
from app.tasks.jobs import (
    refresh_live_opportunities_and_monitors,
    run_olostep_research_job,
    sync_crustdata_company,
)

JWT_SECRET = "test-olostep-control-jwt-secret-minimum-32-chars"
JWT_ISSUER = "https://demo-project.supabase.co/auth/v1"


def _make_token(user_id: UUID, extra_claims: dict[str, Any] | None = None) -> str:
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "aud": "authenticated",
        "iss": JWT_ISSUER,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(hours=1)).timestamp()),
        "role": "authenticated",
    }
    if extra_claims:
        payload.update(extra_claims)
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


@dataclass
class _InMemoryState:
    profiles: dict[UUID, Profile] = field(default_factory=dict)
    settings_rows: dict[str, PlatformRuntimeSetting] = field(default_factory=dict)
    runs: dict[UUID, OlostepResearchRun] = field(default_factory=dict)
    monitors: dict[UUID, OpportunityMonitor] = field(default_factory=dict)
    organizations: dict[UUID, Organization] = field(default_factory=dict)
    opportunities: dict[UUID, Opportunity] = field(default_factory=dict)
    sources: dict[str, OpportunitySource] = field(default_factory=dict)
    embeddings: dict[UUID, OpportunityEmbedding] = field(default_factory=dict)
    usage_logs: list[OlostepUsageLog] = field(default_factory=list)


class _ScalarList:
    def __init__(self, rows: list[Any]) -> None:
        self._rows = rows

    def all(self) -> list[Any]:
        return list(self._rows)

    def first(self) -> Any:
        return self._rows[0] if self._rows else None


class _Result:
    def __init__(self, rows: list[Any] | None = None, scalar_value: Any = None) -> None:
        self._rows = rows or []
        self._scalar_value = scalar_value

    def scalar_one_or_none(self) -> Any:
        return self._rows[0] if self._rows else None

    def scalar(self) -> Any:
        if self._scalar_value is not None:
            return self._scalar_value
        return self._rows[0] if self._rows else None

    def scalars(self) -> _ScalarList:
        return _ScalarList(self._rows)

    def all(self) -> list[Any]:
        return list(self._rows)


class _FakeAsyncSession:
    def __init__(self, state: _InMemoryState) -> None:
        self._state = state
        self._pending: list[Any] = []

    def add(self, obj: Any) -> None:
        now = datetime.now(UTC)
        if getattr(obj, "id", None) is None and hasattr(obj, "id"):
            obj.id = uuid4()
        if hasattr(obj, "created_at") and getattr(obj, "created_at", None) is None:
            obj.created_at = now
        if hasattr(obj, "updated_at") and getattr(obj, "updated_at", None) is None:
            obj.updated_at = now
        self._pending.append(obj)
        self._index_object(obj)

    def _index_object(self, obj: Any) -> None:
        if isinstance(obj, Profile):
            self._state.profiles[obj.id] = obj
        elif isinstance(obj, PlatformRuntimeSetting):
            self._state.settings_rows[obj.setting_key] = obj
        elif isinstance(obj, OlostepResearchRun):
            self._state.runs[obj.id] = obj
        elif isinstance(obj, OpportunityMonitor):
            self._state.monitors[obj.id] = obj
        elif isinstance(obj, Organization):
            self._state.organizations[obj.id] = obj
        elif isinstance(obj, Opportunity):
            self._state.opportunities[obj.id] = obj
        elif isinstance(obj, OpportunitySource):
            self._state.sources[obj.domain] = obj
        elif isinstance(obj, OlostepUsageLog) and obj not in self._state.usage_logs:
            self._state.usage_logs.append(obj)

    async def flush(self) -> None:
        for obj in self._pending:
            self._index_object(obj)

    async def commit(self) -> None:
        await self.flush()
        self._pending.clear()

    async def rollback(self) -> None:
        for obj in self._pending:
            if isinstance(obj, OlostepResearchRun) and obj.id in self._state.runs:
                del self._state.runs[obj.id]
        self._pending.clear()

    async def refresh(self, obj: Any) -> None:
        return None

    async def execute(self, stmt: Any, *_args: Any, **_kwargs: Any) -> _Result:
        sql_text = str(stmt)
        params = stmt.compile().params if hasattr(stmt, "compile") else {}
        col_descs = getattr(stmt, "column_descriptions", None) or []
        entity = col_descs[0].get("entity") if col_descs else None

        if "INSERT INTO public.opportunity_embeddings" in sql_text:
            opp_id = next((v for v in params.values() if isinstance(v, UUID)), uuid4())
            emb = self._state.embeddings.get(opp_id)
            if emb is None:
                emb = OpportunityEmbedding(
                    opportunity_id=opp_id,
                    embedding_model_id="sentence-transformers/all-MiniLM-L6-v2",
                    embedding_status="pending",
                    retry_count=0,
                )
                self._state.embeddings[opp_id] = emb
            return _Result([emb])

        if sql_text.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
            return _Result([])

        if entity is OpportunityEmbedding or "FROM public.opportunity_embeddings" in sql_text:
            opp_ids = [v for v in params.values() if isinstance(v, UUID)]
            rows = [self._state.embeddings[oid] for oid in opp_ids if oid in self._state.embeddings]
            return _Result(rows)

        if "count(" in sql_text.lower() and "public.opportunities" in sql_text.lower():
            return _Result(scalar_value=len(self._state.opportunities))

        if entity is Profile or "FROM public.profiles" in sql_text:
            uid = next(
                (v for k, v in params.items() if "id" in k.lower() and isinstance(v, UUID)),
                None,
            )
            if uid is not None:
                prof = self._state.profiles.get(uid)
                return _Result([prof] if prof is not None else [])
            return _Result(list(self._state.profiles.values()))

        if entity is PlatformRuntimeSetting or "FROM public.platform_runtime_settings" in sql_text:
            key = next((v for v in params.values() if isinstance(v, str)), OLOSTEP_SETTING_KEY)
            row = self._state.settings_rows.get(key)
            return _Result([row] if row is not None else [])

        if entity is OlostepResearchRun or "FROM public.olostep_research_runs" in sql_text:
            rows = list(self._state.runs.values())
            for val in params.values():
                if isinstance(val, UUID):
                    rows = [r for r in rows if r.id == val]
                elif isinstance(val, (tuple, list)):
                    rows = [r for r in rows if r.status in val]
                elif isinstance(val, str) and "idempotency_key" in sql_text:
                    rows = [r for r in rows if r.idempotency_key == val]
            rows.sort(
                key=lambda r: r.created_at or datetime.min.replace(tzinfo=UTC),
                reverse=True,
            )
            return _Result(rows)

        if entity is OpportunityMonitor or "FROM public.opportunity_monitors" in sql_text:
            rows = list(self._state.monitors.values())
            if "is_active" in sql_text:
                rows = [r for r in rows if r.is_active]
            return _Result(rows)

        if entity is Opportunity or "FROM public.opportunities" in sql_text:
            rows = list(self._state.opportunities.values())
            if "source_url" in sql_text:
                urls = [v for v in params.values() if isinstance(v, str) and v.startswith("http")]
                if urls:
                    rows = [r for r in rows if r.source_url in urls]
            return _Result(rows)

        if entity is Organization or "FROM public.organizations" in sql_text:
            rows = list(self._state.organizations.values())
            if "domain" in sql_text:
                domains = [v for v in params.values() if isinstance(v, str) and "." in v]
                if domains:
                    rows = [r for r in rows if r.domain in domains]
            return _Result(rows)

        if entity is OpportunitySource or "FROM public.opportunity_sources" in sql_text:
            domains = [v for v in params.values() if isinstance(v, str) and "." in v]
            rows = [self._state.sources[d] for d in domains if d in self._state.sources]
            return _Result(rows)

        return _Result([])


def _make_session_factory(state: _InMemoryState):
    @asynccontextmanager
    async def _factory():
        yield _FakeAsyncSession(state)

    return _factory


class _FakeRedis:
    def __init__(self, *, healthy: bool = True) -> None:
        self.healthy = healthy
        self.kv: dict[str, str] = {}

    async def ping(self) -> bool:
        if not self.healthy:
            raise OSError("Redis connection refused")
        return True

    async def set(self, key: str, val: str, *, nx: bool = False, ex: int | None = None) -> bool:
        if not self.healthy:
            raise OSError("Redis connection refused")
        if nx and key in self.kv:
            return False
        self.kv[key] = val
        return True

    async def get(self, key: str) -> str | None:
        return self.kv.get(key)

    async def delete(self, key: str) -> int:
        return 1 if self.kv.pop(key, None) is not None else 0


def _seed_state(*, olostep_enabled: bool = False) -> tuple[_InMemoryState, dict[str, UUID]]:
    state = _InMemoryState()
    users = {
        "admin": uuid4(),
        "student": uuid4(),
        "company": uuid4(),
        "university": uuid4(),
    }
    for role_name, uid in users.items():
        state.profiles[uid] = Profile(
            id=uid,
            email=f"{role_name}@example.ac.in",
            full_name=f"Test {role_name.title()}",
            user_role=role_name,
            onboarding_completed=True,
        )
    state.settings_rows[OLOSTEP_SETTING_KEY] = PlatformRuntimeSetting(
        setting_key=OLOSTEP_SETTING_KEY,
        is_enabled=olostep_enabled,
        active_run_id=None,
    )
    return state, users


def test_default_settings_fail_closed() -> None:
    cfg = Settings()
    assert cfg.OLOSTEP_ALLOWED is False
    assert cfg.OLOSTEP_CRON_ENABLED is False
    assert Settings.parse_fail_closed_flag(None) is False
    assert Settings.parse_fail_closed_flag("") is False
    assert Settings.parse_fail_closed_flag("false") is False
    assert Settings.parse_fail_closed_flag("0") is False
    assert Settings.parse_fail_closed_flag("true") is True
    assert Settings.parse_fail_closed_flag("YES") is True
    assert Settings(OLOSTEP_ALLOWED="").OLOSTEP_ALLOWED is False
    assert Settings(OLOSTEP_ALLOWED="false").OLOSTEP_ALLOWED is False
    assert Settings(OLOSTEP_ALLOWED="true").OLOSTEP_ALLOWED is True


def test_failure_reason_sanitizes_secrets() -> None:
    raw = "Auth error using Bearer olo_live_secret1234567890 and sk-supersecretvalue at https://api.olostep.com"
    cleaned = sanitize_failure_reason(raw)
    assert "olo_live_secret1234567890" not in cleaned
    assert "sk-supersecretvalue" not in cleaned
    assert "[REDACTED]" in cleaned


def test_rbac_blocks_anonymous_and_all_non_admin_roles_on_every_olostep_route() -> None:
    reset_local_rate_limits()
    state, users = _seed_state(olostep_enabled=False)
    olostep_http_calls = 0

    def _olostep_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal olostep_http_calls
        olostep_http_calls += 1
        return httpx.Response(200, json={"result": {"links": []}})

    app = create_application(
        Settings(
            ENVIRONMENT="development",
            REDIS_URL="",
            SUPABASE_JWT_SECRET=JWT_SECRET,
            SUPABASE_JWT_ISSUER=JWT_ISSUER,
            OLOSTEP_ALLOWED=True,
            OLOSTEP_API_KEY="olo_live_test_key_123456",
        )
    )
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(
        Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_JWT_SECRET=JWT_SECRET,
            SUPABASE_JWT_AUDIENCE="authenticated",
        )
    )

    async def _override_db():
        yield _FakeAsyncSession(state)

    app.dependency_overrides[get_db_session] = _override_db
    app.state.olostep_client = OlostepClient(
        Settings(OLOSTEP_ALLOWED=True, OLOSTEP_API_KEY="olo_live_test_key_123456"),
        transport=httpx.MockTransport(_olostep_handler),
    )

    with TestClient(app) as client:
        # 1. Anonymous user -> 401 across all protected Olostep & job/agent triggers
        for method, path, body in (
            ("GET", "/api/v1/research/olostep/status", None),
            ("POST", "/api/v1/research/olostep/run", {"query": "python intern"}),
            ("POST", "/api/v1/research/olostep/cancel", None),
            ("POST", "/api/v1/research/discover", {"query": "python intern"}),
            ("POST", "/api/v1/research/verify-freshness", None),
            ("POST", "/api/v1/jobs", {"jobType": "run_olostep_research_job", "payload": {}}),
            ("POST", "/api/v1/agents/runs", {"query": "find jobs", "enableWebResearch": True}),
        ):
            r = client.request(method, path, json=body)
            assert r.status_code == 401, f"Anon {method} {path} got {r.status_code}"

        # 2. Student, Company, University (even with spoofed JWT role claims) -> 403
        for role_name in ("student", "company", "university"):
            token = _make_token(
                users[role_name],
                extra_claims={"user_metadata": {"user_role": "admin"}},
            )
            hdrs = {"Authorization": f"Bearer {token}"}
            for method, path, body in (
                ("GET", "/api/v1/research/olostep/status", None),
                ("POST", "/api/v1/research/olostep/run", {"query": "python intern"}),
                ("POST", "/api/v1/research/olostep/cancel", None),
                ("POST", "/api/v1/research/discover", {"query": "python intern"}),
                ("POST", "/api/v1/research/verify-freshness", None),
                (
                    "POST",
                    "/api/v1/jobs",
                    {"jobType": "run_olostep_research_job", "payload": {"query": "intern"}},
                ),
                ("POST", "/api/v1/agents/runs", {"query": "find jobs", "enableWebResearch": True}),
            ):
                r = client.request(method, path, headers=hdrs, json=body)
                assert r.status_code == 403, (
                    f"{role_name} {method} {path} got {r.status_code}: {r.text}"
                )

        # 3. Authenticated admin sees OFF default state cleanly
        admin_hdrs = {"Authorization": f"Bearer {_make_token(users['admin'])}"}
        status_resp = client.get("/api/v1/research/olostep/status", headers=admin_hdrs)
        assert status_resp.status_code == 200
        status_body = status_resp.json()
        assert status_body["status"] == "OFF"
        assert status_body["liveIntelligenceEnabled"] is False
        assert status_body["scheduledCronEnabled"] is False

    assert olostep_http_calls == 0


@pytest.mark.asyncio
async def test_admin_manual_control_concurrency_idempotency_cooldown_and_cancel() -> None:
    state, users = _seed_state(olostep_enabled=False)
    admin_id = users["admin"]

    # 1. Server permission OLOSTEP_ALLOWED=False blocks activation
    async with _make_session_factory(state)() as sess:
        svc_disallowed = OlostepControlService(
            sess,
            app_settings=Settings(OLOSTEP_ALLOWED=False, OLOSTEP_API_KEY="olo_live_test_123456"),
        )
        with pytest.raises(ProblemDetailError) as exc_info:
            await svc_disallowed.initiate_manual_run(
                admin_user_id=admin_id,
                payload=OlostepManualRunRequest(query="python intern"),
                redis_client=_FakeRedis(healthy=True),
            )
        assert exc_info.value.status_code == 403

    # 2. Redis unavailable fails closed with 503 and leaves flag OFF
    async with _make_session_factory(state)() as sess:
        svc_no_redis = OlostepControlService(
            sess,
            app_settings=Settings(
                OLOSTEP_ALLOWED=True,
                OLOSTEP_API_KEY="olo_live_test_123456",
                REDIS_URL="redis://localhost:6379/0",
            ),
        )
        with pytest.raises(ProblemDetailError) as exc_redis:
            await svc_no_redis.initiate_manual_run(
                admin_user_id=admin_id,
                payload=OlostepManualRunRequest(query="python intern"),
                redis_client=_FakeRedis(healthy=False),
            )
        assert exc_redis.value.status_code == 503
        assert state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled is False

    # 3. Enqueue failure rolls back to OFF and records FAILED run
    async def _failing_enqueuer(**_kwargs: Any) -> str:
        raise RuntimeError("Queue write failed")

    async with _make_session_factory(state)() as sess:
        svc = OlostepControlService(
            sess,
            app_settings=Settings(
                OLOSTEP_ALLOWED=True,
                OLOSTEP_API_KEY="olo_live_test_123456",
                REDIS_URL="redis://localhost:6379/0",
                OLOSTEP_COOLDOWN_SECONDS=0,
            ),
        )
        with pytest.raises(ProblemDetailError) as exc_enq:
            await svc.initiate_manual_run(
                admin_user_id=admin_id,
                payload=OlostepManualRunRequest(
                    query="python intern", idempotency_key="idem-fail-1"
                ),
                arq_enqueuer=_failing_enqueuer,
            )
        assert exc_enq.value.status_code == 503
        assert state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled is False

    # 4. Successful bounded activation + duplicate idempotency + concurrent run lock + cancel
    state.runs.clear()
    enqueued_jobs: list[dict[str, Any]] = []

    async def _ok_enqueuer(**kwargs: Any) -> str:
        enqueued_jobs.append(kwargs)
        return str(kwargs["job_id"])

    async with _make_session_factory(state)() as sess:
        svc = OlostepControlService(
            sess,
            app_settings=Settings(
                OLOSTEP_ALLOWED=True,
                OLOSTEP_API_KEY="olo_live_test_123456",
                REDIS_URL="redis://localhost:6379/0",
                OLOSTEP_COOLDOWN_SECONDS=60,
            ),
        )
        started = await svc.initiate_manual_run(
            admin_user_id=admin_id,
            payload=OlostepManualRunRequest(
                query="ai backend intern", idempotency_key="idem-run-1"
            ),
            arq_enqueuer=_ok_enqueuer,
        )
        assert started.status == "QUEUED"
        assert started.live_intelligence_enabled is True
        assert started.active_run is not None
        assert len(enqueued_jobs) == 1

        # Same idempotency key -> 409
        with pytest.raises(ProblemDetailError) as exc_dup:
            await svc.initiate_manual_run(
                admin_user_id=admin_id,
                payload=OlostepManualRunRequest(
                    query="ai backend intern", idempotency_key="idem-run-1"
                ),
                arq_enqueuer=_ok_enqueuer,
            )
        assert exc_dup.value.status_code == 409

        # Different key while QUEUED -> 409
        with pytest.raises(ProblemDetailError) as exc_conc:
            await svc.initiate_manual_run(
                admin_user_id=admin_id,
                payload=OlostepManualRunRequest(query="ml intern", idempotency_key="idem-run-2"),
                arq_enqueuer=_ok_enqueuer,
            )
        assert exc_conc.value.status_code == 409

        # Cancel resets flag OFF immediately and clears active run
        fake_redis = _FakeRedis(healthy=True)
        cancelled = await svc.cancel_or_disable(admin_user_id=admin_id, redis_client=fake_redis)
        assert cancelled.status == "OFF"
        assert cancelled.live_intelligence_enabled is False
        assert cancelled.active_run is None
        assert cancelled.last_run is not None
        assert cancelled.last_run.status == "CANCELLED"

        # Immediate re-activation within cooldown window -> 429
        with pytest.raises(ProblemDetailError) as exc_cool:
            await svc.initiate_manual_run(
                admin_user_id=admin_id,
                payload=OlostepManualRunRequest(query="ml intern", idempotency_key="idem-run-3"),
                arq_enqueuer=_ok_enqueuer,
            )
        assert exc_cool.value.status_code == 429
        assert exc_cool.value.headers is not None and "Retry-After" in exc_cool.value.headers


@pytest.mark.asyncio
async def test_worker_job_gates_execution_auto_off_reset_and_cron_protection() -> None:
    state, users = _seed_state(olostep_enabled=False)
    admin_id = users["admin"]
    session_factory = _make_session_factory(state)

    # Hourly minute-10 cron skips cleanly with 0 Olostep HTTP calls when OFF & cron disabled
    cron_calls = 0

    def _cron_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal cron_calls
        cron_calls += 1
        return httpx.Response(200, json={"result": {"links": []}})

    cron_client = OlostepClient(
        Settings(OLOSTEP_ALLOWED=True, OLOSTEP_API_KEY="olo_live_test_123456"),
        transport=httpx.MockTransport(_cron_handler),
    )

    # Case A: Default cron disabled even when OLOSTEP_ALLOWED=True and manual flag True
    state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled = True
    cron_res = await refresh_live_opportunities_and_monitors(
        {
            "settings": Settings(OLOSTEP_ALLOWED=True, OLOSTEP_CRON_ENABLED=False),
            "session_factory": session_factory,
            "olostep_client": cron_client,
        }
    )
    assert cron_res["status"] == "skipped"
    assert cron_res["provider_calls"] == 0
    assert cron_calls == 0

    # Case B: Cron enabled at env level, but DB runtime flag is OFF -> still skipped
    state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled = False
    cron_res2 = await refresh_live_opportunities_and_monitors(
        {
            "settings": Settings(OLOSTEP_ALLOWED=True, OLOSTEP_CRON_ENABLED=True),
            "session_factory": session_factory,
            "olostep_client": cron_client,
        }
    )
    assert cron_res2["status"] == "skipped"
    assert cron_res2["provider_calls"] == 0
    assert cron_calls == 0

    # Case C: run_olostep_research_job fail-closed when OLOSTEP_ALLOWED=False / Redis down / non-admin
    blocked_res = await run_olostep_research_job(
        {"settings": Settings(OLOSTEP_ALLOWED=False), "session_factory": session_factory},
        str(admin_id),
        "backend intern",
    )
    assert blocked_res["status"] == "blocked"
    assert blocked_res["provider_calls"] == 0

    no_redis_res = await run_olostep_research_job(
        {
            "settings": Settings(OLOSTEP_ALLOWED=True, REDIS_URL=""),
            "session_factory": session_factory,
            "redis": None,
        },
        str(admin_id),
        "backend intern",
    )
    assert no_redis_res["status"] == "failed"
    assert no_redis_res["provider_calls"] == 0

    fake_redis = _FakeRedis(healthy=True)
    forbid_res = await run_olostep_research_job(
        {
            "settings": Settings(OLOSTEP_ALLOWED=True),
            "session_factory": session_factory,
            "redis": fake_redis,
        },
        str(users["student"]),
        "backend intern",
    )
    assert forbid_res["status"] == "forbidden"
    assert forbid_res["provider_calls"] == 0

    # Case D: Full authorized worker execution -> completes, logs metrics, releases lock, auto-resets OFF
    worker_olostep_calls = 0

    def _ok_olostep_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal worker_olostep_calls
        worker_olostep_calls += 1
        return httpx.Response(
            200,
            json={
                "result": {
                    "links": [
                        {
                            "title": "Backend Intern at NovaStack",
                            "url": "https://novastack.example.com/jobs/backend-intern",
                            "snippet": "Python FastAPI Bengaluru internship",
                        }
                    ]
                }
            },
        )

    cfg = Settings(
        OLOSTEP_ALLOWED=True,
        OLOSTEP_CRON_ENABLED=False,
        OLOSTEP_API_KEY="olo_live_test_123456",
        REDIS_URL="redis://localhost:6379/0",
        OLOSTEP_MAX_RESULTS_PER_RUN=10,
    )
    run_id = uuid4()
    run_obj = OlostepResearchRun(
        id=run_id,
        job_id=f"olostep_manual:{run_id}",
        initiated_by=admin_id,
        status="QUEUED",
        query="backend intern bengaluru",
        request_params={"country": "India", "limit": 10, "enrichCompanies": False},
        activated_at=datetime.now(UTC),
    )
    state.runs[run_id] = run_obj
    state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled = True
    state.settings_rows[OLOSTEP_SETTING_KEY].active_run_id = run_id

    result = await run_olostep_research_job(
        {
            "settings": cfg,
            "session_factory": session_factory,
            "redis": fake_redis,
            "olostep_client": OlostepClient(
                cfg, transport=httpx.MockTransport(_ok_olostep_handler)
            ),
        },
        str(admin_id),
        "backend intern bengaluru",
        run_id_str=str(run_id),
    )
    assert result["status"] == "completed", (
        f"result={result} failure_reason={result.get('failure_reason')}"
    )
    assert result["discovered"] == 1
    assert result["provider_calls"] == 1
    assert result["credits_consumed"] is None  # never fabricated
    assert worker_olostep_calls == 1
    # Flag auto-resets OFF & lock is freed
    assert state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled is False
    assert state.settings_rows[OLOSTEP_SETTING_KEY].active_run_id is None
    assert run_obj.status == "COMPLETED"
    assert OLOSTEP_REDIS_LOCK_KEY not in fake_redis.kv

    # Case E: Watchtower monitor creation while OFF persists locally with 0 Olostep calls
    async with session_factory() as sess:
        watchtower_svc = IntelligenceService(
            sess,
            olostep_client=OlostepClient(cfg, transport=httpx.MockTransport(_cron_handler)),
            app_settings=cfg,
        )
        mon = await watchtower_svc.create_monitor(
            admin_id,
            MonitorCreateRequest(
                target_organization="NovaStack",
                target_url="https://novastack.example.com/careers",
                frequency="daily",
            ),
        )
        assert mon.criteria["providerSyncStatus"] == "local_only_olostep_off"
        assert cron_calls == 0

    # Case F: Timeout inside run_olostep_research_job triggers bounded fail + auto-reset OFF
    async def _slow_handler(request: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0.25)
        return _ok_olostep_handler(request)

    slow_run_id = uuid4()
    slow_run = OlostepResearchRun(
        id=slow_run_id,
        job_id=f"olostep_manual:{slow_run_id}",
        initiated_by=admin_id,
        status="QUEUED",
        query="timeout test",
        request_params={"country": "India", "limit": 5, "enrichCompanies": False},
        activated_at=datetime.now(UTC),
    )
    state.runs[slow_run_id] = slow_run
    state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled = True
    state.settings_rows[OLOSTEP_SETTING_KEY].active_run_id = slow_run_id
    timeout_cfg = Settings(
        OLOSTEP_ALLOWED=True,
        OLOSTEP_API_KEY="olo_live_test_123456",
        REDIS_URL="redis://localhost:6379/0",
        OLOSTEP_MAX_RUN_DURATION_SECONDS=5,  # overridden below via monkeypatch wait_for test
    )
    # Force immediate timeout using 0.05s cap directly
    timeout_cfg.OLOSTEP_MAX_RUN_DURATION_SECONDS = 0  # wait_for(..., timeout=0)
    timeout_res = await run_olostep_research_job(
        {
            "settings": timeout_cfg,
            "session_factory": session_factory,
            "redis": fake_redis,
            "olostep_client": OlostepClient(
                timeout_cfg, transport=httpx.MockTransport(_slow_handler)
            ),
        },
        str(admin_id),
        "timeout test",
        run_id_str=str(slow_run_id),
    )
    assert timeout_res["status"] == "failed"
    assert state.settings_rows[OLOSTEP_SETTING_KEY].is_enabled is False
    assert state.settings_rows[OLOSTEP_SETTING_KEY].active_run_id is None
    assert slow_run.status == "FAILED"


@pytest.mark.asyncio
async def test_crustdata_and_cached_opportunities_remain_operational_while_olostep_off(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, users = _seed_state(olostep_enabled=False)
    # Seed cached PG opportunity
    cached_opp = Opportunity(
        id=uuid4(),
        title="Existing Cached Intern",
        organization="Postman",
        location="Bengaluru, Karnataka",
        type="internship",
        description="Indexed opportunity already stored in PostgreSQL.",
        work_mode="hybrid",
        city="Bengaluru",
        state="Karnataka",
        country="India",
        opportunity_environment="real",
        is_simulated=False,
        is_active=True,
        source_url="https://postman.com/careers/intern",
        source_provider="olostep",
    )
    state.opportunities[cached_opp.id] = cached_opp

    crust_calls = 0

    def _crust_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal crust_calls
        crust_calls += 1
        return httpx.Response(
            200,
            json=[
                {
                    "company_name": "Postman",
                    "company_website_domain": "postman.com",
                    "industry": "Developer Tools",
                    "headcount_range": "1001-5000",
                    "funding_stage": "Series D",
                    "headcount_growth_6m_percent": 12.0,
                }
            ],
        )

    # Independent Crustdata enrichment works cleanly while OLOSTEP_ALLOWED=False & flag OFF
    cfg = Settings(
        OLOSTEP_ALLOWED=False,
        OLOSTEP_CRON_ENABLED=False,
        CRUSTDATA_API_KEY="crust_live_test_12345",
    )
    session_factory = _make_session_factory(state)

    monkeypatch.setattr(
        "app.tasks.jobs.IntelligenceService",
        lambda s: IntelligenceService(
            s,
            olostep_client=OlostepClient(cfg),
            crustdata_client=CrustdataClient(cfg, transport=httpx.MockTransport(_crust_handler)),
            app_settings=cfg,
        ),
    )
    sync_res = await sync_crustdata_company(
        {"session_factory": session_factory},
        domain="postman.com",
    )
    assert sync_res["status"] == "synced"
    assert sync_res["name"] == "Postman"
    assert crust_calls == 1

    # Cached Opportunity listing stays intact while Olostep is OFF
    reset_local_rate_limits()
    app = create_application(
        Settings(
            ENVIRONMENT="development",
            REDIS_URL="",
            SUPABASE_JWT_SECRET=JWT_SECRET,
            SUPABASE_JWT_ISSUER=JWT_ISSUER,
            OLOSTEP_ALLOWED=False,
        )
    )
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(
        Settings(
            SUPABASE_URL="https://demo-project.supabase.co",
            SUPABASE_JWT_SECRET=JWT_SECRET,
            SUPABASE_JWT_AUDIENCE="authenticated",
        )
    )

    async def _override_db():
        yield _FakeAsyncSession(state)

    app.dependency_overrides[get_db_session] = _override_db
    student_hdrs = {"Authorization": f"Bearer {_make_token(users['student'])}"}
    with TestClient(app) as client:
        opp_res = client.get("/api/v1/opportunities", headers=student_hdrs)
        assert opp_res.status_code == 200
        assert len(opp_res.json()["items"]) == 1
        assert opp_res.json()["items"][0]["title"] == "Existing Cached Intern"
