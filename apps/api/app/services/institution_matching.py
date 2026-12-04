"""Institution matching & consent-backed student affiliation helpers."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    StudentInstitutionAffiliation,
    StudentProfile,
    UniversityInstitution,
)


def normalize_institution_text(value: str | None) -> str:
    """Normalize institution or college names for deterministic matching."""
    cleaned = "".join(ch.lower() if ch.isalnum() or ch.isspace() else " " for ch in (value or ""))
    return " ".join(cleaned.split())


def institution_matches_college(
    college_name: str | None,
    institution: UniversityInstitution | SimpleNamespace | str | None,
) -> bool:
    """Return True if a student's declared college matches an institution name, short name, or aliases."""
    col = normalize_institution_text(college_name)
    if len(col) < 3:
        return False

    if isinstance(institution, str):
        uni = normalize_institution_text(institution)
        if len(uni) < 3:
            return False
        return uni in col or col in uni

    if institution is None:
        return False

    candidates: list[str] = [institution.name]
    if institution.short_name:
        candidates.append(institution.short_name)
    candidates.extend(institution.aliases or [])

    for cand in candidates:
        norm = normalize_institution_text(cand)
        if len(norm) >= 3 and (norm in col or col in norm):
            return True
    return False


async def resolve_institution_for_student(
    session: AsyncSession,
    *,
    email: str | None,
    college_name: str | None,
) -> tuple[UniversityInstitution | None, str, str | None]:
    """Resolve matching UniversityInstitution and affiliation status from email domain or college name."""
    domain: str | None = None
    if email and "@" in email:
        domain = email.strip().lower().split("@", 1)[1] or None

    if not hasattr(session, "execute"):
        return None, "self_declared", domain

    try:
        institutions = list((await session.execute(select(UniversityInstitution))).scalars().all())
    except Exception:  # noqa: BLE001
        return None, "self_declared", domain

    if domain:
        for inst in institutions:
            if inst.domain.strip().lower() == domain:
                return inst, "domain_matched", domain

    for inst in institutions:
        if institution_matches_college(college_name, inst):
            return inst, "self_declared", domain

    return None, "self_declared", domain


async def sync_student_institution_affiliation(
    session: AsyncSession,
    *,
    user_id: UUID,
    student: StudentProfile,
    email: str | None,
    consent_granted: bool | None = None,
    consent_scope: str | None = None,
) -> StudentInstitutionAffiliation | None:
    """Idempotently sync student_institution_affiliations without fabricating consent."""
    if not hasattr(session, "execute") or not hasattr(session, "get_bind"):
        return None

    bind = session.get_bind()
    if bind is None:
        return None

    inst, affil_status, email_domain = await resolve_institution_for_student(
        session,
        email=email,
        college_name=student.college_name,
    )

    existing = (
        await session.execute(
            select(StudentInstitutionAffiliation).where(
                StudentInstitutionAffiliation.user_id == user_id
            )
        )
    ).scalar_one_or_none()

    resolved_consent = (
        consent_granted
        if consent_granted is not None
        else (existing.consent_granted if existing is not None else False)
    )
    if resolved_consent:
        resolved_scope = (
            consent_scope
            if consent_scope in ("academic_only", "academic_and_applications")
            else (
                existing.consent_scope
                if existing is not None
                and existing.consent_scope in ("academic_only", "academic_and_applications")
                else "academic_and_applications"
            )
        )
    else:
        resolved_scope = "none"

    now = datetime.now(UTC)
    values: dict[str, Any] = {
        "student_profile_id": student.id,
        "user_id": user_id,
        "institution_id": inst.id if inst else None,
        "declared_college_name": student.college_name,
        "institutional_email_domain": email_domain,
        "affiliation_status": (
            existing.affiliation_status
            if existing is not None and existing.affiliation_status == "institution_verified"
            else affil_status
        ),
        "consent_granted": resolved_consent,
        "consent_scope": resolved_scope,
        "consent_updated_at": (
            now
            if consent_granted is not None or consent_scope is not None
            else (existing.consent_updated_at if existing is not None else None)
        ),
    }

    stmt = (
        pg_insert(StudentInstitutionAffiliation)
        .values(**values)
        .on_conflict_do_update(
            index_elements=["user_id"],
            set_={
                "student_profile_id": values["student_profile_id"],
                "institution_id": values["institution_id"],
                "declared_college_name": values["declared_college_name"],
                "institutional_email_domain": values["institutional_email_domain"],
                "affiliation_status": values["affiliation_status"],
                "consent_granted": values["consent_granted"],
                "consent_scope": values["consent_scope"],
                "consent_updated_at": values["consent_updated_at"],
            },
        )
        .returning(StudentInstitutionAffiliation)
    )
    return (await session.execute(stmt)).scalar_one()
