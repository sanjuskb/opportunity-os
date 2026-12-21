from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """Base schema serializing snake_case internals to camelCase JSON wire format."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True)


class StrictCamelModel(CamelModel):
    """Strict input schema rejecting unexpected fields (e.g. client-supplied userId)."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Service health status")
    version: str = Field(default="0.1.0", description="API version")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    environment: str


class ReadinessDependencies(CamelModel):
    database: Literal["healthy", "unavailable"]
    redis: Literal["healthy", "unavailable"]


class ReadinessResponse(CamelModel):
    status: Literal["ready", "degraded"]
    version: str = Field(default="0.1.0")
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    environment: str
    dependencies: ReadinessDependencies


class ProfileResponse(CamelModel):
    user_id: UUID
    email: str
    full_name: str | None = None
    avatar_url: str | None = None
    preferred_language: str = "en"
    user_role: str = "student"
    role_verification_status: str = "verified"
    verified_organization_id: UUID | None = None
    verified_organization_name: str | None = None
    company_verification_status: str | None = None
    verified_university_name: str | None = None
    onboarding_completed: bool = False
    onboarding_completed_at: datetime | None = None
    supabase_role: str


class ProfileUpdateRequest(StrictCamelModel):
    full_name: str | None = Field(default=None, max_length=200)
    avatar_url: str | None = Field(default=None, max_length=500)
    preferred_language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"] | None = None
    user_role: Literal["student", "company", "university"] | None = None


class RoleUpgradeRequestCreate(StrictCamelModel):
    requested_role: Literal["company", "university"]
    organization_name: str = Field(min_length=2, max_length=200)
    work_email: str = Field(min_length=5, max_length=255)
    verification_evidence: str | None = Field(default=None, max_length=1000)
    invite_code: str | None = Field(default=None, max_length=120)


class RoleUpgradeRequestResponse(CamelModel):
    id: UUID
    user_id: UUID
    requested_role: str
    organization_name: str
    work_email: str
    verification_evidence: str | None = None
    status: str
    reviewed_at: datetime | None = None
    created_at: datetime | None = None


class EducationCreateRequest(StrictCamelModel):
    institution: str = Field(min_length=2, max_length=200)
    degree: str = Field(min_length=1, max_length=100)
    field_of_study: str = Field(min_length=1, max_length=150)
    start_year: int = Field(ge=1990, le=2035)
    end_year: int | None = Field(default=None, ge=1990, le=2038)
    score: str | None = Field(default=None, max_length=40)


class EducationItemResponse(CamelModel):
    id: UUID
    institution: str
    degree: str
    field_of_study: str
    start_year: int
    end_year: int | None = None
    score: str | None = None


class StudentProfileResponse(CamelModel):
    id: UUID
    user_id: UUID
    college_name: str
    degree: str
    branch: str
    graduation_year: int
    cgpa: Decimal | None = None
    state: str | None = None
    bio: str | None = None
    current_academic_year: int | None = None
    active_backlogs: int = 0
    experience_months: int = 0
    citizenship: str | None = None
    skills: list[str] = []
    preferred_locations: list[str] = []
    open_to_relocate: bool = True
    phone: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None
    portfolio_url: str | None = None
    interests: list[str] = []
    career_goals: str | None = None
    preferred_roles: list[str] = []
    preferred_industries: list[str] = []
    languages: list[str] = []
    education: list[EducationItemResponse] = []


