"""Server-side Submission Receipt Validation & Integrity Ledger."""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ProblemDetailError
from app.models.entities import Application, Opportunity, SubmissionReceipt

_SBX_RECEIPT_RE = re.compile(r"\b(NX-SBX-[A-Z0-9]{6,})\b")
_REJECTED_PLACEHOLDERS = {
    "demo",
    "fake",
    "test",
    "testing",
    "placeholder",
    "null",
    "none",
    "n/a",
    "na",
    "submitted",
    "success",
    "123456",
    "000000",
    "abcdef",
}


def compute_receipt_integrity_hash(
    *,
    receipt_code: str,
    application_id: UUID,
    user_id: UUID,
    opportunity_id: UUID,
    environment: str,
    portal_identifier: str,
    submission_status: str,
    issued_at_iso: str,
) -> str:
    """Compute a deterministic HMAC-SHA256 digest binding a receipt to its application."""
    secret = (
        settings.SUPABASE_JWT_SECRET
        or settings.SUPABASE_SERVICE_ROLE_KEY
        or "nexteras-dev-receipt-integrity-key"
    ).encode("utf-8")
    canonical = "|".join(
        [
            receipt_code.strip(),
            str(application_id),
            str(user_id),
            str(opportunity_id),
            environment.strip(),
            portal_identifier.strip(),
            submission_status.strip(),
            issued_at_iso.strip(),
        ]
    ).encode("utf-8")
    return hmac.new(secret, canonical, hashlib.sha256).hexdigest()


def extract_sandbox_receipt_code(text: str | None) -> str | None:
    """Extract a structured NX-SBX-* confirmation code from sandbox DOM text."""
    if not text:
        return None
    match = _SBX_RECEIPT_RE.search(text.upper())
    return match.group(1) if match else None


def is_valid_receipt_code_format(receipt_code: str | None) -> bool:
    """Validate minimum entropy and non-placeholder format for confirmation/receipt IDs."""
    if not receipt_code or not isinstance(receipt_code, str):
        return False
    cleaned = receipt_code.strip()
    if len(cleaned) < 6 or len(cleaned) > 80:
        return False
    if cleaned.lower() in _REJECTED_PLACEHOLDERS:
        return False
    if len(set(cleaned.replace("-", "").lower())) <= 1:
        return False
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9\-_]{5,79}", cleaned))


def verify_receipt_record(
    receipt: SubmissionReceipt | None,
    application: Application | None,
) -> bool:
    """Verify server-side cryptographic & relational validity of a submission receipt."""
    if receipt is None or application is None:
        return False
    if receipt.application_id != application.id:
        return False
    if receipt.user_id != application.user_id:
        return False
    if receipt.opportunity_id != application.opportunity_id:
        return False
    if receipt.submission_status not in ("submitted", "receipt_verified"):
        return False
    if not is_valid_receipt_code_format(receipt.receipt_code):
        return False
    if not (receipt.portal_identifier or "").strip():
        return False

    issued_iso = (
        receipt.issued_at.astimezone(UTC).isoformat()
        if receipt.issued_at is not None
        else ""
    )
    if issued_iso:
        expected_hash = compute_receipt_integrity_hash(
            receipt_code=receipt.receipt_code,
            application_id=receipt.application_id,
            user_id=receipt.user_id,
            opportunity_id=receipt.opportunity_id,
            environment=receipt.environment,
            portal_identifier=receipt.portal_identifier,
            submission_status="receipt_verified",
            issued_at_iso=issued_iso,
        )
        alt_hash = compute_receipt_integrity_hash(
            receipt_code=receipt.receipt_code,
            application_id=receipt.application_id,
            user_id=receipt.user_id,
            opportunity_id=receipt.opportunity_id,
            environment=receipt.environment,
            portal_identifier=receipt.portal_identifier,
            submission_status=receipt.submission_status,
            issued_at_iso=issued_iso,
        )
        if not (
            hmac.compare_digest(receipt.integrity_hash, expected_hash)
            or hmac.compare_digest(receipt.integrity_hash, alt_hash)
        ):
            return False
    return True


