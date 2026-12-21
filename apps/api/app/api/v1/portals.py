"""Interview Simulator, Market Analytics, Company Portal & University Portal APIs."""

from __future__ import annotations

import logging
from collections import Counter
from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status
from pydantic import Field
from sqlalchemy import desc, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ProblemDetailError
from app.core.observability import track_product_event
from app.core.security import AuthenticatedUser, require_supabase_role
from app.core.security_middleware import rate_limit
from app.db.session import get_db_session
from app.integrations.gemini import GeminiClient
from app.integrations.olostep import validate_public_http_url
from app.integrations.supabase_storage import ResumeStorageClient
from app.models.entities import (
    AnalyticsEvent,
    Application,
    CareerPassport,
    CompanyVerificationDocument,
    InterviewSession,
    Notification,
    Opportunity,
    OpportunityEligibility,
    Organization,
    Profile,
    StudentInstitutionAffiliation,
    StudentProfile,
    UniversityAccessAuditLog,
    UniversityAdminMembership,
    UniversityInstitution,
    UniversityVerification,
)
from app.repositories.profiles import ProfileRepository
from app.schemas.common import CamelModel, StrictCamelModel
from app.services.company_verification import (
    CompanyVerificationService,
)
from app.services.institution_matching import (
    institution_matches_college,
    resolve_institution_for_student,
    sync_student_institution_affiliation,
)
from app.services.interview import evaluate_interview_answer, generate_interview_questions

portals_router = APIRouter(tags=["Portals, Interview & Analytics"])

_AuthenticatedUser = Annotated[AuthenticatedUser, Depends(require_supabase_role("authenticated"))]
_DbSession = Annotated[AsyncSession, Depends(get_db_session)]

logger = logging.getLogger("opportunity_os.portals")


async def _require_workspace_role(
    session: AsyncSession,
    user_id: UUID,
    allowed: tuple[str, ...],
    *,
    email: str | None = None,
) -> Profile:
    repo = ProfileRepository(session)
    profile = await repo.get_by_user_id(user_id)
    if profile is None and hasattr(repo, "ensure_for_user"):
        profile = await repo.ensure_for_user(user_id, email=email)
    if profile is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Profile Not Found",
            detail="User profile must exist before accessing portal resources.",
        )
    role = profile.user_role or "student"
    if role not in allowed:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Role Access Restricted",
            detail=f"Current workspace role '{role}' cannot access this portal endpoint (requires {', '.join(allowed)}).",
        )
    return profile


def _normalize_institution_name(name: str | None) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() or ch.isspace() else " " for ch in (name or ""))
    return " ".join(cleaned.split())


def _college_matches_university(
    college_name: str | None, verified_university_name: str | None
) -> bool:
    uni = _normalize_institution_name(verified_university_name)
    col = _normalize_institution_name(college_name)
    if len(uni) < 3 or len(col) < 3:
        return False
    return uni in col or col in uni


def _require_verified_company_org(profile: Profile) -> UUID:
    org_id: UUID | None = getattr(profile, "verified_organization_id", None)
    if org_id is None:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:role_verification_required",
            title="Verified Organization Required",
            detail="A corporate organization link is required to access company portal data.",
        )
    return org_id


async def _require_verified_company_for_publishing(
    session: AsyncSession, profile: Profile
) -> Organization:
    """Strictly enforce on the backend that only VERIFIED companies can publish or browse talent."""
    org_id = _require_verified_company_org(profile)
    org = (
        await session.execute(select(Organization).where(Organization.id == org_id))
    ).scalar_one_or_none()
    if org is None:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:company_verification_required",
            title="Company Verification Required",
            detail="Your company record could not be verified. Complete Company Verification first.",
        )
    v_status = getattr(org, "verification_status", "NOT_SUBMITTED") or "NOT_SUBMITTED"
    if v_status != "VERIFIED" or not bool(getattr(org, "is_verified", False)):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:company_verification_required",
            title="Company Verification Required",
            detail=(
                f"Only VERIFIED companies can perform this action. Current verification status: {v_status}. "
                "Submit your corporate verification details and await authorized review."
            ),
        )
    return org


def _require_verified_university(profile: Profile) -> str:
    univ_name = str(getattr(profile, "verified_university_name", None) or "").strip()
    if len(univ_name) < 3:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:role_verification_required",
            title="Verified Institution Required",
            detail="A verified university affiliation is required to access university portal data.",
        )
    return univ_name


# ---------------------------------------------------------------------------
# Interview Simulator
# ---------------------------------------------------------------------------


class InterviewSessionCreateRequest(StrictCamelModel):
    target_role: str = Field(min_length=2, max_length=200)
    language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"] = "en"


class InterviewRespondRequest(StrictCamelModel):
    question_index: int = Field(ge=0, le=20)
    answer_text: str = Field(min_length=3, max_length=8000)
    input_mode: Literal["text", "voice"] = "text"
    audio_duration_seconds: float | None = Field(default=None, ge=0.0, le=1800.0)
    transcript_edited: bool = False
    stt_provider: str | None = Field(default=None, max_length=60)
    spoken_language: str | None = Field(default=None, max_length=16)


class InterviewSessionResponse(CamelModel):
    id: UUID
    user_id: UUID
    target_role: str
    language: str
    questions: list[dict[str, Any]] = []
    responses: list[dict[str, Any]] = []
    feedback: list[dict[str, Any]] = []
    overall_score: float | None = None
    status: str
    created_at: datetime | None = None


def _to_interview_response(row: InterviewSession) -> InterviewSessionResponse:
    return InterviewSessionResponse(
        id=row.id,
        user_id=row.user_id,
        target_role=row.target_role,
        language=row.language or "en",
        questions=list(row.questions or []),
        responses=list(row.responses or []),
        feedback=list(row.feedback or []),
        overall_score=float(row.overall_score) if row.overall_score is not None else None,
        status=row.status or "in_progress",
        created_at=row.created_at,
    )


@portals_router.post(
    "/interview/sessions",
    response_model=InterviewSessionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("interview", limit=20, window_seconds=60))],
)
async def create_interview_session(
    payload: InterviewSessionCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> InterviewSessionResponse:
    """Create a grounded technical mock interview session tailored to the student's target role."""
    profile = await ProfileRepository(session).get_by_user_id(current_user.user_id)
    if profile is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Profile Not Found",
            detail="User profile must exist before starting an interview session.",
        )

    questions = await generate_interview_questions(
        payload.target_role, payload.language, gemini_client=GeminiClient()
    )
    row = InterviewSession(
        user_id=current_user.user_id,
        target_role=payload.target_role,
        language=payload.language,
        questions=questions,
        responses=[],
        feedback=[],
        status="in_progress",
    )
    session.add(row)
    if getattr(row, "id", None) is None and hasattr(session, "flush"):
        await session.flush()
    if getattr(row, "id", None) is None:
        from uuid import uuid4

        row.id = uuid4()
    from app.services.automation_outbox import enqueue_outbox_event

    await enqueue_outbox_event(
        session,
        event_type="interview.scheduled",
        aggregate_type="interview",
        aggregate_id=row.id,
        user_id=current_user.user_id,
        idempotency_key=f"wf08:iv_sched:{row.id}",
        payload={
            "interviewSessionId": str(row.id),
            "targetRole": payload.target_role,
            "language": payload.language,
        },
    )
    await session.commit()
    await session.refresh(row)
    track_product_event(
        current_user.user_id,
        "mock_interview_started",
        {"language": payload.language},
    )
    return _to_interview_response(row)


