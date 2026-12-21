import asyncio
import hmac
import logging
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Header,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.orchestrator import AgentOrchestratorService
from app.api.v1.automation import ops_router
from app.api.v1.ml import eligibility_router, ml_router
from app.api.v1.n8n_internal import n8n_router
from app.api.v1.portals import portals_router
from app.api.v1.sandbox import sandbox_router
from app.api.v1.voice import voice_router
from app.core.config import settings
from app.core.observability import track_product_event
from app.core.security import AuthenticatedUser, require_supabase_role
from app.core.security_middleware import rate_limit
from app.db.session import DatabaseManager, check_db_health, get_db_session
from app.schemas.common import (
    AiChatRequest,
    AiChatResponse,
    ApplicationCreateRequest,
    ApplicationResponse,
    ApplicationStatusUpdateRequest,
    ApprovalDecisionRequest,
    ApprovalDecisionResponse,
    ApprovalRequestResponse,
    CanonicalCareerPassportPatchRequest,
    CanonicalCareerPassportResponse,
    CareerPassportItemCreateRequest,
    CareerPassportResponse,
    CompanyEnrichRequest,
    ConversationDetailResponse,
    ConversationSummaryResponse,
    EducationCreateRequest,
    EducationItemResponse,
    EligibilityCheckResponse,
    EligibilityEvaluateRequest,
    HealthResponse,
    ManualReceiptVerifyRequest,
    MonitorCreateRequest,
    MonitorResponse,
    MonitorUpdateRequest,
    NotificationResponse,
    OlostepControlStatusResponse,
    OlostepManualRunRequest,
    OlostepMetricsResponse,
    OpportunityDiscoverRequest,
    OpportunityResponse,
    OrganizationResponse,
    PaginatedOpportunitiesResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    ReadinessDependencies,
    ReadinessResponse,
    ResearchDiscoverRequest,
    ResearchDiscoverResponse,
    ResumeAnalyzeRequest,
    ResumeAnalyzeResponse,
    ResumeCreateRequest,
    ResumeCustomizationResponse,
    ResumeDownloadUrlResponse,
    ResumeGenerateFromPassportRequest,
    ResumeResponse,
    ResumeTailorRequest,
    ResumeUpdateRequest,
    ResumeVersionResponse,
    RoleUpgradeRequestCreate,
    RoleUpgradeRequestResponse,
    SaveOpportunityRequest,
    SaveOpportunityResponse,
    StudentProfileResponse,
    StudentProfileUpsertRequest,
    SubmissionReceiptResponse,
)
from app.services import (
    ApplicationService,
    ApprovalService,
    CareerPassportService,
    ConversationService,
    EligibilityService,
    IntelligenceService,
    NotificationService,
    OpportunityService,
    ProfileService,
    ResumeService,
    StudentProfileService,
)
from app.services.olostep_control import OlostepControlService, require_admin_profile

_logger = logging.getLogger("opportunity_os.health")

v1_router = APIRouter(prefix="/v1")
v1_router.include_router(voice_router)
v1_router.include_router(ml_router)
v1_router.include_router(eligibility_router)
v1_router.include_router(ops_router)
v1_router.include_router(portals_router)
v1_router.include_router(sandbox_router)
v1_router.include_router(n8n_router)

_AuthenticatedUser = Annotated[AuthenticatedUser, Depends(require_supabase_role("authenticated"))]
_DbSession = Annotated[AsyncSession, Depends(get_db_session)]


async def _check_redis_health(redis_client: Any | None, timeout_seconds: float = 2.0) -> bool:
    if redis_client is None:
        return False
    try:
        return bool(await asyncio.wait_for(redis_client.ping(), timeout=timeout_seconds))
    except (RedisError, OSError, TimeoutError):
        _logger.warning("Redis readiness check failed.")
        return False


@v1_router.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check() -> HealthResponse:
    """Liveness check confirming the FastAPI process is running."""
    return HealthResponse(
        status="healthy",
        version="0.1.0",
        environment=settings.ENVIRONMENT,
    )


