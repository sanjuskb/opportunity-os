"""Unit tests covering Environment A vs B isolation, RBAC governance, Olostep/Crustdata upgrades & Gemini routing."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.automation.playwright_runner import assert_sandbox_opportunity_allowed
from app.core.config import Settings
from app.core.errors import ProblemDetailError
from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
from app.core.security_middleware import reset_local_rate_limits
from app.db.session import get_db_session
from app.integrations.crustdata import CrustdataClient
from app.integrations.gemini import GeminiClient
from app.main import create_application
from app.services.intelligence import _canonicalize_url, _is_noise_or_listicle

JWT_SECRET = f"arch-unit-{uuid4().hex}-{uuid4().hex}"


def _token(user_id: UUID) -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def test_environment_a_real_vs_environment_b_sandbox_isolation() -> None:
    real_opp = SimpleNamespace(
        opportunity_environment="real",
        is_simulated=False,
        application_execution_mode="external_manual",
        source_url="https://careers.google.com/jobs/123",
    )
    with pytest.raises(ProblemDetailError) as exc:
        assert_sandbox_opportunity_allowed(real_opp)  # type: ignore[arg-type]
    assert exc.value.status_code == 403
    assert "real_external_submission_forbidden" in exc.value.problem_type

    disguised_external_sandbox = SimpleNamespace(
        opportunity_environment="simulation",
        is_simulated=True,
        application_execution_mode="sandbox_autonomous",
        source_url="https://evil-external.com/phishing",
    )
    with pytest.raises(ProblemDetailError) as exc_host:
        assert_sandbox_opportunity_allowed(disguised_external_sandbox)  # type: ignore[arg-type]
    assert exc_host.value.status_code == 403

    valid_sandbox = SimpleNamespace(
        opportunity_environment="simulation",
        is_simulated=True,
        application_execution_mode="sandbox_autonomous",
        source_url="/sandbox/apply/kaveri-cloud-backend-intern",
    )
    resolved = assert_sandbox_opportunity_allowed(valid_sandbox)  # type: ignore[arg-type]
    assert resolved == "http://127.0.0.1:3000/sandbox/apply/kaveri-cloud-backend-intern"


def test_noise_filter_and_canonical_url_normalization() -> None:
    assert _is_noise_or_listicle("Top 10 Internships in India 2026", "https://example.com/list")
    assert _is_noise_or_listicle("ML Intern Roadmap", "https://www.youtube.com/watch?v=123")
    assert not _is_noise_or_listicle(
        "Software Engineering Intern | GE Vernova",
        "https://careers.gevernova.com/software-engineering-intern/job/R5050069",
    )
    cleaned = _canonicalize_url(
        "https://careers.gevernova.com/job/R5050069/?utm_source=olostep&ref=1#section"
    )
    assert cleaned == "https://careers.gevernova.com/job/R5050069?ref=1"


@pytest.mark.asyncio
async def test_crustdata_job_listings_normalization() -> None:
    def _handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/job/search")
        return httpx.Response(
            200,
            json={
                "job_listings": [
                    {
                        "crustdata_job_id": 999,
                        "job_details": {
                            "title": "Software Engineering Intern",
                            "url": "https://careers.postman.com/jobs/1",
                            "source": "greenhouse",
                            "employment_type": "internship",
                        },
                        "company": {
                            "basic_info": {"name": "Postman", "primary_domain": "postman.com"},
                            "locations": {
                                "country": "India",
                                "state": "Karnataka",
                                "city": "Bengaluru",
                            },
                        },
                    }
                ]
            },
        )

    client = CrustdataClient(
        Settings(CRUSTDATA_API_KEY="crust_live_test_key_12345"),
        transport=httpx.MockTransport(_handler),
    )
    jobs = await client.search_jobs("Software", location="India", limit=5)
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Software Engineering Intern"
    assert jobs[0]["company"] == "Postman"
    assert jobs[0]["city"] == "Bengaluru"


@pytest.mark.asyncio
async def test_gemini_multi_key_and_exact_model_attribution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_keys: list[str] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            seen_keys.append(headers["x-goog-api-key"])
            if "gemini-3-flash-preview" in url:
                return httpx.Response(
                    429, json={"error": "quota"}, request=httpx.Request("POST", url)
                )
            return httpx.Response(
                200,
                json={"candidates": [{"content": {"parts": [{"text": "Fallback OK"}]}}]},
                request=httpx.Request("POST", url),
            )

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    res = await GeminiClient(api_key="test-key-1").chat_with_tools(
        user_message="Hello", language="en"
    )
    assert res.provider == "gemini"
    assert res.reply == "Fallback OK"
    assert res.model != "gemini-3-flash-preview"


def test_rbac_blocks_unverified_role_self_elevation() -> None:
    reset_local_rate_limits()
    uid = uuid4()
    prof = SimpleNamespace(
        id=uid,
        email="student@gmail.com",
        full_name="Student User",
        avatar_url=None,
        preferred_language="en",
        user_role="student",
        role_verification_status="verified",
        verified_organization_id=None,
        verified_university_name=None,
    )

    class _Res:
        def __init__(self, obj=None):
            self._obj = obj

        def scalar_one_or_none(self):
            return self._obj

    class _FakeDb:
        def add(self, obj):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()

        async def flush(self):
            return None

        async def refresh(self, obj):
            return None

        async def commit(self):
            return None

        async def execute(self, stmt):
            return _Res(prof)

    async def _override_db():
        yield _FakeDb()

    cfg = Settings(
        ENVIRONMENT="development",
        REDIS_URL="",
        SUPABASE_JWT_SECRET=JWT_SECRET,
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
    )
    app = create_application(cfg)
    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)

    with TestClient(app) as client:
        hdrs = {"Authorization": f"Bearer {_token(uid)}"}
        resp = client.put("/api/v1/users/me", headers=hdrs, json={"userRole": "company"})
        assert resp.status_code == 403

        bad_email = client.post(
            "/api/v1/users/me/role-request",
            headers=hdrs,
            json={
                "requestedRole": "university",
                "organizationName": "Test Univ",
                "workEmail": "personal@gmail.com",
            },
        )
        assert bad_email.status_code == 422


def test_dev_email_fallback_endpoint_not_exposed() -> None:
    """Part 3.2 security rule: registration/login must never expose dev OTPs or public fallback endpoints."""
    test_app = create_application(Settings(ENVIRONMENT="development", REDIS_URL=""))
    with TestClient(test_app) as client:
        resp = client.post(
            "/api/v1/auth/dev-email-fallback",
            json={"mode": "signup", "email": "student@test.local", "password": "Password123!"},
        )
        assert resp.status_code == 404


def test_canonical_career_passport_helper_and_completeness() -> None:
    from types import SimpleNamespace

    from app.services.career_passports import (
        build_canonical_student_text,
        compute_passport_completeness,
    )

    profile = SimpleNamespace(full_name="Aarav Sharma")
    student = SimpleNamespace(
        degree="B.Tech",
        branch="CSE",
        college_name="NIT Trichy",
        state="Tamil Nadu",
        bio="Backend Engineer",
        career_goals="Build distributed ML APIs",
        skills=["Python", "FastAPI", "PostgreSQL"],
        interests=["Distributed Systems"],
        preferred_roles=["Backend Intern"],
        preferred_locations=["Bengaluru"],
        preferred_industries=["Developer Tools"],
        languages=["English", "Hindi"],
    )
    passport = SimpleNamespace(
        projects=[{"title": "Queue Engine", "description": "Async worker"}] ,
        work_experience=[],
        certifications=[],
        coursework=[],
        verified_achievements=[],
    )
    text = build_canonical_student_text(student, passport, [])
    assert "Build distributed ML APIs" in text
    assert "Queue Engine" in text
    assert "FastAPI" in text

    score, missing = compute_passport_completeness(profile, student, passport, [], [])
    assert score == 80
    assert missing == ["education_or_credentials", "resume"]


def test_sandbox_route_path_isolation_and_docx_export() -> None:
    import io
    import zipfile

    from app.services.resume_pdf import render_resume_docx, render_resume_pdf

    # Even on allowed localhost host, non-/sandbox/ paths must be blocked strictly
    disallowed_path_opp = SimpleNamespace(
        opportunity_environment="simulation",
        is_simulated=True,
        application_execution_mode="sandbox_autonomous",
        source_url="http://127.0.0.1:3000/overview",
    )
    with pytest.raises(ProblemDetailError) as exc_path:
        assert_sandbox_opportunity_allowed(disallowed_path_opp)  # type: ignore[arg-type]
    assert exc_path.value.status_code == 403

    sample_content = {
        "profile": {
            "full_name": "Ananya Iyer",
            "email": "ananya@nitk.edu.in",
            "degree": "B.Tech",
            "branch_or_specialization": "CSE",
            "graduation_year": 2027,
            "cgpa": 9.1,
        },
        "summary": "Backend engineer focused on FastAPI and PostgreSQL.",
        "skills": ["Python", "FastAPI", "PostgreSQL"],
        "projects": [{"title": "NexteRaS Queue", "description": "ARQ + Redis worker"}],
    }
    pdf_bytes = render_resume_pdf("Ananya ATS Resume", sample_content)
    assert pdf_bytes.startswith(b"%PDF-")

    docx_bytes = render_resume_docx("Ananya ATS Resume", sample_content)
    assert docx_bytes.startswith(b"PK\x03\x04")
    with zipfile.ZipFile(io.BytesIO(docx_bytes)) as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "word/document.xml" in names
        doc_xml = zf.read("word/document.xml").decode("utf-8")
        assert "Ananya Iyer" in doc_xml
        assert "FastAPI" in doc_xml


def test_voice_career_tool_declarations_cover_full_lifecycle() -> None:
    from app.integrations.gemini import CAREER_TOOL_DECLARATIONS

    names = {t["name"] for t in CAREER_TOOL_DECLARATIONS}
    for required in (
        "search_opportunities",
        "check_eligibility",
        "get_career_passport",
        "list_applications",
        "generate_resume_from_passport",
        "tailor_resume",
        "prepare_application",
        "start_mock_interview",
        "create_watchtower_monitor",
    ):
        assert required in names


def test_sandbox_production_blocks_both_localhost_and_127_loopback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from uuid import uuid4

    from app.automation.playwright_runner import assert_sandbox_opportunity_allowed
    from app.core.config import Settings
    from app.core.errors import ProblemDetailError
    from app.models.entities import Opportunity

    prod_settings = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SUPABASE_URL="https://example.supabase.co",
        REDIS_URL="redis://localhost:6379/0",
        PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS="sandbox.nexteras.in",
    )
    monkeypatch.setattr("app.automation.playwright_runner.settings", prod_settings)

    for loopback_url in (
        "https://localhost:3000/sandbox/apply/kaveri-cloud-backend-intern",
        "https://127.0.0.1:3000/sandbox/apply/kaveri-cloud-backend-intern",
    ):
        opp = Opportunity(
            id=uuid4(),
            title="Sandbox Loopback Check",
            organization="Kaveri Cloud",
            location="Bengaluru",
            type="internship",
            description="desc",
            source_url=loopback_url,
            source_provider="sandbox",
            opportunity_environment="simulation",
            is_simulated=True,
            application_execution_mode="sandbox_autonomous",
        )
        with pytest.raises(ProblemDetailError) as exc_info:
            assert_sandbox_opportunity_allowed(opp, portal_url=loopback_url)
        assert exc_info.value.status_code == 403


def test_sandbox_submission_rejects_manipulated_execution_mode_or_external_url() -> None:
    from datetime import UTC, datetime, timedelta
    from uuid import uuid4

    import jwt
    from fastapi.testclient import TestClient

    from app.core.config import Settings
    from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
    from app.core.security_middleware import reset_local_rate_limits
    from app.db.session import get_db_session
    from app.main import create_application
    from app.models.entities import Opportunity

    reset_local_rate_limits()
    jwt_secret = "test-arch-secret-32-bytes-minimum-len"
    cfg = Settings(
        ENVIRONMENT="development",
        REDIS_URL="",
        SUPABASE_JWT_SECRET=jwt_secret,
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
    )
    user_id = uuid4()
    opp_bad_mode = Opportunity(
        id=uuid4(),
        title="Simulated Bad Mode",
        organization="Kaveri Cloud",
        location="Bengaluru",
        type="internship",
        description="desc",
        source_url="http://localhost:3000/sandbox/apply/kaveri",
        source_provider="sandbox",
        opportunity_environment="simulation",
        is_simulated=True,
        application_execution_mode="external_manual",
    )
    opp_bad_url = Opportunity(
        id=uuid4(),
        title="Simulated Bad URL",
        organization="Kaveri Cloud",
        location="Bengaluru",
        type="internship",
        description="desc",
        source_url="https://external.example.com/careers/apply",
        source_provider="sandbox",
        opportunity_environment="simulation",
        is_simulated=True,
        application_execution_mode="sandbox_autonomous",
    )
    opps = {opp_bad_mode.id: opp_bad_mode, opp_bad_url.id: opp_bad_url}

    class _FakeDb:
        async def get(self, model, key):
            if model is Opportunity:
                return opps.get(key)
            return None

    async def _override_db():
        yield _FakeDb()

    app = create_application(cfg)
    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)

    now = datetime.now(UTC)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        jwt_secret,
        algorithm="HS256",
    )

    with TestClient(app) as client:
        for bad_opp_id in (opp_bad_mode.id, opp_bad_url.id):
            resp = client.post(
                "/api/v1/sandbox/submissions",
                headers={"Authorization": f"Bearer {token}"},
                json={
                    "opportunityId": str(bad_opp_id),
                    "fullName": "Aarav Sharma",
                    "email": "aarav@iitb.ac.in",
                    "college": "IIT Bombay",
                    "degree": "B.Tech CSE",
                },
            )
            assert resp.status_code == 403
            assert resp.json()["type"] == "urn:problem:real_external_submission_forbidden"


def test_watchtower_patch_updates_monitor_and_enforces_ownership_and_ssrf() -> None:
    from datetime import UTC, datetime, timedelta
    from uuid import uuid4

    import jwt
    from fastapi.testclient import TestClient

    from app.core.config import Settings
    from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
    from app.core.security_middleware import reset_local_rate_limits
    from app.db.session import get_db_session
    from app.main import create_application
    from app.models.entities import OpportunityMonitor

    reset_local_rate_limits()
    jwt_secret = "test-wt-secret-32-bytes-minimum-len!!"
    cfg = Settings(
        ENVIRONMENT="development",
        REDIS_URL="",
        SUPABASE_JWT_SECRET=jwt_secret,
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
    )
    owner_id = uuid4()
    other_id = uuid4()
    monitor_id = uuid4()
    monitor = OpportunityMonitor(
        id=monitor_id,
        user_id=owner_id,
        target_organization="Razorpay Careers",
        criteria={"frequency": "daily", "targetUrl": "https://razorpay.com/jobs"},
        is_active=True,
        created_at=datetime.now(UTC),
    )

    class _Res:
        def __init__(self, obj):
            self._obj = obj

        def scalar_one_or_none(self):
            return self._obj

    class _WatchtowerDb:
        async def execute(self, stmt):
            params = set(stmt.compile().params.values())
            if monitor.id in params and monitor.user_id in params:
                return _Res(monitor)
            return _Res(None)

        async def commit(self):
            return None

        async def refresh(self, obj):
            return None

    async def _override_db():
        yield _WatchtowerDb()

    app = create_application(cfg)
    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)

    now = datetime.now(UTC)

    def _tok(uid):
        return jwt.encode(
            {
                "sub": str(uid),
                "role": "authenticated",
                "aud": "authenticated",
                "iss": "https://example.supabase.co/auth/v1",
                "iat": int(now.timestamp()),
                "exp": int((now + timedelta(hours=1)).timestamp()),
            },
            jwt_secret,
            algorithm="HS256",
        )

    with TestClient(app) as client:
        ok = client.patch(
            f"/api/v1/watchtower/monitors/{monitor_id}",
            headers={"Authorization": f"Bearer {_tok(owner_id)}"},
            json={
                "frequency": "hourly",
                "isActive": False,
                "targetUrl": "https://careers.razorpay.com",
            },
        )
        assert ok.status_code == 200
        body = ok.json()
        assert body["isActive"] is False
        assert body["criteria"]["frequency"] == "hourly"
        assert body["criteria"]["targetUrl"] == "https://careers.razorpay.com"

        ssrf = client.patch(
            f"/api/v1/watchtower/monitors/{monitor_id}",
            headers={"Authorization": f"Bearer {_tok(owner_id)}"},
            json={"targetUrl": "http://127.0.0.1:8000/admin"},
        )
        assert ssrf.status_code == 422

        forbidden = client.patch(
            f"/api/v1/watchtower/monitors/{monitor_id}",
            headers={"Authorization": f"Bearer {_tok(other_id)}"},
            json={"frequency": "weekly"},
        )
        assert forbidden.status_code == 404

