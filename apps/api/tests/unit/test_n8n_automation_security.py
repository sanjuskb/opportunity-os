"""Security, HMAC, consent, M11 boundary, RBAC, and outbox tests for n8n automation."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ProblemDetailError
from app.core.security import AuthenticatedUser, SupabaseJWTVerifier, get_jwt_verifier
from app.core.security_middleware import reset_local_rate_limits
from app.db.session import get_db_session
from app.main import create_application
from app.models.entities import (
    Application,
    AutomationDeliveryLog,
    AutomationOutboxEvent,
    Opportunity,
    OpportunityEligibility,
    Profile,
    RoleUpgradeRequest,
    StudentProfile,
    UserPreferences,
)
from app.schemas.common import ProfileUpdateRequest, RoleUpgradeRequestCreate
from app.services.automation_outbox import (
    build_ics_calendar_event,
    classify_webhook_error,
    create_unsubscribe_token,
    dispatch_pending_outbox_events,
    evaluate_delivery_consent,
    is_within_quiet_hours,
    sanitize_outbox_payload,
    sign_webhook_payload,
    verify_unsubscribe_token,
    verify_webhook_signature,
)
from app.services.profiles import ProfileService


def _test_settings() -> Settings:
    return Settings(
        ENVIRONMENT="development",
        DATABASE_URL="postgresql+asyncpg://postgres:postgres@127.0.0.1:59999/postgres",
        REDIS_URL="",
        SENTRY_DSN="",
        POSTHOG_PROJECT_TOKEN="",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
        SUPABASE_JWT_SECRET="unit-test-jwt-secret-min-32-chars-ok",
        SUPABASE_SERVICE_ROLE_KEY="sb_secret_unit_test_service_role_never_allowed_for_n8n",
        N8N_SERVICE_TOKEN="nexteras-scoped-n8n-service-token-123456",
        N8N_SERVICE_TOKEN_PREVIOUS="nexteras-previous-scoped-n8n-token-7890",
        WEBHOOK_HMAC_SECRET="nexteras-primary-hmac-secret-32-bytes-ok",
        WEBHOOK_HMAC_PREVIOUS_SECRET="nexteras-rotated-prev-hmac-secret-32b",
        WEBHOOK_REPLAY_WINDOW_SECONDS=300,
        UNSUBSCRIBE_SIGNING_SECRET="nexteras-unsub-hmac-secret-key-32-bytes",
        N8N_WEBHOOK_BASE_URL="https://n8n.example.com",
    )


def test_hmac_signing_replay_and_secret_rotation() -> None:
    secret = "primary-hmac-secret-1234567890"
    prev_secret = "rotated-previous-secret-1234567"
    body = '{"eventId":"ev-1","eventType":"user.first_login"}'
    now_ts = 1_760_000_000
    sig = sign_webhook_payload(secret, now_ts, body)
    assert sig.startswith("sha256=")

    assert verify_webhook_signature(
        secret=secret,
        previous_secret=prev_secret,
        timestamp=str(now_ts),
        signature=sig,
        raw_body=body,
        max_age_seconds=300,
        now_ts=now_ts + 120,
    )
    # Dual-secret rotation: old secret still verifies within window
    prev_sig = sign_webhook_payload(prev_secret, now_ts, body)
    assert verify_webhook_signature(
        secret=secret,
        previous_secret=prev_secret,
        timestamp=str(now_ts),
        signature=prev_sig,
        raw_body=body,
        max_age_seconds=300,
        now_ts=now_ts + 10,
    )
    # Replay outside 300s rejected
    assert not verify_webhook_signature(
        secret=secret,
        previous_secret=prev_secret,
        timestamp=str(now_ts - 301),
        signature=sign_webhook_payload(secret, now_ts - 301, body),
        raw_body=body,
        max_age_seconds=300,
        now_ts=now_ts,
    )
    # Tampered body rejected
    assert not verify_webhook_signature(
        secret=secret,
        timestamp=str(now_ts),
        signature=sig,
        raw_body='{"eventId":"ev-1","tampered":true}',
        now_ts=now_ts,
    )


def test_outbox_payload_scrubber_strips_pii_secrets_and_raw_resumes() -> None:
    cleaned = sanitize_outbox_payload(
        {
            "opportunityId": "opp-123",
            "email": "student@example.com",
            "phone": "+919999999999",
            "resume_text": "SENSITIVE RAW RESUME",
            "transcript": "Private interview audio text",
            "note": "Authorization: Bearer abc1234567890",
            "sentryToken": "sntryu_secret_token_should_redact",
        }
    )
    assert cleaned["opportunityId"] == "opp-123"
    assert "email" not in cleaned
    assert "phone" not in cleaned
    assert "SENSITIVE RAW RESUME" not in json.dumps(cleaned)
    assert "Private interview audio text" not in json.dumps(cleaned)
    assert "abc1234567890" not in json.dumps(cleaned)


def test_unsubscribe_token_and_ics_generation() -> None:
    cfg = _test_settings()
    uid = uuid4()
    tok = create_unsubscribe_token(uid, "email_digest", cfg=cfg)
    parsed = verify_unsubscribe_token(tok, cfg=cfg)
    assert parsed == (uid, "email_digest")
    assert verify_unsubscribe_token(tok + "tampered", cfg=cfg) is None

    ics = build_ics_calendar_event(
        uid="opp-42",
        title="Deadline: ML Intern (Acme Labs)",
        description="Apply via NexteRaS; semicolon test.",
        start_utc=datetime(2026, 12, 15, 12, 30, tzinfo=UTC),
        duration_minutes=45,
        url="https://nexteras.example.com/opportunities/42",
    )
    assert "BEGIN:VCALENDAR" in ics
    assert "UID:opp-42@nexteras.app" in ics
    assert "SUMMARY:Deadline: ML Intern (Acme Labs)" in ics
    assert "DTSTART:20261215T123000Z" in ics


def test_public_api_v1_base_resolves_separate_api_origin(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.api.v1.n8n_internal import _public_api_v1_base

    cfg = SimpleNamespace(NEXT_PUBLIC_APP_URL="https://nexteras.terrafluxapp.xyz")
    monkeypatch.setenv("NEXT_PUBLIC_API_BASE_URL", "https://api.nexteras.terrafluxapp.xyz/api/v1")
    assert _public_api_v1_base(cfg) == "https://api.nexteras.terrafluxapp.xyz/api/v1"

    monkeypatch.setenv("NEXT_PUBLIC_API_BASE_URL", "https://api.nexteras.terrafluxapp.xyz")
    assert _public_api_v1_base(cfg) == "https://api.nexteras.terrafluxapp.xyz/api/v1"

    monkeypatch.delenv("NEXT_PUBLIC_API_BASE_URL", raising=False)
    assert _public_api_v1_base(cfg) == "https://nexteras.terrafluxapp.xyz/api/v1"


@pytest.mark.asyncio
async def test_quiet_hours_and_dpdp_consent_gating() -> None:
    uid = uuid4()

    def _pref_session(pref_obj: UserPreferences | None, *, sent_count: int = 0) -> AsyncMock:
        class _S:
            async def execute(self, stmt):
                sql = str(stmt)
                if "count(" in sql.lower():
                    return SimpleNamespace(scalar=lambda: sent_count)
                return SimpleNamespace(scalar_one_or_none=lambda: pref_obj)

        return _S()  # type: ignore[return-value]

    pref_unsub = UserPreferences(
        user_id=uid,
        email_digest=True,
        email_urgent=True,
        whatsapp_urgent=False,
        whatsapp_verified=False,
        calendar_invites=True,
        timezone="Asia/Kolkata",
        quiet_hours_start=22,
        quiet_hours_end=7,
        unsubscribed_all=True,
    )
    ok, reason = await evaluate_delivery_consent(
        _pref_session(pref_unsub),
        uid,
        channel="email",
        urgency="high",
        workflow_name="WF-04",
    )
    assert (ok, reason) == (False, "skipped_opt_out")

    # Quiet hours check in Asia/Kolkata: 23:30 IST == 18:00 UTC
    pref_active = UserPreferences(
        user_id=uid,
        email_digest=True,
        email_urgent=True,
        whatsapp_urgent=True,
        whatsapp_verified=False,
        calendar_invites=True,
        timezone="Asia/Kolkata",
        quiet_hours_start=22,
        quiet_hours_end=7,
        unsubscribed_all=False,
    )
    quiet_utc = datetime(2026, 12, 1, 18, 0, tzinfo=UTC)
    assert is_within_quiet_hours(pref_active, now_utc=quiet_utc) is True
    assert await evaluate_delivery_consent(
        _pref_session(pref_active),
        uid,
        channel="whatsapp",
        urgency="high",
        workflow_name="WF-07",
        now_utc=quiet_utc,
    ) == (False, "skipped_opt_out")

    # Normal alert blocked in quiet hours; high alert permitted if email_urgent=True
    assert await evaluate_delivery_consent(
        _pref_session(pref_active),
        uid,
        channel="email",
        urgency="normal",
        workflow_name="WF-02",
        now_utc=quiet_utc,
    ) == (False, "skipped_quiet_hours")

    assert await evaluate_delivery_consent(
        _pref_session(pref_active),
        uid,
        channel="email",
        urgency="high",
        workflow_name="WF-06a",
        now_utc=quiet_utc,
    ) == (True, "allowed")


@pytest.mark.asyncio
async def test_outbox_dispatcher_signs_retries_and_dead_letters() -> None:
    cfg = _test_settings()
    ev_ok = AutomationOutboxEvent(
        id=uuid4(),
        event_type="user.first_login",
        event_version="v1",
        aggregate_type="profile",
        aggregate_id=uuid4(),
        user_id=uuid4(),
        idempotency_key="wf01:welcome:test-1",
        payload={"userRole": "student"},
        status="pending",
        retry_count=0,
        max_retries=5,
        created_at=datetime.now(UTC),
    )
    ev_503 = AutomationOutboxEvent(
        id=uuid4(),
        event_type="resume.processed",
        event_version="v1",
        aggregate_type="resume",
        aggregate_id=uuid4(),
        user_id=uuid4(),
        idempotency_key="wf05:resume:test-2",
        payload={},
        status="pending",
        retry_count=0,
        max_retries=5,
        created_at=datetime.now(UTC),
    )
    ev_400 = AutomationOutboxEvent(
        id=uuid4(),
        event_type="interview.scheduled",
        event_version="v1",
        aggregate_type="interview",
        aggregate_id=uuid4(),
        user_id=uuid4(),
        idempotency_key="wf08:bad:test-3",
        payload={},
        status="pending",
        retry_count=0,
        max_retries=5,
        created_at=datetime.now(UTC),
    )

    class _FakeScalarList:
        def __init__(self, items):
            self._items = items

        def all(self):
            return self._items

    class _FakeResult:
        def __init__(self, items):
            self._items = items

        def scalars(self):
            return _FakeScalarList(self._items)

    class _FakeSession:
        def get_bind(self):
            return None

        async def execute(self, stmt):
            return _FakeResult([ev_ok, ev_503, ev_400])

        async def commit(self):
            return None

    sent_requests: list[tuple[str, dict[str, str], bytes]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        sent_requests.append((str(request.url), dict(request.headers), request.content))
        eid = request.headers.get("X-NexteRaS-Event-Id")
        if eid == str(ev_ok.id):
            return httpx.Response(202, json={"accepted": True})
        if eid == str(ev_503.id):
            return httpx.Response(503, json={"error": "upstream down"})
        return httpx.Response(400, json={"error": "bad payload"})

    client = httpx.AsyncClient(transport=httpx.MockTransport(_handler))
    stats = await dispatch_pending_outbox_events(_FakeSession(), cfg=cfg, http_client=client)
    assert stats == {"claimed": 3, "dispatched": 1, "retried": 1, "dead_lettered": 1}
    assert ev_ok.status == "dispatched"
    assert (
        ev_503.status == "failed" and ev_503.retry_count == 1 and ev_503.next_attempt_at is not None
    )
    assert ev_400.status == "dead_letter"
    assert classify_webhook_error(429)[1] is True
    assert classify_webhook_error(422)[1] is False

    # Verify sent HMAC header is actually valid against payload
    _, req_hdrs, req_bytes = sent_requests[0]
    assert verify_webhook_signature(
        secret=cfg.WEBHOOK_HMAC_SECRET,
        timestamp=req_hdrs.get("x-nexteras-timestamp"),
        signature=req_hdrs.get("x-nexteras-signature"),
        raw_body=req_bytes,
    )


@pytest.mark.asyncio
async def test_spoofed_work_email_cannot_auto_approve_role_upgrade(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cfg = _test_settings()
    monkeypatch.setattr("app.services.profiles.settings", cfg)
    uid = uuid4()
    prof = Profile(
        id=uid,
        email="attacker@gmail.com",
        user_role="student",
        role_verification_status="verified",
    )
    saved_reqs: list[RoleUpgradeRequest] = []

    class _FakeRepo:
        async def ensure_for_user(self, user_id, email=None, **kwargs):
            return prof

        async def get_by_user_id(self, user_id):
            return prof

    class _FakeSession:
        def get_bind(self):
            return None

        def add(self, obj):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if isinstance(obj, RoleUpgradeRequest):
                saved_reqs.append(obj)

        async def execute(self, stmt):
            return SimpleNamespace(scalar_one_or_none=lambda: None)

        async def flush(self):
            return None

        async def refresh(self, obj):
            return None

        async def commit(self):
            return None

        async def rollback(self):
            return None

    svc = ProfileService(_FakeSession())
    svc._repo = _FakeRepo()

    # Spoofed @google.com claim from a Gmail account -> MUST stay pending & student
    res = await svc.request_role_upgrade(
        AuthenticatedUser(
            user_id=uid,
            email="attacker@gmail.com",
            role="authenticated",
            supabase_role="authenticated",
        ),
        RoleUpgradeRequestCreate(
            requested_role="company",
            organization_name="Google",
            work_email="hr@google.com",
        ),
    )
    assert res.status == "pending"
    assert prof.user_role == "student"

    # Spoofed .edu university claim from Yahoo account -> MUST stay pending
    res_uni = await svc.request_role_upgrade(
        AuthenticatedUser(
            user_id=uid,
            email="student@yahoo.com",
            role="authenticated",
            supabase_role="authenticated",
        ),
        RoleUpgradeRequestCreate(
            requested_role="university",
            organization_name="IIT Bombay",
            work_email="dean@iitb.ac.in",
        ),
    )
    assert res_uni.status == "pending"
    assert prof.user_role == "student"

    # Matching verified work email auto-approves company workspace cleanly
    res_ok = await svc.request_role_upgrade(
        AuthenticatedUser(
            user_id=uid,
            email="hr@google.com",
            role="authenticated",
            supabase_role="authenticated",
        ),
        RoleUpgradeRequestCreate(
            requested_role="company",
            organization_name="Google",
            work_email="hr@google.com",
        ),
    )
    assert res_ok.status == "approved"
    assert prof.user_role == "company"

    # Direct role escalation attempt via update_profile fails 403 when unverified
    prof.user_role = "student"
    prof.role_verification_status = "pending"
    prof.verified_organization_id = None
    with pytest.raises(ProblemDetailError) as exc:
        await svc.update_profile(
            AuthenticatedUser(
                user_id=uid,
                email="attacker@gmail.com",
                role="authenticated",
                supabase_role="authenticated",
            ),
            ProfileUpdateRequest(user_role="company"),
        )
    assert exc.value.status_code == 403


def test_internal_endpoints_service_auth_m11_guard_and_ssrf(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_local_rate_limits()
    cfg = _test_settings()
    monkeypatch.setattr("app.api.v1.n8n_internal.settings", cfg)
    app = create_application(cfg)

    seen_idem_keys: set[str] = set()

    class _FakeScalarList:
        def __init__(self, rows):
            self._rows = rows

        def all(self):
            return self._rows

    class _FakeRes:
        def __init__(self, row=None, rows=None, count=0):
            self._row = row
            self._rows = rows or []
            self._count = count

        def scalar_one_or_none(self):
            return self._row

        def scalar(self):
            return self._count

        def scalars(self):
            return _FakeScalarList(self._rows)

        def all(self):
            return self._rows

    class _FakeDb:
        def get_bind(self):
            return None

        def add(self, obj):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if isinstance(obj, AutomationDeliveryLog):
                seen_idem_keys.add(obj.idempotency_key)

        async def execute(self, stmt):
            sql = str(stmt)
            if "automation_delivery_logs.idempotency_key" in sql:
                # Match second deduplication probe by checking bound params or seen set
                return _FakeRes(
                    row=uuid4() if "cb:evt-dup" in seen_idem_keys and len(seen_idem_keys) else None
                )
            if "count(" in sql.lower():
                return _FakeRes(count=0)
            return _FakeRes(row=None, rows=[])

        async def commit(self):
            return None

    async def _override_db():
        yield _FakeDb()

    app.dependency_overrides[get_db_session] = _override_db
    with TestClient(app) as client:
        # 1. Scoped Service Token enforcement (must reject SUPABASE_SERVICE_ROLE_KEY)
        assert client.get("/api/v1/internal/automation/ops-health-audit").status_code == 401
        assert (
            client.get(
                "/api/v1/internal/automation/ops-health-audit",
                headers={"Authorization": f"Bearer {cfg.SUPABASE_SERVICE_ROLE_KEY}"},
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/internal/automation/ops-health-audit",
                headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
            ).status_code
            == 200
        )
        assert (
            client.get(
                "/api/v1/internal/automation/ops-health-audit",
                headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN_PREVIOUS}"},
            ).status_code
            == 200
        )

        # 2. Signed n8n callback replay/HMAC/M11 checks
        bad_cb = client.post("/api/v1/internal/webhooks/n8n-callback", json={"action": "log"})
        assert bad_cb.status_code == 403

        ts = str(int(datetime.now(UTC).timestamp()))
        m11_body = json.dumps({"action": "approve", "approvalId": str(uuid4())}).encode("utf-8")
        m11_sig = sign_webhook_payload(cfg.WEBHOOK_HMAC_SECRET, ts, m11_body)
        m11_resp = client.post(
            "/api/v1/internal/webhooks/n8n-callback",
            content=m11_body,
            headers={"X-NexteRaS-Timestamp": ts, "X-NexteRaS-Signature": m11_sig},
        )
        assert m11_resp.status_code == 403

        ok_body = json.dumps({"workflowName": "WF-06a", "action": "telemetry"}).encode("utf-8")
        ok_sig = sign_webhook_payload(cfg.WEBHOOK_HMAC_SECRET, ts, ok_body)
        r1 = client.post(
            "/api/v1/internal/webhooks/n8n-callback",
            content=ok_body,
            headers={
                "X-NexteRaS-Timestamp": ts,
                "X-NexteRaS-Signature": ok_sig,
                "X-NexteRaS-Event-Id": "evt-dup",
            },
        )
        assert r1.status_code == 200 and r1.json()["deduplicated"] is False

        # 3. SSRF block on internal opportunity ingest-batch
        ssrf_resp = client.post(
            "/api/v1/internal/opportunities/ingest-batch",
            headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
            json={
                "items": [
                    {
                        "title": "Internal SSRF Bait",
                        "organization": "Evil",
                        "description": "Attempting SSRF against loopback metadata service.",
                        "sourceUrl": "http://127.0.0.1:8000/internal/secrets",
                    }
                ]
            },
        )
        assert ssrf_resp.status_code == 200
        assert ssrf_resp.json()["insertedCount"] == 0
        assert len(ssrf_resp.json()["rejected"]) == 1


def _make_hs256_jwt(user_id, email: str, secret: str) -> str:
    return jwt.encode(
        {
            "sub": str(user_id),
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "iat": int(datetime.now(UTC).timestamp()),
            "exp": int(datetime.now(UTC).timestamp()) + 3600,
        },
        secret,
        algorithm="HS256",
    )


def test_portals_tenant_isolation_company_and_university(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_local_rate_limits()
    cfg = _test_settings()
    app = create_application(cfg)

    org_a = uuid4()
    org_b = uuid4()
    comp_user_id = uuid4()
    uni_user_id = uuid4()

    comp_profile = Profile(
        id=comp_user_id,
        email="recruiter@org-a.com",
        user_role="company",
        role_verification_status="verified",
        verified_organization_id=org_a,
    )
    uni_profile = Profile(
        id=uni_user_id,
        email="dean@iitb.ac.in",
        user_role="university",
        role_verification_status="verified",
        verified_university_name="IIT Bombay",
    )
    other_org_opp_id = uuid4()
    unowned_opp_id = uuid4()
    other_org_app_id = uuid4()
    unowned_app_id = uuid4()
    other_college_sp_id = uuid4()

    other_opp = Opportunity(
        id=other_org_opp_id,
        title="Org B Role",
        organization="Org B",
        organization_id=org_b,
        type="internship",
        location="Remote",
        description="Org B opp",
        source_url="https://orgb.example.com/1",
        is_active=True,
    )
    unowned_opp = Opportunity(
        id=unowned_opp_id,
        title="Legacy Public Opp",
        organization="Public",
        organization_id=None,
        type="internship",
        location="Remote",
        description="No org owner",
        source_url="https://public.example.com/1",
        is_active=True,
    )
    other_app = Application(
        id=other_org_app_id,
        user_id=uuid4(),
        opportunity_id=other_org_opp_id,
        status="submitted",
    )
    unowned_app = Application(
        id=unowned_app_id,
        user_id=uuid4(),
        opportunity_id=unowned_opp_id,
        status="submitted",
    )
    other_college_sp = StudentProfile(
        id=other_college_sp_id,
        user_id=uuid4(),
        college_name="MIT Manipal",
        degree="B.Tech",
        branch="CSE",
        graduation_year=2027,
    )

    class _FakeDb:
        async def get(self, model, key):
            if model is Profile and key == comp_user_id:
                return comp_profile
            if model is Profile and key == uni_user_id:
                return uni_profile
            if model is Application and key == other_org_app_id:
                return other_app
            if model is Application and key == unowned_app_id:
                return unowned_app
            if model is Opportunity and key == other_org_opp_id:
                return other_opp
            if model is Opportunity and key == unowned_opp_id:
                return unowned_opp
            if model is StudentProfile and key == other_college_sp_id:
                return other_college_sp
            return None

        async def execute(self, stmt):
            sql = str(stmt).lower()
            if "from public.profiles" in sql:
                params = list(stmt.compile().params.values())
                if comp_user_id in params:
                    return SimpleNamespace(scalar_one_or_none=lambda: comp_profile)
                if uni_user_id in params:
                    return SimpleNamespace(scalar_one_or_none=lambda: uni_profile)
                return SimpleNamespace(scalar_one_or_none=lambda: None)
            return SimpleNamespace(
                all=lambda: [],
                scalars=lambda: SimpleNamespace(all=lambda: []),
                scalar=lambda: 0,
                scalar_one_or_none=lambda: None,
            )

        async def commit(self):
            return None

    async def _override_db():
        yield _FakeDb()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)
    comp_tok = _make_hs256_jwt(comp_user_id, comp_profile.email, cfg.SUPABASE_JWT_SECRET)
    uni_tok = _make_hs256_jwt(uni_user_id, uni_profile.email, cfg.SUPABASE_JWT_SECRET)

    with TestClient(app) as client:
        # Cross-company advance blocked (different org -> 403, unowned org=None -> 403)
        r_cross = client.patch(
            f"/api/v1/company/applications/{other_org_app_id}/advance",
            headers={"Authorization": f"Bearer {comp_tok}"},
            json={"status": "eligible"},
        )
        assert r_cross.status_code == 403

        r_unowned = client.patch(
            f"/api/v1/company/applications/{unowned_app_id}/advance",
            headers={"Authorization": f"Bearer {comp_tok}"},
            json={"status": "eligible"},
        )
        assert r_unowned.status_code == 403

        # Cross-university student verification blocked -> 403
        r_uni_cross = client.post(
            f"/api/v1/university/students/{other_college_sp_id}/verify",
            headers={"Authorization": f"Bearer {uni_tok}"},
            json={"credentialType": "academic_transcript", "notes": "Cross college test"},
        )
        assert r_uni_cross.status_code == 403


def test_match_students_requires_deterministic_eligible_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_local_rate_limits()
    cfg = _test_settings()
    monkeypatch.setattr("app.api.v1.n8n_internal.settings", cfg)
    app = create_application(cfg)

    opp_id = uuid4()
    low_cgpa_user = uuid4()
    elig_user = uuid4()

    opp = Opportunity(
        id=opp_id,
        title="Backend Intern",
        organization="NexteRaS Partner",
        type="internship",
        location="Remote",
        description="Python and FastAPI backend internship",
        source_url="https://partner.example.com/backend",
        is_active=True,
    )
    opp.eligibility = OpportunityEligibility(
        opportunity_id=opp_id,
        min_cgpa=8.5,
        required_skills=["Python", "FastAPI"],
    )

    sp_fail = StudentProfile(
        id=uuid4(),
        user_id=low_cgpa_user,
        college_name="IIT Bombay",
        degree="B.Tech",
        branch="CSE",
        graduation_year=2027,
        cgpa=6.2,
        skills=["Python", "FastAPI"],
    )
    sp_ok = StudentProfile(
        id=uuid4(),
        user_id=elig_user,
        college_name="IIT Bombay",
        degree="B.Tech",
        branch="CSE",
        graduation_year=2027,
        cgpa=9.1,
        skills=["Python", "FastAPI", "PostgreSQL"],
    )
    prof_ok = Profile(
        id=elig_user, email="top@iitb.ac.in", full_name="Aditi Rao", preferred_language="en"
    )
    pref_awake = UserPreferences(
        user_id=elig_user,
        email_digest=True,
        email_urgent=True,
        whatsapp_urgent=False,
        whatsapp_verified=False,
        calendar_invites=True,
        timezone="Asia/Kolkata",
        quiet_hours_start=0,
        quiet_hours_end=0,
        unsubscribed_all=False,
    )

    class _FakeDb:
        async def get(self, model, key):
            if model is Profile and key == elig_user:
                return prof_ok
            return None

        async def execute(self, stmt):
            sql = str(stmt).lower()
            if "from public.opportunities" in sql and "opportunity_embeddings" not in sql:
                return SimpleNamespace(scalar_one_or_none=lambda: opp)
            if "from public.student_profiles" in sql:
                return SimpleNamespace(
                    scalars=lambda: SimpleNamespace(all=lambda: [sp_fail, sp_ok])
                )
            if "from public.user_preferences" in sql:
                return SimpleNamespace(scalar_one_or_none=lambda: pref_awake)
            if "from public.resumes" in sql:
                return SimpleNamespace(scalars=lambda: SimpleNamespace(all=lambda: []))
            return SimpleNamespace(scalar_one_or_none=lambda: None, scalar=lambda: 0)

    async def _override_db():
        yield _FakeDb()

    app.dependency_overrides[get_db_session] = _override_db
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/internal/automation/match-students",
            headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
            json={"opportunityId": str(opp_id), "minScore": 50.0, "limit": 20},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["eligibleMatchCount"] == 1
        assert body["matches"][0]["userId"] == str(elig_user)


@pytest.mark.asyncio
async def test_try_upsert_student_embedding_handles_slow_adapter_non_blocking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time

    from app.services import profiles as prof_mod

    class _SlowAdapter:
        def embed_one(self, text: str):
            time.sleep(0.25)
            return ([0.1] * 384, "mini-lm", "v1")

    orig_wait_for = prof_mod.asyncio.wait_for

    async def _fast_timeout(coro, timeout=None):
        return await orig_wait_for(coro, timeout=0.05)

    monkeypatch.setattr(prof_mod.asyncio, "wait_for", _fast_timeout)
    ok = await prof_mod.try_upsert_student_embedding(
        AsyncMock(),
        uuid4(),
        "Python FastAPI student profile text",
        embedding_adapter=_SlowAdapter(),
    )
    assert ok is False


def test_delivery_receipt_nullifies_missing_outbox_fk_on_postgresql(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_local_rate_limits()
    cfg = _test_settings()
    monkeypatch.setattr("app.api.v1.n8n_internal.settings", cfg)
    app = create_application(cfg)

    uid = uuid4()
    missing_outbox_id = uuid4()
    inserted_vals: list[dict] = []
    updated_welcome = False

    class _FakePgDb:
        def get_bind(self):
            return SimpleNamespace(dialect=SimpleNamespace(name="postgresql"))

        async def execute(self, stmt):
            nonlocal updated_welcome
            sql = str(stmt).lower()
            if "from public.automation_outbox_events" in sql:
                return SimpleNamespace(scalar_one_or_none=lambda: None)
            if "from public.profiles" in sql:
                return SimpleNamespace(scalar_one_or_none=lambda: uid)
            if "insert into public.automation_delivery_logs" in sql:
                params = stmt.compile().params
                inserted_vals.append(dict(params))
                return SimpleNamespace(scalar_one_or_none=lambda: uuid4())
            if "update public.profiles" in sql:
                updated_welcome = True
                return SimpleNamespace(scalar_one_or_none=lambda: None)
            return SimpleNamespace(scalar_one_or_none=lambda: None)

        async def commit(self):
            return None

    async def _override_db():
        yield _FakePgDb()

    app.dependency_overrides[get_db_session] = _override_db
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/internal/webhooks/delivery-receipt",
            headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
            json={
                "outboxEventId": str(missing_outbox_id),
                "workflowName": "WF-00b",
                "channel": "email",
                "userId": str(uid),
                "idempotencyKey": f"wf00b:email:{uid}",
                "providerMessageId": "resend_msg_123",
                "deliveryStatus": "sent",
                "markWelcomeSent": True,
            },
        )
        assert resp.status_code == 200
        assert resp.json()["recorded"] is True
        assert inserted_vals and inserted_vals[0]["outbox_event_id"] is None
        assert inserted_vals[0]["user_id"] == uid
        assert updated_welcome is True
