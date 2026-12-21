"""Domain service for application lifecycle tracking and state-machine enforcement."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ProblemDetailError
from app.core.observability import track_product_event
from app.models.entities import Application, ApprovalRequest, Opportunity, SubmissionReceipt
from app.repositories.applications import ApplicationRepository
from app.repositories.opportunities import OpportunityRepository
from app.repositories.profiles import ProfileRepository
from app.schemas.common import (
    ApplicationCreateRequest,
    ApplicationResponse,
    ApplicationStatusUpdateRequest,
    ManualReceiptVerifyRequest,
    SubmissionReceiptResponse,
)
from app.services.receipts import SubmissionReceiptService, verify_receipt_record

# Client-allowed pre-approval state transitions.
# 'approved' can only be set by ApprovalService; 'submission_initiated'/'submitted'/'receipt_verified'/'accepted'/'rejected' only by verified backend workflows.
_CLIENT_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "discovered": {"saved", "evaluating", "drafting"},
    "saved": {"evaluating", "drafting"},
    "evaluating": {"eligible", "ineligible", "drafting"},
    "eligible": {"drafting", "ready_for_review"},
    "drafting": {"ready_for_review", "saved"},
    "ready_for_review": {"drafting"},
    "failed": {"drafting", "ready_for_review"},
    "requires_manual_completion": {"drafting", "ready_for_review"},
}

_PRIVILEGED_TARGET_STATES = {
    "approved",
    "submission_initiated",
    "submitted",
    "receipt_verified",
    "rejected",
    "accepted",
}


class ApplicationService:
    """Business logic for public.applications."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = ApplicationRepository(session)
        self._opp_repo = OpportunityRepository(session)
        self._profile_repo = ProfileRepository(session)

    async def list_applications(
        self, user_id: UUID, *, limit: int = 50, offset: int = 0
    ) -> list[ApplicationResponse]:
        rows = await self._repo.list_for_user(user_id, limit=limit, offset=offset)
        return await self._hydrate_responses(rows, user_id=user_id)

    async def get_application(self, application_id: UUID, user_id: UUID) -> ApplicationResponse:
        record = await self._repo.get_for_user(application_id, user_id)
        if record is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Application Not Found",
                detail="Requested application does not exist.",
            )
        hydrated = await self._hydrate_responses([record], user_id=user_id)
        return hydrated[0]

    async def create_application(
        self, user_id: UUID, payload: ApplicationCreateRequest
    ) -> ApplicationResponse:
        if await self._profile_repo.get_by_user_id(user_id) is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="User profile must exist before creating an application.",
            )
        if await self._opp_repo.get_by_id(payload.opportunity_id) is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Opportunity Not Found",
                detail="Target opportunity does not exist.",
            )

        try:
            created = await self._repo.create_draft(
                user_id, payload.opportunity_id, status=payload.status
            )
            await self._session.commit()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:conflict",
                title="Duplicate Application",
                detail="An application already exists for this opportunity.",
            ) from exc
        return self._to_response(created)

    async def update_status_by_client(
        self,
        application_id: UUID,
        user_id: UUID,
        payload: ApplicationStatusUpdateRequest,
    ) -> ApplicationResponse:
        target = payload.status
        if target in _PRIVILEGED_TARGET_STATES:
            raise ProblemDetailError(
                status_code=403,
                problem_type="urn:problem:forbidden",
                title="Approval Required",
                detail=f"Transitioning an application to '{target}' requires human approval or backend submission.",
            )

        record = await self._repo.get_for_user(application_id, user_id)
        if record is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Application Not Found",
                detail="Requested application does not exist.",
            )

        current_status = record.status or "drafting"
        if payload.expected_status != current_status:
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:conflict",
                title="Stale Application Status",
                detail=(
                    f"Application status is '{current_status}', "
                    f"expected '{payload.expected_status}'."
                ),
            )

        expected_status = payload.expected_status
        if target == expected_status:
            return self._to_response(record)

        allowed = _CLIENT_ALLOWED_TRANSITIONS.get(expected_status, set())
        if target not in allowed:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:invalid_state_transition",
                title="Invalid Status Transition",
                detail=f"Cannot transition application from '{expected_status}' to '{target}'.",
            )

        updated = await self._repo.transition_status_for_user(
            application_id,
            user_id,
            expected_status=expected_status,
            new_status=target,
        )
        if updated is None:
            await self._session.rollback()
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:conflict",
                title="Concurrent Application Update",
                detail="Application status was modified concurrently.",
            )
        from app.services.automation_outbox import enqueue_outbox_event

        await enqueue_outbox_event(
            self._session,
            event_type="application.status.updated",
            aggregate_type="application",
            aggregate_id=application_id,
            user_id=user_id,
            idempotency_key=f"wf07:app_status:{application_id}:{expected_status}:{target}",
            payload={
                "applicationId": str(application_id),
                "opportunityId": str(updated.opportunity_id),
                "fromStatus": expected_status,
                "toStatus": target,
            },
        )
        await self._session.commit()
        track_product_event(
            user_id,
            "application_status_changed",
            {"fromStatus": expected_status, "toStatus": target},
        )
        return self._to_response(updated)

    async def delete_draft(self, application_id: UUID, user_id: UUID) -> None:
        record = await self._repo.get_for_user(application_id, user_id)
        if record is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Application Not Found",
                detail="Requested application does not exist.",
            )

        deleted = await self._repo.delete_draft_for_user(application_id, user_id)
        if not deleted:
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:conflict",
                title="Cannot Delete Active Application",
                detail="Only applications in 'drafting' or 'saved' status can be deleted.",
            )
        await self._session.commit()

    async def get_application_receipt(
        self, application_id: UUID, user_id: UUID
    ) -> SubmissionReceiptResponse:
        receipt = await SubmissionReceiptService(self._session).get_verified_receipt_for_user(
            application_id=application_id,
            user_id=user_id,
        )
        return self._receipt_to_response(receipt)

    async def verify_manual_receipt(
        self,
        application_id: UUID,
        user_id: UUID,
        payload: ManualReceiptVerifyRequest,
    ) -> ApplicationResponse:
        """Record a validated receipt for a real-world manual Environment A application."""
        app_row = await self._repo.get_for_user(application_id, user_id)
        if app_row is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Application Not Found",
                detail="Requested application does not exist.",
            )
        opp = await self._opp_repo.get_by_id(app_row.opportunity_id)
        if opp is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Opportunity Not Found",
                detail="Linked opportunity does not exist.",
            )
        is_sim = bool(getattr(opp, "is_simulated", False)) or (
            getattr(opp, "opportunity_environment", "real") == "simulation"
        )
        if is_sim:
            raise ProblemDetailError(
                status_code=403,
                problem_type="urn:problem:sandbox_verification_required",
                title="Sandbox Portal Receipt Required",
                detail="Environment B sandbox opportunities must be submitted through the sandbox portal or approved automation.",
            )

        receipt_svc = SubmissionReceiptService(self._session)
        await receipt_svc.record_verified_receipt(
            application=app_row,
            opportunity=opp,
            receipt_code=payload.confirmation_code,
            environment="real_manual",
            portal_identifier=(payload.portal_url or opp.source_url or "").strip(),
            submission_method="manual",
            evidence_reference=payload.evidence_reference,
            metadata={"manualConfirmation": True},
        )
        await self._session.commit()
        refreshed = await self._repo.get_for_user(application_id, user_id)
        assert refreshed is not None
        hydrated = await self._hydrate_responses([refreshed], user_id=user_id)
        return hydrated[0]

    async def _hydrate_responses(
        self, rows: list[Application], *, user_id: UUID
    ) -> list[ApplicationResponse]:
        if not rows:
            return []
        opp_map: dict[UUID, Opportunity] = {}
        latest_approval_map: dict[UUID, ApprovalRequest] = {}
        approved_approval_map: dict[UUID, ApprovalRequest] = {}
        receipt_map: dict[UUID, SubmissionReceipt] = {}
        if hasattr(self._session, "execute"):
            opp_ids = list({r.opportunity_id for r in rows})
            app_ids = [r.id for r in rows]
            try:
                opp_res = await self._session.execute(
                    select(Opportunity).where(Opportunity.id.in_(opp_ids))
                )
                opp_map = {opp.id: opp for opp in opp_res.scalars().all()}
                apr_res = await self._session.execute(
                    select(ApprovalRequest)
                    .where(
                        ApprovalRequest.user_id == user_id,
                        ApprovalRequest.opportunity_id.in_(opp_ids),
                    )
                    .order_by(ApprovalRequest.created_at.desc())
                )
                for apr in apr_res.scalars().all():
                    latest_approval_map.setdefault(apr.opportunity_id, apr)
                    if apr.status == "approved":
                        approved_approval_map.setdefault(apr.opportunity_id, apr)
                rec_res = await self._session.execute(
                    select(SubmissionReceipt)
                    .where(
                        SubmissionReceipt.application_id.in_(app_ids),
                        SubmissionReceipt.submission_status.in_(("submitted", "receipt_verified")),
                    )
                    .order_by(SubmissionReceipt.created_at.desc())
                )
                for rec in rec_res.scalars().all():
                    receipt_map.setdefault(rec.application_id, rec)
            except Exception:
                opp_map = {}
                latest_approval_map = {}
                approved_approval_map = {}
                receipt_map = {}
        return [
            self._to_response(
                r,
                opp=opp_map.get(r.opportunity_id),
                approval=(
                    approved_approval_map.get(r.opportunity_id)
                    or latest_approval_map.get(r.opportunity_id)
                    if r.status == "approved"
                    else latest_approval_map.get(r.opportunity_id)
                ),
                receipt=receipt_map.get(r.id),
            )
            for r in rows
        ]

    @staticmethod
    def _receipt_to_response(receipt: SubmissionReceipt) -> SubmissionReceiptResponse:
        env: str = "simulation" if receipt.environment == "simulation" else "real_manual"
        return SubmissionReceiptResponse(
            id=receipt.id,
            receipt_code=receipt.receipt_code,
            application_id=receipt.application_id,
            user_id=receipt.user_id,
            opportunity_id=receipt.opportunity_id,
            environment="simulation" if env == "simulation" else "real_manual",
            portal_identifier=receipt.portal_identifier,
            submission_status=receipt.submission_status,
            evidence_reference=receipt.evidence_reference,
            integrity_hash=receipt.integrity_hash,
            issued_at=receipt.issued_at,
            verified_at=receipt.verified_at,
            metadata=dict(receipt.metadata_json or {}),
        )

    @classmethod
    def _to_response(
        cls,
        record: Application,
        *,
        opp: Opportunity | None = None,
        approval: ApprovalRequest | None = None,
        receipt: SubmissionReceipt | None = None,
    ) -> ApplicationResponse:
        verified_receipt = receipt if verify_receipt_record(receipt, record) else None
        return ApplicationResponse(
            id=record.id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            status=record.status or "drafting",
            applied_at=record.applied_at,
            submission_method=record.submission_method or "manual",
            confirmation_code=record.confirmation_code,
            receipt_id=getattr(record, "receipt_id", None),
            receipt_verified_at=getattr(record, "receipt_verified_at", None),
            last_error=getattr(record, "last_error", None),
            receipt=cls._receipt_to_response(verified_receipt) if verified_receipt is not None else None,
            created_at=record.created_at,
            opportunity_title=opp.title if opp is not None else None,
            organization_name=opp.organization if opp is not None else None,
            opportunity_environment=(
                getattr(opp, "opportunity_environment", None) if opp is not None else None
            ),
            is_simulated=(bool(getattr(opp, "is_simulated", False)) if opp is not None else None),
            source_url=opp.source_url if opp is not None else None,
            latest_approval_id=approval.id if approval is not None else None,
            latest_approval_status=approval.status if approval is not None else None,
        )