class SubmissionReceiptService:
    """Manages tamper-resistant application receipts across Environment A (manual) & B (sandbox)."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_active_receipt_for_application(
        self, application_id: UUID
    ) -> SubmissionReceipt | None:
        stmt = (
            select(SubmissionReceipt)
            .where(
                SubmissionReceipt.application_id == application_id,
                SubmissionReceipt.submission_status.in_(("submitted", "receipt_verified")),
            )
            .order_by(SubmissionReceipt.created_at.desc())
            .limit(1)
        )
        return (await self._session.execute(stmt)).scalar_one_or_none()

    async def get_verified_receipt_for_user(
        self, *, application_id: UUID, user_id: UUID
    ) -> SubmissionReceipt:
        app_row = (
            await self._session.execute(
                select(Application).where(
                    Application.id == application_id,
                    Application.user_id == user_id,
                )
            )
        ).scalar_one_or_none()
        if app_row is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Application Not Found",
                detail="Target application does not exist for this user.",
            )
        receipt = await self.get_active_receipt_for_application(application_id)
        if not verify_receipt_record(receipt, app_row):
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:receipt_not_found",
                title="No Verified Submission Receipt",
                detail="This application does not have a valid server-verified submission receipt.",
            )
        assert receipt is not None
        return receipt

    async def record_verified_receipt(
        self,
        *,
        application: Application,
        opportunity: Opportunity,
        receipt_code: str,
        environment: Literal["real_manual", "simulation"],
        portal_identifier: str,
        submission_method: str,
        evidence_reference: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> SubmissionReceipt:
        """Issue (or return idempotently) a verified receipt and transition application cleanly."""
        if not is_valid_receipt_code_format(receipt_code):
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:invalid_receipt",
                title="Invalid Submission Receipt",
                detail=(
                    "A genuine confirmation receipt code (at least 6 alphanumeric characters, "
                    "non-placeholder) is required before an application can be marked submitted."
                ),
            )

        clean_code = receipt_code.strip()
        portal_id = (portal_identifier or opportunity.source_url or "").strip()
        if not portal_id:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:invalid_receipt",
                title="Missing Portal Identifier",
                detail="Receipt requires a destination portal URL or identifier.",
            )

        if environment == "simulation":
            is_sim = bool(getattr(opportunity, "is_simulated", False))
            env_name = getattr(opportunity, "opportunity_environment", "real") or "real"
            if not is_sim or env_name != "simulation":
                raise ProblemDetailError(
                    status_code=403,
                    problem_type="urn:problem:real_external_submission_forbidden",
                    title="Environment Mismatch",
                    detail="Sandbox receipts cannot be recorded against real-world opportunities.",
                )

        # Idempotency: return existing active verified receipt for this application
        existing = await self.get_active_receipt_for_application(application.id)
        if existing is not None and verify_receipt_record(existing, application):
            if evidence_reference and not existing.evidence_reference:
                existing.evidence_reference = evidence_reference
            if application.receipt_id != existing.id or application.status != "submitted":
                await self._session.execute(
                    update(Application)
                    .where(Application.id == application.id)
                    .values(
                        status="submitted",
                        receipt_id=existing.id,
                        confirmation_code=existing.receipt_code,
                        receipt_verified_at=existing.verified_at or datetime.now(UTC),
                        applied_at=application.applied_at or existing.issued_at,
                        submission_method=submission_method,
                        last_error=None,
                    )
                )
            return existing

        # Prevent duplicate receipt code reuse across distinct applications
        dup_code = (
            await self._session.execute(
                select(SubmissionReceipt).where(SubmissionReceipt.receipt_code == clean_code)
            )
        ).scalar_one_or_none()
        if dup_code is not None and dup_code.application_id != application.id:
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:duplicate_receipt",
                title="Duplicate Submission Receipt",
                detail="This confirmation receipt code is already registered to another submission.",
            )

        now = datetime.now(UTC)
        now_iso = now.isoformat()
        integrity_hash = compute_receipt_integrity_hash(
            receipt_code=clean_code,
            application_id=application.id,
            user_id=application.user_id,
            opportunity_id=opportunity.id,
            environment=environment,
            portal_identifier=portal_id,
            submission_status="receipt_verified",
            issued_at_iso=now_iso,
        )
        receipt = SubmissionReceipt(
            receipt_code=clean_code,
            application_id=application.id,
            user_id=application.user_id,
            opportunity_id=opportunity.id,
            environment=environment,
            portal_identifier=portal_id,
            submission_status="receipt_verified",
            evidence_reference=evidence_reference,
            integrity_hash=integrity_hash,
            issued_at=now,
            verified_at=now,
            metadata_json=dict(metadata or {}),
        )
        self._session.add(receipt)
        await self._session.flush()
        await self._session.refresh(receipt)

        await self._session.execute(
            update(Application)
            .where(Application.id == application.id)
            .values(
                status="submitted",
                receipt_id=receipt.id,
                confirmation_code=clean_code,
                receipt_verified_at=now,
                applied_at=now,
                submission_method=submission_method,
                last_error=None,
            )
        )
        return receipt

    async def mark_submission_failed(
        self,
        *,
        application_id: UUID,
        user_id: UUID,
        reason: str,
        target_status: Literal["failed", "requires_manual_completion"] = "failed",
    ) -> None:
        """Record explicit submission failure without ever setting a submitted/completed state."""
        await self._session.execute(
            update(Application)
            .where(Application.id == application_id, Application.user_id == user_id)
            .values(
                status=target_status,
                last_error=reason[:1000],
            )
        )
