"""Domain services for user profiles, student academic profiles & education records."""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ProblemDetailError
from app.core.security import AuthenticatedUser
from app.models.entities import (
    Education,
    Organization,
    Profile,
    RoleUpgradeRequest,
    StudentEmbedding,
    StudentProfile,
    UniversityAdminMembership,
    UniversityInstitution,
)
from app.repositories.profiles import ProfileRepository
from app.repositories.student_profiles import StudentProfileRepository
from app.schemas.common import (
    EducationCreateRequest,
    EducationItemResponse,
    ProfileResponse,
    ProfileUpdateRequest,
    RoleUpgradeRequestCreate,
    RoleUpgradeRequestResponse,
    StudentProfileResponse,
    StudentProfileUpsertRequest,
)

logger = logging.getLogger("opportunity_os.profiles")

_CONSUMER_EMAIL_DOMAINS = frozenset(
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
_ACADEMIC_DOMAIN_SUFFIXES = (".ac.in", ".edu.in", ".edu", ".res.in", ".ernet.in")


_STUDENT_EMBEDDING_ADAPTER: Any | None = None


def _get_student_embedding_adapter() -> Any:
    global _STUDENT_EMBEDDING_ADAPTER
    if _STUDENT_EMBEDDING_ADAPTER is None:
        from app.ml.embeddings import CanonicalEmbeddingAdapter

        _STUDENT_EMBEDDING_ADAPTER = CanonicalEmbeddingAdapter(
            cpu_threads=settings.TORCH_NUM_THREADS,
            allow_subprocess_bridge=(not settings.is_production),
        )
    return _STUDENT_EMBEDDING_ADAPTER


async def try_upsert_student_embedding(
    session: AsyncSession,
    user_id: UUID,
    text_source: str,
    *,
    embedding_adapter: Any | None = None,
) -> bool:
    """Compute and persist 384-dim MiniLM student embedding non-fatally when backend is available."""
    cleaned = " ".join((text_source or "").split())[:4000]
    if len(cleaned) < 5:
        return False
    adapter = embedding_adapter or _get_student_embedding_adapter()
    try:
        vector, model_id, _ = await asyncio.wait_for(
            asyncio.to_thread(adapter.embed_one, cleaned),
            timeout=3.5,
        )
        digest = hashlib.sha256(cleaned.encode("utf-8")).hexdigest()
        async with session.begin_nested():
            stmt = (
                pg_insert(StudentEmbedding)
                .values(
                    user_id=user_id,
                    embedding_minilm_384=vector,
                    content_hash=digest,
                    embedding_model_id=model_id,
                )
                .on_conflict_do_update(
                    index_elements=["user_id"],
                    set_={
                        "embedding_minilm_384": vector,
                        "content_hash": digest,
                        "embedding_model_id": model_id,
                        "updated_at": func.now(),
                    },
                )
            )
            await session.execute(stmt)
        return True
    except Exception as exc:  # noqa: BLE001
        logger.debug("Student embedding update skipped (%s).", type(exc).__name__)
        return False


class ProfileService:
    """Business logic for public.profiles and verified workspace role transitions."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repo = ProfileRepository(session)

    async def get_profile(self, current_user: AuthenticatedUser) -> ProfileResponse:
        profile = await self._repo.get_by_user_id(current_user.user_id)
        if profile is None and hasattr(self._repo, "ensure_for_user"):
            profile = await self._repo.ensure_for_user(
                current_user.user_id, email=current_user.email
            )
            if profile is not None:
                with contextlib.suppress(Exception):
                    await self._session.commit()
        if profile is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="Authenticated user profile does not exist.",
            )
        if getattr(profile, "welcome_sent_at", None) is None:
            from app.services.automation_outbox import enqueue_outbox_event

            await enqueue_outbox_event(
                self._session,
                event_type="user.first_login",
                aggregate_type="user",
                aggregate_id=profile.id,
                user_id=profile.id,
                idempotency_key=f"wf01:first_login:{profile.id}",
                payload={
                    "userId": str(profile.id),
                    "preferredLanguage": profile.preferred_language or "en",
                    "userRole": profile.user_role or "student",
                },
            )
            with contextlib.suppress(Exception):
                await self._session.commit()
        org_name, org_status = await self._resolve_org_summary(profile)
        return self._to_response(
            profile,
            current_user.supabase_role,
            org_name=org_name,
            org_status=org_status,
        )

    async def update_profile(
        self, current_user: AuthenticatedUser, payload: ProfileUpdateRequest
    ) -> ProfileResponse:
        if hasattr(self._repo, "ensure_for_user"):
            await self._repo.ensure_for_user(
                current_user.user_id,
                email=current_user.email,
                full_name=payload.full_name,
                preferred_language=payload.preferred_language,
                user_role="student",
            )

        existing = await self._repo.get_by_user_id(current_user.user_id)
        if existing is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="Authenticated user profile does not exist.",
            )

        requested_role = payload.user_role
        if requested_role is not None and requested_role != (existing.user_role or "student"):
            if requested_role == "student":
                pass
            elif requested_role == "company":
                if (
                    getattr(existing, "role_verification_status", "verified") != "verified"
                    or getattr(existing, "verified_organization_id", None) is None
                ):
                    raise ProblemDetailError(
                        status_code=403,
                        problem_type="urn:problem:role_verification_required",
                        title="Verified Corporate Recruiter Status Required",
                        detail=(
                            "Self-elevation to 'company' via profile update is disabled. "
                            "Submit corporate work email or invite verification via POST /api/v1/users/me/role-request."
                        ),
                    )
            elif requested_role == "university" and (
                getattr(existing, "role_verification_status", "verified") != "verified"
                or not getattr(existing, "verified_university_name", None)
            ):
                raise ProblemDetailError(
                    status_code=403,
                    problem_type="urn:problem:role_verification_required",
                    title="Verified University Authority Required",
                    detail=(
                        "Self-elevation to 'university' via profile update is disabled. "
                        "Submit an accredited institutional (.ac.in/.edu.in/.edu) verification via POST /api/v1/users/me/role-request."
                    ),
                )

        profile = await self._repo.update_by_user_id(
            current_user.user_id,
            full_name=payload.full_name,
            avatar_url=payload.avatar_url,
            preferred_language=payload.preferred_language,
            user_role=requested_role,
        )
        assert profile is not None
        await self._session.commit()
        org_name, org_status = await self._resolve_org_summary(profile)
        return self._to_response(
            profile,
            current_user.supabase_role,
            org_name=org_name,
            org_status=org_status,
        )

    async def request_role_upgrade(
        self, current_user: AuthenticatedUser, payload: RoleUpgradeRequestCreate
    ) -> RoleUpgradeRequestResponse:
        if hasattr(self._repo, "ensure_for_user"):
            await self._repo.ensure_for_user(current_user.user_id, email=current_user.email)
        profile = await self._repo.get_by_user_id(current_user.user_id)
        if profile is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="Authenticated user profile does not exist.",
            )

        work_email = payload.work_email.strip().lower()
        if "@" not in work_email:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:validation_failed",
                title="Invalid Work Email",
                detail="Provide a valid organizational email address.",
            )
        domain = work_email.split("@", 1)[1]
        invite_ok = bool(
            settings.PORTAL_INVITE_CODE.strip()
            and payload.invite_code
            and payload.invite_code.strip() == settings.PORTAL_INVITE_CODE.strip()
        )
        if domain in _CONSUMER_EMAIL_DOMAINS and not invite_ok:
            raise ProblemDetailError(
                status_code=422,
                problem_type="urn:problem:institutional_email_required",
                title="Institutional or Corporate Domain Required",
                detail=f"Public consumer domain '{domain}' cannot verify a {payload.requested_role} workspace.",
            )

        email_matches_verified_identity = bool(
            current_user.email and current_user.email.strip().lower() == work_email
        )
        approved = False
        now = datetime.now(UTC)
        if payload.requested_role == "university":
            is_acad = any(domain.endswith(sfx) for sfx in _ACADEMIC_DOMAIN_SUFFIXES)
            approved = invite_ok or (is_acad and email_matches_verified_identity)
            if approved:
                inst = (
                    await self._session.execute(
                        select(UniversityInstitution).where(UniversityInstitution.domain == domain)
                    )
                ).scalar_one_or_none()
                profile.user_role = "university"
                profile.role_verification_status = "verified"
                profile.verified_university_name = (
                    inst.name if inst is not None else payload.organization_name.strip()
                )
                if (
                    inst is not None
                    and hasattr(self._session, "get_bind")
                    and self._session.get_bind() is not None
                ):
                    existing_mem = (
                        await self._session.execute(
                            select(UniversityAdminMembership).where(
                                UniversityAdminMembership.user_id == current_user.user_id
                            )
                        )
                    ).scalar_one_or_none()
                    if existing_mem is None:
                        self._session.add(
                            UniversityAdminMembership(
                                user_id=current_user.user_id,
                                institution_id=inst.id,
                                admin_role="UNIVERSITY_ADMIN",
                                is_active=True,
                                authorized_email=work_email,
                            )
                        )
        elif payload.requested_role == "company":
            # Workspace role access is distinct from verified internship publishing.
            # New organizations start as NOT_SUBMITTED (is_verified=False) until reviewed.
            is_corp = domain not in _CONSUMER_EMAIL_DOMAINS and "." in domain
            approved = invite_ok or (is_corp and email_matches_verified_identity)
            if approved:
                org = (
                    await self._session.execute(
                        select(Organization).where(Organization.domain == domain)
                    )
                ).scalar_one_or_none()
                if org is None:
                    org = Organization(
                        name=payload.organization_name.strip(),
                        domain=domain,
                        official_domain=domain,
                        is_verified=False,
                        verification_status="NOT_SUBMITTED",
                        authorized_rep_email=work_email,
                        owner_user_id=current_user.user_id,
                    )
                    self._session.add(org)
                    await self._session.flush()
                    await self._session.refresh(org)
                elif getattr(org, "owner_user_id", None) not in (None, current_user.user_id):
                    approved = False
                if approved and org is not None:
                    profile.user_role = "company"
                    profile.role_verification_status = "verified"
                    profile.verified_organization_id = org.id

        req_row = RoleUpgradeRequest(
            user_id=current_user.user_id,
            requested_role=payload.requested_role,
            organization_name=payload.organization_name.strip(),
            work_email=work_email,
            verification_evidence=payload.verification_evidence,
            status="approved" if approved else "pending",
            reviewed_by=current_user.user_id if approved else None,
            reviewed_at=now if approved else None,
        )
        self._session.add(req_row)
        await self._session.commit()
        await self._session.refresh(req_row)
        return RoleUpgradeRequestResponse(
            id=req_row.id,
            user_id=req_row.user_id,
            requested_role=req_row.requested_role,
            organization_name=req_row.organization_name,
            work_email=req_row.work_email,
            verification_evidence=req_row.verification_evidence,
            status=req_row.status,
            reviewed_at=req_row.reviewed_at,
            created_at=req_row.created_at,
        )

    async def list_role_upgrade_requests(self, user_id: UUID) -> list[RoleUpgradeRequestResponse]:
        rows = list(
            (
                await self._session.execute(
                    select(RoleUpgradeRequest)
                    .where(RoleUpgradeRequest.user_id == user_id)
                    .order_by(RoleUpgradeRequest.created_at.desc())
                )
            )
            .scalars()
            .all()
        )
        return [
            RoleUpgradeRequestResponse(
                id=r.id,
                user_id=r.user_id,
                requested_role=r.requested_role,
                organization_name=r.organization_name,
                work_email=r.work_email,
                verification_evidence=r.verification_evidence,
                status=r.status,
                reviewed_at=r.reviewed_at,
                created_at=r.created_at,
            )
            for r in rows
        ]

    async def _resolve_org_summary(self, profile: Profile) -> tuple[str | None, str | None]:
        org_id = getattr(profile, "verified_organization_id", None)
        if org_id is None or not hasattr(self._session, "execute"):
            return None, None
        try:
            org = (
                await self._session.execute(select(Organization).where(Organization.id == org_id))
            ).scalar_one_or_none()
        except Exception:  # noqa: BLE001
            return None, None
        if org is None:
            return None, None
        return org.name, getattr(org, "verification_status", None)

    @staticmethod
    def _to_response(
        profile: Profile,
        supabase_role: str,
        *,
        org_name: str | None = None,
        org_status: str | None = None,
    ) -> ProfileResponse:
        return ProfileResponse(
            user_id=profile.id,
            email=profile.email,
            full_name=profile.full_name,
            avatar_url=profile.avatar_url,
            preferred_language=profile.preferred_language or "en",
            user_role=profile.user_role or "student",
            role_verification_status=getattr(profile, "role_verification_status", "verified")
            or "verified",
            verified_organization_id=getattr(profile, "verified_organization_id", None),
            verified_organization_name=org_name,
            company_verification_status=org_status,
            verified_university_name=getattr(profile, "verified_university_name", None),
            onboarding_completed=bool(getattr(profile, "onboarding_completed", False)),
            onboarding_completed_at=getattr(profile, "onboarding_completed_at", None),
            supabase_role=supabase_role,
        )


class StudentProfileService:
    """Business logic for public.student_profiles and public.education."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        embedding_adapter: Any | None = None,
    ) -> None:
        self._session = session
        self._repo = StudentProfileRepository(session)
        self._profile_repo = ProfileRepository(session)
        self._embedding_adapter = embedding_adapter

    async def get_student_profile(self, user_id: UUID) -> StudentProfileResponse:
        student = await self._repo.get_by_user_id(user_id)
        if student is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Student Profile Not Found",
                detail="Student academic profile has not been created yet.",
            )
        return self._to_response(student)

    async def upsert_student_profile(
        self,
        user_id: UUID,
        payload: StudentProfileUpsertRequest,
        *,
        email: str | None = None,
    ) -> StudentProfileResponse:
        parent_profile = await self._profile_repo.get_by_user_id(user_id)
        if parent_profile is None and hasattr(self._profile_repo, "ensure_for_user"):
            parent_profile = await self._profile_repo.ensure_for_user(user_id, email=email)
        if parent_profile is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="Base user profile must exist before creating a student profile.",
            )
        await self._repo.upsert_for_user(
            user_id,
            college_name=payload.college_name,
            degree=payload.degree,
            branch=payload.branch,
            graduation_year=payload.graduation_year,
            cgpa=payload.cgpa,
            state=payload.state,
            bio=payload.bio,
            current_academic_year=payload.current_academic_year,
            active_backlogs=payload.active_backlogs,
            experience_months=payload.experience_months,
            citizenship=payload.citizenship,
            skills=payload.skills,
            preferred_locations=payload.preferred_locations,
            open_to_relocate=payload.open_to_relocate,
            phone=payload.phone,
            linkedin_url=payload.linkedin_url,
            github_url=payload.github_url,
            portfolio_url=payload.portfolio_url,
            interests=payload.interests,
            career_goals=payload.career_goals,
            preferred_roles=payload.preferred_roles,
            preferred_industries=payload.preferred_industries,
            languages=payload.languages,
        )
        from app.repositories.career_passports import CareerPassportRepository
        from app.services.career_passports import build_canonical_student_text

        refreshed_student = await self._repo.get_by_user_id(user_id)
        if (
            refreshed_student is not None
            and refreshed_student.college_name.strip()
            and refreshed_student.college_name.strip() != "Pending College Details"
            and refreshed_student.degree.strip()
            and refreshed_student.branch.strip()
        ):
            parent_profile.onboarding_completed = True
            if getattr(parent_profile, "onboarding_completed_at", None) is None:
                parent_profile.onboarding_completed_at = datetime.now(UTC)
            from app.services.institution_matching import sync_student_institution_affiliation

            await sync_student_institution_affiliation(
                self._session,
                user_id=user_id,
                student=refreshed_student,
                email=getattr(parent_profile, "email", email),
            )
        passport = await CareerPassportRepository(self._session).get_by_user_id(user_id)
        edu_rows = await self._repo.list_education_for_user(user_id)
        stu_text = build_canonical_student_text(refreshed_student, passport, edu_rows)
        await try_upsert_student_embedding(
            self._session,
            user_id,
            stu_text,
            embedding_adapter=self._embedding_adapter,
        )
        from app.services.automation_outbox import enqueue_outbox_event

        await enqueue_outbox_event(
            self._session,
            event_type="onboarding.completed",
            aggregate_type="user",
            aggregate_id=user_id,
            user_id=user_id,
            idempotency_key=f"wf01:onboarding:{user_id}",
            payload={
                "userId": str(user_id),
                "degree": payload.degree,
                "branch": payload.branch,
                "graduationYear": payload.graduation_year,
            },
        )
        await enqueue_outbox_event(
            self._session,
            event_type="user.profile.updated",
            aggregate_type="user",
            aggregate_id=user_id,
            user_id=user_id,
            idempotency_key=f"wf02:profile_updated:{user_id}:{int(datetime.now(UTC).timestamp())}",
            payload={"userId": str(user_id), "skillsCount": len(payload.skills or [])},
        )
        await self._session.commit()
        refreshed = await self._repo.get_by_user_id(user_id)
        assert refreshed is not None
        return self._to_response(refreshed)

    async def list_education(self, user_id: UUID) -> list[EducationItemResponse]:
        rows = await self._repo.list_education_for_user(user_id)
        return [self._edu_to_response(ed) for ed in rows]

    async def add_education(
        self, user_id: UUID, payload: EducationCreateRequest
    ) -> EducationItemResponse:
        if await self._repo.get_by_user_id(user_id) is None and hasattr(
            self._repo, "ensure_for_user"
        ):
            parent_profile = await self._profile_repo.get_by_user_id(user_id)
            if parent_profile is None and hasattr(self._profile_repo, "ensure_for_user"):
                parent_profile = await self._profile_repo.ensure_for_user(user_id)
            if parent_profile is not None:
                await self._repo.ensure_for_user(user_id)

        created = await self._repo.add_education_for_user(
            user_id,
            institution=payload.institution,
            degree=payload.degree,
            field_of_study=payload.field_of_study,
            start_year=payload.start_year,
            end_year=payload.end_year,
            score=payload.score,
        )
        if created is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Student Profile Not Found",
                detail="Create your student profile before adding education records.",
            )
        from app.repositories.career_passports import CareerPassportRepository
        from app.services.career_passports import build_canonical_student_text

        student = await self._repo.get_by_user_id(user_id)
        passport = await CareerPassportRepository(self._session).get_by_user_id(user_id)
        edu_rows = await self._repo.list_education_for_user(user_id)
        await try_upsert_student_embedding(
            self._session,
            user_id,
            build_canonical_student_text(student, passport, edu_rows),
            embedding_adapter=self._embedding_adapter,
        )
        await self._session.commit()
        return self._edu_to_response(created)

    async def delete_education(self, user_id: UUID, education_id: UUID) -> None:
        deleted = await self._repo.delete_education_for_user(user_id, education_id)
        if not deleted:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Education Record Not Found",
                detail="Requested education record does not exist.",
            )
        from app.repositories.career_passports import CareerPassportRepository
        from app.services.career_passports import build_canonical_student_text

        student = await self._repo.get_by_user_id(user_id)
        passport = await CareerPassportRepository(self._session).get_by_user_id(user_id)
        edu_rows = await self._repo.list_education_for_user(user_id)
        await try_upsert_student_embedding(
            self._session,
            user_id,
            build_canonical_student_text(student, passport, edu_rows),
            embedding_adapter=self._embedding_adapter,
        )
        await self._session.commit()

    @staticmethod
    def _edu_to_response(ed: Education) -> EducationItemResponse:
        return EducationItemResponse(
            id=ed.id,
            institution=ed.institution,
            degree=ed.degree,
            field_of_study=ed.field_of_study,
            start_year=ed.start_year,
            end_year=ed.end_year,
            score=ed.score,
        )

    @classmethod
    def _to_response(cls, student: StudentProfile) -> StudentProfileResponse:
        return StudentProfileResponse(
            id=student.id,
            user_id=student.user_id,
            college_name=student.college_name,
            degree=student.degree,
            branch=student.branch,
            graduation_year=student.graduation_year,
            cgpa=student.cgpa,
            state=student.state,
            bio=student.bio,
            current_academic_year=student.current_academic_year,
            active_backlogs=student.active_backlogs if student.active_backlogs is not None else 0,
            experience_months=(
                student.experience_months if student.experience_months is not None else 0
            ),
            citizenship=student.citizenship,
            skills=list(student.skills or []),
            preferred_locations=list(student.preferred_locations or []),
            open_to_relocate=(
                True if student.open_to_relocate is None else bool(student.open_to_relocate)
            ),
            phone=getattr(student, "phone", None),
            linkedin_url=getattr(student, "linkedin_url", None),
            github_url=getattr(student, "github_url", None),
            portfolio_url=getattr(student, "portfolio_url", None),
            interests=list(getattr(student, "interests", None) or []),
            career_goals=getattr(student, "career_goals", None),
            preferred_roles=list(getattr(student, "preferred_roles", None) or []),
            preferred_industries=list(getattr(student, "preferred_industries", None) or []),
            languages=list(getattr(student, "languages", None) or []),
            education=[cls._edu_to_response(ed) for ed in student.education_records],
        )
