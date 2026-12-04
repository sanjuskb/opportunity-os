"""Scoped n8n Automation APIs, Notification Preferences, RFC 8058 Unsubscribe & Calendar ICS."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal
from urllib.parse import urlparse
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import Field
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.errors import ProblemDetailError
from app.core.security import AuthenticatedUser, require_supabase_role
from app.core.security_middleware import rate_limit
from app.db.session import get_db_session
from app.integrations.olostep import sanitize_scraped_text, validate_public_http_url
from app.models.entities import (
    AnalyticsEvent,
    Application,
    ApprovalRequest,
    AutomationDeliveryLog,
    AutomationOutboxEvent,
    InterviewSession,
    Notification,
    Opportunity,
    OpportunityEligibility,
    OpportunityEmbedding,
    Profile,
    Resume,
    SavedOpportunity,
    StudentEmbedding,
    StudentProfile,
    UniversityVerification,
    UserPreferences,
)
from app.schemas.common import CamelModel, StrictCamelModel
from app.services.automation_outbox import (
    build_ics_calendar_event,
    create_unsubscribe_token,
    dispatch_pending_outbox_events,
    enqueue_outbox_event,
    evaluate_delivery_consent,
    is_within_quiet_hours,
    sanitize_outbox_payload,
    verify_unsubscribe_token,
    verify_webhook_signature,
)
from app.services.career_passports import CareerPassportService
from app.services.eligibility import EligibilityService, _cosine_similarity
from app.services.intelligence import _is_valid_org_candidate

n8n_router = APIRouter(tags=["n8n Automation & Preferences"])

_AuthenticatedUser = Annotated[AuthenticatedUser, Depends(require_supabase_role("authenticated"))]
_DbSession = Annotated[AsyncSession, Depends(get_db_session)]
_service_bearer = HTTPBearer(auto_error=False)
_PLACEHOLDER_MARKERS = ("placeholder-", "your-", "<your", "changeme", "dummy")

logger = logging.getLogger("opportunity_os.n8n_api")


def _is_usable_token(val: str) -> bool:
    s = val.strip()
    if len(s) < 16:
        return False
    low = s.lower()
    return not any(marker in low for marker in _PLACEHOLDER_MARKERS)


def _public_api_v1_base(cfg: Any) -> str:
    """Resolve the public `/api/v1` base URL for direct API links (.ics downloads, RFC 8058 unsubscribe)."""
    explicit = (
        (getattr(cfg, "NEXT_PUBLIC_API_BASE_URL", "") or os.getenv("NEXT_PUBLIC_API_BASE_URL", ""))
        .strip()
        .rstrip("/")
    )
    if explicit.startswith(("https://", "http://")):
        return explicit if explicit.endswith("/api/v1") else f"{explicit}/api/v1"
    return f"{cfg.NEXT_PUBLIC_APP_URL.rstrip('/')}/api/v1"


async def require_n8n_service_caller(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_service_bearer)] = None,
    x_nexteras_service_key: Annotated[str | None, Header()] = None,
) -> str:
    """Authenticate internal automation requests exclusively via scoped N8N_SERVICE_TOKEN."""
    provided = ""
    if credentials is not None and credentials.scheme.lower() == "bearer":
        provided = credentials.credentials.strip()
    elif x_nexteras_service_key:
        provided = x_nexteras_service_key.strip()

    if not provided:
        raise ProblemDetailError(
            status_code=401,
            problem_type="urn:problem:unauthorized",
            title="Automation Service Token Required",
            detail="Provide scoped Bearer or X-NexteRaS-Service-Key automation credential.",
        )

    # Explicitly reject Supabase admin/service keys or JWT secret reuse inside n8n
    banned = (
        settings.SUPABASE_SERVICE_ROLE_KEY.strip(),
        settings.SUPABASE_JWT_SECRET.strip(),
    )
    if any(b and hmac.compare_digest(provided, b) for b in banned):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Privileged Credential Rejected",
            detail="Supabase service-role or JWT keys cannot be used for n8n service authentication.",
        )

    valid_tokens = [
        t
        for t in (
            settings.N8N_SERVICE_TOKEN.strip(),
            settings.N8N_SERVICE_TOKEN_PREVIOUS.strip(),
        )
        if _is_usable_token(t)
    ]
    if not valid_tokens:
        raise ProblemDetailError(
            status_code=503,
            problem_type="urn:problem:automation_unconfigured",
            title="Automation Service Auth Unconfigured",
            detail="N8N_SERVICE_TOKEN is not configured on this backend.",
        )

    if not any(hmac.compare_digest(provided, tok) for tok in valid_tokens):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Invalid Automation Service Credential",
            detail="Provided n8n service credential is invalid or revoked.",
        )
    return "automation_worker"


_ServiceCaller = Annotated[str, Depends(require_n8n_service_caller)]


# ---------------------------------------------------------------------------
# User Notification Consent Preferences, RFC 8058 Unsubscribe & Calendar .ics
# ---------------------------------------------------------------------------


class UserPreferencesResponse(CamelModel):
    preferred_roles: list[str] = []
    preferred_locations: list[str] = []
    remote_only: bool = False
    min_stipend: float = 0.0
    notification_frequency: Literal["instant", "daily", "weekly", "none"] = "daily"
    email_digest: bool = True
    email_urgent: bool = True
    whatsapp_urgent: bool = False
    whatsapp_verified: bool = False
    calendar_invites: bool = True
    timezone: str = "Asia/Kolkata"
    quiet_hours_start: int = 22
    quiet_hours_end: int = 7
    unsubscribed_all: bool = False


class UserPreferencesUpdateRequest(StrictCamelModel):
    preferred_roles: list[str] | None = Field(default=None, max_length=20)
    preferred_locations: list[str] | None = Field(default=None, max_length=20)
    remote_only: bool | None = None
    min_stipend: float | None = Field(default=None, ge=0.0, le=10_000_000.0)
    notification_frequency: Literal["instant", "daily", "weekly", "none"] | None = None
    email_digest: bool | None = None
    email_urgent: bool | None = None
    whatsapp_urgent: bool | None = None
    whatsapp_phone: str | None = Field(default=None, max_length=30)
    calendar_invites: bool | None = None
    timezone: str | None = Field(default=None, max_length=80)
    quiet_hours_start: int | None = Field(default=None, ge=0, le=23)
    quiet_hours_end: int | None = Field(default=None, ge=0, le=23)
    unsubscribed_all: bool | None = None


def _pref_to_response(pref: UserPreferences | None) -> UserPreferencesResponse:
    if pref is None:
        return UserPreferencesResponse()
    freq = str(pref.notification_frequency or "daily").lower()
    if freq not in {"instant", "daily", "weekly", "none"}:
        freq = "daily"
    return UserPreferencesResponse(
        preferred_roles=list(pref.preferred_roles or []),
        preferred_locations=list(pref.preferred_locations or []),
        remote_only=bool(pref.remote_only),
        min_stipend=float(pref.min_stipend) if pref.min_stipend is not None else 0.0,
        notification_frequency=freq,  # type: ignore[arg-type]
        email_digest=bool(pref.email_digest),
        email_urgent=bool(pref.email_urgent),
        whatsapp_urgent=bool(pref.whatsapp_urgent),
        whatsapp_verified=bool(pref.whatsapp_verified),
        calendar_invites=bool(pref.calendar_invites),
        timezone=str(pref.timezone or "Asia/Kolkata"),
        quiet_hours_start=int(pref.quiet_hours_start),
        quiet_hours_end=int(pref.quiet_hours_end),
        unsubscribed_all=bool(pref.unsubscribed_all),
    )


@n8n_router.get("/users/me/preferences", response_model=UserPreferencesResponse, tags=["Users"])
async def get_my_preferences(
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> UserPreferencesResponse:
    """Fetch authenticated student's notification consent, quiet hours & communication preferences."""
    pref = (
        await session.execute(
            select(UserPreferences).where(UserPreferences.user_id == current_user.user_id)
        )
    ).scalar_one_or_none()
    return _pref_to_response(pref)