class StudentProfileUpsertRequest(StrictCamelModel):
    college_name: str = Field(min_length=2, max_length=200)
    degree: str = Field(min_length=2, max_length=100)
    branch: str = Field(min_length=2, max_length=120)
    graduation_year: int = Field(ge=2020, le=2035)
    cgpa: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("10.00"))
    state: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)
    current_academic_year: int | None = Field(default=None, ge=1, le=6)
    active_backlogs: int | None = Field(default=None, ge=0, le=50)
    experience_months: int | None = Field(default=None, ge=0, le=240)
    citizenship: str | None = Field(default=None, max_length=80)
    skills: list[str] | None = Field(default=None, max_length=100)
    preferred_locations: list[str] | None = Field(default=None, max_length=50)
    open_to_relocate: bool | None = None
    phone: str | None = Field(default=None, max_length=32)
    linkedin_url: str | None = Field(default=None, max_length=300)
    github_url: str | None = Field(default=None, max_length=300)
    portfolio_url: str | None = Field(default=None, max_length=300)
    interests: list[str] | None = Field(default=None, max_length=50)
    career_goals: str | None = Field(default=None, max_length=1500)
    preferred_roles: list[str] | None = Field(default=None, max_length=50)
    preferred_industries: list[str] | None = Field(default=None, max_length=50)
    languages: list[str] | None = Field(default=None, max_length=30)


class CareerPassportResponse(CamelModel):
    id: UUID
    student_id: UUID
    verified_achievements: list[dict[str, Any]] = []
    coursework: list[dict[str, Any]] = []
    certifications: list[dict[str, Any]] = []
    projects: list[dict[str, Any]] = []
    work_experience: list[dict[str, Any]] = []
    last_updated: datetime | None = None


class CareerPassportItemCreateRequest(StrictCamelModel):
    category: Literal[
        "verified_achievements", "coursework", "certifications", "projects", "work_experience"
    ]
    data: dict[str, Any] = Field(min_length=1)


class CanonicalResumeSummary(CamelModel):
    id: UUID
    title: str
    updated_at: datetime | None = None


class CanonicalCareerPassportResponse(CamelModel):
    user_id: UUID
    email: str
    full_name: str | None = None
    avatar_url: str | None = None
    preferred_language: str = "en"
    user_role: str = "student"
    onboarding_completed: bool = False
    onboarding_completed_at: datetime | None = None
    student_profile: StudentProfileResponse | None = None
    education: list[EducationItemResponse] = []
    career_passport: CareerPassportResponse | None = None
    resumes: list[CanonicalResumeSummary] = []
    completeness_score: int = 0
    missing_sections: list[str] = []


class CanonicalCareerPassportPatchRequest(StrictCamelModel):
    full_name: str | None = Field(default=None, max_length=200)
    avatar_url: str | None = Field(default=None, max_length=500)
    preferred_language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"] | None = None
    complete_onboarding: bool | None = None
    university_consent_granted: bool | None = None
    university_consent_scope: (
        Literal["none", "academic_only", "academic_and_applications"] | None
    ) = None
    college_name: str | None = Field(default=None, min_length=2, max_length=200)
    degree: str | None = Field(default=None, min_length=2, max_length=100)
    branch: str | None = Field(default=None, min_length=2, max_length=120)
    graduation_year: int | None = Field(default=None, ge=2020, le=2035)
    cgpa: Decimal | None = Field(default=None, ge=Decimal("0.00"), le=Decimal("10.00"))
    state: str | None = Field(default=None, max_length=100)
    bio: str | None = Field(default=None, max_length=1000)
    current_academic_year: int | None = Field(default=None, ge=1, le=6)
    active_backlogs: int | None = Field(default=None, ge=0, le=50)
    experience_months: int | None = Field(default=None, ge=0, le=240)
    citizenship: str | None = Field(default=None, max_length=80)
    skills: list[str] | None = Field(default=None, max_length=100)
    preferred_locations: list[str] | None = Field(default=None, max_length=50)
    open_to_relocate: bool | None = None
    phone: str | None = Field(default=None, max_length=32)
    linkedin_url: str | None = Field(default=None, max_length=300)
    github_url: str | None = Field(default=None, max_length=300)
    portfolio_url: str | None = Field(default=None, max_length=300)
    interests: list[str] | None = Field(default=None, max_length=50)
    career_goals: str | None = Field(default=None, max_length=1500)
    preferred_roles: list[str] | None = Field(default=None, max_length=50)
    preferred_industries: list[str] | None = Field(default=None, max_length=50)
    languages: list[str] | None = Field(default=None, max_length=30)
    projects: list[dict[str, Any]] | None = None
    certifications: list[dict[str, Any]] | None = None
    coursework: list[dict[str, Any]] | None = None
    verified_achievements: list[dict[str, Any]] | None = None
    work_experience: list[dict[str, Any]] | None = None


