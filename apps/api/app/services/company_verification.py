"""Company registration, Indian corporate identifier validation, document storage & verification review."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse
from uuid import UUID, uuid4

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ProblemDetailError
from app.integrations.olostep import validate_public_http_url
from app.integrations.supabase_storage import ResumeStorageClient, sanitize_storage_filename
from app.models.entities import (
    CompanyVerificationAuditLog,
    CompanyVerificationDocument,
    Notification,
    Organization,
    Profile,
)

VERIFICATION_STATUSES = (
    "NOT_SUBMITTED",
    "PENDING_REVIEW",
    "UNDER_REVIEW",
    "VERIFIED",
    "REJECTED",
    "NEEDS_MORE_INFORMATION",
)

REVIEW_DECISION_STATUSES = (
    "UNDER_REVIEW",
    "VERIFIED",
    "REJECTED",
    "NEEDS_MORE_INFORMATION",
)

COMPANY_TYPES = (
    "Private Limited",
    "Public Limited",
    "LLP",
    "MSME / Proprietorship",
    "Partnership",
    "Startup / Section 8",
    "Foreign Subsidiary",
    "Other",
)

DOCUMENT_TYPES = (
    "COI_MCA21",
    "GST_CERTIFICATE",
    "UDYAM_CERTIFICATE",
    "DOMAIN_PROOF",
    "AUTHORIZED_REP_ID",
    "OTHER",
)

_CIN_RE = re.compile(r"^[LU][0-9]{5}[A-Z]{2}[0-9]{4}[A-Z]{3}[0-9]{6}$")
_GSTIN_RE = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
_UDYAM_RE = re.compile(r"^UDYAM-[A-Z]{2}-[0-9]{2}-[0-9]{7}$")

_MAX_DOC_BYTES = 5 * 1024 * 1024
_DOC_MIME_BY_EXT: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
_CONSUMER_DOMAINS = frozenset(
    {
        "gmail.com",
        "yahoo.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "icloud.com",
        "proton.me",
        "protonmail.com",
    }
)

FUTURE_COMPANY_INTEGRATIONS: list[dict[str, str]] = [
    {
        "key": "mca21_api",
        "label": "MCA21 Corporate Records & CIN Live Verification",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Live Ministry of Corporate Affairs (MCA21) / API Setu registry lookup for CIN and active company status.",
    },
    {
        "key": "gst_api",
        "label": "GSTIN Verification Integration",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Automated GSTN / CBIC taxpayer status verification (currently format-validated and reviewed manually).",
    },
    {
        "key": "udyam_api",
        "label": "Udyam MSME Registration Verification",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Direct Ministry of MSME Udyam registration check for startups and MSMEs.",
    },
    {
        "key": "authorized_rep",
        "label": "Authorized Company Representative Verification",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "DIN/eSign/official corporate DNS TXT & representative identity verification.",
    },
    {
        "key": "trust_scoring",
        "label": "Automated Company Trust Scoring",
        "status": "PLANNED_FUTURE_INTEGRATION",
        "description": "Composite trust score combining statutory filings, domain age, and hiring history.",
    },
]


def _normalize_optional(val: str | None) -> str | None:
    cleaned = (val or "").strip()
    return cleaned or None


def validate_company_identifiers(
    *,
    cin: str | None = None,
    gstin: str | None = None,
    udyam_number: str | None = None,
    website_url: str | None = None,
    authorized_rep_email: str | None = None,
) -> dict[str, Any]:
    """Validate Indian corporate registration identifiers and website/domain consistency."""
    norm_cin = _normalize_optional(cin)
    if norm_cin is not None:
        norm_cin = norm_cin.upper().replace(" ", "")
        if not _CIN_RE.match(norm_cin):
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid CIN Format",
                detail="CIN must be a 21-character MCA21 identifier (e.g., U72900TG2024PTC123456).",
            )

    norm_gstin = _normalize_optional(gstin)
    if norm_gstin is not None:
        norm_gstin = norm_gstin.upper().replace(" ", "")
        if not _GSTIN_RE.match(norm_gstin):
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid GSTIN Format",
                detail="GSTIN must be a valid 15-character tax identifier (e.g., 36AABCU9603R1ZM).",
            )

    norm_udyam = _normalize_optional(udyam_number)
    if norm_udyam is not None:
        norm_udyam = norm_udyam.upper().replace(" ", "")
        if not _UDYAM_RE.match(norm_udyam):
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid Udyam Number Format",
                detail="Udyam Registration Number must follow UDYAM-XX-00-0000000 format.",
            )

    safe_website: str | None = None
    official_domain: str | None = None
    raw_site = _normalize_optional(website_url)
    if raw_site is not None:
        candidate = (
            raw_site if raw_site.startswith(("http://", "https://")) else f"https://{raw_site}"
        )
        try:
            safe_website = validate_public_http_url(candidate)
        except ValueError as exc:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid Company Website URL",
                detail=str(exc),
            ) from exc
        host = (urlparse(safe_website).hostname or "").lower()
        official_domain = host[4:] if host.startswith("www.") else host

    norm_rep_email = _normalize_optional(authorized_rep_email)
    if norm_rep_email is not None:
        norm_rep_email = norm_rep_email.lower()
        if "@" not in norm_rep_email or "." not in norm_rep_email.split("@", 1)[1]:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid Representative Email",
                detail="Provide a valid email address for the authorized representative.",
            )

    domain_verified = False
    if official_domain and norm_rep_email and "@" in norm_rep_email:
        rep_domain = norm_rep_email.split("@", 1)[1]
        if rep_domain not in _CONSUMER_DOMAINS and (
            rep_domain == official_domain or rep_domain.endswith(f".{official_domain}")
        ):
            domain_verified = True

    return {
        "cin": norm_cin,
        "gstin": norm_gstin,
        "udyam_number": norm_udyam,
        "website_url": safe_website,
        "official_domain": official_domain,
        "authorized_rep_email": norm_rep_email,
        "domain_verified": domain_verified,
    }


def validate_verification_document(filename: str, raw_bytes: bytes) -> str:
    """Validate uploaded company verification document extension, size, and magic bytes."""
    if not raw_bytes:
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Empty File",
            detail="Uploaded supporting document must not be empty.",
        )
    if len(raw_bytes) > _MAX_DOC_BYTES:
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="File Too Large",
            detail="Supporting documents must be 5 MB or smaller.",
        )

    ext = Path(filename or "").suffix.lower()
    mime = _DOC_MIME_BY_EXT.get(ext)
    if mime is None:
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Unsupported File Type",
            detail="Allowed supporting document types: PDF, PNG, JPEG, DOCX.",
        )

    if ext == ".pdf" and not raw_bytes.startswith(b"%PDF-"):
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid PDF File",
            detail="Uploaded PDF header does not match PDF specification.",
        )
    if ext == ".png" and not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid PNG File",
            detail="Uploaded PNG signature is invalid.",
        )
    if ext in (".jpg", ".jpeg") and not raw_bytes.startswith(b"\xff\xd8\xff"):
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid JPEG File",
            detail="Uploaded JPEG signature is invalid.",
        )
    if ext == ".docx" and not raw_bytes.startswith(b"PK\x03\x04"):
        raise ProblemDetailError(
            status_code=422,
            problem_type="urn:problem:validation_failed",
            title="Invalid DOCX File",
            detail="Uploaded DOCX archive header is invalid.",
        )
    return mime


def _serialize_doc(doc: CompanyVerificationDocument) -> dict[str, Any]:
    return {
        "id": str(doc.id),
        "organizationId": str(doc.organization_id),
        "documentType": doc.document_type,
        "originalFilename": doc.original_filename,
        "mimeType": doc.mime_type,
        "fileSizeBytes": doc.file_size_bytes,
        "fileSha256": doc.file_sha256,
        "createdAt": doc.created_at.isoformat() if doc.created_at else None,
    }


def _serialize_audit(log: CompanyVerificationAuditLog) -> dict[str, Any]:
    return {
        "id": str(log.id),
        "organizationId": str(log.organization_id),
        "actorUserId": str(log.actor_user_id) if log.actor_user_id else None,
        "previousStatus": log.previous_status,
        "newStatus": log.new_status,
        "action": log.action,
        "notes": log.notes,
        "createdAt": log.created_at.isoformat() if log.created_at else None,
    }


def serialize_company_verification(
    org: Organization,
    docs: list[CompanyVerificationDocument] | None = None,
    audits: list[CompanyVerificationAuditLog] | None = None,
) -> dict[str, Any]:
    status_val = getattr(org, "verification_status", "NOT_SUBMITTED") or "NOT_SUBMITTED"
    can_publish = status_val == "VERIFIED" and bool(org.is_verified)
    submitted_at = getattr(org, "verification_submitted_at", None)
    reviewed_at = getattr(org, "verification_reviewed_at", None)
    return {
        "organizationId": str(org.id),
        "companyName": org.name,
        "domain": org.domain,
        "officialDomain": getattr(org, "official_domain", None) or org.domain,
        "websiteUrl": getattr(org, "website_url", None),
        "industry": org.industry,
        "headcountRange": org.headcount_range,
        "companyType": getattr(org, "company_type", None),
        "description": org.description,
        "registeredAddress": getattr(org, "registered_address", None),
        "cin": getattr(org, "cin", None),
        "gstin": getattr(org, "gstin", None),
        "udyamNumber": getattr(org, "udyam_number", None),
        "mca21RecordStatus": getattr(org, "mca21_record_status", "PLANNED_MANUAL_REVIEW"),
        "domainVerified": bool(getattr(org, "domain_verified", False)),
        "authorizedRepName": getattr(org, "authorized_rep_name", None),
        "authorizedRepDesignation": getattr(org, "authorized_rep_designation", None),
        "authorizedRepEmail": getattr(org, "authorized_rep_email", None),
        "authorizedRepPhone": getattr(org, "authorized_rep_phone", None),
        "verificationStatus": status_val,
        "isVerified": bool(org.is_verified),
        "canPublishOpportunities": can_publish,
        "verificationNotes": getattr(org, "verification_notes", None),
        "verificationReviewNotes": getattr(org, "verification_review_notes", None),
        "rejectionReason": getattr(org, "rejection_reason", None),
        "verificationSubmittedAt": submitted_at.isoformat() if submitted_at else None,
        "verificationReviewedAt": reviewed_at.isoformat() if reviewed_at else None,
        "documents": [_serialize_doc(d) for d in (docs or [])],
        "auditLogs": [_serialize_audit(a) for a in (audits or [])],
        "futureIntegrations": FUTURE_COMPANY_INTEGRATIONS,
    }


class CompanyVerificationService:
    """Service managing Company Portal registration, verification submission, documents & admin review."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_org_for_profile(self, profile: Profile) -> Organization:
        org_id = getattr(profile, "verified_organization_id", None)
        if org_id is None:
            raise ProblemDetailError(
                status_code=403,
                problem_type="urn:problem:company_registration_required",
                title="Company Registration Required",
                detail="No company organization is linked to your account yet. Complete Company Registration first.",
            )
        org = (
            await self._session.execute(select(Organization).where(Organization.id == org_id))
        ).scalar_one_or_none()
        if org is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Organization Not Found",
                detail="Linked company organization record could not be located.",
            )
        return org

    async def register_company_workspace(
        self,
        profile: Profile,
        *,
        company_name: str,
        industry: str | None = None,
        company_type: str | None = None,
        website_url: str | None = None,
        authorized_rep_name: str | None = None,
        authorized_rep_designation: str | None = None,
        authorized_rep_email: str | None = None,
    ) -> dict[str, Any]:
        """Provision a new unverified company organization (`NOT_SUBMITTED`) linked to the user."""
        existing_org_id = getattr(profile, "verified_organization_id", None)
        if existing_org_id is not None and profile.user_role == "company":
            org = await self.get_org_for_profile(profile)
            return await self.build_detail(org)

        validated = validate_company_identifiers(
            website_url=website_url,
            authorized_rep_email=authorized_rep_email or profile.email,
        )
        domain = validated["official_domain"]
        if domain:
            existing_domain_org = (
                await self._session.execute(
                    select(Organization).where(Organization.domain == domain)
                )
            ).scalar_one_or_none()
            if existing_domain_org is not None and getattr(
                existing_domain_org, "owner_user_id", None
            ) not in (None, profile.id):
                raise ProblemDetailError(
                    status_code=409,
                    problem_type="urn:problem:conflict",
                    title="Organization Domain Already Registered",
                    detail=(
                        f"An organization for domain '{domain}' is already registered under another administrator. "
                        "Contact an authorized NexteRaS verifier to join or transfer administration."
                    ),
                )

        org = Organization(
            name=company_name.strip(),
            domain=None,  # Keep nullable unless unique verified domain is provided
            industry=_normalize_optional(industry),
            company_type=company_type if company_type in COMPANY_TYPES else None,
            website_url=validated["website_url"],
            official_domain=domain,
            domain_verified=validated["domain_verified"],
            authorized_rep_name=_normalize_optional(authorized_rep_name) or profile.full_name,
            authorized_rep_designation=_normalize_optional(authorized_rep_designation),
            authorized_rep_email=validated["authorized_rep_email"],
            is_verified=False,
            verification_status="NOT_SUBMITTED",
            mca21_record_status="PLANNED_MANUAL_REVIEW",
            owner_user_id=profile.id,
        )
        if domain:
            existing_by_dom = (
                await self._session.execute(
                    select(Organization).where(Organization.domain == domain)
                )
            ).scalar_one_or_none()
            if existing_by_dom is None:
                org.domain = domain

        self._session.add(org)
        await self._session.flush()
        await self._session.refresh(org)

        profile.user_role = "company"
        profile.role_verification_status = "verified"
        profile.verified_organization_id = org.id

        self._session.add(
            CompanyVerificationAuditLog(
                organization_id=org.id,
                actor_user_id=profile.id,
                previous_status=None,
                new_status="NOT_SUBMITTED",
                action="company_registered",
                notes="Company workspace registered; awaiting statutory verification submission.",
                metadata_={"companyName": org.name},
            )
        )
        await self._session.commit()
        return await self.build_detail(org)

    async def build_detail(self, org: Organization) -> dict[str, Any]:
        docs = list(
            (
                await self._session.execute(
                    select(CompanyVerificationDocument)
                    .where(CompanyVerificationDocument.organization_id == org.id)
                    .order_by(desc(CompanyVerificationDocument.created_at))
                )
            )
            .scalars()
            .all()
        )
        audits = list(
            (
                await self._session.execute(
                    select(CompanyVerificationAuditLog)
                    .where(CompanyVerificationAuditLog.organization_id == org.id)
                    .order_by(desc(CompanyVerificationAuditLog.created_at))
                    .limit(20)
                )
            )
            .scalars()
            .all()
        )
        return serialize_company_verification(org, docs, audits)

    async def update_and_submit_verification(
        self,
        profile: Profile,
        *,
        company_name: str | None = None,
        industry: str | None = None,
        headcount_range: str | None = None,
        company_type: str | None = None,
        description: str | None = None,
        registered_address: str | None = None,
        cin: str | None = None,
        gstin: str | None = None,
        udyam_number: str | None = None,
        website_url: str | None = None,
        authorized_rep_name: str | None = None,
        authorized_rep_designation: str | None = None,
        authorized_rep_email: str | None = None,
        authorized_rep_phone: str | None = None,
        verification_notes: str | None = None,
        submit_for_review: bool = True,
    ) -> dict[str, Any]:
        org = await self.get_org_for_profile(profile)
        validated = validate_company_identifiers(
            cin=cin,
            gstin=gstin,
            udyam_number=udyam_number,
            website_url=website_url,
            authorized_rep_email=authorized_rep_email,
        )

        prev_status = getattr(org, "verification_status", "NOT_SUBMITTED") or "NOT_SUBMITTED"
        if company_name and company_name.strip():
            org.name = company_name.strip()
        if industry is not None:
            org.industry = _normalize_optional(industry)
        if headcount_range is not None:
            org.headcount_range = _normalize_optional(headcount_range)
        if company_type is not None:
            if company_type and company_type not in COMPANY_TYPES:
                raise ProblemDetailError(
                    status_code=422,
                    problem_type="urn:problem:validation_failed",
                    title="Invalid Company Type",
                    detail=f"Company type must be one of: {', '.join(COMPANY_TYPES)}.",
                )
            org.company_type = _normalize_optional(company_type)
        if description is not None:
            org.description = _normalize_optional(description)
        if registered_address is not None:
            org.registered_address = _normalize_optional(registered_address)

        org.cin = validated["cin"]
        org.gstin = validated["gstin"]
        org.udyam_number = validated["udyam_number"]
        org.website_url = validated["website_url"]
        if validated["official_domain"]:
            org.official_domain = validated["official_domain"]
        org.domain_verified = validated["domain_verified"]
        if authorized_rep_name is not None:
            org.authorized_rep_name = _normalize_optional(authorized_rep_name)
        if authorized_rep_designation is not None:
            org.authorized_rep_designation = _normalize_optional(authorized_rep_designation)
        if validated["authorized_rep_email"] is not None:
            org.authorized_rep_email = validated["authorized_rep_email"]
        if authorized_rep_phone is not None:
            org.authorized_rep_phone = _normalize_optional(authorized_rep_phone)
        if verification_notes is not None:
            org.verification_notes = _normalize_optional(verification_notes)

        if submit_for_review:
            has_identifier = bool(org.cin or org.gstin or org.udyam_number or org.website_url)
            if not has_identifier or not (org.authorized_rep_name and org.authorized_rep_email):
                raise ProblemDetailError(
                    status_code=422,
                    problem_type="urn:problem:validation_failed",
                    title="Verification Details Incomplete",
                    detail=(
                        "Provide at least one corporate identifier (CIN, GSTIN, Udyam, or Official Website) "
                        "and authorized representative name & email before submitting for verification."
                    ),
                )
            org.verification_status = "PENDING_REVIEW"
            org.is_verified = False
            org.rejection_reason = None
            org.verification_submitted_at = datetime.now(UTC)
            action = "submitted_for_review"
        else:
            action = "updated_verification_draft"

        self._session.add(
            CompanyVerificationAuditLog(
                organization_id=org.id,
                actor_user_id=profile.id,
                previous_status=prev_status,
                new_status=org.verification_status,
                action=action,
                notes=org.verification_notes,
                metadata_={
                    "hasCin": bool(org.cin),
                    "hasGstin": bool(org.gstin),
                    "hasUdyam": bool(org.udyam_number),
                    "domainVerified": org.domain_verified,
                },
            )
        )
        await self._session.commit()
        return await self.build_detail(org)

    async def upload_document(
        self,
        profile: Profile,
        *,
        document_type: str,
        filename: str,
        raw_bytes: bytes,
        storage_client: ResumeStorageClient | None = None,
    ) -> dict[str, Any]:
        if document_type not in DOCUMENT_TYPES:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid Document Type",
                detail=f"Document type must be one of: {', '.join(DOCUMENT_TYPES)}.",
            )
        org = await self.get_org_for_profile(profile)
        mime_type = validate_verification_document(filename, raw_bytes)
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        doc_id = uuid4()
        safe_name = sanitize_storage_filename(filename)
        storage_path = f"{profile.id}/{org.id}/{doc_id}/{safe_name}"

        client = storage_client or ResumeStorageClient(bucket="company-documents")
        await client.upload_bytes(
            storage_path=storage_path,
            raw_bytes=raw_bytes,
            content_type=mime_type,
        )

        doc = CompanyVerificationDocument(
            id=doc_id,
            organization_id=org.id,
            uploaded_by_user_id=profile.id,
            document_type=document_type,
            original_filename=safe_name[:255],
            mime_type=mime_type,
            file_size_bytes=len(raw_bytes),
            file_sha256=sha256,
            storage_bucket=client.bucket,
            storage_path=storage_path,
        )
        self._session.add(doc)
        self._session.add(
            CompanyVerificationAuditLog(
                organization_id=org.id,
                actor_user_id=profile.id,
                previous_status=org.verification_status,
                new_status=org.verification_status,
                action="document_uploaded",
                notes=f"Uploaded {document_type}: {safe_name[:120]}",
                metadata_={"documentId": str(doc_id), "documentType": document_type},
            )
        )
        await self._session.commit()
        return _serialize_doc(doc)

    async def list_for_admin_review(
        self, *, status_filter: str | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        stmt = select(Organization)
        if status_filter and status_filter in VERIFICATION_STATUSES:
            stmt = stmt.where(Organization.verification_status == status_filter)
        else:
            stmt = stmt.where(
                (Organization.owner_user_id.is_not(None))
                | (Organization.verification_status != "VERIFIED")
            )
        stmt = stmt.order_by(desc(Organization.updated_at)).limit(limit)
        orgs = list((await self._session.execute(stmt)).scalars().all())
        results: list[dict[str, Any]] = []
        for org in orgs:
            results.append(await self.build_detail(org))
        return results

    async def review_company(
        self,
        reviewer_profile: Profile,
        *,
        organization_id: UUID,
        decision_status: str,
        review_notes: str | None = None,
        rejection_reason: str | None = None,
    ) -> dict[str, Any]:
        if decision_status not in REVIEW_DECISION_STATUSES:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid Verification Decision",
                detail=f"Decision status must be one of: {', '.join(REVIEW_DECISION_STATUSES)}.",
            )
        org = (
            await self._session.execute(
                select(Organization).where(Organization.id == organization_id)
            )
        ).scalar_one_or_none()
        if org is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Organization Not Found",
                detail="Requested company organization does not exist.",
            )
        if decision_status in ("REJECTED", "NEEDS_MORE_INFORMATION") and not (
            (rejection_reason or "").strip() or (review_notes or "").strip()
        ):
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Review Reason Required",
                detail="Provide review notes or a rejection reason when requesting more information or rejecting.",
            )

        prev_status = org.verification_status
        org.verification_status = decision_status
        org.is_verified = decision_status == "VERIFIED"
        org.verification_reviewed_by = reviewer_profile.id
        org.verification_reviewed_at = datetime.now(UTC)
        org.verification_review_notes = _normalize_optional(review_notes)
        org.rejection_reason = (
            _normalize_optional(rejection_reason) or _normalize_optional(review_notes)
            if decision_status in ("REJECTED", "NEEDS_MORE_INFORMATION")
            else None
        )
        if decision_status == "VERIFIED":
            org.mca21_record_status = "MANUALLY_VERIFIED_BY_ADMIN"

        self._session.add(
            CompanyVerificationAuditLog(
                organization_id=org.id,
                actor_user_id=reviewer_profile.id,
                previous_status=prev_status,
                new_status=decision_status,
                action="admin_verification_review",
                notes=org.verification_review_notes or org.rejection_reason,
                metadata_={"reviewerEmail": reviewer_profile.email},
            )
        )

        # Notify company administrators linked to this organization
        notified_ids: set[UUID] = set()
        if org.owner_user_id:
            notified_ids.add(org.owner_user_id)
        linked_profiles = list(
            (
                await self._session.execute(
                    select(Profile).where(Profile.verified_organization_id == org.id)
                )
            )
            .scalars()
            .all()
        )
        for lp in linked_profiles:
            notified_ids.add(lp.id)

        for uid in notified_ids:
            self._session.add(
                Notification(
                    user_id=uid,
                    title=f"Company Verification Status: {decision_status.replace('_', ' ')}",
                    message=(
                        f"{org.name} verification status updated to {decision_status}. "
                        + (org.verification_review_notes or org.rejection_reason or "")
                    ).strip(),
                    type="verification",
                )
            )

        await self._session.commit()
        return await self.build_detail(org)