@n8n_router.put("/users/me/preferences", response_model=UserPreferencesResponse, tags=["Users"])
async def update_my_preferences(
    payload: UserPreferencesUpdateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> UserPreferencesResponse:
    """Update authenticated user's DPDP consent flags, quiet hours & notification channels."""
    pref = (
        await session.execute(
            select(UserPreferences).where(UserPreferences.user_id == current_user.user_id)
        )
    ).scalar_one_or_none()
    if pref is None:
        pref = UserPreferences(user_id=current_user.user_id)
        session.add(pref)

    if payload.preferred_roles is not None:
        pref.preferred_roles = [r.strip()[:80] for r in payload.preferred_roles if r.strip()]
    if payload.preferred_locations is not None:
        pref.preferred_locations = [
            loc.strip()[:80] for loc in payload.preferred_locations if loc.strip()
        ]
    if payload.remote_only is not None:
        pref.remote_only = payload.remote_only
    if payload.min_stipend is not None:
        from decimal import Decimal

        pref.min_stipend = Decimal(str(payload.min_stipend))
    if payload.notification_frequency is not None:
        pref.notification_frequency = payload.notification_frequency
    if payload.email_digest is not None:
        pref.email_digest = payload.email_digest
    if payload.email_urgent is not None:
        pref.email_urgent = payload.email_urgent
    if payload.whatsapp_urgent is not None:
        pref.whatsapp_urgent = payload.whatsapp_urgent
    if payload.whatsapp_phone is not None:
        cleaned_phone = payload.whatsapp_phone.strip()
        if cleaned_phone != (pref.whatsapp_phone or ""):
            pref.whatsapp_phone = cleaned_phone or None
            pref.whatsapp_verified = False  # Re-verification required on phone change
    if payload.calendar_invites is not None:
        pref.calendar_invites = payload.calendar_invites
    if payload.timezone is not None:
        pref.timezone = payload.timezone.strip() or "Asia/Kolkata"
    if payload.quiet_hours_start is not None:
        pref.quiet_hours_start = payload.quiet_hours_start
    if payload.quiet_hours_end is not None:
        pref.quiet_hours_end = payload.quiet_hours_end
    if payload.unsubscribed_all is not None:
        pref.unsubscribed_all = payload.unsubscribed_all
    pref.updated_at = datetime.now(UTC)

    await session.commit()
    await session.refresh(pref)
    return _pref_to_response(pref)


async def _apply_unsubscribe_token(session: AsyncSession, token: str) -> dict[str, Any]:
    verified = verify_unsubscribe_token(token, cfg=settings)
    if verified is None:
        raise ProblemDetailError(
            status_code=400,
            problem_type="urn:problem:invalid_token",
            title="Invalid or Expired Unsubscribe Link",
            detail="Unsubscribe token is malformed or expired.",
        )
    uid, channel = verified
    pref = (
        await session.execute(select(UserPreferences).where(UserPreferences.user_id == uid))
    ).scalar_one_or_none()
    if pref is None:
        pref = UserPreferences(user_id=uid)
        session.add(pref)

    if channel in {"all", "global"}:
        pref.unsubscribed_all = True
        pref.email_digest = False
        pref.email_urgent = False
        pref.whatsapp_urgent = False
        pref.notification_frequency = "none"
    elif channel == "email_digest":
        pref.email_digest = False
        if pref.notification_frequency in {"daily", "weekly"}:
            pref.notification_frequency = "none"
    elif channel == "email":
        pref.email_digest = False
        pref.email_urgent = False
    elif channel == "whatsapp":
        pref.whatsapp_urgent = False
    else:
        pref.unsubscribed_all = True
    pref.updated_at = datetime.now(UTC)
    await session.commit()
    return {"unsubscribed": True, "channel": channel}


@n8n_router.get(
    "/preferences/unsubscribe",
    tags=["Preferences"],
    dependencies=[Depends(rate_limit("unsubscribe", limit=30, window_seconds=60))],
)
async def unsubscribe_via_get(
    session: _DbSession,
    token: str = Query(min_length=10, max_length=512),
) -> dict[str, Any]:
    """Login-free RFC 8058 unsubscribe handler triggered via email link."""
    return await _apply_unsubscribe_token(session, token)


@n8n_router.post(
    "/preferences/unsubscribe",
    tags=["Preferences"],
    dependencies=[Depends(rate_limit("unsubscribe", limit=30, window_seconds=60))],
)
async def unsubscribe_via_post(
    session: _DbSession,
    token: str = Query(min_length=10, max_length=512),
) -> dict[str, Any]:
    """RFC 8058 one-click POST unsubscribe handler (`List-Unsubscribe-Post`)."""
    return await _apply_unsubscribe_token(session, token)


@n8n_router.get(
    "/opportunities/{opportunity_id}/calendar.ics",
    tags=["Opportunities"],
)
async def download_opportunity_calendar_ics(
    opportunity_id: UUID,
    session: _DbSession,
) -> Response:
    """Download an RFC 5545 .ics calendar reminder for an active opportunity deadline."""
    opp = await session.get(Opportunity, opportunity_id)
    if opp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Opportunity Not Found",
            detail="Requested opportunity does not exist.",
        )
    start_dt = opp.deadline or (datetime.now(UTC) + timedelta(days=3))
    ics_text = build_ics_calendar_event(
        uid=f"opp-{opp.id}",
        title=f"Deadline: {opp.title} ({opp.organization})",
        description=f"Submit or review your NexteRaS application for {opp.title} at {opp.organization}.",
        start_utc=start_dt,
        duration_minutes=30,
        url=f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/opportunities/{opp.id}",
    )
    return Response(
        content=ics_text,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="nexteras-deadline-{opp.id}.ics"'},
    )


