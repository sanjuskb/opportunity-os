"""Environment B — NexteRaS Controlled Application Sandbox API routes."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.automation.playwright_runner import (
    verify_sandbox_approval_token,
    verify_sandbox_token_for_approval,
)
from app.core.errors import ProblemDetailError
from app.core.observability import track_product_event
from app.core.security import AuthenticatedUser, get_optional_current_user
from app.core.security_middleware import rate_limit
from app.db.session import get_db_session
from app.models.entities import (
    AnalyticsEvent,
    Application,
    ApprovalRequest,
    Notification,
    Opportunity,
    SimulationCompany,
)
from app.schemas.common import (
    SandboxSubmissionRequest,
    SandboxSubmissionResponse,
    SimulationCompanyResponse,
)
from app.services.opportunities import OpportunityService
from app.services.receipts import SubmissionReceiptService

sandbox_router = APIRouter(prefix="/sandbox", tags=["Environment B Sandbox"])

_OptionalUser = Annotated[AuthenticatedUser | None, Depends(get_optional_current_user)]
_DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@sandbox_router.get(
    "/companies",
    response_model=list[SimulationCompanyResponse],
)
async def list_sandbox_companies(
    session: _DbSession,
) -> list[SimulationCompanyResponse]:
    """List fictional Environment B simulation companies and their sandbox internships."""
    companies = list(
        (
            await session.execute(
                select(SimulationCompany)
                .where(SimulationCompany.is_active.is_(True))
                .order_by(SimulationCompany.name.asc())
            )
        )
        .scalars()
        .all()
    )
    from sqlalchemy.orm import selectinload

    opps = list(
        (
            await session.execute(
                select(Opportunity)
                .where(
                    Opportunity.opportunity_environment == "simulation",
                    Opportunity.is_simulated.is_(True),
                    Opportunity.is_active.is_(True),
                )
                .options(selectinload(Opportunity.eligibility))
                .order_by(Opportunity.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    by_company: dict[Any, list[Opportunity]] = {}
    for opp in opps:
        by_company.setdefault(opp.simulation_company_id, []).append(opp)

    return [
        SimulationCompanyResponse(
            id=c.id,
            slug=c.slug,
            name=c.name,
            tagline=c.tagline,
            description=c.description,
            industry=c.industry,
            headquarters=c.headquarters,
            logo_svg_url=c.logo_svg_url,
            banner_color=c.banner_color,
            hiring_announcements=[str(x) for x in (c.hiring_announcements or [])],
            simulation_badge=c.simulation_badge,
            opportunities=[OpportunityService._to_response(o) for o in by_company.get(c.id, [])],
        )
        for c in companies
    ]


@sandbox_router.get(
    "/companies/{slug}",
    response_model=SimulationCompanyResponse,
)
async def get_sandbox_company(
    slug: str,
    session: _DbSession,
) -> SimulationCompanyResponse:
    """Fetch details for a single Environment B fictional simulation company."""
    company = (
        await session.execute(
            select(SimulationCompany).where(SimulationCompany.slug == slug.strip())
        )
    ).scalar_one_or_none()
    if company is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Sandbox Company Not Found",
            detail="Requested controlled simulation company does not exist.",
        )

    from sqlalchemy.orm import selectinload

    opps = list(
        (
            await session.execute(
                select(Opportunity)
                .where(
                    Opportunity.simulation_company_id == company.id,
                    Opportunity.opportunity_environment == "simulation",
                    Opportunity.is_simulated.is_(True),
                )
                .options(selectinload(Opportunity.eligibility))
                .order_by(Opportunity.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return SimulationCompanyResponse(
        id=company.id,
        slug=company.slug,
        name=company.name,
        tagline=company.tagline,
        description=company.description,
        industry=company.industry,
        headquarters=company.headquarters,
        logo_svg_url=company.logo_svg_url,
        banner_color=company.banner_color,
        hiring_announcements=[str(x) for x in (company.hiring_announcements or [])],
        simulation_badge=company.simulation_badge,
        opportunities=[OpportunityService._to_response(o) for o in opps],
    )


@sandbox_router.post(
    "/submissions",
    response_model=SandboxSubmissionResponse,
    dependencies=[Depends(rate_limit("sandbox_submit", limit=20, window_seconds=60))],
)
async def submit_sandbox_application(
    request: Request,
    payload: SandboxSubmissionRequest,
    current_user: _OptionalUser,
    session: _DbSession,
    x_sandbox_approval_token: str | None = Header(default=None),
) -> SandboxSubmissionResponse:
    """Record a simulated Environment B submission strictly for sandbox opportunities."""
    _ = request
    actor_user_id: UUID | None = current_user.user_id if current_user is not None else None
    if actor_user_id is None and x_sandbox_approval_token:
        apr_id = verify_sandbox_approval_token(x_sandbox_approval_token)
        if apr_id is not None:
            apr = await session.get(ApprovalRequest, apr_id)
            if (
                apr is not None
                and apr.status == "approved"
                and apr.opportunity_id == payload.opportunity_id
                and verify_sandbox_token_for_approval(x_sandbox_approval_token, apr)
            ):
                actor_user_id = apr.user_id

    if actor_user_id is None:
        raise ProblemDetailError(
            status_code=401,
            problem_type="urn:problem:unauthorized",
            title="Authentication Required",
            detail="Sign in or supply a verified M11 approved sandbox execution token.",
        )

    opp = await session.get(Opportunity, payload.opportunity_id)
    if opp is None:
        raise ProblemDetailError(
            status_code=404,
            problem_type="urn:problem:not_found",
            title="Opportunity Not Found",
            detail="Target sandbox opportunity does not exist.",
        )
    if (
        opp.opportunity_environment != "simulation"
        or not bool(opp.is_simulated)
        or (getattr(opp, "application_execution_mode", "external_manual") or "external_manual")
        != "sandbox_autonomous"
        or "/sandbox/" not in str(opp.source_url or "")
    ):
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:real_external_submission_forbidden",
            title="Real-World Opportunity Rejected in Sandbox Portal",
            detail=(
                "The Environment B Sandbox Portal only accepts fictional simulation internships. "
                "Real-world opportunities cannot be submitted through the simulation endpoint."
            ),
        )

    company_name = opp.organization
    if opp.simulation_company_id is not None:
        comp = await session.get(SimulationCompany, opp.simulation_company_id)
        if comp is not None:
            company_name = comp.name

    questionnaire = {
        "availability": payload.availability,
        "relocationOk": payload.relocation_ok,
        "portfolioOrGithub": payload.portfolio_or_github,
        "whyInterested": payload.why_interested,
        "resumeFilename": payload.resume_filename,
        "college": payload.college,
        "degree": payload.degree,
        "cgpa": payload.cgpa,
    }
    confirmation_code = f"NX-SBX-{uuid4().hex[:8].upper()}"
    now = datetime.now(UTC)
    stmt = (
        pg_insert(Application)
        .values(
            user_id=actor_user_id,
            opportunity_id=opp.id,
            status="submission_initiated",
            submission_method="sandbox_portal",
            resume_id=payload.resume_id,
            applicant_notes=payload.summary,
            questionnaire_answers=questionnaire,
        )
        .on_conflict_do_update(
            index_elements=["user_id", "opportunity_id"],
            set_={
                "submission_method": "sandbox_portal",
                "resume_id": payload.resume_id,
                "applicant_notes": payload.summary,
                "questionnaire_answers": questionnaire,
            },
        )
        .returning(Application)
    )
    app_row = (await session.execute(stmt)).scalar_one()

    receipt_svc = SubmissionReceiptService(session)
    existing_receipt = await receipt_svc.get_active_receipt_for_application(app_row.id)
    verified_receipt = await receipt_svc.record_verified_receipt(
        application=app_row,
        opportunity=opp,
        receipt_code=(
            existing_receipt.receipt_code if existing_receipt is not None else confirmation_code
        ),
        environment="simulation",
        portal_identifier=str(opp.source_url or f"/sandbox/apply/{opp.id}"),
        submission_method="sandbox_portal",
        evidence_reference=f"sandbox_portal:{opp.id}",
        metadata={"companyName": company_name, "resumeFilename": payload.resume_filename},
    )
    final_code = verified_receipt.receipt_code

    if existing_receipt is None:
        session.add(
            Notification(
                user_id=actor_user_id,
                title=f"[SANDBOX] Receipt Confirmed: {opp.title}",
                message=(
                    f"Simulated submission to {company_name} succeeded ({final_code}). "
                    "No real employer was contacted."
                ),
                type="sandbox_confirmation",
                is_read=False,
            )
        )
        session.add(
            AnalyticsEvent(
                user_id=actor_user_id,
                event_name="sandbox_application_submitted",
                event_metadata={
                    "opportunityId": str(opp.id),
                    "receiptId": str(verified_receipt.id),
                    "confirmationCode": final_code,
                    "environment": "simulation",
                    "resumeFilename": payload.resume_filename,
                },
            )
        )
    await session.commit()
    track_product_event(
        actor_user_id,
        "sandbox_application_submitted",
        {"opportunityId": str(opp.id), "confirmationCode": final_code},
    )
    return SandboxSubmissionResponse(
        application_id=app_row.id,
        opportunity_id=opp.id,
        simulation_company_name=company_name,
        confirmation_code=final_code,
        status="submitted",
        submitted_at=verified_receipt.issued_at or now,
        resume_filename=payload.resume_filename,
        questionnaire_summary=questionnaire,
    )