@v1_router.get("/health/ready", response_model=ReadinessResponse, tags=["Health"])
async def readiness_check(request: Request, response: Response) -> ReadinessResponse:
    """Readiness check verifying live PostgreSQL and Redis connectivity."""
    db_manager: DatabaseManager | None = getattr(request.app.state, "db", None)
    redis_client: Any | None = getattr(request.app.state, "redis_client", None)

    db_ok = await check_db_health(db_manager) if db_manager is not None else False
    redis_ok = await _check_redis_health(redis_client)

    all_healthy = db_ok and redis_ok
    if not all_healthy:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return ReadinessResponse(
        status="ready" if all_healthy else "degraded",
        version="0.1.0",
        environment=settings.ENVIRONMENT,
        dependencies=ReadinessDependencies(
            database="healthy" if db_ok else "unavailable",
            redis="healthy" if redis_ok else "unavailable",
        ),
    )


# ---------------------------------------------------------------------------
# User & Student Profile APIs
# ---------------------------------------------------------------------------


@v1_router.get("/users/me", response_model=ProfileResponse, tags=["Users"])
async def get_me(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ProfileResponse:
    """Fetch the authenticated user's profile derived strictly from JWT sub."""
    return await ProfileService(session).get_profile(current_user)


@v1_router.put("/users/me", response_model=ProfileResponse, tags=["Users"])
async def update_me(
    payload: ProfileUpdateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ProfileResponse:
    """Update editable profile fields (email and unverified role escalation disallowed)."""
    return await ProfileService(session).update_profile(current_user, payload)


@v1_router.post(
    "/users/me/role-request",
    response_model=RoleUpgradeRequestResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Users"],
)
async def request_role_upgrade(
    payload: RoleUpgradeRequestCreate,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> RoleUpgradeRequestResponse:
    """Submit corporate/institutional verification to unlock company or university workspaces."""
    return await ProfileService(session).request_role_upgrade(current_user, payload)


@v1_router.get(
    "/users/me/role-requests",
    response_model=list[RoleUpgradeRequestResponse],
    tags=["Users"],
)
async def list_my_role_requests(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> list[RoleUpgradeRequestResponse]:
    """List workspace role verification requests submitted by the authenticated user."""
    return await ProfileService(session).list_role_upgrade_requests(current_user.user_id)


@v1_router.get(
    "/users/me/student-profile",
    response_model=StudentProfileResponse,
    tags=["Users"],
)
async def get_my_student_profile(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> StudentProfileResponse:
    """Fetch the authenticated student's academic profile and education records."""
    return await StudentProfileService(session).get_student_profile(current_user.user_id)


@v1_router.put(
    "/users/me/student-profile",
    response_model=StudentProfileResponse,
    tags=["Users"],
)
async def upsert_my_student_profile(
    request: Request,
    payload: StudentProfileUpsertRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> StudentProfileResponse:
    """Create or update the authenticated student's academic profile."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    return await StudentProfileService(session, embedding_adapter=adapter).upsert_student_profile(
        current_user.user_id, payload, email=current_user.email
    )


@v1_router.get(
    "/users/me/education",
    response_model=list[EducationItemResponse],
    tags=["Users"],
)
async def list_my_education(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> list[EducationItemResponse]:
    """List education entries owned by the authenticated student."""
    return await StudentProfileService(session).list_education(current_user.user_id)


@v1_router.post(
    "/users/me/education",
    response_model=EducationItemResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Users"],
)
async def add_my_education(
    request: Request,
    payload: EducationCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> EducationItemResponse:
    """Add an academic education record to the authenticated student's profile."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    return await StudentProfileService(session, embedding_adapter=adapter).add_education(
        current_user.user_id, payload
    )


@v1_router.delete(
    "/users/me/education/{education_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Users"],
)
async def delete_my_education(
    request: Request,
    education_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> None:
    """Delete an education record owned by the authenticated student."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    await StudentProfileService(session, embedding_adapter=adapter).delete_education(
        current_user.user_id, education_id
    )


# ---------------------------------------------------------------------------
# Career Passport APIs
# ---------------------------------------------------------------------------


@v1_router.get(
    "/career-passport/canonical",
    response_model=CanonicalCareerPassportResponse,
    tags=["Career Passport"],
)
async def get_canonical_career_passport(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> CanonicalCareerPassportResponse:
    """Fetch unified Canonical Career Passport merging profile, academics, education, goals & resumes."""
    return await CareerPassportService(session).get_canonical_passport(
        current_user.user_id, email=current_user.email
    )


@v1_router.patch(
    "/career-passport/canonical",
    response_model=CanonicalCareerPassportResponse,
    tags=["Career Passport"],
)
async def patch_canonical_career_passport(
    request: Request,
    payload: CanonicalCareerPassportPatchRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> CanonicalCareerPassportResponse:
    """Partially update any Career Passport domain slice transactionally and sync student embeddings."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    res = await CareerPassportService(session, embedding_adapter=adapter).patch_canonical_passport(
        current_user.user_id,
        payload,
        email=current_user.email,
    )
    track_product_event(
        current_user.user_id,
        "canonical_passport_updated",
        {"completenessScore": res.completeness_score},
    )
    return res


@v1_router.get("/career-passport", response_model=CareerPassportResponse, tags=["Career Passport"])
async def get_career_passport(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> CareerPassportResponse:
    """Fetch the authenticated student's Career Passport."""
    return await CareerPassportService(session).get_passport(current_user.user_id)


@v1_router.post(
    "/career-passport/items",
    response_model=CareerPassportResponse,
    tags=["Career Passport"],
)
async def add_career_passport_item(
    request: Request,
    payload: CareerPassportItemCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> CareerPassportResponse:
    """Add a verified achievement, coursework, certification, project, or work experience item."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    return await CareerPassportService(session, embedding_adapter=adapter).add_item(
        current_user.user_id, payload
    )


@v1_router.delete(
    "/career-passport/items/{item_id}",
    response_model=CareerPassportResponse,
    tags=["Career Passport"],
)
async def delete_career_passport_item(
    request: Request,
    item_id: str,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> CareerPassportResponse:
    """Remove an item from the authenticated student's Career Passport."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    return await CareerPassportService(session, embedding_adapter=adapter).delete_item(
        current_user.user_id, item_id
    )


# ---------------------------------------------------------------------------
# Opportunity Discovery & Bookmark APIs
# ---------------------------------------------------------------------------


@v1_router.get(
    "/opportunities",
    response_model=PaginatedOpportunitiesResponse,
    tags=["Opportunities"],
)
async def list_opportunities(
    session: _DbSession,
    cursor: str | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    type: str | None = Query(default=None, alias="type"),  # noqa: A002
    environment: Literal["all", "real", "simulation"] | None = Query(default=None),
    country: str | None = Query(default=None, max_length=80),
    state: str | None = Query(default=None, max_length=120),
    city: str | None = Query(default=None, max_length=120),
    work_mode: Literal["onsite", "hybrid", "remote"] | None = Query(default=None),
    q: str | None = Query(default=None, min_length=1, max_length=200),
    active_only: bool = Query(default=True),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
) -> PaginatedOpportunitiesResponse:
    """Return cursor-paginated, filterable opportunities from PostgreSQL."""
    return await OpportunityService(session).list_opportunities(
        cursor=cursor,
        limit=limit,
        opp_type=type,
        environment=environment,
        country=country,
        state=state,
        city=city,
        work_mode=work_mode,
        search_query=q,
        active_only=active_only,
        sort_order=sort_order,
    )


@v1_router.get(
    "/opportunities/saved",
    response_model=list[OpportunityResponse],
    tags=["Opportunities"],
)
async def list_saved_opportunities(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    active_only: bool = Query(default=True),
) -> list[OpportunityResponse]:
    """List opportunities saved by the authenticated user."""
    return await OpportunityService(session).list_saved_opportunities(
        current_user.user_id, limit=limit, offset=offset, active_only=active_only
    )


@v1_router.get(
    "/opportunities/{opportunity_id}",
    response_model=OpportunityResponse,
    tags=["Opportunities"],
)
async def get_opportunity_detail(
    opportunity_id: UUID,
    session: _DbSession,
) -> OpportunityResponse:
    """Fetch a single opportunity with eligibility criteria."""
    return await OpportunityService(session).get_opportunity(opportunity_id)


@v1_router.post(
    "/opportunities/discover",
    response_model=PaginatedOpportunitiesResponse,
    tags=["Opportunities"],
    dependencies=[Depends(rate_limit("discover", window_seconds=60))],
)
async def discover_opportunities(
    request: Request,
    payload: OpportunityDiscoverRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> PaginatedOpportunitiesResponse:
    """Authenticated hybrid pgvector + eligibility-ranked discovery over vetted opportunities."""
    embedding_adapter = getattr(request.app.state, "embedding_adapter", None)
    return await OpportunityService(session, embedding_adapter=embedding_adapter).discover(
        current_user.user_id, payload
    )


@v1_router.post(
    "/opportunities/{opportunity_id}/save",
    response_model=SaveOpportunityResponse,
    tags=["Opportunities"],
)
async def save_opportunity(
    opportunity_id: UUID,
    payload: SaveOpportunityRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> SaveOpportunityResponse:
    """Bookmark or unbookmark an opportunity for the authenticated user."""
    return await OpportunityService(session).toggle_save(
        current_user.user_id, opportunity_id, payload
    )


# ---------------------------------------------------------------------------
# Applications, Approvals & Notifications APIs
# ---------------------------------------------------------------------------


@v1_router.get("/applications", response_model=list[ApplicationResponse], tags=["Applications"])
async def list_applications(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[ApplicationResponse]:
    """List applications owned by the authenticated user."""
    return await ApplicationService(session).list_applications(
        current_user.user_id, limit=limit, offset=offset
    )


@v1_router.post(
    "/applications",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Applications"],
)
async def create_application(
    payload: ApplicationCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ApplicationResponse:
    """Create a draft/saved application for the authenticated user."""
    return await ApplicationService(session).create_application(current_user.user_id, payload)


@v1_router.get(
    "/applications/{application_id}",
    response_model=ApplicationResponse,
    tags=["Applications"],
)
async def get_application(
    application_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ApplicationResponse:
    """Fetch a single application owned by the authenticated user."""
    return await ApplicationService(session).get_application(application_id, current_user.user_id)


@v1_router.patch(
    "/applications/{application_id}/status",
    response_model=ApplicationResponse,
    tags=["Applications"],
)
async def update_application_status(
    application_id: UUID,
    payload: ApplicationStatusUpdateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ApplicationResponse:
    """Transition an application through allowed pre-approval draft statuses."""
    return await ApplicationService(session).update_status_by_client(
        application_id, current_user.user_id, payload
    )


@v1_router.delete(
    "/applications/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Applications"],
)
async def delete_application(
    application_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> None:
    """Delete a draft/saved application owned by the authenticated user."""
    await ApplicationService(session).delete_draft(application_id, current_user.user_id)


@v1_router.get(
    "/applications/{application_id}/receipt",
    response_model=SubmissionReceiptResponse,
    tags=["Applications"],
)
async def get_application_receipt(
    application_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> SubmissionReceiptResponse:
    """Return the server-verified submission receipt for an owned application."""
    return await ApplicationService(session).get_application_receipt(
        application_id, current_user.user_id
    )


@v1_router.post(
    "/applications/{application_id}/verify-receipt",
    response_model=ApplicationResponse,
    tags=["Applications"],
)
async def verify_manual_application_receipt(
    application_id: UUID,
    payload: ManualReceiptVerifyRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ApplicationResponse:
    """Verify and record a confirmation receipt for a manually completed Environment A submission."""
    return await ApplicationService(session).verify_manual_receipt(
        application_id, current_user.user_id, payload
    )


@v1_router.get(
    "/agents/approvals/pending",
    response_model=list[ApprovalRequestResponse],
    tags=["Agents"],
)
async def list_pending_approvals(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> list[ApprovalRequestResponse]:
    """List pending human-in-the-loop approval requests for the authenticated user."""
    return await ApprovalService(session).list_pending(current_user.user_id)


@v1_router.get(
    "/agents/approvals/{approval_id}",
    response_model=ApprovalRequestResponse,
    tags=["Agents"],
)
async def get_approval_detail(
    approval_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ApprovalRequestResponse:
    """Fetch a single approval request owned by the authenticated user."""
    return await ApprovalService(session).get_approval(approval_id, current_user.user_id)


@v1_router.post(
    "/agents/approvals/{approval_id}/decision",
    response_model=ApprovalDecisionResponse,
    tags=["Agents"],
)
async def decide_approval(
    approval_id: UUID,
    request: Request,
    payload: ApprovalDecisionRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ApprovalDecisionResponse:
    """Atomically decide a pending approval request and resume any suspended LangGraph thread."""
    decision = await ApprovalService(session).decide_approval(
        approval_id, current_user.user_id, payload
    )
    orchestrator = AgentOrchestratorService(
        session,
        olostep_client=getattr(request.app.state, "olostep_client", None),
        crustdata_client=getattr(request.app.state, "crustdata_client", None),
    )
    resumed = await orchestrator.resume_after_approval(
        user_id=current_user.user_id,
        approval_id=approval_id,
        approved=payload.approved,
        rejection_reason=payload.rejection_reason,
        execute_submission=payload.execute_submission,
    )
    track_product_event(
        current_user.user_id,
        "human_approval_completed",
        {"approved": payload.approved, "workflowResumed": bool(resumed.get("workflow_resumed"))},
    )
    return decision.model_copy(
        update={
            "workflow_resumed": bool(resumed.get("workflow_resumed", False)),
            "resumed_stage": resumed.get("resumed_stage"),
            "submission_status": resumed.get("submission_status"),
        }
    )


@v1_router.get(
    "/notifications",
    response_model=list[NotificationResponse],
    tags=["Notifications"],
)
async def list_notifications(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    unread_only: bool = Query(default=False),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[NotificationResponse]:
    """List notifications for the authenticated user."""
    return await NotificationService(session).list_notifications(
        current_user.user_id, unread_only=unread_only, limit=limit, offset=offset
    )


@v1_router.patch(
    "/notifications/{notification_id}/read",
    response_model=NotificationResponse,
    tags=["Notifications"],
)
async def mark_notification_read(
    notification_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> NotificationResponse:
    """Mark a notification owned by the authenticated user as read."""
    return await NotificationService(session).mark_read(notification_id, current_user.user_id)


# ---------------------------------------------------------------------------
# Eligibility Evaluation (Deterministic Rules + Career Passport + Vector)
# ---------------------------------------------------------------------------


@v1_router.post(
    "/eligibility/evaluate",
    response_model=EligibilityCheckResponse,
    tags=["Eligibility"],
)
async def evaluate_eligibility(
    payload: EligibilityEvaluateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> EligibilityCheckResponse:
    """Evaluate real eligibility for the authenticated student from Postgres + deterministic rules."""
    return await EligibilityService(session).evaluate(current_user.user_id, payload.opportunity_id)


# ---------------------------------------------------------------------------
# Resumes (Upload, Storage, Extraction, Grounded Tailoring & PDF Export)
# ---------------------------------------------------------------------------


@v1_router.get("/resumes", response_model=list[ResumeResponse], tags=["Resumes"])
async def list_resumes(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[ResumeResponse]:
    """List resumes owned by the authenticated user."""
    return await ResumeService(session).list_resumes(
        current_user.user_id, limit=limit, offset=offset
    )


@v1_router.post(
    "/resumes",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Resumes"],
)
async def create_resume(
    payload: ResumeCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResumeResponse:
    """Create a resume record owned by the authenticated user."""
    return await ResumeService(session).create_resume(current_user.user_id, payload)


@v1_router.post(
    "/resumes/generate",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Resumes"],
    dependencies=[Depends(rate_limit("resume_generate", limit=20, window_seconds=60))],
)
async def generate_resume_from_passport(
    payload: ResumeGenerateFromPassportRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResumeResponse:
    """Automatically generate an ATS-clean structured resume directly from Canonical Career Passport."""
    res = await ResumeService(session).generate_from_passport(
        current_user.user_id,
        title=payload.title,
        opportunity_id=payload.opportunity_id,
        custom_focus=payload.custom_focus,
    )
    track_product_event(
        current_user.user_id,
        "resume_generated_from_passport",
        {"resumeId": str(res.id)},
    )
    return res


@v1_router.patch(
    "/resumes/{resume_id}",
    response_model=ResumeResponse,
    tags=["Resumes"],
)
async def update_resume(
    resume_id: UUID,
    payload: ResumeUpdateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResumeResponse:
    """Update resume title or structured sections and record an immutable ResumeVersion."""
    return await ResumeService(session).update_resume(
        resume_id,
        current_user.user_id,
        title=payload.title,
        master_content=payload.master_content,
    )


@v1_router.post(
    "/resumes/upload",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Resumes"],
    dependencies=[Depends(rate_limit("resume_upload", limit=20, window_seconds=60))],
)
async def upload_resume(
    request: Request,
    current_user: _AuthenticatedUser,
    session: _DbSession,
    file: Annotated[UploadFile, File(...)],
    title: Annotated[str | None, Form()] = None,
    sync_to_profile: Annotated[bool, Form()] = True,
) -> ResumeResponse:
    """Upload a PDF/DOCX/TXT/MD/JSON resume, store privately, and extract structured fields."""
    raw_bytes = await file.read()
    storage_client = getattr(request.app.state, "resume_storage", None)
    return await ResumeService(session, storage_client=storage_client).upload_resume(
        current_user.user_id,
        filename=file.filename or "resume.pdf",
        raw_bytes=raw_bytes,
        title=title,
        sync_to_profile=sync_to_profile,
    )


@v1_router.get(
    "/resumes/{resume_id}",
    response_model=ResumeResponse,
    tags=["Resumes"],
)
async def get_resume(
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResumeResponse:
    """Fetch a single resume owned by the authenticated user."""
    return await ResumeService(session).get_resume(resume_id, current_user.user_id)


@v1_router.get(
    "/resumes/{resume_id}/download-url",
    response_model=ResumeDownloadUrlResponse,
    tags=["Resumes"],
)
async def get_resume_download_url(
    request: Request,
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResumeDownloadUrlResponse:
    """Generate a private signed download URL for an uploaded resume file."""
    storage_client = getattr(request.app.state, "resume_storage", None)
    return await ResumeService(session, storage_client=storage_client).get_download_url(
        resume_id, current_user.user_id
    )


@v1_router.get(
    "/resumes/{resume_id}/versions",
    response_model=list[ResumeVersionResponse],
    tags=["Resumes"],
)
async def list_resume_versions(
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> list[ResumeVersionResponse]:
    """List immutable version snapshots for an owned resume."""
    return await ResumeService(session).list_versions(resume_id, current_user.user_id)


@v1_router.post(
    "/resumes/{resume_id}/analyze",
    response_model=ResumeAnalyzeResponse,
    tags=["Resumes"],
    dependencies=[Depends(rate_limit("resume_analyze", limit=30, window_seconds=60))],
)
async def analyze_resume(
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
    payload: ResumeAnalyzeRequest | None = None,
) -> ResumeAnalyzeResponse:
    """Analyze resume completeness and skill gaps (optionally against a target opportunity)."""
    opp_id = payload.opportunity_id if payload is not None else None
    return await ResumeService(session).analyze_resume(
        resume_id, current_user.user_id, opportunity_id=opp_id
    )


@v1_router.post(
    "/resumes/{resume_id}/tailor",
    response_model=ResumeCustomizationResponse,
    tags=["Resumes"],
    dependencies=[Depends(rate_limit("resume_tailor", limit=30, window_seconds=60))],
)
async def tailor_resume(
    resume_id: UUID,
    payload: ResumeTailorRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResumeCustomizationResponse:
    """Tailor an owned resume to a target opportunity using NLI-grounded Passport evidence."""
    res = await ResumeService(session).tailor_resume(resume_id, current_user.user_id, payload)
    track_product_event(
        current_user.user_id,
        "resume_tailored",
        {"resumeId": str(resume_id), "opportunityId": str(payload.opportunity_id)},
    )
    return res


@v1_router.get(
    "/resumes/{resume_id}/pdf",
    tags=["Resumes"],
)
async def export_resume_pdf(
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
    version: int | None = Query(default=None, ge=1),
) -> Response:
    """Render and download an ATS-clean PDF for the resume (latest or specified version)."""
    pdf_bytes, filename = await ResumeService(session).export_pdf(
        resume_id, current_user.user_id, version_number=version
    )
    track_product_event(
        current_user.user_id,
        "resume_exported",
        {"resumeId": str(resume_id), "format": "pdf"},
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@v1_router.get(
    "/resumes/{resume_id}/docx",
    tags=["Resumes"],
)
async def export_resume_docx(
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
    version: int | None = Query(default=None, ge=1),
) -> Response:
    """Render and download an ATS-clean DOCX for the resume (latest or specified version)."""
    docx_bytes, filename = await ResumeService(session).export_docx(
        resume_id, current_user.user_id, version_number=version
    )
    track_product_event(
        current_user.user_id,
        "resume_exported",
        {"resumeId": str(resume_id), "format": "docx"},
    )
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@v1_router.delete(
    "/resumes/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Resumes"],
)
async def delete_resume(
    resume_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> None:
    """Delete a resume owned by the authenticated user."""
    await ResumeService(session).delete_resume(resume_id, current_user.user_id)


# ---------------------------------------------------------------------------
# External Web Research (Olostep), Company Intelligence (Crustdata) & Watchtower
# ---------------------------------------------------------------------------


@v1_router.get(
    "/research/olostep/status",
    response_model=OlostepControlStatusResponse,
    tags=["Research"],
)
async def get_olostep_control_status(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> OlostepControlStatusResponse:
    """Return authoritative Olostep activation status and latest manual run metrics (admin only)."""
    return await OlostepControlService(session).get_status(current_user.user_id)


@v1_router.post(
    "/research/olostep/run",
    response_model=OlostepControlStatusResponse,
    status_code=status.HTTP_202_ACCEPTED,
    tags=["Research"],
    dependencies=[Depends(rate_limit("olostep_admin_run", limit=10, window_seconds=60))],
)
async def start_olostep_manual_run(
    request: Request,
    payload: OlostepManualRunRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> OlostepControlStatusResponse:
    """Initiate one bounded, admin-only, one-shot Olostep live web intelligence run."""
    redis_client = getattr(request.app.state, "redis_client", None)
    return await OlostepControlService(session).initiate_manual_run(
        admin_user_id=current_user.user_id,
        payload=payload,
        redis_client=redis_client,
    )


@v1_router.post(
    "/research/olostep/cancel",
    response_model=OlostepControlStatusResponse,
    tags=["Research"],
    dependencies=[Depends(rate_limit("olostep_admin_cancel", limit=15, window_seconds=60))],
)
async def cancel_olostep_manual_run(
    request: Request,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> OlostepControlStatusResponse:
    """Immediately disable Olostep live intelligence and cancel any queued/running run (admin only)."""
    redis_client = getattr(request.app.state, "redis_client", None)
    return await OlostepControlService(session).cancel_or_disable(
        admin_user_id=current_user.user_id,
        redis_client=redis_client,
    )


@v1_router.post(
    "/research/discover",
    response_model=ResearchDiscoverResponse,
    tags=["Research"],
    dependencies=[Depends(rate_limit("research", limit=15, window_seconds=60))],
)
async def research_live_opportunities(
    request: Request,
    payload: ResearchDiscoverRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ResearchDiscoverResponse:
    """Run live web opportunity research via Olostep (admin + active runtime gate required)."""
    await require_admin_profile(session, current_user.user_id)
    olostep_client = getattr(request.app.state, "olostep_client", None)
    crustdata_client = getattr(request.app.state, "crustdata_client", None)
    embedding_adapter = getattr(request.app.state, "embedding_adapter", None)
    return await IntelligenceService(
        session,
        olostep_client=olostep_client,
        crustdata_client=crustdata_client,
        embedding_adapter=embedding_adapter,
    ).research_opportunities(current_user.user_id, payload)


@v1_router.get(
    "/research/olostep/metrics",
    response_model=OlostepMetricsResponse,
    tags=["Research"],
)
async def get_olostep_telemetry(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> OlostepMetricsResponse:
    """Return aggregated Olostep search/scrape/monitor usage and quality metrics."""
    _ = current_user.user_id
    return await IntelligenceService(session).get_olostep_metrics()


@v1_router.post(
    "/research/verify-freshness",
    tags=["Research"],
    dependencies=[Depends(rate_limit("research_verify", limit=10, window_seconds=60))],
)
async def verify_real_opportunities_freshness(
    request: Request,
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=15, ge=1, le=50),
) -> dict[str, int]:
    """Re-verify public accessibility and expiry state of real-world opportunities (admin + active gate)."""
    await require_admin_profile(session, current_user.user_id)
    olostep_client = getattr(request.app.state, "olostep_client", None)
    return await IntelligenceService(
        session, olostep_client=olostep_client
    ).verify_opportunities_freshness(user_id=current_user.user_id, limit=limit)


@v1_router.post(
    "/research/olostep/webhook",
    tags=["Research"],
)
async def receive_olostep_webhook(
    request: Request,
    session: _DbSession,
    x_olostep_secret: str | None = Header(default=None),
) -> dict[str, Any]:
    """Authenticated webhook receiver for Olostep monitor/crawl completion notifications."""
    expected = settings.OLOSTEP_WEBHOOK_SECRET.strip()
    if not expected or not x_olostep_secret or not hmac.compare_digest(x_olostep_secret, expected):
        from app.core.errors import ProblemDetailError

        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Invalid Olostep Webhook Signature",
            detail="Missing or invalid X-Olostep-Secret webhook credential.",
        )
    body = await request.json()
    from app.models.entities import AnalyticsEvent

    session.add(
        AnalyticsEvent(
            user_id=None,
            event_name="olostep_webhook_received",
            event_metadata=body if isinstance(body, dict) else {"payload": body},
        )
    )
    await session.commit()
    return {"accepted": True}


@v1_router.post(
    "/companies/enrich",
    response_model=OrganizationResponse,
    tags=["Companies"],
    dependencies=[Depends(rate_limit("companies", limit=20, window_seconds=60))],
)
async def enrich_company_intelligence(
    request: Request,
    payload: CompanyEnrichRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> OrganizationResponse:
    """Enrich and verify organization firmographics via Crustdata (24h cached in DB)."""
    _ = current_user.user_id
    crustdata_client = getattr(request.app.state, "crustdata_client", None)
    return await IntelligenceService(session, crustdata_client=crustdata_client).enrich_company(
        payload
    )


@v1_router.get(
    "/companies",
    response_model=list[OrganizationResponse],
    tags=["Companies"],
)
async def list_verified_companies(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[OrganizationResponse]:
    """List verified/enriched organizations."""
    _ = current_user.user_id
    return await IntelligenceService(session).list_companies(limit=limit)


@v1_router.get(
    "/companies/{org_id}",
    response_model=OrganizationResponse,
    tags=["Companies"],
)
async def get_company_detail(
    org_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> OrganizationResponse:
    """Fetch enriched firmographics for a single organization."""
    _ = current_user.user_id
    return await IntelligenceService(session).get_company(org_id)


@v1_router.get(
    "/watchtower/monitors",
    response_model=list[MonitorResponse],
    tags=["Watchtower"],
)
async def list_watchtower_monitors(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> list[MonitorResponse]:
    """List opportunity monitors owned by the authenticated user."""
    return await IntelligenceService(session).list_monitors(current_user.user_id)


@v1_router.post(
    "/watchtower/monitors",
    response_model=MonitorResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Watchtower"],
)
async def create_watchtower_monitor(
    request: Request,
    payload: MonitorCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> MonitorResponse:
    """Create a persistent organization/portal monitor owned by the authenticated user."""
    olostep_client = getattr(request.app.state, "olostep_client", None)
    return await IntelligenceService(session, olostep_client=olostep_client).create_monitor(
        current_user.user_id, payload
    )


@v1_router.patch(
    "/watchtower/monitors/{monitor_id}",
    response_model=MonitorResponse,
    tags=["Watchtower"],
)
async def update_watchtower_monitor(
    monitor_id: UUID,
    payload: MonitorUpdateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> MonitorResponse:
    """Update frequency, URL, organization, or active state for an owned Watchtower monitor."""
    return await IntelligenceService(session).update_monitor(
        current_user.user_id, monitor_id, payload
    )


@v1_router.delete(
    "/watchtower/monitors/{monitor_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Watchtower"],
)
async def delete_watchtower_monitor(
    monitor_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> None:
    """Delete a watchtower monitor owned by the authenticated user."""
    await IntelligenceService(session).delete_monitor(current_user.user_id, monitor_id)


@v1_router.post(
    "/ai/chat",
    response_model=AiChatResponse,
    tags=["AI Copilot"],
    dependencies=[Depends(rate_limit("ai_chat", limit=40, window_seconds=60))],
)
async def ai_copilot_chat(
    payload: AiChatRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> AiChatResponse:
    """Multilingual Career Copilot turn with grounded DB tool calling and conversation persistence."""
    return await ConversationService(session).chat(current_user.user_id, payload)


@v1_router.get(
    "/conversations",
    response_model=list[ConversationSummaryResponse],
    tags=["AI Copilot"],
)
async def list_conversations(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=20, ge=1, le=50),
) -> list[ConversationSummaryResponse]:
    """List past Career Copilot conversations owned by the authenticated user."""
    return await ConversationService(session).list_conversations(current_user.user_id, limit=limit)


@v1_router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationDetailResponse,
    tags=["AI Copilot"],
)
async def get_conversation(
    conversation_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> ConversationDetailResponse:
    """Retrieve ordered message history for a specific Career Copilot conversation."""
    return await ConversationService(session).get_conversation(
        current_user.user_id, conversation_id
    )