@n8n_router.get(
    "/interview/sessions/{session_id}/calendar.ics",
    tags=["Portals, Interview & Analytics"],
)
async def download_interview_calendar_ics(
    session_id: UUID,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> Response:
    """Download an owned .ics practice hold for a scheduled mock interview."""
    iv = await session.get(InterviewSession, session_id)
    if iv is None or iv.user_id != current_user.user_id:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Interview Session Not Found",
            detail="Requested interview session does not exist for this user.",
        )
    start_dt = datetime.now(UTC) + timedelta(hours=24)
    ics_text = build_ics_calendar_event(
        uid=f"iv-{iv.id}",
        title=f"NexteRaS Mock Interview Prep: {iv.target_role}",
        description="Structured interview preparation & English phrasing session inside NexteRaS.",
        start_utc=start_dt,
        duration_minutes=45,
        url=f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/interview",
    )
    return Response(
        content=ics_text,
        media_type="text/calendar; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="nexteras-interview-{iv.id}.ics"'},
    )


# ---------------------------------------------------------------------------
# Internal Automation Endpoints (Scoped Service Credential Required)
# ---------------------------------------------------------------------------


@n8n_router.get(
    "/internal/automation/students/{user_id}/summary",
    dependencies=[Depends(rate_limit("n8n_internal", limit=120, window_seconds=60))],
)
async def get_automation_student_summary(
    user_id: UUID,
    _caller: _ServiceCaller,
    session: _DbSession,
    channel: Literal["email", "in_app", "whatsapp", "calendar"] = Query(default="email"),
    urgency: Literal["normal", "urgent", "digest"] = Query(default="normal"),
    workflow_name: str = Query(default="WF-01", max_length=60),
) -> dict[str, Any]:
    """Return privacy-minimized student state, consent decision & RFC 8058 unsubscribe URL for n8n."""
    prof = await session.get(Profile, user_id)
    if prof is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Student Not Found",
            detail="Student profile does not exist.",
        )
    sp = (
        await session.execute(select(StudentProfile).where(StudentProfile.user_id == user_id))
    ).scalar_one_or_none()
    resumes_cnt = int(
        (
            await session.execute(select(func.count(Resume.id)).where(Resume.user_id == user_id))
        ).scalar()
        or 0
    )
    pref = (
        await session.execute(select(UserPreferences).where(UserPreferences.user_id == user_id))
    ).scalar_one_or_none()

    allowed, skip_reason = await evaluate_delivery_consent(
        session,
        user_id,
        channel=channel,
        urgency=urgency,
        workflow_name=workflow_name,
    )
    unsub_token = create_unsubscribe_token(user_id, "all", cfg=settings)
    first_name = (prof.full_name or "").strip().split(" ")[0] or "Learner"
    return {
        "userId": str(prof.id),
        "firstName": first_name,
        "preferredLanguage": prof.preferred_language or "en",
        "userRole": prof.user_role or "student",
        "welcomeSent": prof.welcome_sent_at is not None,
        "hasStudentProfile": sp is not None,
        "resumeCount": resumes_cnt,
        "consentAllowed": allowed,
        "consentReason": skip_reason,
        "quietHoursActive": is_within_quiet_hours(pref),
        "recipientEmail": prof.email if (allowed and channel == "email") else None,
        "unsubscribeUrl": f"{_public_api_v1_base(settings)}/preferences/unsubscribe?token={unsub_token}",
        "appDeepLink": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/overview",
    }


