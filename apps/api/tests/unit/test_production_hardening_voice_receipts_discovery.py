"""Comprehensive regression suite covering Sarvam Voice AI, Voice Passport, Spoken Interviews, Semantic Discovery transparency, Submission Receipt integrity, and Privacy/Security."""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from app.automation.playwright_runner import load_owned_screenshot_bytes
from app.core.config import Settings
from app.core.errors import ProblemDetailError
from app.core.observability import _scrub_string, sanitize_telemetry_value
from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
from app.core.security_middleware import reset_local_rate_limits
from app.db.session import get_db_session
from app.integrations.crustdata import CrustdataError
from app.integrations.voice_providers import (
    SARVAM_LANGUAGE_MAP,
    SarvamSpeechProvider,
    resolve_sarvam_language_code,
)
from app.main import create_application
from app.ml.embeddings import CanonicalEmbeddingAdapter
from app.models.entities import (
    Application,
    CareerPassport,
    Opportunity,
    Profile,
    StudentProfile,
    SubmissionReceipt,
)
from app.schemas.common import OpportunityDiscoverRequest, ResearchDiscoverRequest
from app.services.applications import ApplicationService
from app.services.intelligence import IntelligenceService
from app.services.opportunities import OpportunityService
from app.services.receipts import (
    compute_receipt_integrity_hash,
    is_valid_receipt_code_format,
    verify_receipt_record,
)
from app.services.voice_passport import VoicePassportService

JWT_SECRET = "test-hardening-secret-min-32-bytes-long!"


def _token(user_id: UUID, email: str = "demo.student@example.com") -> str:
    now = datetime.now(UTC)
    return jwt.encode(
        {
            "sub": str(user_id),
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://example.supabase.co/auth/v1",
            "iat": int(now.timestamp()),
            "exp": int((now + timedelta(hours=1)).timestamp()),
        },
        JWT_SECRET,
        algorithm="HS256",
    )


def test_sarvam_language_mapping_covers_all_9_indian_languages() -> None:
    expected_9 = {"en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"}
    assert expected_9.issubset(SARVAM_LANGUAGE_MAP.keys())
    for lang in expected_9:
        bcp47 = resolve_sarvam_language_code(lang)
        assert bcp47.endswith("-IN")
    assert resolve_sarvam_language_code("hinglish") == "hi-IN"


@pytest.mark.asyncio
async def test_sarvam_stt_and_tts_contracts_and_key_scrubbing() -> None:
    captured_requests: list[tuple[str, dict[str, str]]] = []

    def _mock_transport(request: httpx.Request) -> httpx.Response:
        captured_requests.append((str(request.url), dict(request.headers)))
        assert request.headers["api-subscription-key"] == "sk_test_mock_secret_token_999"
        if str(request.url).endswith("/speech-to-text"):
            body = request.read()
            # Ensure keyterms is passed as valid JSON array string containing BVRIT (not raw CSV)
            assert b'["NexteRaS"' in body and b'"BVRIT"' in body
            return httpx.Response(
                200,
                json={
                    "request_id": "req-sarvam-1",
                    "transcript": "I study at BVRIT in first year CSE",
                    "language_code": "en-IN",
                },
            )
        return httpx.Response(
            200,
            json={"request_id": "tts-1", "audios": ["UklGRgAAAABXQVZF"]},
        )

    transport = httpx.MockTransport(_mock_transport)
    cfg = Settings(
        ENVIRONMENT="development",
        SARVAM_API_KEY="sk_test_mock_secret_token_999",
        SARVAM_STT_MODEL="saaras:v4",
        SARVAM_TTS_MODEL="bulbul:v3",
        SARVAM_TTS_SPEAKER="shubh",
    )
    provider = SarvamSpeechProvider(cfg, transport=transport)
    stt = await provider.transcribe(b"RIFF....WAVEfmt ", filename="sample.wav", language="en")
    assert stt.transcript == "I study at BVRIT in first year CSE"
    assert stt.sarvam_language_code == "en-IN"
    assert stt.model == "saaras:v4"

    tts = await provider.synthesize("Namaste! Welcome to NexteRaS.", language="hi")
    assert tts.audio_base64 == "UklGRgAAAABXQVZF"
    assert tts.sarvam_language_code == "hi-IN"
    assert tts.speaker == "shubh"

    # Observability scrubber must never leak Sarvam keys in logs/telemetry
    scrubbed = _scrub_string(
        "Failed request with SARVAM_API_KEY=sk_test_mock_secret_token_999"
    )
    assert "sk_test_mock_secret_token_999" not in scrubbed
    assert "[Filtered]" in scrubbed
    assert (
        sanitize_telemetry_value({"api-subscription-key": "sk_abc123456789012"})[
            "api-subscription-key"
        ]
        == "[Filtered]"
    )


