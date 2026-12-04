"""Unit tests for onboarding persistence, company verification gates, and BVRIT university isolation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from uuid import UUID, uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.errors import ProblemDetailError
from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
from app.core.security_middleware import reset_local_rate_limits
from app.db.session import get_db_session
from app.main import create_application
from app.schemas.common import CanonicalCareerPassportPatchRequest
from app.services.career_passports import CareerPassportService
from app.services.company_verification import validate_company_identifiers
from app.services.institution_matching import institution_matches_college

JWT_SECRET = "test-onboarding-company-uni-32chars"


def _make_token(user_id: UUID) -> str:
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


def test_indian_company_identifier_validators_accept_valid_and_reject_invalid() -> None:
    valid = validate_company_identifiers(
        cin="U72900TG2024PTC123456",
        gstin="36AABCU9603R1ZM",
        udyam_number="UDYAM-TS-02-0012345",
        website_url="https://demo-tech.example.in/careers",
        authorized_rep_email="hr@demo-tech.example.in",
    )
    assert valid["cin"] == "U72900TG2024PTC123456"
    assert valid["gstin"] == "36AABCU9603R1ZM"
    assert valid["udyam_number"] == "UDYAM-TS-02-0012345"
    assert valid["official_domain"] == "demo-tech.example.in"
    assert valid["domain_verified"] is True

    with pytest.raises(ProblemDetailError) as cin_err:
        validate_company_identifiers(cin="INVALID-CIN")
    assert cin_err.value.status_code == 422

    with pytest.raises(ProblemDetailError) as gst_err:
        validate_company_identifiers(gstin="BADGST")
    assert gst_err.value.status_code == 422

    with pytest.raises(ProblemDetailError) as udyam_err:
        validate_company_identifiers(udyam_number="UDYAM-123")
    assert udyam_err.value.status_code == 422


def test_bvrit_institution_matching_handles_variants_and_isolates_other_colleges() -> None:
    bvrit = SimpleNamespace(
        name="B V Raju Institute of Technology (BVRIT)",
        short_name="BVRIT",
        domain="bvrit.ac.in",
        aliases=["bvrit", "bvrit narsapur", "b v raju institute of technology"],
    )
    assert institution_matches_college("BVRIT", bvrit) is True
    assert institution_matches_college("BVRIT narsapur", bvrit) is True
    assert institution_matches_college("B V Raju Institute of Technology, Narsapur", bvrit) is True
    assert institution_matches_college("IIT Bombay", bvrit) is False
    assert institution_matches_college("CBIT Hyderabad", bvrit) is False


@pytest.mark.asyncio
async def test_failed_passport_save_does_not_mark_onboarding_complete() -> None:
    user_id = uuid4()
    profile = SimpleNamespace(
        id=user_id,
        email="student@bvrit.ac.in",
        full_name="Test Student",
        avatar_url=None,
        preferred_language="en",
        user_role="student",
        role_verification_status="verified",
        verified_organization_id=None,
        verified_university_name=None,
        onboarding_completed=False,
        onboarding_completed_at=None,
    )

    class _FailStudentRepo:
        async def get_by_user_id(self, _uid: UUID):
            return None

        async def upsert_for_user(self, *_args, **_kwargs):
            raise RuntimeError("Simulated PostgreSQL write failure")

    class _ProfileRepo:
        async def get_by_user_id(self, _uid: UUID):
            return profile

        async def update_by_user_id(self, *_args, **_kwargs):
            return profile

    class _NoopRepo:
        pass

    class _Session:
        def add(self, _obj):
            return None

        async def commit(self):
            return None

    svc = CareerPassportService(_Session())  # type: ignore[arg-type]
    svc._profile_repo = _ProfileRepo()  # type: ignore[assignment]
    svc._student_repo = _FailStudentRepo()  # type: ignore[assignment]
    svc._repo = _NoopRepo()  # type: ignore[assignment]
    svc._resume_repo = _NoopRepo()  # type: ignore[assignment]

    with pytest.raises(RuntimeError, match="Simulated PostgreSQL write failure"):
        await svc.patch_canonical_passport(
            user_id,
            CanonicalCareerPassportPatchRequest(
                college_name="BVRIT",
                degree="B.Tech",
                branch="CSE",
                graduation_year=2027,
                complete_onboarding=True,
            ),
        )
    assert profile.onboarding_completed is False
    assert profile.onboarding_completed_at is None


def test_company_verification_gate_admin_review_and_cross_org_isolation() -> None:
    reset_local_rate_limits()
    cfg = Settings(
        ENVIRONMENT="development",
        REDIS_URL="",
        SUPABASE_JWT_SECRET=JWT_SECRET,
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
    )
    app = create_application(cfg)

    company_user_id = uuid4()
    other_company_user_id = uuid4()
    admin_user_id = uuid4()
    org_id = uuid4()
    other_org_id = uuid4()
    other_doc_id = uuid4()

    org = SimpleNamespace(
        id=org_id,
        name="NexteRaS Demo Technologies",
        domain="demo.example.in",
        official_domain="demo.example.in",
        website_url="https://demo.example.in",
        industry="AI Software",
        headcount_range="11-50",
        funding_stage=None,
        company_type="Private Limited",
        description="Demo engineering company",
        registered_address="Hyderabad, Telangana",
        cin="U72900TG2024PTC123456",
        gstin="36AABCU9603R1ZM",
        udyam_number=None,
        mca21_record_status="SUBMITTED",
        domain_verified=True,
        authorized_rep_name="Demo Representative",
        authorized_rep_designation="Director",
        authorized_rep_email="hr@demo.example.in",
        authorized_rep_phone=None,
        verification_status="PENDING_REVIEW",
        is_verified=False,
        verification_notes="Submitted identifiers for hackathon verification",
        verification_review_notes=None,
        rejection_reason=None,
        verification_submitted_at=datetime.now(UTC),
        verification_reviewed_at=None,
        verified_by_user_id=None,
        owner_user_id=company_user_id,
        created_at=datetime.now(UTC),
    )

    profiles = {
        company_user_id: SimpleNamespace(
            id=company_user_id,
            email="rep@demo.example.in",
            full_name="Company Rep",
            user_role="company",
            role_verification_status="verified",
            verified_organization_id=org_id,
            verified_university_name=None,
            onboarding_completed=True,
            onboarding_completed_at=datetime.now(UTC),
        ),
        other_company_user_id: SimpleNamespace(
            id=other_company_user_id,
            email="rep@other.example.in",
            full_name="Other Rep",
            user_role="company",
            role_verification_status="verified",
            verified_organization_id=other_org_id,
            verified_university_name=None,
            onboarding_completed=True,
            onboarding_completed_at=datetime.now(UTC),
        ),
        admin_user_id: SimpleNamespace(
            id=admin_user_id,
            email="verifier@nexteras.example.in",
            full_name="Verifier Admin",
            user_role="admin",
            role_verification_status="verified",
            verified_organization_id=None,
            verified_university_name=None,
            onboarding_completed=True,
            onboarding_completed_at=datetime.now(UTC),
        ),
    }

    other_doc = SimpleNamespace(
        id=other_doc_id,
        organization_id=other_org_id,
        uploaded_by_user_id=other_company_user_id,
        document_type="COI_MCA21",
        storage_bucket="company-documents",
        storage_path=f"company/{other_org_id}/coi.pdf",
        original_filename="coi.pdf",
        mime_type="application/pdf",
        file_size_bytes=1234,
        file_sha256="a" * 64,
        created_at=datetime.now(UTC),
    )

    audit_logs: list[object] = []

    class _Scalars:
        def __init__(self, items):
            self._items = items

        def all(self):
            return self._items

    class _Res:
        def __init__(self, scalar_val=None, scalars_list=None):
            self._scalar_val = scalar_val
            self._scalars_list = scalars_list or []

        def scalar_one_or_none(self):
            return self._scalar_val

        def scalars(self):
            return _Scalars(self._scalars_list)

    class _FakeDb:
        async def get(self, model, pk):
            name = model.__name__
            if name == "Profile":
                return profiles.get(pk)
            if name == "Organization" and pk == org_id:
                return org
            return None

        async def execute(self, stmt):
            sql = str(stmt)
            if "FROM public.profiles" in sql:
                params = stmt.compile().params
                for val in params.values():
                    if val in profiles:
                        return _Res(profiles[val], [profiles[val]])
                    if val == org_id:
                        return _Res(profiles[company_user_id], [profiles[company_user_id]])
                return _Res(None, [])
            if "FROM public.organizations" in sql:
                return _Res(org, [org])
            if "FROM public.company_verification_documents" in sql:
                params = stmt.compile().params
                if other_doc_id in params.values():
                    return _Res(other_doc, [other_doc])
                return _Res(None, [])
            if "FROM public.company_verification_audit_logs" in sql:
                return _Res(None, audit_logs)
            if "FROM public.university_institutions" in sql:
                return _Res(None, [])
            return _Res(None, [])

        def add(self, obj):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if getattr(obj, "created_at", None) is None:
                obj.created_at = datetime.now(UTC)
            if obj.__class__.__name__ == "CompanyVerificationAuditLog":
                audit_logs.append(obj)

        async def flush(self):
            return None

        async def commit(self):
            return None

        async def refresh(self, _obj):
            return None

    async def _db_override():
        yield _FakeDb()

    app.dependency_overrides[get_db_session] = _db_override
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)
    client = TestClient(app)

    company_headers = {"Authorization": f"Bearer {_make_token(company_user_id)}"}
    admin_headers = {"Authorization": f"Bearer {_make_token(admin_user_id)}"}

    # 1. Pending company cannot publish an internship (strict backend enforcement)
    publish_payload = {
        "title": "Backend Intern",
        "organization": "NexteRaS Demo Technologies",
        "location": "Hyderabad",
        "type": "internship",
        "description": "FastAPI & Postgres internship.",
        "sourceUrl": "https://demo.example.in/jobs/backend-intern",
    }
    blocked_post = client.post(
        "/api/v1/company/opportunities", json=publish_payload, headers=company_headers
    )
    assert blocked_post.status_code == 403
    assert "PENDING_REVIEW" in blocked_post.text

    # 2. Pending company cannot browse candidate directory
    blocked_cand = client.get("/api/v1/company/candidates", headers=company_headers)
    assert blocked_cand.status_code == 403

    # 3. Non-admin company user cannot call admin verification endpoints (no hardcoded bypass)
    non_admin_list = client.get("/api/v1/admin/company-verifications", headers=company_headers)
    assert non_admin_list.status_code == 403
    non_admin_approve = client.post(
        f"/api/v1/admin/company-verifications/{org_id}/review",
        json={"decisionStatus": "VERIFIED"},
        headers=company_headers,
    )
    assert non_admin_approve.status_code == 403

    # 4. Cross-organization document download is forbidden
    cross_doc = client.get(
        f"/api/v1/company/verification/documents/{other_doc_id}/download-url",
        headers=company_headers,
    )
    assert cross_doc.status_code == 403

    # 5. Authorized admin approves verification -> status transitions to VERIFIED + audit log recorded
    approve_res = client.post(
        f"/api/v1/admin/company-verifications/{org_id}/review",
        json={"decisionStatus": "VERIFIED", "reviewNotes": "CIN & domain checked cleanly."},
        headers=admin_headers,
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["verificationStatus"] == "VERIFIED"
    assert approve_res.json()["canPublishOpportunities"] is True
    assert len(audit_logs) == 1

    # 6. Now verified company publishes internship successfully
    allowed_post = client.post(
        "/api/v1/company/opportunities", json=publish_payload, headers=company_headers
    )
    assert allowed_post.status_code == 201
    assert allowed_post.json()["title"] == "Backend Intern"


def test_bvrit_university_portal_tenant_isolation_consent_privacy_and_audit_logs() -> None:
    reset_local_rate_limits()
    cfg = Settings(
        ENVIRONMENT="development",
        REDIS_URL="",
        SUPABASE_JWT_SECRET=JWT_SECRET,
        SUPABASE_JWT_ISSUER="https://example.supabase.co/auth/v1",
    )
    app = create_application(cfg)

    bvrit_admin_id = uuid4()
    other_uni_admin_id = uuid4()
    bvrit_id = uuid4()

    bvrit_inst = SimpleNamespace(
        id=bvrit_id,
        name="B V Raju Institute of Technology (BVRIT)",
        short_name="BVRIT",
        domain="bvrit.ac.in",
        city="Narsapur",
        state="Telangana",
        aliases=["bvrit", "bvrit narsapur", "b v raju institute of technology"],
        is_demo_mode=True,
        verification_status="DEMO_MODE",
        disclaimer="Demonstration of Proposed Integration (Not Officially Connected)",
    )

    bvrit_consented_uid = uuid4()
    bvrit_unconsented_uid = uuid4()
    iitb_consented_uid = uuid4()

    bvrit_consented_sp = SimpleNamespace(
        id=uuid4(),
        user_id=bvrit_consented_uid,
        college_name="BVRIT",
        degree="B.Tech",
        branch="CSE",
        graduation_year=2027,
        cgpa=Decimal("8.90"),
        skills=["Python", "FastAPI"],
        phone="+919999999999",
    )
    bvrit_unconsented_sp = SimpleNamespace(
        id=uuid4(),
        user_id=bvrit_unconsented_uid,
        college_name="BVRIT narsapur",
        degree="B.Tech",
        branch="ECE",
        graduation_year=2027,
        cgpa=Decimal("8.40"),
        skills=["Embedded"],
        phone="+918888888888",
    )
    iitb_consented_sp = SimpleNamespace(
        id=uuid4(),
        user_id=iitb_consented_uid,
        college_name="IIT Bombay",
        degree="B.Tech",
        branch="CSE",
        graduation_year=2027,
        cgpa=Decimal("9.40"),
        skills=["ML"],
        phone="+917777777777",
    )

    profiles = {
        bvrit_admin_id: SimpleNamespace(
            id=bvrit_admin_id,
            email="placement.demo@bvrit.ac.in",
            full_name="BVRIT Placement Admin",
            user_role="university",
            verified_university_name="B V Raju Institute of Technology (BVRIT)",
        ),
        other_uni_admin_id: SimpleNamespace(
            id=other_uni_admin_id,
            email="tpo@iitb.ac.in",
            full_name="IITB TPO",
            user_role="university",
            verified_university_name="IIT Bombay",
        ),
        bvrit_consented_uid: SimpleNamespace(
            id=bvrit_consented_uid,
            email="consented@bvrit.ac.in",
            full_name="Ananya Rao",
            user_role="student",
        ),
        bvrit_unconsented_uid: SimpleNamespace(
            id=bvrit_unconsented_uid,
            email="private@bvrit.ac.in",
            full_name="Private BVRIT Student",
            user_role="student",
        ),
        iitb_consented_uid: SimpleNamespace(
            id=iitb_consented_uid,
            email="iitb@iitb.ac.in",
            full_name="Rohan IITB",
            user_role="student",
        ),
    }

    joined_student_rows = [
        (
            bvrit_consented_sp,
            profiles[bvrit_consented_uid],
            SimpleNamespace(student_id=bvrit_consented_sp.id, projects=[]),
            None,
            SimpleNamespace(
                institution_id=bvrit_id,
                affiliation_status="matched",
                consent_granted=True,
                consent_scope="academic_and_applications",
            ),
        ),
        (
            bvrit_unconsented_sp,
            profiles[bvrit_unconsented_uid],
            None,
            None,
            SimpleNamespace(
                institution_id=bvrit_id,
                affiliation_status="matched",
                consent_granted=False,
                consent_scope="none",
            ),
        ),
        (
            iitb_consented_sp,
            profiles[iitb_consented_uid],
            None,
            None,
            SimpleNamespace(
                institution_id=uuid4(),
                affiliation_status="matched",
                consent_granted=True,
                consent_scope="academic_and_applications",
            ),
        ),
    ]

    app_rows = [
        (
            SimpleNamespace(
                id=uuid4(),
                user_id=bvrit_consented_uid,
                opportunity_id=uuid4(),
                status="submitted",
                applied_at=datetime.now(UTC),
                created_at=datetime.now(UTC),
            ),
            SimpleNamespace(
                id=uuid4(),
                title="AI Research Intern",
                organization="NexteRaS Demo Technologies",
                type="internship",
                opportunity_environment="real",
            ),
        ),
        (
            SimpleNamespace(
                id=uuid4(),
                user_id=bvrit_unconsented_uid,
                opportunity_id=uuid4(),
                status="submitted",
                applied_at=datetime.now(UTC),
                created_at=datetime.now(UTC),
            ),
            SimpleNamespace(
                id=uuid4(),
                title="Hidden Private App",
                organization="Secret Corp",
                type="internship",
                opportunity_environment="real",
            ),
        ),
        (
            SimpleNamespace(
                id=uuid4(),
                user_id=iitb_consented_uid,
                opportunity_id=uuid4(),
                status="accepted",
                applied_at=datetime.now(UTC),
                created_at=datetime.now(UTC),
            ),
            SimpleNamespace(
                id=uuid4(),
                title="IITB Only Intern",
                organization="Alpha Labs",
                type="internship",
                opportunity_environment="real",
            ),
        ),
    ]

    audit_entries: list[object] = []

    class _Scalars:
        def __init__(self, items):
            self._items = items

        def all(self):
            return self._items

    class _Res:
        def __init__(self, scalar_val=None, rows=None):
            self._scalar_val = scalar_val
            self._rows = rows or []

        def scalar_one_or_none(self):
            return self._scalar_val

        def scalar(self):
            return self._scalar_val if isinstance(self._scalar_val, int) else len(self._rows)

        def scalars(self):
            return _Scalars(self._rows)

        def all(self):
            return self._rows

    class _FakeDb:
        def get_bind(self):
            return True

        async def execute(self, stmt):
            sql = str(stmt)
            if "FROM public.profiles" in sql:
                params = stmt.compile().params
                for v in params.values():
                    if v in profiles:
                        return _Res(profiles[v])
                return _Res(None)
            if "FROM public.university_admin_memberships" in sql:
                return _Res(None, [])
            if "FROM public.university_institutions" in sql:
                params = stmt.compile().params
                if any("bvrit" in str(v).lower() for v in params.values()):
                    return _Res(bvrit_inst, [bvrit_inst])
                return _Res(None, [bvrit_inst])
            if "FROM public.student_profiles" in sql:
                return _Res(rows=joined_student_rows)
            if "FROM public.applications" in sql:
                if "JOIN public.opportunities" in sql:
                    return _Res(rows=[r for r in app_rows if r[0].user_id == bvrit_consented_uid])
                return _Res(rows=[(bvrit_consented_uid,)])
            if "count(" in sql.lower():
                return _Res(len(audit_entries))
            return _Res(None, [])

        async def get(self, model, pk):
            if model.__name__ == "StudentProfile":
                for sp in (bvrit_consented_sp, bvrit_unconsented_sp, iitb_consented_sp):
                    if sp.id == pk:
                        return sp
            return None

        def add(self, obj):
            if getattr(obj, "id", None) is None:
                obj.id = uuid4()
            if obj.__class__.__name__ == "UniversityAccessAuditLog":
                audit_entries.append(obj)

        async def flush(self):
            return None

        async def commit(self):
            return None

    async def _db_override():
        yield _FakeDb()

    app.dependency_overrides[get_db_session] = _db_override
    app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)
    client = TestClient(app)
    bvrit_headers = {"Authorization": f"Bearer {_make_token(bvrit_admin_id)}"}
    iitb_headers = {"Authorization": f"Bearer {_make_token(other_uni_admin_id)}"}

    # 1. Overview shows BVRIT metadata, 1 consented student, 1 affiliated pending consent, never leaks IITB
    ov = client.get("/api/v1/university/overview", headers=bvrit_headers)
    assert ov.status_code == 200
    body = ov.json()
    assert body["institution"]["domain"] == "bvrit.ac.in"
    assert body["institution"]["isDemoMode"] is True
    assert body["totalStudents"] == 1
    assert body["affiliatedPendingConsentCount"] == 1
    assert body["activeApplications"] == 1

    # 2. Students endpoint exposes ONLY consented BVRIT student, with no phone/email/resume fields
    st = client.get("/api/v1/university/students", headers=bvrit_headers)
    assert st.status_code == 200
    students = st.json()
    assert [s["fullName"] for s in students] == ["Ananya Rao"]
    assert "email" not in students[0]
    assert "phone" not in students[0]

    # 3. Applications endpoint shows consented BVRIT student's application only
    apps_res = client.get("/api/v1/university/applications", headers=bvrit_headers)
    assert apps_res.status_code == 200
    apps_data = apps_res.json()
    assert len(apps_data) == 1
    assert apps_data[0]["studentName"] == "Ananya Rao"
    assert apps_data[0]["opportunityTitle"] == "AI Research Intern"

    # 4. Cross-university verification by IITB admin against BVRIT student is forbidden (403)
    cross_verify = client.post(
        f"/api/v1/university/students/{bvrit_consented_sp.id}/verify",
        json={"credentialType": "cgpa_transcript"},
        headers=iitb_headers,
    )
    assert cross_verify.status_code == 403

    # 5. Sensitive reads created audit logs
    assert len(audit_entries) >= 3