@portals_router.get(
    "/interview/sessions",
    response_model=list[InterviewSessionResponse],
)
async def list_interview_sessions(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=15, ge=1, le=50),
) -> list[InterviewSessionResponse]:
    """List mock interview sessions owned by the authenticated student."""
    rows = list(
        (
            await session.execute(
                select(InterviewSession)
                .where(InterviewSession.user_id == current_user.user_id)
                .order_by(desc(InterviewSession.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [_to_interview_response(r) for r in rows]


@portals_router.post(
    "/interview/sessions/{session_id}/respond",
    response_model=InterviewSessionResponse,
    dependencies=[Depends(rate_limit("interview", limit=30, window_seconds=60))],
)
async def submit_interview_response(
    session_id: UUID,
    payload: InterviewRespondRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> InterviewSessionResponse:
    """Submit a student answer for an interview question and receive Gemini/rubric feedback."""
    row = (
        await session.execute(
            select(InterviewSession).where(
                InterviewSession.id == session_id,
                InterviewSession.user_id == current_user.user_id,
            )
        )
    ).scalar_one_or_none()
    if row is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Interview Session Not Found",
            detail="Interview session does not exist for this user.",
        )
    questions = list(row.questions or [])
    if payload.question_index >= len(questions):
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid Question Index",
            detail="Question index exceeds session question count.",
        )

    q_obj = questions[payload.question_index]
    eval_res = await evaluate_interview_answer(
        target_role=row.target_role,
        question=str(q_obj.get("question", "")),
        ideal_points=[str(x) for x in q_obj.get("idealPoints", [])],
        answer=payload.answer_text,
        language=row.language or "en",
        gemini_client=GeminiClient(),
    )

    responses = [
        r for r in (row.responses or []) if r.get("questionIndex") != payload.question_index
    ]
    responses.append(
        {
            "questionIndex": payload.question_index,
            "answerText": payload.answer_text,
            "inputMode": payload.input_mode,
            "audioDurationSeconds": payload.audio_duration_seconds,
            "transcriptEdited": payload.transcript_edited,
            "sttProvider": payload.stt_provider,
            "spokenLanguage": payload.spoken_language or row.language or "en",
            "submittedAt": datetime.now(UTC).isoformat(),
        }
    )
    feedback = [f for f in (row.feedback or []) if f.get("questionIndex") != payload.question_index]
    feedback.append(
        {
            "questionIndex": payload.question_index,
            "score": eval_res["score"],
            "summary": eval_res["summary"],
            "strengths": eval_res["strengths"],
            "improvements": eval_res["improvements"],
            "dimensions": eval_res.get("dimensions") or {},
            "inputMode": payload.input_mode,
        }
    )
    scores = [float(f["score"]) for f in feedback if isinstance(f.get("score"), (int, float))]
    row.responses = responses
    row.feedback = feedback
    row.overall_score = Decimal(str(round(sum(scores) / len(scores), 2))) if scores else None
    row.status = "completed" if len(responses) >= len(questions) else "in_progress"
    if row.status == "completed":
        from app.services.automation_outbox import enqueue_outbox_event

        await enqueue_outbox_event(
            session,
            event_type="interview.completed",
            aggregate_type="interview",
            aggregate_id=row.id,
            user_id=current_user.user_id,
            idempotency_key=f"wf08:iv_done:{row.id}",
            payload={
                "interviewSessionId": str(row.id),
                "targetRole": row.target_role,
                "language": row.language or "en",
                "overallScore": float(row.overall_score) if row.overall_score is not None else None,
            },
        )
    await session.commit()
    await session.refresh(row)
    if row.status == "completed":
        track_product_event(
            current_user.user_id,
            "mock_interview_completed",
            {
                "language": row.language or "en",
                "questionsCount": len(questions),
                "overallScore": float(row.overall_score) if row.overall_score is not None else None,
            },
        )
    return _to_interview_response(row)


# ---------------------------------------------------------------------------
# Analytics & Telemetry
# ---------------------------------------------------------------------------


class AnalyticsEventCreateRequest(StrictCamelModel):
    event_name: str = Field(min_length=2, max_length=100)
    event_metadata: dict[str, Any] = Field(default_factory=dict)


class AnalyticsOverviewResponse(CamelModel):
    total_opportunities: int
    total_applications: int
    applications_by_status: dict[str, int]
    top_skills: list[dict[str, Any]]
    top_locations: list[dict[str, Any]]
    recent_events_count: int


@portals_router.get(
    "/analytics/overview",
    response_model=AnalyticsOverviewResponse,
)
async def get_analytics_overview(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> AnalyticsOverviewResponse:
    """Compute real database metrics for opportunities, applications, skills & locations."""
    opps = list(
        (await session.execute(select(Opportunity).where(Opportunity.is_active.is_(True))))
        .scalars()
        .all()
    )
    eligs = list((await session.execute(select(OpportunityEligibility))).scalars().all())
    apps = list(
        (
            await session.execute(
                select(Application).where(Application.user_id == current_user.user_id)
            )
        )
        .scalars()
        .all()
    )
    ev_count = int(
        (
            await session.execute(
                select(func.count(AnalyticsEvent.id)).where(
                    AnalyticsEvent.user_id == current_user.user_id
                )
            )
        ).scalar()
        or 0
    )

    skill_counts: Counter[str] = Counter()
    for el in eligs:
        for sk in el.required_skills or []:
            if isinstance(sk, str) and sk.strip():
                skill_counts[sk.strip()] += 1

    loc_counts: Counter[str] = Counter()
    for opp in opps:
        if opp.location:
            loc_counts[opp.location.split("/")[0].strip()] += 1

    app_status_counts: Counter[str] = Counter()
    for app in apps:
        app_status_counts[app.status or "drafting"] += 1

    return AnalyticsOverviewResponse(
        total_opportunities=len(opps),
        total_applications=len(apps),
        applications_by_status=dict(app_status_counts),
        top_skills=[{"skill": k, "count": v} for k, v in skill_counts.most_common(6)],
        top_locations=[{"location": k, "count": v} for k, v in loc_counts.most_common(6)],
        recent_events_count=ev_count,
    )


@portals_router.post(
    "/analytics/events",
    status_code=status.HTTP_201_CREATED,
)
async def record_analytics_event(
    payload: AnalyticsEventCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Record a user-attributed telemetry event in public.analytics_events."""
    row = AnalyticsEvent(
        user_id=current_user.user_id,
        event_name=payload.event_name,
        event_metadata=payload.event_metadata,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return {"id": str(row.id), "eventName": row.event_name, "recorded": True}


# ---------------------------------------------------------------------------
# Company Recruiter Portal
# ---------------------------------------------------------------------------


class CompanyOpportunityCreateRequest(StrictCamelModel):
    title: str = Field(min_length=3, max_length=255)
    organization: str = Field(min_length=2, max_length=255)
    location: str = Field(min_length=2, max_length=200)
    type: Literal[
        "internship",
        "full_time",
        "scholarship",
        "hackathon",
        "fellowship",
        "government_scheme",
    ] = "internship"
    stipend_or_salary: str | None = Field(default=None, max_length=200)
    deadline: datetime | None = None
    description: str = Field(min_length=10, max_length=8000)
    source_url: str = Field(min_length=8, max_length=1000)
    required_skills: list[str] = Field(default_factory=list, max_length=30)
    eligible_batches: list[int] = Field(default_factory=list, max_length=10)
    eligible_degrees: list[str] = Field(default_factory=list, max_length=15)
    min_cgpa: float | None = Field(default=None, ge=0.0, le=10.0)


class RecruiterCandidateSummary(CamelModel):
    student_profile_id: UUID
    full_name: str
    college_name: str
    degree: str
    branch: str
    graduation_year: int
    cgpa: float | None = None
    skills: list[str] = []
    is_verified: bool = False


class CompanyApplicantItem(CamelModel):
    application_id: UUID
    opportunity_id: UUID
    opportunity_title: str
    candidate_name: str
    college_name: str
    cgpa: float | None = None
    status: str
    created_at: datetime | None = None


class AdvanceApplicationRequest(StrictCamelModel):
    status: Literal["evaluating", "eligible", "accepted", "rejected"] = "eligible"


class CompanyRegisterRequest(StrictCamelModel):
    company_name: str = Field(min_length=2, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    company_type: str | None = Field(default=None, max_length=60)
    website_url: str | None = Field(default=None, max_length=500)
    authorized_rep_name: str | None = Field(default=None, max_length=150)
    authorized_rep_designation: str | None = Field(default=None, max_length=150)
    authorized_rep_email: str | None = Field(default=None, max_length=255)


class CompanyVerificationUpsertRequest(StrictCamelModel):
    company_name: str | None = Field(default=None, min_length=2, max_length=200)
    industry: str | None = Field(default=None, max_length=120)
    headcount_range: str | None = Field(default=None, max_length=80)
    company_type: str | None = Field(default=None, max_length=60)
    description: str | None = Field(default=None, max_length=2000)
    registered_address: str | None = Field(default=None, max_length=500)
    cin: str | None = Field(default=None, max_length=21)
    gstin: str | None = Field(default=None, max_length=15)
    udyam_number: str | None = Field(default=None, max_length=25)
    website_url: str | None = Field(default=None, max_length=500)
    authorized_rep_name: str | None = Field(default=None, max_length=150)
    authorized_rep_designation: str | None = Field(default=None, max_length=150)
    authorized_rep_email: str | None = Field(default=None, max_length=255)
    authorized_rep_phone: str | None = Field(default=None, max_length=40)
    verification_notes: str | None = Field(default=None, max_length=1500)
    submit_for_review: bool = True


class AdminCompanyReviewRequest(StrictCamelModel):
    decision_status: Literal[
        "UNDER_REVIEW",
        "VERIFIED",
        "REJECTED",
        "NEEDS_MORE_INFORMATION",
    ]
    review_notes: str | None = Field(default=None, max_length=1500)
    rejection_reason: str | None = Field(default=None, max_length=1000)


class CompanyOpportunitySummary(CamelModel):
    id: UUID
    title: str
    organization: str
    location: str
    type: str
    stipend_or_salary: str | None = None
    source_url: str
    is_active: bool = True
    created_at: datetime | None = None


@portals_router.post(
    "/company/verification/register",
    status_code=status.HTTP_201_CREATED,
)
async def register_company_workspace(
    payload: CompanyRegisterRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Register an unverified Company workspace (`NOT_SUBMITTED`) linked to the signed-in account."""
    repo = ProfileRepository(session)
    profile = await repo.get_by_user_id(current_user.user_id)
    if profile is None and hasattr(repo, "ensure_for_user"):
        profile = await repo.ensure_for_user(current_user.user_id, email=current_user.email)
    if profile is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Profile Not Found",
            detail="User profile must exist before registering a company workspace.",
        )
    if (profile.user_role or "student") in ("university", "admin"):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Role Switch Restricted",
            detail=f"Accounts with role '{profile.user_role}' cannot self-register as a company.",
        )
    return await CompanyVerificationService(session).register_company_workspace(
        profile,
        company_name=payload.company_name,
        industry=payload.industry,
        company_type=payload.company_type,
        website_url=payload.website_url,
        authorized_rep_name=payload.authorized_rep_name,
        authorized_rep_designation=payload.authorized_rep_designation,
        authorized_rep_email=payload.authorized_rep_email,
    )


@portals_router.get("/company/verification")
async def get_company_verification(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Return company verification details, Indian entity identifiers, documents, and status."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    svc = CompanyVerificationService(session)
    org = await svc.get_org_for_profile(comp_profile)
    return await svc.build_detail(org)


@portals_router.put("/company/verification")
async def submit_company_verification(
    payload: CompanyVerificationUpsertRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Update corporate verification records and submit for review (`PENDING_REVIEW`)."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    return await CompanyVerificationService(session).update_and_submit_verification(
        comp_profile,
        company_name=payload.company_name,
        industry=payload.industry,
        headcount_range=payload.headcount_range,
        company_type=payload.company_type,
        description=payload.description,
        registered_address=payload.registered_address,
        cin=payload.cin,
        gstin=payload.gstin,
        udyam_number=payload.udyam_number,
        website_url=payload.website_url,
        authorized_rep_name=payload.authorized_rep_name,
        authorized_rep_designation=payload.authorized_rep_designation,
        authorized_rep_email=payload.authorized_rep_email,
        authorized_rep_phone=payload.authorized_rep_phone,
        verification_notes=payload.verification_notes,
        submit_for_review=payload.submit_for_review,
    )


@portals_router.post(
    "/company/verification/documents",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit("company_doc_upload", limit=15, window_seconds=60))],
)
async def upload_company_verification_document(
    request: Request,
    current_user: _AuthenticatedUser,
    session: _DbSession,
    file: Annotated[UploadFile, File(...)],
    document_type: Annotated[str, Form()] = "COI_MCA21",
) -> dict[str, Any]:
    """Upload a supporting corporate verification document to private Supabase Storage."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    raw_bytes = await file.read()
    storage_client = getattr(request.app.state, "company_doc_storage", None) or ResumeStorageClient(
        bucket="company-documents"
    )
    return await CompanyVerificationService(session).upload_document(
        comp_profile,
        document_type=document_type,
        filename=file.filename or "document.pdf",
        raw_bytes=raw_bytes,
        storage_client=storage_client,
    )


@portals_router.get("/company/verification/documents/{document_id}/download-url")
async def get_company_verification_document_url(
    request: Request,
    document_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Generate a short-lived signed download URL for an owned or admin-reviewed verification doc."""
    profile = await _require_workspace_role(session, current_user.user_id, ("company", "admin"))
    doc = (
        await session.execute(
            select(CompanyVerificationDocument).where(CompanyVerificationDocument.id == document_id)
        )
    ).scalar_one_or_none()
    if doc is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Document Not Found",
            detail="Verification document does not exist.",
        )
    if (profile.user_role or "student") != "admin" and getattr(
        profile, "verified_organization_id", None
    ) != doc.organization_id:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Cross-Organization Document Access Denied",
            detail="You may only access verification documents for your own organization.",
        )
    storage_client = getattr(request.app.state, "company_doc_storage", None) or ResumeStorageClient(
        bucket=doc.storage_bucket or "company-documents"
    )
    signed_url = await storage_client.create_signed_url(storage_path=doc.storage_path)
    return {
        "documentId": str(doc.id),
        "signedUrl": signed_url,
        "originalFilename": doc.original_filename,
    }


@portals_router.get(
    "/company/opportunities",
    response_model=list[CompanyOpportunitySummary],
)
async def list_company_opportunities(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[CompanyOpportunitySummary]:
    """List opportunities strictly owned by the authenticated Company workspace."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    org_id = _require_verified_company_org(comp_profile)
    rows = list(
        (
            await session.execute(
                select(Opportunity)
                .where(Opportunity.organization_id == org_id)
                .order_by(desc(Opportunity.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [
        CompanyOpportunitySummary(
            id=o.id,
            title=o.title,
            organization=o.organization,
            location=o.location,
            type=o.type,
            stipend_or_salary=o.stipend_or_salary,
            source_url=o.source_url,
            is_active=bool(o.is_active if o.is_active is not None else True),
            created_at=o.created_at,
        )
        for o in rows
    ]


@portals_router.post(
    "/company/opportunities",
    status_code=status.HTTP_201_CREATED,
)
async def create_company_opportunity(
    payload: CompanyOpportunityCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Publish a verified opportunity directly from an authenticated, VERIFIED Company workspace."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    org = await _require_verified_company_for_publishing(session, comp_profile)
    org_id = org.id
    try:
        safe_url = validate_public_http_url(payload.source_url)
    except ValueError as exc:
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid Portal URL",
            detail=str(exc),
        ) from exc

    opp = Opportunity(
        title=payload.title,
        organization=payload.organization,
        organization_id=org_id,
        location=payload.location,
        type=payload.type,
        description=payload.description,
        stipend_or_salary=payload.stipend_or_salary,
        deadline=payload.deadline,
        source_url=safe_url,
        source_provider="direct_portal",
        is_active=True,
    )
    session.add(opp)
    await session.flush()
    await session.refresh(opp)

    elig = OpportunityEligibility(
        opportunity_id=opp.id,
        required_skills=payload.required_skills,
        eligible_batches=payload.eligible_batches,
        eligible_degrees=payload.eligible_degrees,
        min_cgpa=Decimal(str(payload.min_cgpa)) if payload.min_cgpa is not None else None,
    )
    session.add(elig)
    await session.commit()
    return {
        "id": str(opp.id),
        "title": opp.title,
        "organization": opp.organization,
        "location": opp.location,
        "type": opp.type,
        "sourceUrl": opp.source_url,
    }


async def _query_candidate_summaries(
    session: AsyncSession,
    *,
    q: str | None,
    limit: int,
    institution_filter: str | None = None,
) -> list[RecruiterCandidateSummary]:
    """Fetch student candidate summaries with optional query and strict institution scoping."""
    stmt = (
        select(StudentProfile, Profile, CareerPassport, UniversityVerification)
        .join(Profile, StudentProfile.user_id == Profile.id)
        .outerjoin(CareerPassport, CareerPassport.student_id == StudentProfile.id)
        .outerjoin(
            UniversityVerification,
            UniversityVerification.student_profile_id == StudentProfile.id,
        )
        .order_by(desc(StudentProfile.cgpa))
        .limit(limit * 3 if institution_filter else limit)
    )
    rows = (await session.execute(stmt)).all()
    results: list[RecruiterCandidateSummary] = []
    q_low = q.strip().lower() if q else ""
    for sp, prof, cp, ver in rows:
        if institution_filter and not _college_matches_university(
            sp.college_name, institution_filter
        ):
            continue
        skills = [str(s) for s in (sp.skills or [])]
        if cp and isinstance(cp.projects, list):
            for proj in cp.projects:
                if isinstance(proj, dict):
                    for t in proj.get("technologies", []):
                        if isinstance(t, str) and t not in skills:
                            skills.append(t)
        full_name = prof.full_name or "Verified Student"
        if (
            q_low
            and q_low not in full_name.lower()
            and q_low not in sp.college_name.lower()
            and q_low not in sp.branch.lower()
            and not any(q_low in sk.lower() for sk in skills)
        ):
            continue
        results.append(
            RecruiterCandidateSummary(
                student_profile_id=sp.id,
                full_name=full_name,
                college_name=sp.college_name,
                degree=sp.degree,
                branch=sp.branch,
                graduation_year=sp.graduation_year,
                cgpa=float(sp.cgpa) if sp.cgpa is not None else None,
                skills=skills,
                is_verified=(ver is not None and ver.status == "verified"),
            )
        )
        if len(results) >= limit:
            break
    return results


@portals_router.get(
    "/company/candidates",
    response_model=list[RecruiterCandidateSummary],
)
async def list_company_candidates(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=30, ge=1, le=100),
) -> list[RecruiterCandidateSummary]:
    """List verified student talent profiles for VERIFIED Company recruiter discovery."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    await _require_verified_company_for_publishing(session, comp_profile)
    return await _query_candidate_summaries(session, q=q, limit=limit)


@portals_router.get(
    "/company/applicants",
    response_model=list[CompanyApplicantItem],
)
async def list_company_applicants(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=30, ge=1, le=100),
) -> list[CompanyApplicantItem]:
    """List submitted/active student applications for recruiter review."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    org_id = _require_verified_company_org(comp_profile)
    stmt = (
        select(Application, Opportunity, Profile, StudentProfile)
        .join(Opportunity, Application.opportunity_id == Opportunity.id)
        .join(Profile, Application.user_id == Profile.id)
        .outerjoin(StudentProfile, StudentProfile.user_id == Profile.id)
        .where(Opportunity.organization_id == org_id)
    )
    stmt = stmt.order_by(desc(Application.created_at)).limit(limit)
    rows = (await session.execute(stmt)).all()
    return [
        CompanyApplicantItem(
            application_id=app.id,
            opportunity_id=opp.id,
            opportunity_title=opp.title,
            candidate_name=prof.full_name or "Student Applicant",
            college_name=sp.college_name if sp else "Partner Institute",
            cgpa=float(sp.cgpa) if sp and sp.cgpa is not None else None,
            status=app.status or "drafting",
            created_at=app.created_at,
        )
        for app, opp, prof, sp in rows
    ]


@portals_router.patch(
    "/company/applications/{application_id}/advance",
    response_model=CompanyApplicantItem,
)
async def advance_company_application(
    application_id: UUID,
    payload: AdvanceApplicationRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> CompanyApplicantItem:
    """Advance an application status from the Company recruiter pipeline and notify candidate."""
    comp_profile = await _require_workspace_role(session, current_user.user_id, ("company",))
    org_id = _require_verified_company_org(comp_profile)
    app = await session.get(Application, application_id)
    if app is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Application Not Found",
            detail="Target application does not exist.",
        )
    opp = await session.get(Opportunity, app.opportunity_id)
    if opp is None or opp.organization_id != org_id:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Cross-Organization Action Forbidden",
            detail="You may only manage applicants for your organization's postings.",
        )
    await session.execute(
        update(Application).where(Application.id == application_id).values(status=payload.status)
    )
    session.add(
        Notification(
            user_id=app.user_id,
            title="Recruiter Status Update",
            message=f"Your application status was updated to '{payload.status}'.",
            type="application_status",
        )
    )
    from app.services.automation_outbox import enqueue_outbox_event

    await enqueue_outbox_event(
        session,
        event_type="application.status.updated",
        aggregate_type="application",
        aggregate_id=app.id,
        user_id=app.user_id,
        idempotency_key=f"wf07:recruiter_status:{app.id}:{payload.status}",
        payload={
            "applicationId": str(app.id),
            "opportunityId": str(app.opportunity_id),
            "toStatus": payload.status,
            "source": "company_portal",
        },
    )
    await session.commit()
    opp = await session.get(Opportunity, app.opportunity_id)
    prof = await session.get(Profile, app.user_id)
    sp = (
        await session.execute(select(StudentProfile).where(StudentProfile.user_id == app.user_id))
    ).scalar_one_or_none()
    return CompanyApplicantItem(
        application_id=app.id,
        opportunity_id=app.opportunity_id,
        opportunity_title=opp.title if opp else "Role",
        candidate_name=prof.full_name if prof and prof.full_name else "Student Applicant",
        college_name=sp.college_name if sp else "Partner Institute",
        cgpa=float(sp.cgpa) if sp and sp.cgpa is not None else None,
        status=payload.status,
        created_at=app.created_at,
    )


# ---------------------------------------------------------------------------
# Authorized Verifier / Super Admin Verification Review
# ---------------------------------------------------------------------------


@portals_router.get("/admin/company-verifications")
async def list_admin_company_verifications(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    status_filter: str | None = Query(default=None, alias="status", max_length=40),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[dict[str, Any]]:
    """List company verification submissions for authorized admin reviewers."""
    await _require_workspace_role(session, current_user.user_id, ("admin",))
    return await CompanyVerificationService(session).list_for_admin_review(
        status_filter=status_filter, limit=limit
    )


@portals_router.post("/admin/company-verifications/{organization_id}/review")
async def review_admin_company_verification(
    organization_id: UUID,
    payload: AdminCompanyReviewRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Transition a company's verification status via authorized administrative review."""
    admin_profile = await _require_workspace_role(session, current_user.user_id, ("admin",))
    return await CompanyVerificationService(session).review_company(
        admin_profile,
        organization_id=organization_id,
        decision_status=payload.decision_status,
        review_notes=payload.review_notes,
        rejection_reason=payload.rejection_reason,
    )


@portals_router.get("/admin/institutions")
async def list_admin_institutions(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> list[dict[str, Any]]:
    """List registered university institutions and demonstration metadata for authorized admins."""
    await _require_workspace_role(session, current_user.user_id, ("admin",))
    rows = list((await session.execute(select(UniversityInstitution))).scalars().all())
    return [
        {
            "id": str(inst.id),
            "name": inst.name,
            "shortName": inst.short_name,
            "domain": inst.domain,
            "aliases": list(inst.aliases or []),
            "city": inst.city,
            "state": inst.state,
            "isDemoMode": bool(inst.is_demo_mode),
            "verificationStatus": inst.verification_status,
        }
        for inst in rows
    ]


# ---------------------------------------------------------------------------
# University Placement Portal (Tenant-Isolated, Consent-Backed & Audited)
# ---------------------------------------------------------------------------


FUTURE_UNIVERSITY_INTEGRATIONS: list[dict[str, str]] = [
    {
        "key": "digilocker_api_setu",
        "label": "DigiLocker / API Setu Academic Verification",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Direct cryptographic pull of verified marksheets, transcripts, and degrees from NAD/DigiLocker.",
    },
    {
        "key": "institutional_identity",
        "label": "Institutional Identity & SSO Verification",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "University SAML/OIDC SSO & official registrar roster verification.",
    },
    {
        "key": "university_affiliation",
        "label": "Automated Student-University Affiliation Verification",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Official enrollment & roll-number verification against university ERP records.",
    },
    {
        "key": "erp_sync",
        "label": "Automated University Data Synchronization",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Scheduled bidirectional placement cell synchronization with campus ERP systems.",
    },
]


class UniversityInstitutionSummary(CamelModel):
    id: UUID | None = None
    name: str
    short_name: str | None = None
    domain: str
    city: str | None = None
    state: str | None = None
    is_demo_mode: bool = True
    verification_status: str = "DEMO_ACTIVE"
    disclaimer: str = "Demonstration of proposed university integration. Not officially connected to live institutional ERP systems."


class UniversityOverviewResponse(CamelModel):
    institution: UniversityInstitutionSummary
    total_students: int
    affiliated_pending_consent_count: int = 0
    verified_students: int
    active_applications: int
    submitted_applications: int = 0
    accepted_applications: int = 0
    unique_opportunities_applied: int = 0
    department_breakdown: list[dict[str, Any]]
    application_status_breakdown: dict[str, int] = {}
    top_applied_companies: list[dict[str, Any]] = []
    recent_audit_events_count: int = 0
    future_integrations: list[dict[str, str]] = FUTURE_UNIVERSITY_INTEGRATIONS


class UniversityStudentItem(CamelModel):
    student_profile_id: UUID
    full_name: str
    college_name: str
    degree: str
    branch: str
    graduation_year: int
    cgpa: float | None = None
    skills: list[str] = []
    is_verified: bool = False
    affiliation_status: str = "self_declared"
    consent_scope: str = "academic_and_applications"
    applications_count: int = 0


class UniversityStudentApplicationItem(CamelModel):
    application_id: UUID
    student_profile_id: UUID
    student_name: str
    branch: str
    graduation_year: int
    cgpa: float | None = None
    opportunity_id: UUID
    opportunity_title: str
    organization_name: str
    opportunity_type: str
    opportunity_environment: str
    status: str
    applied_at: datetime | None = None
    created_at: datetime | None = None


class UniversityAuditLogItem(CamelModel):
    id: UUID
    actor_user_id: UUID
    action: str
    target_student_profile_id: UUID | None = None
    filters_used: dict[str, Any] = {}
    record_count: int = 0
    created_at: datetime | None = None


class VerifyStudentRequest(StrictCamelModel):
    credential_type: str = Field(default="academic_transcript", max_length=100)
    notes: str | None = Field(default=None, max_length=500)


class UniversityConsentResponse(CamelModel):
    institution_id: UUID | None = None
    institution_name: str | None = None
    institution_domain: str | None = None
    declared_college_name: str | None = None
    affiliation_status: str = "self_declared"
    consent_granted: bool = False
    consent_scope: str = "none"
    consent_updated_at: datetime | None = None


class UniversityConsentUpdateRequest(StrictCamelModel):
    consent_granted: bool
    consent_scope: Literal["none", "academic_only", "academic_and_applications"] = (
        "academic_and_applications"
    )
    college_name: str | None = Field(default=None, min_length=2, max_length=200)


async def _resolve_university_institution(
    session: AsyncSession, uni_profile: Profile
) -> UniversityInstitution | SimpleNamespace:
    mem = (
        await session.execute(
            select(UniversityAdminMembership).where(
                UniversityAdminMembership.user_id == uni_profile.id,
                UniversityAdminMembership.is_active.is_(True),
            )
        )
    ).scalar_one_or_none()
    if mem is not None:
        inst = (
            await session.execute(
                select(UniversityInstitution).where(UniversityInstitution.id == mem.institution_id)
            )
        ).scalar_one_or_none()
        if inst is not None:
            return inst

    univ_name = _require_verified_university(uni_profile)
    institutions = list((await session.execute(select(UniversityInstitution))).scalars().all())
    for inst in institutions:
        if institution_matches_college(univ_name, inst):
            return inst

    return SimpleNamespace(
        id=None,
        name=univ_name,
        short_name=univ_name,
        domain="verified.ac.in",
        aliases=[],
        city=None,
        state=None,
        is_demo_mode=True,
        verification_status="DEMO_ACTIVE",
    )


async def _record_university_audit(
    session: AsyncSession,
    *,
    institution_id: UUID | None,
    actor_user_id: UUID,
    action: str,
    target_student_profile_id: UUID | None = None,
    filters_used: dict[str, Any] | None = None,
    record_count: int = 0,
) -> None:
    if not hasattr(session, "get_bind") or session.get_bind() is None:
        return
    session.add(
        UniversityAccessAuditLog(
            institution_id=institution_id,
            actor_user_id=actor_user_id,
            action=action,
            target_student_profile_id=target_student_profile_id,
            filters_used=filters_used or {},
            record_count=record_count,
        )
    )
    await session.flush()


async def _load_institution_student_rows(
    session: AsyncSession,
    institution: UniversityInstitution | SimpleNamespace,
) -> tuple[
    list[
        tuple[
            StudentProfile,
            Profile,
            CareerPassport | None,
            UniversityVerification | None,
            StudentInstitutionAffiliation,
        ]
    ],
    int,
]:
    stmt = (
        select(
            StudentProfile,
            Profile,
            CareerPassport,
            UniversityVerification,
            StudentInstitutionAffiliation,
        )
        .join(Profile, StudentProfile.user_id == Profile.id)
        .outerjoin(CareerPassport, CareerPassport.student_id == StudentProfile.id)
        .outerjoin(
            UniversityVerification,
            UniversityVerification.student_profile_id == StudentProfile.id,
        )
        .outerjoin(
            StudentInstitutionAffiliation,
            StudentInstitutionAffiliation.student_profile_id == StudentProfile.id,
        )
        .order_by(desc(StudentProfile.cgpa))
    )
    rows = (await session.execute(stmt)).all()
    consented: list[
        tuple[
            StudentProfile,
            Profile,
            CareerPassport | None,
            UniversityVerification | None,
            StudentInstitutionAffiliation,
        ]
    ] = []
    pending_consent_count = 0
    inst_id = getattr(institution, "id", None)

    for sp, prof, cp, ver, affil in rows:
        matches_inst = (
            affil is not None and inst_id is not None and affil.institution_id == inst_id
        ) or institution_matches_college(sp.college_name, institution)
        if not matches_inst:
            continue
        if affil is None or not bool(affil.consent_granted):
            pending_consent_count += 1
            continue
        consented.append((sp, prof, cp, ver, affil))
    return consented, pending_consent_count


@portals_router.get(
    "/university/overview",
    response_model=UniversityOverviewResponse,
)
async def get_university_overview(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> UniversityOverviewResponse:
    """Return institution-scoped, consent-gated placement cohort metrics and audit log count."""
    uni_profile = await _require_workspace_role(session, current_user.user_id, ("university",))
    inst = await _resolve_university_institution(session, uni_profile)
    consented_rows, pending_consent_count = await _load_institution_student_rows(session, inst)

    scoped_sp_ids = [sp.id for sp, _, _, _, _ in consented_rows]
    scoped_user_ids = [
        sp.user_id
        for sp, _, _, _, affil in consented_rows
        if affil.consent_scope == "academic_and_applications"
    ]

    verified_cnt = sum(
        1 for _, _, _, ver, _ in consented_rows if ver is not None and ver.status == "verified"
    )

    apps: list[tuple[Application, Opportunity]] = []
    if scoped_user_ids:
        app_rows = (
            await session.execute(
                select(Application, Opportunity)
                .join(Opportunity, Application.opportunity_id == Opportunity.id)
                .where(Application.user_id.in_(scoped_user_ids))
            )
        ).all()
        apps = list(app_rows)

    branch_counts: Counter[str] = Counter()
    for sp, _, _, _, _ in consented_rows:
        branch_counts[sp.branch] += 1

    status_counts: Counter[str] = Counter()
    company_counts: Counter[str] = Counter()
    unique_opp_ids: set[UUID] = set()
    for app, opp in apps:
        st = app.status or "drafting"
        status_counts[st] += 1
        company_counts[opp.organization] += 1
        unique_opp_ids.add(opp.id)

    inst_id = getattr(inst, "id", None)
    await _record_university_audit(
        session,
        institution_id=inst_id,
        actor_user_id=current_user.user_id,
        action="view_overview",
        record_count=len(consented_rows),
    )

    audit_cnt = 0
    if inst_id is not None and hasattr(session, "get_bind") and session.get_bind() is not None:
        audit_cnt = int(
            (
                await session.execute(
                    select(func.count(UniversityAccessAuditLog.id)).where(
                        UniversityAccessAuditLog.institution_id == inst_id
                    )
                )
            ).scalar()
            or 0
        )
    if hasattr(session, "get_bind") and session.get_bind() is not None:
        await session.commit()

    return UniversityOverviewResponse(
        institution=UniversityInstitutionSummary(
            id=inst_id,
            name=inst.name,
            short_name=getattr(inst, "short_name", None),
            domain=inst.domain,
            city=getattr(inst, "city", None),
            state=getattr(inst, "state", None),
            is_demo_mode=bool(getattr(inst, "is_demo_mode", True)),
            verification_status=getattr(inst, "verification_status", "DEMO_ACTIVE"),
        ),
        total_students=len(scoped_sp_ids),
        affiliated_pending_consent_count=pending_consent_count,
        verified_students=verified_cnt,
        active_applications=len(apps),
        submitted_applications=status_counts.get("submitted", 0),
        accepted_applications=status_counts.get("accepted", 0),
        unique_opportunities_applied=len(unique_opp_ids),
        department_breakdown=[
            {"department": branch, "students": count}
            for branch, count in branch_counts.most_common(10)
        ],
        application_status_breakdown=dict(status_counts),
        top_applied_companies=[
            {"organization": org_name, "applications": count}
            for org_name, count in company_counts.most_common(8)
        ],
        recent_audit_events_count=audit_cnt,
    )


@portals_router.get(
    "/university/students",
    response_model=list[UniversityStudentItem],
)
async def list_university_students(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    q: str | None = Query(default=None, max_length=120),
    branch: str | None = Query(default=None, max_length=120),
    graduation_year: int | None = Query(default=None, ge=2020, le=2035),
    verified_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
) -> list[UniversityStudentItem]:
    """List consented student directory strictly scoped to the university admin's institution."""
    uni_profile = await _require_workspace_role(session, current_user.user_id, ("university",))
    inst = await _resolve_university_institution(session, uni_profile)
    consented_rows, _ = await _load_institution_student_rows(session, inst)

    app_counts: Counter[UUID] = Counter()
    app_user_ids = [
        sp.user_id
        for sp, _, _, _, affil in consented_rows
        if affil.consent_scope == "academic_and_applications"
    ]
    if app_user_ids:
        app_rows = (
            await session.execute(
                select(Application.user_id).where(Application.user_id.in_(app_user_ids))
            )
        ).all()
        for (uid,) in app_rows:
            app_counts[uid] += 1

    q_low = q.strip().lower() if q else ""
    branch_low = branch.strip().lower() if branch else ""
    results: list[UniversityStudentItem] = []

    for sp, prof, cp, ver, affil in consented_rows:
        is_verified = ver is not None and ver.status == "verified"
        if verified_only and not is_verified:
            continue
        if branch_low and branch_low not in (sp.branch or "").lower():
            continue
        if graduation_year is not None and sp.graduation_year != graduation_year:
            continue

        skills = [str(s) for s in (sp.skills or [])]
        if cp and isinstance(cp.projects, list):
            for proj in cp.projects:
                if isinstance(proj, dict):
                    for t in proj.get("technologies", []):
                        if isinstance(t, str) and t not in skills:
                            skills.append(t)

        full_name = prof.full_name or "Verified Student"
        if (
            q_low
            and q_low not in full_name.lower()
            and q_low not in sp.college_name.lower()
            and q_low not in sp.branch.lower()
            and not any(q_low in sk.lower() for sk in skills)
        ):
            continue

        results.append(
            UniversityStudentItem(
                student_profile_id=sp.id,
                full_name=full_name,
                college_name=sp.college_name,
                degree=sp.degree,
                branch=sp.branch,
                graduation_year=sp.graduation_year,
                cgpa=float(sp.cgpa) if sp.cgpa is not None else None,
                skills=skills,
                is_verified=is_verified,
                affiliation_status=affil.affiliation_status,
                consent_scope=affil.consent_scope,
                applications_count=(
                    app_counts.get(sp.user_id, 0)
                    if affil.consent_scope == "academic_and_applications"
                    else 0
                ),
            )
        )
        if len(results) >= limit:
            break

    await _record_university_audit(
        session,
        institution_id=getattr(inst, "id", None),
        actor_user_id=current_user.user_id,
        action="list_students",
        filters_used={
            "q": q,
            "branch": branch,
            "graduationYear": graduation_year,
            "verifiedOnly": verified_only,
        },
        record_count=len(results),
    )
    if hasattr(session, "get_bind") and session.get_bind() is not None:
        await session.commit()
    return results


@portals_router.get(
    "/university/applications",
    response_model=list[UniversityStudentApplicationItem],
)
async def list_university_applications(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    q: str | None = Query(default=None, max_length=120),
    status_filter: str | None = Query(default=None, alias="status", max_length=50),
    branch: str | None = Query(default=None, max_length=120),
    graduation_year: int | None = Query(default=None, ge=2020, le=2035),
    environment: str | None = Query(default=None, max_length=20),
    limit: int = Query(default=60, ge=1, le=150),
) -> list[UniversityStudentApplicationItem]:
    """List application activity for institution-affiliated students who consented to application monitoring."""
    uni_profile = await _require_workspace_role(session, current_user.user_id, ("university",))
    inst = await _resolve_university_institution(session, uni_profile)
    consented_rows, _ = await _load_institution_student_rows(session, inst)

    by_user: dict[UUID, tuple[StudentProfile, Profile]] = {}
    for sp, prof, _, _, affil in consented_rows:
        if affil.consent_scope == "academic_and_applications":
            by_user[sp.user_id] = (sp, prof)

    results: list[UniversityStudentApplicationItem] = []
    if by_user:
        stmt = (
            select(Application, Opportunity)
            .join(Opportunity, Application.opportunity_id == Opportunity.id)
            .where(Application.user_id.in_(list(by_user.keys())))
            .order_by(desc(Application.created_at))
        )
        rows = (await session.execute(stmt)).all()
        q_low = q.strip().lower() if q else ""
        branch_low = branch.strip().lower() if branch else ""
        st_low = status_filter.strip().lower() if status_filter else ""
        env_low = environment.strip().lower() if environment else ""

        for app, opp in rows:
            sp, prof = by_user[app.user_id]
            app_status = (app.status or "drafting").lower()
            opp_env = (opp.opportunity_environment or "real").lower()
            if st_low and app_status != st_low:
                continue
            if env_low and opp_env != env_low:
                continue
            if branch_low and branch_low not in (sp.branch or "").lower():
                continue
            if graduation_year is not None and sp.graduation_year != graduation_year:
                continue
            student_name = prof.full_name or "Verified Student"
            if (
                q_low
                and q_low not in student_name.lower()
                and q_low not in opp.title.lower()
                and q_low not in opp.organization.lower()
                and q_low not in (sp.branch or "").lower()
            ):
                continue

            results.append(
                UniversityStudentApplicationItem(
                    application_id=app.id,
                    student_profile_id=sp.id,
                    student_name=student_name,
                    branch=sp.branch,
                    graduation_year=sp.graduation_year,
                    cgpa=float(sp.cgpa) if sp.cgpa is not None else None,
                    opportunity_id=opp.id,
                    opportunity_title=opp.title,
                    organization_name=opp.organization,
                    opportunity_type=opp.type,
                    opportunity_environment=opp_env,
                    status=app.status or "drafting",
                    applied_at=app.applied_at,
                    created_at=app.created_at,
                )
            )
            if len(results) >= limit:
                break

    await _record_university_audit(
        session,
        institution_id=getattr(inst, "id", None),
        actor_user_id=current_user.user_id,
        action="list_applications",
        filters_used={
            "q": q,
            "status": status_filter,
            "branch": branch,
            "graduationYear": graduation_year,
            "environment": environment,
        },
        record_count=len(results),
    )
    if hasattr(session, "get_bind") and session.get_bind() is not None:
        await session.commit()
    return results


@portals_router.get(
    "/university/audit-logs",
    response_model=list[UniversityAuditLogItem],
)
async def list_university_audit_logs(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=40, ge=1, le=100),
) -> list[UniversityAuditLogItem]:
    """List sensitive university access audit logs strictly for the officer's institution."""
    uni_profile = await _require_workspace_role(session, current_user.user_id, ("university",))
    inst = await _resolve_university_institution(session, uni_profile)
    inst_id = getattr(inst, "id", None)
    if inst_id is None:
        return []
    rows = list(
        (
            await session.execute(
                select(UniversityAccessAuditLog)
                .where(UniversityAccessAuditLog.institution_id == inst_id)
                .order_by(desc(UniversityAccessAuditLog.created_at))
                .limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [
        UniversityAuditLogItem(
            id=r.id,
            actor_user_id=r.actor_user_id,
            action=r.action,
            target_student_profile_id=r.target_student_profile_id,
            filters_used=dict(r.filters_used or {}),
            record_count=r.record_count,
            created_at=r.created_at,
        )
        for r in rows
    ]


@portals_router.post(
    "/university/students/{student_profile_id}/verify",
)
async def verify_university_student(
    student_profile_id: UUID,
    payload: VerifyStudentRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> dict[str, Any]:
    """Mark an institution-matched, consented student's academic transcript/CGPA verified."""
    uni_profile = await _require_workspace_role(session, current_user.user_id, ("university",))
    inst = await _resolve_university_institution(session, uni_profile)
    sp = await session.get(StudentProfile, student_profile_id)
    if sp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Student Profile Not Found",
            detail="Student profile does not exist.",
        )
    if not institution_matches_college(sp.college_name, inst):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Cross-University Verification Forbidden",
            detail="You may only verify students belonging to your verified institution.",
        )

    affil = (
        await session.execute(
            select(StudentInstitutionAffiliation).where(
                StudentInstitutionAffiliation.student_profile_id == student_profile_id
            )
        )
    ).scalar_one_or_none()
    if affil is not None and not bool(affil.consent_granted):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:consent_required",
            title="Student Consent Required",
            detail="This student has not authorized institutional sharing/verification yet.",
        )

    stmt = (
        pg_insert(UniversityVerification)
        .values(
            student_profile_id=student_profile_id,
            verified_by_user_id=current_user.user_id,
            status="verified",
            credential_type=payload.credential_type,
            notes=payload.notes,
        )
        .on_conflict_do_update(
            index_elements=["student_profile_id"],
            set_={
                "verified_by_user_id": current_user.user_id,
                "status": "verified",
                "credential_type": payload.credential_type,
                "notes": payload.notes,
                "verified_at": func.now(),
            },
        )
        .returning(UniversityVerification)
    )
    record = (await session.execute(stmt)).scalar_one()
    if affil is not None:
        affil.affiliation_status = "institution_verified"
    session.add(
        Notification(
            user_id=sp.user_id,
            title="Credential Institutionally Verified",
            message=f"Your {payload.credential_type.replace('_', ' ')} was verified by your placement cell.",
            type="verification",
        )
    )
    await _record_university_audit(
        session,
        institution_id=getattr(inst, "id", None),
        actor_user_id=current_user.user_id,
        action="verify_student_credential",
        target_student_profile_id=student_profile_id,
        filters_used={"credentialType": payload.credential_type},
        record_count=1,
    )
    await session.commit()
    return {
        "id": str(record.id),
        "studentProfileId": str(student_profile_id),
        "status": record.status,
        "credentialType": record.credential_type,
    }


@portals_router.get(
    "/users/me/university-consent",
    response_model=UniversityConsentResponse,
)
async def get_my_university_consent(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> UniversityConsentResponse:
    """Return the authenticated student's university affiliation and data-sharing consent."""
    sp = (
        await session.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.user_id)
        )
    ).scalar_one_or_none()
    affil = (
        await session.execute(
            select(StudentInstitutionAffiliation).where(
                StudentInstitutionAffiliation.user_id == current_user.user_id
            )
        )
    ).scalar_one_or_none()
    inst: UniversityInstitution | None = None
    if affil and affil.institution_id:
        inst = (
            await session.execute(
                select(UniversityInstitution).where(
                    UniversityInstitution.id == affil.institution_id
                )
            )
        ).scalar_one_or_none()
    elif sp is not None:
        inst, _, _ = await resolve_institution_for_student(
            session, email=current_user.email, college_name=sp.college_name
        )
    return UniversityConsentResponse(
        institution_id=inst.id if inst else None,
        institution_name=inst.name if inst else None,
        institution_domain=inst.domain if inst else None,
        declared_college_name=(
            affil.declared_college_name if affil else (sp.college_name if sp else None)
        ),
        affiliation_status=affil.affiliation_status if affil else "self_declared",
        consent_granted=bool(affil.consent_granted) if affil else False,
        consent_scope=affil.consent_scope if affil else "none",
        consent_updated_at=affil.consent_updated_at if affil else None,
    )


@portals_router.put(
    "/users/me/university-consent",
    response_model=UniversityConsentResponse,
)
async def update_my_university_consent(
    payload: UniversityConsentUpdateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> UniversityConsentResponse:
    """Grant or revoke consent for verified university placement cell monitoring."""
    sp = (
        await session.execute(
            select(StudentProfile).where(StudentProfile.user_id == current_user.user_id)
        )
    ).scalar_one_or_none()
    if sp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Student Profile Not Found",
            detail="Complete onboarding or academic profile before configuring university sharing consent.",
        )
    if payload.college_name:
        sp.college_name = payload.college_name.strip()
        await session.flush()

    affil = await sync_student_institution_affiliation(
        session,
        user_id=current_user.user_id,
        student=sp,
        email=current_user.email,
        consent_granted=payload.consent_granted,
        consent_scope=payload.consent_scope if payload.consent_granted else "none",
    )
    await session.commit()
    inst: UniversityInstitution | None = None
    if affil and affil.institution_id:
        inst = (
            await session.execute(
                select(UniversityInstitution).where(
                    UniversityInstitution.id == affil.institution_id
                )
            )
        ).scalar_one_or_none()
    return UniversityConsentResponse(
        institution_id=inst.id if inst else None,
        institution_name=inst.name if inst else None,
        institution_domain=inst.domain if inst else None,
        declared_college_name=affil.declared_college_name if affil else sp.college_name,
        affiliation_status=affil.affiliation_status if affil else "self_declared",
        consent_granted=bool(affil.consent_granted) if affil else False,
        consent_scope=affil.consent_scope if affil else "none",
        consent_updated_at=affil.consent_updated_at if affil else None,
    )