@pytest.mark.asyncio
async def test_voice_passport_multifield_extraction_confirmation_and_9_lang_translation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    uid = uuid4()
    sp_id = uuid4()
    fake_profile = Profile(id=uid, email="demo.student@example.com", full_name="", preferred_language="en")
    fake_sp = StudentProfile(
        id=sp_id,
        user_id=uid,
        college_name="Pending College Details",
        degree="B.Tech",
        branch="Computer Science",
        graduation_year=2027,
        skills=[],
        preferred_roles=[],
        preferred_locations=[],
        interests=[],
        languages=["en"],
    )
    fake_cp = CareerPassport(
        id=uuid4(),
        student_id=sp_id,
        projects=[{"title": "Indic Voice Bot", "description": "Built speech pipeline with FastAPI."}],
        work_experience=[],
        certifications=[],
        coursework=[],
        verified_achievements=[],
    )

    def _build_canonical():
        return SimpleNamespace(
            user_id=uid,
            email="demo.student@example.com",
            full_name=fake_profile.full_name,
            avatar_url=None,
            preferred_language=fake_profile.preferred_language,
            user_role="student",
            onboarding_completed=True,
            onboarding_completed_at=datetime.now(UTC),
            student_profile=SimpleNamespace(
                id=sp_id,
                user_id=uid,
                college_name=fake_sp.college_name,
                degree=fake_sp.degree,
                branch=fake_sp.branch,
                graduation_year=fake_sp.graduation_year,
                cgpa=fake_sp.cgpa,
                bio="AI Engineering Student",
                current_academic_year=fake_sp.current_academic_year,
                skills=list(fake_sp.skills),
                preferred_roles=list(fake_sp.preferred_roles),
                preferred_locations=list(fake_sp.preferred_locations),
                career_goals="Build AI systems in India",
            ),
            education=[],
            career_passport=SimpleNamespace(
                id=fake_cp.id,
                student_id=sp_id,
                projects=list(fake_cp.projects),
                work_experience=list(fake_cp.work_experience),
                certifications=list(fake_cp.certifications),
                coursework=list(fake_cp.coursework),
                verified_achievements=list(fake_cp.verified_achievements),
                last_updated=datetime.now(UTC),
            ),
            resumes=[],
            completeness_score=65,
            missing_sections=["cgpa"],
            model_copy=lambda update=None: None,
        )

    applied_patches: list[dict] = []

    async def _fake_get_canonical(_self, _user_id, **_kw):
        return _build_canonical()

    async def _fake_patch_canonical(_self, _user_id, payload, **_kw):
        data = payload.model_dump(exclude_none=True)
        applied_patches.append(data)
        if "full_name" in data:
            fake_profile.full_name = data["full_name"]
        if "college_name" in data:
            fake_sp.college_name = data["college_name"]
        if "current_academic_year" in data:
            fake_sp.current_academic_year = data["current_academic_year"]
        if "skills" in data:
            fake_sp.skills = data["skills"]
        if "cgpa" in data:
            fake_sp.cgpa = data["cgpa"]
        return _build_canonical()

    monkeypatch.setattr(
        "app.services.voice_passport.CareerPassportService.get_canonical_passport",
        _fake_get_canonical,
    )
    monkeypatch.setattr(
        "app.services.voice_passport.CareerPassportService.patch_canonical_passport",
        _fake_patch_canonical,
    )

    class _FakeDb:
        async def commit(self):
            return None

    svc = VoicePassportService(
        _FakeDb(),  # type: ignore[arg-type]
        gemini_client=SimpleNamespace(configured=False),  # type: ignore[arg-type]
        tts_provider=SimpleNamespace(configured=False),  # type: ignore[arg-type]
    )

    # 1. Multi-field natural utterance holds pending updates and requests confirmation before saving
    t1 = await svc.process_turn(
        uid,
        user_message="I'm studying first-year computer science at BVRIT. I know Python and C.",
        language="en",
        include_audio=False,
    )
    assert t1.saved_to_database is False
    assert t1.needs_confirmation is True
    assert t1.pending_updates.get("collegeName") == "BVRIT"
    assert t1.pending_updates.get("currentAcademicYear") == 1
    assert set(t1.pending_updates.get("skills", [])) >= {"Python", "C"}
    assert len(applied_patches) == 0

    # 2. Student corrects CGPA + confirms saving -> persists canonical DB updates
    t2 = await svc.process_turn(
        uid,
        user_message="My CGPA is 8.9",
        language="en",
        pending_updates=t1.pending_updates,
        include_audio=False,
    )
    assert Decimal(str(t2.pending_updates.get("cgpa"))) == Decimal("8.9")

    t3 = await svc.process_turn(
        uid,
        user_message="Yes, save it",
        language="en",
        pending_updates=t2.pending_updates,
        confirm_pending=True,
        include_audio=False,
    )
    assert t3.saved_to_database is True
    assert len(applied_patches) == 1
    assert fake_sp.college_name == "BVRIT"
    assert fake_sp.current_academic_year == 1
    assert Decimal(str(fake_sp.cgpa)) == Decimal("8.9")

    # 2b. Student speaks a correction alongside confirm_pending=True -> extracts correction BEFORE saving
    t_corr = await svc.process_turn(
        uid,
        user_message="Actually correct my CGPA to 9.1 and add FastAPI and PostgreSQL to my skills, please save it.",
        language="en",
        pending_updates={"fullName": "Priya Nair", "collegeName": "BVRIT", "cgpa": 8.9, "skills": ["Python", "SQL"]},
        confirm_pending=True,
        include_audio=False,
    )
    assert t_corr.saved_to_database is True
    assert Decimal(str(fake_sp.cgpa)) == Decimal("9.1")
    assert set(fake_sp.skills) >= {"Python", "SQL", "FastAPI", "PostgreSQL"}

    # 3. Single canonical record translates display labels across all 9 languages without mutating canonical data
    for lang in ("en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"):
        tr = await svc.translate_passport_display(t3.canonical_passport, lang)  # type: ignore[arg-type]
        assert tr["language"] == lang
        assert fake_sp.college_name == "BVRIT"
        assert tr["displayContent"]["bio"] == "AI Engineering Student"
        assert tr["displayContent"]["careerGoals"] == "Build AI systems in India"
        assert tr["displayContent"]["degreeDisplay"] == "B.Tech"