@n8n_router.get(
    "/internal/automation/incomplete-onboarding",
    dependencies=[Depends(rate_limit("n8n_internal", limit=60, window_seconds=60))],
)
async def list_incomplete_onboarding_candidates(
    _caller: _ServiceCaller,
    session: _DbSession,
    min_age_hours: Annotated[int, Query(ge=0, le=720)] = 24,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor_created_at: Annotated[datetime | None, Query()] = None,
) -> dict[str, Any]:
    """Return cursor-paginated consented students needing onboarding or first resume nudges."""
    cutoff = datetime.now(UTC) - timedelta(hours=min_age_hours)
    stmt = (
        select(Profile, StudentProfile, UserPreferences)
        .outerjoin(StudentProfile, StudentProfile.user_id == Profile.id)
        .outerjoin(UserPreferences, UserPreferences.user_id == Profile.id)
        .where(Profile.created_at <= cutoff)
        .order_by(Profile.created_at.asc())
        .limit(limit)
    )
    if cursor_created_at is not None:
        stmt = stmt.where(Profile.created_at > cursor_created_at)

    rows = (await session.execute(stmt)).all()
    items: list[dict[str, Any]] = []
    next_cursor: str | None = None
    for prof, sp, pref in rows:
        next_cursor = prof.created_at.isoformat() if prof.created_at else next_cursor
        if pref is not None and bool(pref.unsubscribed_all):
            continue
        resumes_cnt = int(
            (
                await session.execute(
                    select(func.count(Resume.id)).where(Resume.user_id == prof.id)
                )
            ).scalar()
            or 0
        )
        missing_steps: list[str] = []
        if sp is None or not bool(getattr(prof, "onboarding_completed", False)):
            missing_steps.append("student_profile")
        if resumes_cnt == 0:
            missing_steps.append("first_resume")
        if not missing_steps:
            continue
        items.append(
            {
                "userId": str(prof.id),
                "firstName": (prof.full_name or "").strip().split(" ")[0] or "Learner",
                "preferredLanguage": prof.preferred_language or "en",
                "missingSteps": missing_steps,
                "quietHoursActive": is_within_quiet_hours(pref),
                "onboardingUrl": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/onboarding",
            }
        )
    return {"items": items, "nextCursor": next_cursor, "count": len(items)}


@n8n_router.get(
    "/internal/automation/passport-completeness/{user_id}",
    dependencies=[Depends(rate_limit("n8n_internal", limit=120, window_seconds=60))],
)
async def get_automation_passport_completeness(
    user_id: UUID,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Return read-only Career Passport completeness score and safe checklist suggestions."""
    canonical = await CareerPassportService(session).get_canonical_passport(user_id)
    return {
        "userId": str(user_id),
        "completenessScore": canonical.completeness_score,
        "missingSections": list(canonical.missing_sections),
        "needsReminder": canonical.completeness_score < 80,
        "passportUrl": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/career-passport",
    }


class IngestOpportunityItem(StrictCamelModel):
    title: str = Field(min_length=3, max_length=250)
    organization: str = Field(min_length=2, max_length=200)
    location: str = Field(default="India / Remote", max_length=120)
    opportunity_type: Literal[
        "internship", "full_time", "scholarship", "fellowship", "hackathon"
    ] = "internship"
    description: str = Field(min_length=10, max_length=10_000)
    source_url: str = Field(min_length=10, max_length=1000)
    source_provider: str = Field(default="n8n_feed", max_length=50)
    stipend_or_salary: str | None = Field(default=None, max_length=100)
    deadline: datetime | None = None
    required_skills: list[str] = Field(default_factory=list, max_length=20)
    is_official_trusted_source: bool = False


class IngestBatchRequest(StrictCamelModel):
    items: list[IngestOpportunityItem] = Field(min_length=1, max_length=25)


@n8n_router.post(
    "/internal/opportunities/ingest-batch",
    dependencies=[Depends(rate_limit("n8n_internal", limit=30, window_seconds=60))],
)
async def internal_ingest_opportunities_batch(
    payload: IngestBatchRequest,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Validate URLs (SSRF-safe), strip HTML/listicles, deduplicate, and enqueue verified alerts."""
    inserted_ids: list[str] = []
    dedup_count = 0
    rejected: list[dict[str, str]] = []

    for item in payload.items:
        title_clean = sanitize_scraped_text(item.title, max_chars=250)
        org_clean = sanitize_scraped_text(item.organization, max_chars=200)
        desc_clean = sanitize_scraped_text(item.description, max_chars=8000)

        try:
            safe_url = validate_public_http_url(item.source_url, resolve_dns=False)
        except ValueError as exc:
            rejected.append({"url": item.source_url[:120], "reason": str(exc)})
            continue

        low_text = f"{title_clean} {desc_clean}".lower()
        if (
            not _is_valid_org_candidate(org_clean)
            or "registration fee" in low_text
            or "join telegram" in low_text
            or "top 10 internships" in low_text
        ):
            rejected.append({"url": safe_url[:120], "reason": "noise_or_untrusted_pattern"})
            continue

        existing = (
            await session.execute(select(Opportunity).where(Opportunity.source_url == safe_url))
        ).scalar_one_or_none()
        if existing is not None:
            dedup_count += 1
            continue

        domain = (urlparse(safe_url).hostname or "unknown").lower()
        # Deterministic verification rule: never let external/LLM inputs self-mark official ATS verified without backend domain check.
        official_domains = (
            "greenhouse.io",
            "lever.co",
            "jobs.ashbyhq.com",
            ".ac.in",
            ".edu",
            ".gov.in",
        )
        ver_status = (
            "accessible_verified"
            if (
                item.is_official_trusted_source
                and any(domain.endswith(d) or d in domain for d in official_domains)
            )
            else "newly_discovered"
        )
        opp = Opportunity(
            title=title_clean,
            organization=org_clean,
            location=item.location.strip() or "India / Remote",
            type=item.opportunity_type,
            description=desc_clean,
            stipend_or_salary=item.stipend_or_salary,
            deadline=item.deadline,
            source_url=safe_url,
            source_provider=item.source_provider,
            source_domain=domain,
            verification_status=ver_status,
            verification_checked_at=datetime.now(UTC),
            content_hash=hashlib.sha256(
                f"{title_clean}|{org_clean}|{safe_url}".encode()
            ).hexdigest(),
            is_active=True,
        )
        session.add(opp)
        await session.flush()
        await session.refresh(opp)

        session.add(
            OpportunityEligibility(
                opportunity_id=opp.id,
                required_skills=item.required_skills,
                remote_allowed=("remote" in item.location.lower()),
            )
        )
        session.add(
            OpportunityEmbedding(
                opportunity_id=opp.id,
                embedding_status="pending",
                content_hash=opp.content_hash,
            )
        )
        event_name = (
            "opportunity.verified"
            if ver_status == "accessible_verified"
            else "opportunity.discovered"
        )
        await enqueue_outbox_event(
            session,
            event_type=event_name,
            aggregate_type="opportunity",
            aggregate_id=opp.id,
            user_id=None,
            idempotency_key=f"opp:{event_name}:{opp.id}",
            payload={
                "opportunityId": str(opp.id),
                "title": opp.title,
                "organization": opp.organization,
                "type": opp.type,
                "verificationStatus": ver_status,
            },
        )
        inserted_ids.append(str(opp.id))

    await session.commit()
    return {
        "insertedCount": len(inserted_ids),
        "insertedIds": inserted_ids,
        "deduplicatedCount": dedup_count,
        "rejected": rejected,
    }


@n8n_router.patch(
    "/internal/opportunities/{opportunity_id}/expire",
    dependencies=[Depends(rate_limit("n8n_internal", limit=60, window_seconds=60))],
)
async def internal_expire_dead_opportunity(
    opportunity_id: UUID,
    _caller: _ServiceCaller,
    session: _DbSession,
    reason: str = Query(default="dead_link_verified", max_length=120),
) -> dict[str, Any]:
    """Deactivate an expired/404 opportunity discovered by WF-03b link hygiene."""
    opp = await session.get(Opportunity, opportunity_id)
    if opp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Opportunity Not Found",
            detail="Target opportunity does not exist.",
        )
    opp.is_active = False
    opp.verification_status = "expired_or_removed"
    opp.verification_checked_at = datetime.now(UTC)
    session.add(
        AnalyticsEvent(
            user_id=None,
            event_name="opportunity_deactivated_by_hygiene",
            event_metadata={"opportunityId": str(opportunity_id), "reason": reason},
        )
    )
    await session.commit()
    return {
        "opportunityId": str(opportunity_id),
        "isActive": False,
        "verificationStatus": "expired_or_removed",
    }