class OpportunityResponse(CamelModel):
    id: UUID
    title: str
    organization: str
    location: str
    type: str
    description: str
    stipend_or_salary: str | None = None
    deadline: datetime | None = None
    source_url: str
    source_provider: str
    source_type: str = "external_web"
    source_domain: str | None = None
    opportunity_environment: Literal["real", "simulation"] = "real"
    is_simulated: bool = False
    simulation_company_id: UUID | None = None
    application_execution_mode: Literal[
        "external_manual", "sandbox_autonomous", "internal_direct"
    ] = "external_manual"
    verification_status: str = "newly_discovered"
    verification_checked_at: datetime | None = None
    country: str | None = "India"
    state: str | None = None
    city: str | None = None
    work_mode: str | None = None
    experience_level: str | None = None
    retrieval_timestamp: datetime | None = None
    is_active: bool = True
    required_skills: list[str] = []
    eligible_batches: list[int] = []
    eligible_degrees: list[str] = []
    eligible_branches: list[str] = []
    eligible_academic_years: list[int] = []
    min_cgpa: Decimal | None = None
    max_active_backlogs: int | None = None
    min_experience_months: int | None = None
    allowed_locations: list[str] = []
    remote_allowed: bool = True
    required_citizenship: str | None = None
    preferred_skills: list[str] = []
    match_score: float | None = None
    semantic_score: float | None = None
    is_eligible: bool | None = None
    match_reasons: list[str] = []
    matched_skills: list[str] = []
    missing_skills: list[str] = []


class OpportunityDiscoveryMetadata(CamelModel):
    pipeline_mode: Literal[
        "hybrid_semantic_pgvector",
        "hybrid_student_vector_fallback",
        "basic_sql_fallback",
    ]
    semantic_available: bool
    query_embedded: bool
    embedding_model_id: str | None = None
    embedding_model_version: str | None = None
    vector_hits_count: int = 0
    sql_hits_count: int = 0
    degraded_reason: str | None = None
    olostep_status: str = "cached_catalog"
    crustdata_enriched_count: int = 0


class PaginatedOpportunitiesResponse(CamelModel):
    items: list[OpportunityResponse]
    next_cursor: str | None = None
    has_more: bool
    discovery_metadata: OpportunityDiscoveryMetadata | None = None


class SaveOpportunityRequest(StrictCamelModel):
    saved: bool = True
    notes: str | None = Field(default=None, max_length=500)


class SaveOpportunityResponse(CamelModel):
    opportunity_id: UUID
    saved: bool
    notes: str | None = None


class EligibilityEvaluateRequest(CamelModel):
    """Eligibility evaluation request; student identity is derived strictly from JWT."""

    opportunity_id: UUID


class DeterministicChecksSummary(CamelModel):
    batch_matched: bool = True
    degree_matched: bool = True
    cgpa_matched: bool = True
    backlogs_matched: bool = True
    location_matched: bool = True
    deadline_active: bool = True


class SkillOverlapSummary(CamelModel):
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    preferred_matched: list[str] = []


class EligibilityCheckResponse(CamelModel):
    opportunity_id: str
    student_id: str
    is_eligible: bool
    status: Literal["eligible", "ineligible", "needs_more_info"] = "needs_more_info"
    score: float = Field(ge=0.0, le=100.0)
    reasons: list[str] = []
    missing_skills: list[str] = []
    explanation: str = ""
    semantic_similarity: float | None = None
    deterministic_checks: DeterministicChecksSummary = Field(
        default_factory=DeterministicChecksSummary
    )
    skill_overlap: SkillOverlapSummary = Field(default_factory=SkillOverlapSummary)