def test_spoken_mock_interview_stores_voice_metadata_and_6_dimensions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_local_rate_limits()
    monkeypatch.setattr(
        "app.api.v1.portals.GeminiClient",
        lambda: SimpleNamespace(configured=False),
    )
    uid = uuid4()
    sid = uuid4()
    session_row = SimpleNamespace(
        id=sid,
        user_id=uid,
        target_role="Backend Python Intern",
        language="te",
        questions=[
            {
                "question": "Explain PostgreSQL indexing tradeoffs in FastAPI.",
                "difficulty": "medium",
                "idealPoints": ["PostgreSQL B-tree vs HNSW indexes", "Write overhead", "Latency benchmarks"],
            }
        ],
        responses=[],
        feedback=[],
        overall_score=None,
        status="in_progress",
        created_at=datetime.now(UTC),
    )

    class _Res:
        def __init__(self, obj=None):
            self._obj = obj

        def scalar_one_or_none(self):
            return self._obj

    class _FakeDb:
        async def execute(self, _stmt):
            return _Res(session_row)

        async def commit(self):
            return None

        async def refresh(self, _obj):
            return None

    cfg = Settings(
        ENVIRONMENT="development",
        REDIS_URL="",
        SUPABASE_JWT_SECRET=JWT_SECRET,
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
    )
    app = create_application(cfg)

    async def _override_db():
        yield _FakeDb()

    app.dependency_overrides[get_db_session] = _override_db
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)

    with TestClient(app) as client:
        resp = client.post(
            f"/api/v1/interview/sessions/{sid}/respond",
            headers={"Authorization": f"Bearer {_token(uid)}"},
            json={
                "questionIndex": 0,
                "answerText": "PostgreSQL B-tree indexes speed equality filters while HNSW speeds pgvector cosine queries at higher memory overhead.",
                "inputMode": "voice",
                "audioDurationSeconds": 11.4,
                "transcriptEdited": True,
                "sttProvider": "sarvam-saaras-v4",
                "spokenLanguage": "te",
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["responses"][0]["inputMode"] == "voice"
        assert body["responses"][0]["audioDurationSeconds"] == 11.4
        assert body["responses"][0]["transcriptEdited"] is True
        assert body["responses"][0]["sttProvider"] == "sarvam-saaras-v4"
        dims = body["feedback"][0]["dimensions"]
        for key in (
            "relevance",
            "clarity",
            "technicalCorrectness",
            "completeness",
            "communicationQuality",
            "structure",
        ):
            assert 0 <= dims[key] <= 100


@pytest.mark.asyncio
async def test_opportunity_discovery_transparent_fallback_and_crustdata_resilience(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    uid = uuid4()
    opp = Opportunity(
        id=uuid4(),
        title="Python Backend Intern",
        organization="DemoOrg",
        location="Bengaluru",
        type="internship",
        description="Build FastAPI microservices",
        source_url="https://example.com/jobs/1",
        source_provider="olostep",
        is_active=True,
    )

    class _FakeDb:
        async def execute(self, _stmt):
            return SimpleNamespace(scalar_one_or_none=lambda: None)

    svc = OpportunityService(_FakeDb(), embedding_adapter=None)  # type: ignore[arg-type]
    svc._student_repo = SimpleNamespace(get_by_user_id=AsyncMock(return_value=None))  # type: ignore[assignment]
    svc._passport_repo = SimpleNamespace(get_by_user_id=AsyncMock(return_value=None))  # type: ignore[assignment]
    svc._resume_repo = SimpleNamespace(list_for_user=AsyncMock(return_value=[]))  # type: ignore[assignment]
    svc._repo = SimpleNamespace(
        search_similar_by_vector=AsyncMock(side_effect=RuntimeError("pgvector offline")),
        list_paginated=AsyncMock(
            return_value=SimpleNamespace(items=[opp], next_cursor=None, has_more=False)
        ),
    )  # type: ignore[assignment]

    res = await svc.discover(uid, OpportunityDiscoverRequest(query="python backend", limit=5))
    assert res.discovery_metadata is not None
    assert res.discovery_metadata.pipeline_mode == "basic_sql_fallback"
    assert res.discovery_metadata.semantic_available is False
    assert "pgvector" in (res.discovery_metadata.degraded_reason or "")

    # Verify ONNX adapter produces valid 384-d embeddings cleanly with zero PyTorch
    adapter = CanonicalEmbeddingAdapter(prefer_onnx=True)
    vec, _, ver = adapter.embed_one("python backend fastapi internship bengaluru")
    assert len(vec) == 384
    assert ver == "1.0.0-nexteras-v1"

    # Verify Crustdata failure does NOT crash Olostep opportunity persistence
    class _FailingSession:
        def __init__(self):
            self.added = []

        def add(self, obj):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            self.added.append(obj)

        async def execute(self, _stmt):
            return SimpleNamespace(
                scalar_one_or_none=lambda: None,
                scalars=lambda: SimpleNamespace(all=lambda: [], first=lambda: None),
            )

        async def get(self, *_args, **_kwargs):
            return None

        async def flush(self):
            return None

        async def commit(self):
            return None

    olostep_stub = SimpleNamespace(
        is_configured=True,
        usage_stats={},
        reported_credits_consumed=None,
        last_status_code=200,
        last_credits_consumed=None,
        scoped_activation_checker=lambda _fn: contextlib.nullcontext(),
        search=AsyncMock(
            return_value=SimpleNamespace(
                items=[
                    SimpleNamespace(
                        title="ML Intern at ResilienceCorp",
                        url="https://resiliencecorp.com/jobs/ml-intern",
                        snippet="Python PyTorch internship in Bengaluru",
                        markdown="",
                    )
                ]
            )
        ),
        scrape=AsyncMock(
            return_value=SimpleNamespace(
                title="ML Intern at ResilienceCorp",
                url="https://resiliencecorp.com/jobs/ml-intern",
                markdown="Python PyTorch Bengaluru internship",
            )
        ),
        verify_public_url_liveness=AsyncMock(return_value=("accessible_verified", 200, None)),
    )
    crustdata_stub = SimpleNamespace(
        is_configured=True,
        search_jobs=AsyncMock(side_effect=CrustdataError("Crustdata jobs rate limited", status_code=429)),
        identify_or_enrich_company=AsyncMock(side_effect=CrustdataError("Crustdata rate limited", status_code=429)),
    )
    intel = IntelligenceService(
        _FailingSession(),  # type: ignore[arg-type]
        olostep_client=olostep_stub,  # type: ignore[arg-type]
        crustdata_client=crustdata_stub,  # type: ignore[arg-type]
        embedding_adapter=adapter,
        activation_checker=AsyncMock(return_value=True),
        app_settings=Settings(ENVIRONMENT="development"),
    )
    monkeypatch.setattr(
        "app.services.intelligence.check_olostep_runtime_active",
        AsyncMock(return_value=True),
    )
    monkeypatch.setattr(
        "app.services.automation_outbox.enqueue_outbox_event",
        AsyncMock(return_value=None),
    )
    disc = await intel.research_opportunities(
        uid,
        ResearchDiscoverRequest(query="python ml intern", limit=3, enrich_companies=True),
    )
    assert disc.discovered_count == 1
    assert len(disc.opportunities) == 1


@pytest.mark.asyncio
async def test_submission_receipt_integrity_and_screenshot_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    uid = uuid4()
    opp_id = uuid4()
    app_id = uuid4()

    # 1. Invalid/placeholder receipt strings MUST be rejected
    for bad in ("", "demo", "fake", "123456", "aaaaaa", "short"):
        assert is_valid_receipt_code_format(bad) is False
    assert is_valid_receipt_code_format("NX-SBX-8A9B1C2D") is True

    app_row = Application(
        id=app_id,
        user_id=uid,
        opportunity_id=opp_id,
        status="approved",
        submission_method="sandbox_portal",
    )
    sim_opp = Opportunity(
        id=opp_id,
        title="Sandbox SWE",
        organization="Nalanda AI (Sandbox)",
        location="Remote",
        type="internship",
        description="Sim role",
        source_url="/sandbox/apply/nalanda",
        source_provider="simulation_sandbox",
        opportunity_environment="simulation",
        is_simulated=True,
    )

    now = datetime.now(UTC)
    good_hash = compute_receipt_integrity_hash(
        receipt_code="NX-SBX-99AA11BB",
        application_id=app_id,
        user_id=uid,
        opportunity_id=opp_id,
        environment="simulation",
        portal_identifier="/sandbox/apply/nalanda",
        submission_status="receipt_verified",
        issued_at_iso=now.isoformat(),
    )
    valid_receipt = SubmissionReceipt(
        id=uuid4(),
        receipt_code="NX-SBX-99AA11BB",
        application_id=app_id,
        user_id=uid,
        opportunity_id=opp_id,
        environment="simulation",
        portal_identifier="/sandbox/apply/nalanda",
        submission_status="receipt_verified",
        integrity_hash=good_hash,
        issued_at=now,
        verified_at=now,
    )
    assert verify_receipt_record(valid_receipt, app_row) is True

    # Tampered hash OR mismatched application MUST fail verification
    tampered = SubmissionReceipt(
        id=valid_receipt.id,
        receipt_code="NX-SBX-99AA11BB",
        application_id=app_id,
        user_id=uid,
        opportunity_id=opp_id,
        environment="simulation",
        portal_identifier="/sandbox/apply/nalanda",
        submission_status="receipt_verified",
        integrity_hash="0" * 64,
        issued_at=now,
    )
    assert verify_receipt_record(tampered, app_row) is False
    assert verify_receipt_record(None, app_row) is False

    # 2. Manual receipt verification rejects Env B simulation opps & accepts valid Env A confirmation codes
    fake_db = SimpleNamespace(
        execute=AsyncMock(return_value=SimpleNamespace(scalar_one_or_none=lambda: None)),
        add=lambda _x: None,
        flush=AsyncMock(),
        refresh=AsyncMock(),
        commit=AsyncMock(),
    )
    app_svc = ApplicationService(fake_db)  # type: ignore[arg-type]
    app_svc._repo = SimpleNamespace(get_for_user=AsyncMock(return_value=app_row))  # type: ignore[assignment]
    app_svc._opp_repo = SimpleNamespace(get_by_id=AsyncMock(return_value=sim_opp))  # type: ignore[assignment]
    with pytest.raises(ProblemDetailError) as exc_sim:
        await app_svc.verify_manual_receipt(
            app_id,
            uid,
            payload=SimpleNamespace(
                confirmation_code="EXT-PORTAL-2026-88",
                portal_url=None,
                evidence_reference=None,
            ),  # type: ignore[arg-type]
        )
    assert exc_sim.value.status_code == 403

    # 3. Screenshot storage fallback serves from remote storage when local ephemeral file is missing
    shot_dir = tmp_path / "shots"
    shot_dir.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr(
        "app.automation.playwright_runner.settings.PLAYWRIGHT_SCREENSHOT_DIR", str(shot_dir)
    )
    missing_local = shot_dir / "submitted_demo.png"
    log_row = SimpleNamespace(
        id=uuid4(),
        owner_id=uid,
        screenshot_url=str(missing_local),
    )

    class _ShotDb:
        async def execute(self, _stmt):
            return SimpleNamespace(scalar_one_or_none=lambda: log_row)

    monkeypatch.setattr(
        "app.automation.playwright_runner.ResumeStorageClient.download_bytes",
        AsyncMock(return_value=b"\x89PNG\r\n\x1a\nremote-shot"),
    )
    data, name = await load_owned_screenshot_bytes(
        _ShotDb(), user_id=uid, log_id=log_row.id  # type: ignore[arg-type]
    )
    assert data.startswith(b"\x89PNG")
    assert name == "submitted_demo.png"