class MatchStudentsRequest(StrictCamelModel):
    opportunity_id: UUID
    min_score: float = Field(default=85.0, ge=0.0, le=100.0)
    limit: int = Field(default=50, ge=1, le=100)


@n8n_router.post(
    "/internal/automation/match-students",
    dependencies=[Depends(rate_limit("n8n_internal", limit=30, window_seconds=60))],
)
async def internal_match_students_for_opportunity(
    payload: MatchStudentsRequest,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Run deterministic EligibilityEngine across candidate students and enforce consent/caps."""
    opp = (
        await session.execute(
            select(Opportunity)
            .where(Opportunity.id == payload.opportunity_id)
            .options(selectinload(Opportunity.eligibility))
        )
    ).scalar_one_or_none()
    if opp is None or not bool(opp.is_active):
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Active Opportunity Not Found",
            detail="Opportunity does not exist or is inactive.",
        )

    opp_emb = (
        await session.execute(
            select(OpportunityEmbedding.embedding_minilm_384).where(
                OpportunityEmbedding.opportunity_id == opp.id,
                OpportunityEmbedding.embedding_status == "ready",
            )
        )
    ).scalar_one_or_none()

    students = list((await session.execute(select(StudentProfile).limit(200))).scalars().all())
    matches: list[dict[str, Any]] = []
    for sp in students:
        allowed, skip_reason = await evaluate_delivery_consent(
            session,
            sp.user_id,
            channel="email",
            urgency="normal",
            workflow_name="WF-04",
        )
        if not allowed:
            continue
        stu_emb = (
            await session.execute(
                select(StudentEmbedding.embedding_minilm_384).where(
                    StudentEmbedding.user_id == sp.user_id
                )
            )
        ).scalar_one_or_none()
        sim = _cosine_similarity(
            list(stu_emb) if stu_emb is not None else None,
            list(opp_emb) if opp_emb is not None else None,
        )
        resumes = list(
            (await session.execute(select(Resume).where(Resume.user_id == sp.user_id).limit(3)))
            .scalars()
            .all()
        )
        elig = EligibilityService.evaluate_loaded(
            user_id=sp.user_id,
            opportunity=opp,
            student=sp,
            passport=None,
            resumes=resumes,
            semantic_similarity=sim,
        )
        # Never notify unless deterministic backend rules confirm 'eligible'
        if elig.status != "eligible" or float(elig.score) < payload.min_score:
            continue
        prof = await session.get(Profile, sp.user_id)
        if prof is None:
            continue
        matches.append(
            {
                "userId": str(sp.user_id),
                "firstName": (prof.full_name or "").strip().split(" ")[0] or "Learner",
                "preferredLanguage": prof.preferred_language or "en",
                "matchScore": round(float(elig.score), 1),
                "matchedSkills": list(elig.skill_overlap.matched_skills),
                "missingSkills": list(elig.skill_overlap.missing_skills),
                "idempotencyKey": f"wf04:match:{sp.user_id}:{opp.id}",
                "deepLink": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/opportunities/{opp.id}",
                "consentReason": skip_reason,
            }
        )
        if len(matches) >= payload.limit:
            break

    return {
        "opportunityId": str(opp.id),
        "opportunityTitle": opp.title,
        "organization": opp.organization,
        "eligibleMatchCount": len(matches),
        "matches": matches,
    }


@n8n_router.get(
    "/internal/automation/due-deadlines-and-followups",
    dependencies=[Depends(rate_limit("n8n_internal", limit=60, window_seconds=60))],
)
async def get_due_deadlines_and_followups(
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Compute due 72h/24h/6h deadlines, stale M11 approvals (>24h), and 7d post-apply follow-ups."""
    now = datetime.now(UTC)
    deadline_items: list[dict[str, Any]] = []
    horizon_72 = now + timedelta(hours=72)

    saved_rows = (
        await session.execute(
            select(SavedOpportunity.user_id, Opportunity)
            .join(Opportunity, Opportunity.id == SavedOpportunity.opportunity_id)
            .where(
                Opportunity.is_active.is_(True),
                Opportunity.deadline.is_not(None),
                Opportunity.deadline >= now,
                Opportunity.deadline <= horizon_72,
            )
            .limit(100)
        )
    ).all()
    for uid, opp in saved_rows:
        if opp.deadline is None:
            continue
        dl = opp.deadline if opp.deadline.tzinfo else opp.deadline.replace(tzinfo=UTC)
        hours_left = max(1, int((dl - now).total_seconds() // 3600))
        tier = "6h" if hours_left <= 6 else ("24h" if hours_left <= 24 else "72h")
        urgency = "urgent" if tier == "6h" else "normal"
        allowed, reason = await evaluate_delivery_consent(
            session, uid, channel="email", urgency=urgency, workflow_name="WF-07"
        )
        if not allowed:
            continue
        deadline_items.append(
            {
                "userId": str(uid),
                "opportunityId": str(opp.id),
                "title": opp.title,
                "organization": opp.organization,
                "tier": tier,
                "hoursRemaining": hours_left,
                "deadlineIso": dl.isoformat(),
                "idempotencyKey": f"wf07:{tier}:{uid}:{opp.id}",
                "icsUrl": f"{_public_api_v1_base(settings)}/opportunities/{opp.id}/calendar.ics",
                "consentReason": reason,
            }
        )

    stale_approvals = (
        (
            await session.execute(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.status == "pending",
                    ApprovalRequest.created_at <= now - timedelta(hours=24),
                )
                .limit(50)
            )
        )
        .scalars()
        .all()
    )
    approval_reminders = [
        {
            "approvalRequestId": str(ap.id),
            "userId": str(ap.user_id),
            "opportunityId": str(ap.opportunity_id),
            "idempotencyKey": f"wf06:reminder24h:{ap.id}",
            "approvalUrl": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/applications?approvalId={ap.id}",
        }
        for ap in stale_approvals
    ]

    submitted_7d = (
        await session.execute(
            select(Application, Opportunity)
            .join(Opportunity, Opportunity.id == Application.opportunity_id)
            .where(
                Application.status == "submitted",
                Application.applied_at.is_not(None),
                Application.applied_at <= now - timedelta(days=7),
                Application.applied_at >= now - timedelta(days=14),
            )
            .limit(50)
        )
    ).all()
    followup_items = [
        {
            "applicationId": str(app.id),
            "userId": str(app.user_id),
            "opportunityId": str(opp.id),
            "title": opp.title,
            "organization": opp.organization,
            "idempotencyKey": f"wf07:followup7d:{app.id}",
        }
        for app, opp in submitted_7d
    ]

    return {
        "deadlines": deadline_items,
        "pendingApprovals": approval_reminders,
        "followups": followup_items,
    }


@n8n_router.get(
    "/internal/automation/weekly-career-digest",
    dependencies=[Depends(rate_limit("n8n_internal", limit=30, window_seconds=60))],
)
async def get_weekly_career_digest_batch(
    _caller: _ServiceCaller,
    session: _DbSession,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> dict[str, Any]:
    """Return strictly isolated per-student weekly progress stats for WF-09 digest orchestration."""
    profiles = list(
        (
            await session.execute(
                select(Profile).order_by(Profile.created_at.asc()).limit(limit).offset(offset)
            )
        )
        .scalars()
        .all()
    )
    digests: list[dict[str, Any]] = []
    for prof in profiles:
        allowed, _ = await evaluate_delivery_consent(
            session, prof.id, channel="email", urgency="digest", workflow_name="WF-09"
        )
        if not allowed:
            continue
        apps_cnt = int(
            (
                await session.execute(
                    select(func.count(Application.id)).where(Application.user_id == prof.id)
                )
            ).scalar()
            or 0
        )
        saved_cnt = int(
            (
                await session.execute(
                    select(func.count(SavedOpportunity.id)).where(
                        SavedOpportunity.user_id == prof.id
                    )
                )
            ).scalar()
            or 0
        )
        iv_cnt = int(
            (
                await session.execute(
                    select(func.count(InterviewSession.id)).where(
                        InterviewSession.user_id == prof.id
                    )
                )
            ).scalar()
            or 0
        )
        digests.append(
            {
                "userId": str(prof.id),
                "firstName": (prof.full_name or "").strip().split(" ")[0] or "Learner",
                "preferredLanguage": prof.preferred_language or "en",
                "applicationsCount": apps_cnt,
                "savedCount": saved_cnt,
                "interviewSessionsCount": iv_cnt,
                "recipientEmail": prof.email,
                "overviewUrl": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/overview",
            }
        )
    return {"items": digests, "count": len(digests), "nextOffset": offset + len(profiles)}


@n8n_router.get(
    "/internal/automation/university-digests",
    dependencies=[Depends(rate_limit("n8n_internal", limit=30, window_seconds=60))],
)
async def get_university_campus_digests(
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Return institution-isolated cohort aggregates for verified university officers (Cat N)."""
    officers = list(
        (
            await session.execute(
                select(Profile).where(
                    Profile.user_role == "university",
                    Profile.role_verification_status == "verified",
                    Profile.verified_university_name.is_not(None),
                )
            )
        )
        .scalars()
        .all()
    )
    all_students = list((await session.execute(select(StudentProfile))).scalars().all())
    digests: list[dict[str, Any]] = []
    for off in officers:
        univ = (off.verified_university_name or "").strip()
        if not univ:
            continue
        cohort = [
            sp
            for sp in all_students
            if univ.lower() in sp.college_name.lower() or sp.college_name.lower() in univ.lower()
        ]
        sp_ids = [sp.id for sp in cohort]
        verified = (
            int(
                (
                    await session.execute(
                        select(func.count(UniversityVerification.id)).where(
                            UniversityVerification.status == "verified",
                            UniversityVerification.student_profile_id.in_(sp_ids),
                        )
                    )
                ).scalar()
                or 0
            )
            if sp_ids
            else 0
        )
        digests.append(
            {
                "officerUserId": str(off.id),
                "institutionName": univ,
                "cohortCount": len(cohort),
                "verifiedStudentsCount": verified,
                "portalUrl": f"{settings.NEXT_PUBLIC_APP_URL.rstrip('/')}/university/dashboard",
            }
        )
    return {"institutions": digests, "count": len(digests)}


class DeliveryReceiptRequest(StrictCamelModel):
    outbox_event_id: UUID | None = None
    workflow_name: str = Field(min_length=2, max_length=120)
    channel: Literal["email", "in_app", "whatsapp", "calendar", "ops"]
    user_id: UUID | None = None
    idempotency_key: str = Field(min_length=3, max_length=255)
    provider_message_id: str | None = Field(default=None, max_length=255)
    delivery_status: Literal[
        "sent", "skipped_opt_out", "skipped_quiet_hours", "skipped_cap", "failed", "bounced"
    ]
    error_code: str | None = Field(default=None, max_length=80)
    mark_welcome_sent: bool = False


@n8n_router.post(
    "/internal/webhooks/delivery-receipt",
    dependencies=[Depends(rate_limit("n8n_internal", limit=120, window_seconds=60))],
)
async def record_automation_delivery_receipt(
    payload: DeliveryReceiptRequest,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Persist idempotent workflow delivery receipt and update welcome/bounce protections."""
    bind = session.get_bind() if hasattr(session, "get_bind") else None
    dialect_name = getattr(getattr(bind, "dialect", None), "name", "") if bind is not None else ""

    resolved_outbox_event_id = payload.outbox_event_id
    resolved_user_id = payload.user_id
    if dialect_name == "postgresql":
        if resolved_outbox_event_id is not None:
            resolved_outbox_event_id = (
                await session.execute(
                    select(AutomationOutboxEvent.id).where(
                        AutomationOutboxEvent.id == resolved_outbox_event_id
                    )
                )
            ).scalar_one_or_none()
        if resolved_user_id is not None:
            resolved_user_id = (
                await session.execute(select(Profile.id).where(Profile.id == resolved_user_id))
            ).scalar_one_or_none()

    inserted_id: UUID | None = None
    if dialect_name == "postgresql":
        stmt = (
            pg_insert(AutomationDeliveryLog)
            .values(
                outbox_event_id=resolved_outbox_event_id,
                workflow_name=payload.workflow_name,
                channel=payload.channel,
                user_id=resolved_user_id,
                idempotency_key=payload.idempotency_key,
                provider_message_id=payload.provider_message_id,
                status=payload.delivery_status,
                error_code=payload.error_code,
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(AutomationDeliveryLog.id)
        )
        inserted_id = (await session.execute(stmt)).scalar_one_or_none()
    else:
        row = AutomationDeliveryLog(
            outbox_event_id=resolved_outbox_event_id,
            workflow_name=payload.workflow_name,
            channel=payload.channel,
            user_id=resolved_user_id,
            idempotency_key=payload.idempotency_key,
            provider_message_id=payload.provider_message_id,
            status=payload.delivery_status,
            error_code=payload.error_code,
        )
        session.add(row)
        inserted_id = getattr(row, "id", None)

    if resolved_user_id is not None:
        if payload.mark_welcome_sent and payload.delivery_status == "sent":
            await session.execute(
                update(Profile)
                .where(Profile.id == resolved_user_id, Profile.welcome_sent_at.is_(None))
                .values(welcome_sent_at=datetime.now(UTC))
            )
        if payload.delivery_status == "bounced":
            await session.execute(
                update(UserPreferences)
                .where(UserPreferences.user_id == resolved_user_id)
                .values(email_digest=False, email_urgent=False, updated_at=datetime.now(UTC))
            )

    await session.commit()
    return {
        "recorded": True,
        "deduplicated": inserted_id is None and dialect_name == "postgresql",
        "deliveryStatus": payload.delivery_status,
    }


class InternalNotificationDispatchRequest(StrictCamelModel):
    user_id: UUID
    workflow_name: str = Field(min_length=2, max_length=120)
    idempotency_key: str = Field(min_length=3, max_length=255)
    title: str = Field(min_length=2, max_length=250)
    message: str = Field(min_length=2, max_length=1000)
    notification_type: Literal[
        "opportunity_match",
        "opportunity_alert",
        "deadline_alert",
        "approval_required",
        "application_status",
        "verification",
        "resume_update",
        "career_digest",
    ] = "opportunity_match"


@n8n_router.post(
    "/internal/automation/notifications/dispatch",
    dependencies=[Depends(rate_limit("n8n_internal", limit=120, window_seconds=60))],
)
async def dispatch_internal_inapp_notification(
    payload: InternalNotificationDispatchRequest,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Create an idempotent in-app notification for a student without exposing raw secrets."""
    existing_log = (
        await session.execute(
            select(AutomationDeliveryLog.id).where(
                AutomationDeliveryLog.idempotency_key == payload.idempotency_key
            )
        )
    ).scalar_one_or_none()
    if existing_log is not None:
        return {"created": False, "deduplicated": True}

    session.add(
        Notification(
            user_id=payload.user_id,
            title=payload.title.strip(),
            message=payload.message.strip(),
            type=payload.notification_type,
            is_read=False,
        )
    )
    session.add(
        AutomationDeliveryLog(
            workflow_name=payload.workflow_name,
            channel="in_app",
            user_id=payload.user_id,
            idempotency_key=payload.idempotency_key,
            status="sent",
        )
    )
    await session.commit()
    return {"created": True, "deduplicated": False}


@n8n_router.get(
    "/internal/automation/ops-health-audit",
    dependencies=[Depends(rate_limit("n8n_internal", limit=60, window_seconds=60))],
)
async def get_automation_ops_health_audit(
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Return non-PII outbox backlog, dead-letter count, and embedding pipeline metrics."""
    status_rows = (
        await session.execute(
            select(AutomationOutboxEvent.status, func.count(AutomationOutboxEvent.id)).group_by(
                AutomationOutboxEvent.status
            )
        )
    ).all()
    counts = {str(st): int(cnt) for st, cnt in status_rows}
    pending_emb = int(
        (
            await session.execute(
                select(func.count(OpportunityEmbedding.id)).where(
                    OpportunityEmbedding.embedding_status != "ready"
                )
            )
        ).scalar()
        or 0
    )
    return {
        "status": "healthy" if counts.get("dead_letter", 0) == 0 else "degraded",
        "outbox": {
            "pending": counts.get("pending", 0),
            "failed": counts.get("failed", 0),
            "dispatched": counts.get("dispatched", 0),
            "deadLetter": counts.get("dead_letter", 0),
        },
        "nonReadyEmbeddings": pending_emb,
        "timestamp": datetime.now(UTC).isoformat(),
    }


@n8n_router.post(
    "/internal/automation/outbox/{event_id}/retry",
    dependencies=[Depends(rate_limit("n8n_internal", limit=30, window_seconds=60))],
)
async def retry_outbox_event(
    event_id: UUID,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Safely requeue and dispatch a failed or dead-lettered outbox event (bounded by max_retries)."""
    ev = await session.get(AutomationOutboxEvent, event_id)
    if ev is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Outbox Event Not Found",
            detail="Requested outbox event does not exist.",
        )
    if ev.status == "dispatched":
        return {"eventId": str(ev.id), "status": "dispatched", "replayed": False}
    if ev.retry_count >= ev.max_retries:
        # Allow a single explicit operator bump of +1 retry cap only
        ev.max_retries = int(ev.max_retries) + 1
    ev.status = "pending"
    ev.next_attempt_at = datetime.now(UTC)
    await session.commit()
    dispatch_stats = await dispatch_pending_outbox_events(session, cfg=settings, limit=1)
    return {"eventId": str(ev.id), "replayed": True, "dispatchStats": dispatch_stats}


@n8n_router.post(
    "/internal/webhooks/n8n-callback",
    dependencies=[Depends(rate_limit("n8n_internal", limit=60, window_seconds=60))],
)
async def receive_signed_n8n_callback(
    request: Request,
    session: _DbSession,
    x_nexteras_timestamp: str | None = Header(default=None),
    x_nexteras_signature: str | None = Header(default=None),
    x_nexteras_event_id: str | None = Header(default=None),
) -> dict[str, Any]:
    """HMAC-SHA256 authenticated callback receiver with 5m replay protection and M11 blocks."""
    raw_bytes = await request.body()
    if not verify_webhook_signature(
        secret=settings.WEBHOOK_HMAC_SECRET,
        previous_secret=settings.WEBHOOK_HMAC_PREVIOUS_SECRET,
        timestamp=x_nexteras_timestamp,
        signature=x_nexteras_signature,
        raw_body=raw_bytes,
        max_age_seconds=settings.WEBHOOK_REPLAY_WINDOW_SECONDS,
    ):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Invalid Webhook Signature",
            detail="HMAC-SHA256 signature validation failed or timestamp outside replay window.",
        )

    try:
        body = json.loads(raw_bytes.decode("utf-8"))
    except ValueError as exc:
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid JSON Payload",
            detail="Webhook body must be valid JSON.",
        ) from exc

    action = str((body or {}).get("action") or "").strip().lower()
    if action in {
        "approve",
        "approve_application",
        "execute_submission",
        "submit_application",
        "change_role",
    }:
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:m11_boundary_violation",
            title="Forbidden Automation Action",
            detail="External automation cannot approve M11 requests, submit applications, or alter roles.",
        )

    idem_key = f"cb:{x_nexteras_event_id or hashlib.sha256(raw_bytes).hexdigest()[:24]}"
    existing = (
        await session.execute(
            select(AutomationDeliveryLog.id).where(
                AutomationDeliveryLog.idempotency_key == idem_key
            )
        )
    ).scalar_one_or_none()
    if existing is not None:
        return {"accepted": True, "deduplicated": True}

    session.add(
        AutomationDeliveryLog(
            workflow_name=str((body or {}).get("workflowName") or "n8n_callback")[:120],
            channel="ops",
            idempotency_key=idem_key,
            status="sent",
        )
    )
    session.add(
        AnalyticsEvent(
            user_id=None,
            event_name="n8n_signed_callback_received",
            event_metadata=sanitize_outbox_payload(
                body if isinstance(body, dict) else {"raw": True}
            ),
        )
    )
    await session.commit()
    return {"accepted": True, "deduplicated": False}


@n8n_router.post(
    "/internal/automation/sentry-alert",
    dependencies=[Depends(rate_limit("n8n_internal", limit=60, window_seconds=60))],
)
async def ingest_sanitized_sentry_alert(
    request: Request,
    _caller: _ServiceCaller,
    session: _DbSession,
) -> dict[str, Any]:
    """Accept scrubbed operational Sentry escalation alert and enqueue non-PII WF-10 outbox event."""
    raw = await request.json()
    safe_meta = sanitize_outbox_payload(raw if isinstance(raw, dict) else {"alert": True})
    alert_id = str(safe_meta.get("event_id") or safe_meta.get("issueId") or uuid4())
    await enqueue_outbox_event(
        session,
        event_type="system.ops.failed",
        aggregate_type="system",
        aggregate_id=uuid4(),
        user_id=None,
        idempotency_key=f"wf10:sentry:{alert_id}",
        payload={
            "source": "sentry",
            "level": safe_meta.get("level", "error"),
            "project": safe_meta.get("project", "nexteras"),
            "issueId": alert_id,
        },
    )
    await session.commit()
    return {"accepted": True, "issueId": alert_id}