class OpportunityDiscoverRequest(StrictCamelModel):
    query: str = Field(min_length=2, max_length=200)
    type: str | None = Field(default=None, max_length=50)
    environment: Literal["all", "real", "simulation"] | None = None
    country: str | None = Field(default=None, max_length=80)
    state: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    work_mode: Literal["onsite", "hybrid", "remote"] | None = None
    limit: int = Field(default=20, ge=1, le=50)


class ApplicationCreateRequest(StrictCamelModel):
    opportunity_id: UUID
    status: Literal["drafting", "saved"] = "drafting"


ApplicationStatusLiteral = Literal[
    "discovered",
    "saved",
    "evaluating",
    "eligible",
    "ineligible",
    "drafting",
    "ready_for_review",
    "approved",
    "submission_initiated",
    "submitted",
    "receipt_verified",
    "failed",
    "requires_manual_completion",
    "rejected",
    "accepted",
]


class ApplicationStatusUpdateRequest(StrictCamelModel):
    status: ApplicationStatusLiteral
    expected_status: ApplicationStatusLiteral


class SubmissionReceiptResponse(CamelModel):
    id: UUID
    receipt_code: str
    application_id: UUID
    user_id: UUID
    opportunity_id: UUID
    environment: Literal["real_manual", "simulation"]
    portal_identifier: str
    submission_status: str
    evidence_reference: str | None = None
    integrity_hash: str
    issued_at: datetime | None = None
    verified_at: datetime | None = None
    metadata: dict[str, Any] = {}


class ManualReceiptVerifyRequest(StrictCamelModel):
    confirmation_code: str = Field(min_length=6, max_length=80)
    portal_url: str | None = Field(default=None, max_length=1000)
    evidence_reference: str | None = Field(default=None, max_length=500)


class ApplicationResponse(CamelModel):
    id: UUID
    user_id: UUID
    opportunity_id: UUID
    status: str
    applied_at: datetime | None = None
    submission_method: str
    confirmation_code: str | None = None
    receipt_id: UUID | None = None
    receipt_verified_at: datetime | None = None
    last_error: str | None = None
    receipt: SubmissionReceiptResponse | None = None
    created_at: datetime | None = None
    opportunity_title: str | None = None
    organization_name: str | None = None
    opportunity_environment: str | None = None
    is_simulated: bool | None = None
    source_url: str | None = None
    latest_approval_id: UUID | None = None
    latest_approval_status: str | None = None


class ApprovalRequestResponse(CamelModel):
    id: UUID
    session_id: UUID
    user_id: UUID
    opportunity_id: UUID
    action_type: str
    payload_summary: dict[str, Any]
    status: str
    user_decision_at: datetime | None = None
    rejection_reason: str | None = None
    created_at: datetime | None = None


class ApprovalDecisionRequest(StrictCamelModel):
    approved: bool
    rejection_reason: str | None = Field(default=None, max_length=1000)
    execute_submission: bool = False


class ApprovalDecisionResponse(CamelModel):
    approval_id: UUID
    user_id: UUID
    opportunity_id: UUID
    status: str
    user_decision_at: datetime | None = None
    workflow_resumed: bool = False
    resumed_stage: str | None = None
    submission_status: str | None = None


class NotificationResponse(CamelModel):
    id: UUID
    user_id: UUID
    title: str
    message: str
    type: str
    is_read: bool
    created_at: datetime | None = None


class VoiceTicketResponse(CamelModel):
    ticket: str
    expires_at: datetime
    ttl_seconds: int


class ResumeCreateRequest(StrictCamelModel):
    title: str = Field(min_length=1, max_length=255)
    master_content: dict[str, Any]

    @field_validator("title")
    @classmethod
    def _strip_non_empty_title(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("title must not be empty or whitespace")
        return stripped


class ResumeGenerateFromPassportRequest(StrictCamelModel):
    title: str | None = Field(default=None, max_length=255)
    opportunity_id: UUID | None = None
    custom_focus: str | None = Field(default=None, max_length=500)


class ResumeUpdateRequest(StrictCamelModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    master_content: dict[str, Any] | None = None


class ResumeResponse(CamelModel):
    id: UUID
    user_id: UUID
    title: str
    master_content: dict[str, Any]
    storage_bucket: str | None = None
    storage_path: str | None = None
    original_filename: str | None = None
    mime_type: str | None = None
    file_size_bytes: int | None = None
    file_sha256: str | None = None
    extraction_status: str | None = None
    extraction_confidence: Decimal | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ResumeVersionResponse(CamelModel):
    id: UUID
    resume_id: UUID
    version_number: int
    content: dict[str, Any]
    pdf_url: str | None = None
    created_at: datetime | None = None


class ResumeDownloadUrlResponse(CamelModel):
    resume_id: UUID
    storage_bucket: str | None = None
    storage_path: str | None = None
    signed_url: str | None = None
    fallback_pdf_endpoint: str


class ResumeAnalyzeRequest(StrictCamelModel):
    opportunity_id: UUID | None = None


class ResumeAnalyzeResponse(CamelModel):
    resume_id: UUID
    opportunity_id: UUID | None = None
    completeness_score: float = Field(ge=0.0, le=100.0)
    extracted_skills: list[str] = []
    matched_skills: list[str] = []
    missing_skills: list[str] = []
    warnings: list[str] = []
    recommendations: list[str] = []


class ResumeTailorRequest(StrictCamelModel):
    opportunity_id: UUID
    custom_focus: str | None = Field(default=None, max_length=500)
    candidate_claims: list[str] = Field(default_factory=list, max_length=20)


class ResumeCustomizationResponse(CamelModel):
    id: UUID
    resume_id: UUID
    opportunity_id: UUID
    version_number: int
    alignment_score: float = Field(ge=0.0, le=100.0)
    tailored_content: dict[str, Any]
    verified_claims: list[dict[str, Any]] = []
    rejected_claims: list[dict[str, Any]] = []
    created_at: datetime | None = None


class ResearchDiscoverRequest(StrictCamelModel):
    query: str = Field(min_length=2, max_length=200)
    target_url: str | None = Field(default=None, max_length=1000)
    country: str = Field(default="India", max_length=80)
    state: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=60)
    work_mode: Literal["onsite", "hybrid", "remote"] | None = None
    experience_level: str | None = Field(default=None, max_length=60)
    skills: list[str] = Field(default_factory=list, max_length=15)
    interests: list[str] = Field(default_factory=list, max_length=15)
    deep_crawl: bool = False
    limit: int = Field(default=10, ge=1, le=25)
    enrich_companies: bool = True


class ResearchDiscoverResponse(CamelModel):
    query: str
    discovered_count: int
    deduplicated_count: int
    filtered_noise_count: int = 0
    opportunities: list[OpportunityResponse] = []
    sources_recorded: list[str] = []
    usage_stats: dict[str, int] = {}
    location_targeted: str | None = None


class OlostepMetricsResponse(CamelModel):
    total_calls: int = 0
    by_operation: dict[str, int] = {}
    total_results_found: int = 0
    total_accepted: int = 0
    total_filtered_noise: int = 0
    avg_latency_ms: float = 0.0
    error_count: int = 0
    recent_logs: list[dict[str, Any]] = []


OlostepControlStatusLiteral = Literal[
    "OFF",
    "QUEUED",
    "RUNNING",
    "COMPLETED",
    "FAILED",
    "CANCELLED",
]


class OlostepManualRunRequest(StrictCamelModel):
    query: str = Field(
        default="software engineering AI internship India 2026 apply",
        min_length=2,
        max_length=200,
    )
    target_url: str | None = Field(default=None, max_length=1000)
    country: str = Field(default="India", max_length=80)
    state: str | None = Field(default=None, max_length=120)
    city: str | None = Field(default=None, max_length=120)
    category: str | None = Field(default=None, max_length=60)
    work_mode: Literal["onsite", "hybrid", "remote"] | None = None
    limit: int = Field(default=10, ge=1, le=12)
    enrich_companies: bool = True
    idempotency_key: str | None = Field(default=None, min_length=8, max_length=120)


class OlostepResearchRunSummary(CamelModel):
    id: UUID
    job_id: str
    status: Literal["QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"]
    query: str
    initiated_by: UUID
    activated_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    cancel_requested_at: datetime | None = None
    provider_calls_count: int = 0
    credits_consumed: int | None = None
    results_discovered: int = 0
    results_accepted: int = 0
    results_duplicate: int = 0
    results_rejected: int = 0
    failure_reason: str | None = None


class OlostepControlStatusResponse(CamelModel):
    server_allowed: bool
    provider_configured: bool
    live_intelligence_enabled: bool
    scheduled_cron_enabled: bool = False
    status: OlostepControlStatusLiteral = "OFF"
    cooldown_remaining_seconds: int = 0
    active_run: OlostepResearchRunSummary | None = None
    last_run: OlostepResearchRunSummary | None = None
    updated_at: datetime | None = None


class SimulationCompanyResponse(CamelModel):
    id: UUID
    slug: str
    name: str
    tagline: str
    description: str
    industry: str
    headquarters: str
    logo_svg_url: str | None = None
    banner_color: str | None = "#0EA5E9"
    hiring_announcements: list[str] = []
    simulation_badge: str = "CONTROLLED SANDBOX SIMULATION"
    opportunities: list[OpportunityResponse] = []


class SandboxSubmissionRequest(StrictCamelModel):
    opportunity_id: UUID
    full_name: str = Field(min_length=2, max_length=200)
    email: str = Field(min_length=5, max_length=255)
    college: str = Field(min_length=2, max_length=200)
    degree: str = Field(min_length=1, max_length=100)
    cgpa: str | None = Field(default=None, max_length=20)
    summary: str | None = Field(default=None, max_length=4000)
    resume_id: UUID | None = None
    resume_filename: str | None = Field(default=None, max_length=255)
    availability: str | None = Field(default=None, max_length=120)
    relocation_ok: bool | None = None
    portfolio_or_github: str | None = Field(default=None, max_length=300)
    why_interested: str | None = Field(default=None, max_length=2000)


class SandboxSubmissionResponse(CamelModel):
    application_id: UUID
    opportunity_id: UUID
    simulation_company_name: str
    confirmation_code: str
    status: str
    submitted_at: datetime
    resume_filename: str | None = None
    questionnaire_summary: dict[str, Any] = {}


class CompanyEnrichRequest(StrictCamelModel):
    domain: str | None = Field(default=None, max_length=255)
    company_name: str | None = Field(default=None, max_length=255)
    force_refresh: bool = False


class OrganizationResponse(CamelModel):
    id: UUID
    name: str
    domain: str | None = None
    industry: str | None = None
    headcount_range: str | None = None
    funding_stage: str | None = None
    description: str | None = None
    hiring_velocity_score: float | None = None
    is_verified: bool = False
    verification_status: str = "NOT_SUBMITTED"
    last_enriched_at: datetime | None = None


class MonitorCreateRequest(StrictCamelModel):
    target_organization: str = Field(min_length=2, max_length=255)
    target_url: str | None = Field(default=None, max_length=1000)
    frequency: Literal["hourly", "daily", "weekly"] = "daily"
    criteria: dict[str, Any] = Field(default_factory=dict)


class MonitorUpdateRequest(StrictCamelModel):
    target_organization: str | None = Field(default=None, min_length=2, max_length=255)
    target_url: str | None = Field(default=None, max_length=1000)
    frequency: Literal["hourly", "daily", "weekly"] | None = None
    is_active: bool | None = None


class MonitorResponse(CamelModel):
    id: UUID
    user_id: UUID
    target_organization: str
    criteria: dict[str, Any] = {}
    is_active: bool = True
    created_at: datetime | None = None


class VoiceSessionCreateRequest(StrictCamelModel):
    detected_language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"] = "en"
    audio_duration_seconds: Decimal = Field(
        default=Decimal("0"), ge=Decimal("0"), le=Decimal("999999.99")
    )
    transcript: str | None = Field(default=None, max_length=20000)
    status: Literal["completed", "interrupted", "failed"] = "completed"


class VoiceSessionResponse(CamelModel):
    id: UUID
    user_id: UUID
    detected_language: str
    audio_duration_seconds: Decimal
    transcript: str | None = None
    status: str
    created_at: datetime | None = None


class AiChatRequest(StrictCamelModel):
    message: str = Field(min_length=1, max_length=4000)
    language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu", "hinglish"] = "en"
    conversation_id: UUID | None = None


class AiChatResponse(CamelModel):
    conversation_id: UUID
    language: str
    reply: str
    provider: str
    model: str
    tool_calls: list[dict[str, Any]] = []


class ConversationSummaryResponse(CamelModel):
    id: UUID
    title: str
    created_at: datetime | None = None


class ConversationMessageResponse(CamelModel):
    id: UUID
    role: str
    content: str
    language: str
    created_at: datetime | None = None


class ConversationDetailResponse(CamelModel):
    id: UUID
    title: str
    created_at: datetime | None = None
    messages: list[ConversationMessageResponse] = []


class VoiceTranscribeResponse(CamelModel):
    transcript: str
    detected_language: str
    sarvam_language_code: str | None = None
    provider: str
    model: str
    mode: str
    latency_ms: int
    request_id: str | None = None


class VoiceSynthesizeRequest(StrictCamelModel):
    text: str = Field(min_length=1, max_length=2400)
    language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu", "hinglish"] = "en"
    speaker: str | None = Field(default=None, max_length=80)
    sample_rate: Literal[8000, 16000, 22050, 24000] = 16000


class VoiceSynthesizeResponse(CamelModel):
    audio_base64: str
    mime_type: str
    sample_rate: int
    language: str
    sarvam_language_code: str
    provider: str
    model: str
    speaker: str
    latency_ms: int


class VoicePassportTurnRequest(StrictCamelModel):
    message: str = Field(default="", max_length=4000)
    language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"] = "en"
    history: list[dict[str, str]] = Field(default_factory=list, max_length=20)
    pending_updates: dict[str, Any] = Field(default_factory=dict)
    pending_items: list[dict[str, Any]] = Field(default_factory=list)
    confirm_pending: bool = False
    auto_save: bool = False
    include_audio: bool = True


class VoicePassportTurnResponse(CamelModel):
    assistant_reply: str
    language: str
    extracted_updates: dict[str, Any] = {}
    pending_updates: dict[str, Any] = {}
    pending_items: list[dict[str, Any]] = []
    saved_to_database: bool = False
    needs_confirmation: bool = False
    clarification_needed: str | None = None
    missing_fields: list[str] = []
    canonical_passport: CanonicalCareerPassportResponse | None = None
    audio_base64: str | None = None
    audio_mime_type: str | None = None
    tts_provider: str | None = None


class PassportTranslateRequest(StrictCamelModel):
    language: Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"] = "en"


class PassportTranslateResponse(CamelModel):
    language: str
    translated: bool
    display_content: dict[str, Any] = {}
    canonical_passport: CanonicalCareerPassportResponse
