"""Domain service for Career Passport management & unified Canonical Career Passport."""

from __future__ import annotations

import contextlib
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ProblemDetailError
from app.models.entities import CareerPassport, Education, Profile, Resume, StudentProfile
from app.repositories.career_passports import CareerPassportRepository
from app.repositories.profiles import ProfileRepository
from app.repositories.resumes import ResumeRepository
from app.repositories.student_profiles import StudentProfileRepository
from app.schemas.common import (
    CanonicalCareerPassportPatchRequest,
    CanonicalCareerPassportResponse,
    CanonicalResumeSummary,
    CareerPassportItemCreateRequest,
    CareerPassportResponse,
    EducationItemResponse,
)

_CATEGORIES = (
    "verified_achievements",
    "coursework",
    "certifications",
    "projects",
    "work_experience",
)


def build_canonical_student_text(
    student: StudentProfile | None,
    passport: CareerPassport | None,
    education_rows: list[Education] | None = None,
) -> str:
    """Build deterministic semantic profile string across all Career Passport modules."""
    parts: list[str] = []
    if student is not None:
        for val in (
            student.degree,
            student.branch,
            student.college_name,
            student.state,
            student.bio,
            student.career_goals,
        ):
            if val:
                parts.append(str(val))
        for list_attr in (
            student.skills,
            student.interests,
            student.preferred_roles,
            student.preferred_locations,
            student.preferred_industries,
            student.languages,
        ):
            if list_attr:
                parts.extend(str(item) for item in list_attr if item)
    for ed in education_rows or []:
        parts.append(f"{ed.degree} {ed.field_of_study} {ed.institution}")
    if passport is not None:
        for cat in _CATEGORIES:
            for item in getattr(passport, cat) or []:
                if isinstance(item, dict):
                    title = item.get("title") or item.get("role") or ""
                    desc = item.get("description") or item.get("company") or ""
                    if title or desc:
                        parts.append(f"{title} {desc}".strip())
    return " ".join(p.strip() for p in parts if p and p.strip())[:4000]


def compute_passport_completeness(
    profile: Profile | None,
    student: StudentProfile | None,
    passport: CareerPassport | None,
    education_rows: list[Education],
    resumes: list[Resume],
) -> tuple[int, list[str]]:
    checks: list[tuple[str, int, bool]] = [
        ("identity", 15, bool(profile and profile.full_name)),
        (
            "academic_profile",
            20,
            bool(student and student.college_name and student.degree and student.branch),
        ),
        ("skills", 15, bool(student and len(student.skills or []) >= 2)),
        (
            "career_goals_preferences",
            15,
            bool(
                student
                and (
                    student.career_goals
                    or student.bio
                    or (student.preferred_roles or [])
                    or (student.preferred_locations or [])
                    or (student.interests or [])
                )
            ),
        ),
        (
            "projects_or_experience",
            15,
            bool(
                passport
                and (len(passport.projects or []) > 0 or len(passport.work_experience or []) > 0)
            ),
        ),
        (
            "education_or_credentials",
            10,
            bool(
                len(education_rows) > 0
                or (
                    passport
                    and (
                        len(passport.certifications or []) > 0
                        or len(passport.coursework or []) > 0
                        or len(passport.verified_achievements or []) > 0
                    )
                )
            ),
        ),
        ("resume", 10, len(resumes) > 0),
    ]
    score = sum(weight for _name, weight, ok in checks if ok)
    missing = [name for name, _w, ok in checks if not ok]
    return score, missing


class CareerPassportService:
    """Business logic for public.career_passports and unified Canonical Career Passport."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        embedding_adapter: Any | None = None,
    ) -> None:
        self._session = session
        self._repo = CareerPassportRepository(session)
        self._student_repo = StudentProfileRepository(session)
        self._profile_repo = ProfileRepository(session)
        self._resume_repo = ResumeRepository(session)
        self._embedding_adapter = embedding_adapter

    async def _sync_embedding(self, user_id: UUID) -> None:
        from app.services.profiles import try_upsert_student_embedding

        student = await self._student_repo.get_by_user_id(user_id)
        passport = await self._repo.get_by_user_id(user_id)
        edu_rows = await self._student_repo.list_education_for_user(user_id)
        text_src = build_canonical_student_text(student, passport, edu_rows)
        if text_src:
            await try_upsert_student_embedding(
                self._session,
                user_id,
                text_src,
                embedding_adapter=self._embedding_adapter,
            )

    async def _ensure_student_and_passport(self, user_id: UUID) -> CareerPassport:
        """Ensure base profile, student profile, and career passport exist for item/passport ops."""
        passport = await self._repo.get_by_user_id(user_id)
        if passport is not None:
            return passport

        profile = await self._profile_repo.get_by_user_id(user_id)
        if profile is None and hasattr(self._profile_repo, "ensure_for_user"):
            profile = await self._profile_repo.ensure_for_user(user_id)
        if profile is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="Authenticated user profile does not exist.",
            )

        student = await self._student_repo.get_by_user_id(user_id)
        if student is None:
            if hasattr(self._student_repo, "ensure_for_user"):
                student = await self._student_repo.ensure_for_user(user_id)
            else:
                raise ProblemDetailError(
                    status_code=404,
                    problem_type="urn:problem:not_found",
                    title="Student Profile Not Found",
                    detail="Create a student profile before accessing Career Passport.",
                )

        passport = await self._repo.upsert_for_user(user_id)
        assert passport is not None
        return passport

    async def get_passport(self, user_id: UUID) -> CareerPassportResponse:
        had_passport = await self._repo.get_by_user_id(user_id) is not None
        passport = await self._ensure_student_and_passport(user_id)
        if not had_passport:
            await self._session.commit()
        return self._to_response(passport)

    async def get_canonical_passport(
        self, user_id: UUID, *, email: str | None = None
    ) -> CanonicalCareerPassportResponse:
        profile = await self._profile_repo.get_by_user_id(user_id)
        if profile is None and hasattr(self._profile_repo, "ensure_for_user"):
            profile = await self._profile_repo.ensure_for_user(user_id, email=email)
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

        student = await self._student_repo.get_by_user_id(user_id)
        edu_rows = await self._student_repo.list_education_for_user(user_id) if student else []
        passport = await self._repo.get_by_user_id(user_id) if student else None
        if student is not None and passport is None:
            passport = await self._repo.upsert_for_user(user_id)
            await self._session.commit()
        resumes = await self._resume_repo.list_for_user(user_id, limit=25)

        return self._build_canonical_response(profile, student, passport, edu_rows, resumes)

    async def patch_canonical_passport(
        self,
        user_id: UUID,
        payload: CanonicalCareerPassportPatchRequest,
        *,
        email: str | None = None,
    ) -> CanonicalCareerPassportResponse:
        fields = payload.model_fields_set
        profile = await self._profile_repo.get_by_user_id(user_id)
        if profile is None and hasattr(self._profile_repo, "ensure_for_user"):
            profile = await self._profile_repo.ensure_for_user(
                user_id,
                email=email,
                full_name=payload.full_name,
                preferred_language=payload.preferred_language or "en",
            )
        if profile is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Profile Not Found",
                detail="Authenticated user profile does not exist.",
            )

        if any(f in fields for f in ("full_name", "avatar_url", "preferred_language")):
            await self._profile_repo.update_by_user_id(
                user_id,
                full_name=payload.full_name if "full_name" in fields else None,
                avatar_url=payload.avatar_url if "avatar_url" in fields else None,
                preferred_language=(
                    payload.preferred_language if "preferred_language" in fields else None
                ),
            )

        student = await self._student_repo.get_by_user_id(user_id)
        student_fields = {
            "college_name",
            "degree",
            "branch",
            "graduation_year",
            "cgpa",
            "state",
            "bio",
            "current_academic_year",
            "active_backlogs",
            "experience_months",
            "citizenship",
            "skills",
            "preferred_locations",
            "open_to_relocate",
            "phone",
            "linkedin_url",
            "github_url",
            "portfolio_url",
            "interests",
            "career_goals",
            "preferred_roles",
            "preferred_industries",
            "languages",
        }
        passport_fields = {
            "projects",
            "certifications",
            "coursework",
            "verified_achievements",
            "work_experience",
        }

        if student is not None or (fields & (student_fields | passport_fields)):
            await self._student_repo.upsert_for_user(
                user_id,
                college_name=(
                    payload.college_name
                    if "college_name" in fields and payload.college_name
                    else (student.college_name if student else "Pending College Details")
                ),
                degree=(
                    payload.degree
                    if "degree" in fields and payload.degree
                    else (student.degree if student else "B.Tech")
                ),
                branch=(
                    payload.branch
                    if "branch" in fields and payload.branch
                    else (student.branch if student else "Computer Science")
                ),
                graduation_year=(
                    payload.graduation_year
                    if "graduation_year" in fields and payload.graduation_year is not None
                    else (student.graduation_year if student else 2027)
                ),
                cgpa=payload.cgpa if "cgpa" in fields else None,
                state=payload.state if "state" in fields else None,
                bio=payload.bio if "bio" in fields else None,
                current_academic_year=(
                    payload.current_academic_year if "current_academic_year" in fields else None
                ),
                active_backlogs=payload.active_backlogs if "active_backlogs" in fields else None,
                experience_months=(
                    payload.experience_months if "experience_months" in fields else None
                ),
                citizenship=payload.citizenship if "citizenship" in fields else None,
                skills=payload.skills if "skills" in fields else None,
                preferred_locations=(
                    payload.preferred_locations if "preferred_locations" in fields else None
                ),
                open_to_relocate=payload.open_to_relocate if "open_to_relocate" in fields else None,
                phone=payload.phone if "phone" in fields else None,
                linkedin_url=payload.linkedin_url if "linkedin_url" in fields else None,
                github_url=payload.github_url if "github_url" in fields else None,
                portfolio_url=payload.portfolio_url if "portfolio_url" in fields else None,
                interests=payload.interests if "interests" in fields else None,
                career_goals=payload.career_goals if "career_goals" in fields else None,
                preferred_roles=payload.preferred_roles if "preferred_roles" in fields else None,
                preferred_industries=(
                    payload.preferred_industries if "preferred_industries" in fields else None
                ),
                languages=payload.languages if "languages" in fields else None,
            )

        if fields & passport_fields:
            await self._repo.upsert_for_user(
                user_id,
                projects=self._ensure_ids(payload.projects) if "projects" in fields else None,
                certifications=(
                    self._ensure_ids(payload.certifications) if "certifications" in fields else None
                ),
                coursework=self._ensure_ids(payload.coursework) if "coursework" in fields else None,
                verified_achievements=(
                    self._ensure_ids(payload.verified_achievements)
                    if "verified_achievements" in fields
                    else None
                ),
                work_experience=(
                    self._ensure_ids(payload.work_experience)
                    if "work_experience" in fields
                    else None
                ),
            )

        await self._sync_embedding(user_id)
        refreshed_profile = await self._profile_repo.get_by_user_id(user_id)
        assert refreshed_profile is not None
        refreshed_student = await self._student_repo.get_by_user_id(user_id)
        if payload.complete_onboarding is True:
            if (
                refreshed_student is None
                or not (refreshed_student.college_name or "").strip()
                or refreshed_student.college_name.strip() == "Pending College Details"
                or not (refreshed_student.degree or "").strip()
                or not (refreshed_student.branch or "").strip()
            ):
                raise ProblemDetailError(
                    status_code=422,
                    problem_type="urn:problem:validation_failed",
                    title="Incomplete Onboarding Details",
                    detail="Valid college name, degree, branch, and graduation year are required to complete onboarding.",
                )
            refreshed_profile.onboarding_completed = True
            if getattr(refreshed_profile, "onboarding_completed_at", None) is None:
                refreshed_profile.onboarding_completed_at = datetime.now(UTC)

        if refreshed_student is not None:
            from app.services.institution_matching import sync_student_institution_affiliation

            await sync_student_institution_affiliation(
                self._session,
                user_id=user_id,
                student=refreshed_student,
                email=getattr(refreshed_profile, "email", email),
                consent_granted=(
                    payload.university_consent_granted
                    if "university_consent_granted" in fields
                    else None
                ),
                consent_scope=(
                    payload.university_consent_scope
                    if "university_consent_scope" in fields
                    else None
                ),
            )
        refreshed_edu = (
            await self._student_repo.list_education_for_user(user_id) if refreshed_student else []
        )
        refreshed_passport = await self._repo.get_by_user_id(user_id) if refreshed_student else None
        if refreshed_student is not None and refreshed_passport is None:
            refreshed_passport = await self._repo.upsert_for_user(user_id)
        resumes = await self._resume_repo.list_for_user(user_id, limit=25)
        canonical_res = self._build_canonical_response(
            refreshed_profile, refreshed_student, refreshed_passport, refreshed_edu, resumes
        )
        from app.services.automation_outbox import enqueue_outbox_event

        await enqueue_outbox_event(
            self._session,
            event_type="user.profile.updated",
            aggregate_type="user",
            aggregate_id=user_id,
            user_id=user_id,
            idempotency_key=f"wf02:passport_patch:{user_id}:{int(datetime.now(UTC).timestamp())}",
            payload={
                "userId": str(user_id),
                "completenessScore": canonical_res.completeness_score,
                "missingSections": list(canonical_res.missing_sections),
            },
        )
        if canonical_res.completeness_score >= 80:
            await enqueue_outbox_event(
                self._session,
                event_type="career_passport.completed",
                aggregate_type="user",
                aggregate_id=user_id,
                user_id=user_id,
                idempotency_key=f"wf02:cp_complete:{user_id}",
                payload={
                    "userId": str(user_id),
                    "completenessScore": canonical_res.completeness_score,
                },
            )
        await self._session.commit()
        return canonical_res

    async def add_item(
        self, user_id: UUID, payload: CareerPassportItemCreateRequest
    ) -> CareerPassportResponse:
        passport = await self._ensure_student_and_passport(user_id)

        item_entry: dict[str, Any] = {**payload.data, "id": str(uuid4())}
        current_items: list[Any] = list(getattr(passport, payload.category) or [])
        current_items.append(item_entry)

        updated = await self._repo.upsert_for_user(user_id, **{payload.category: current_items})
        assert updated is not None
        await self._sync_embedding(user_id)
        await self._session.commit()
        return self._to_response(updated)

    async def delete_item(self, user_id: UUID, item_id: str) -> CareerPassportResponse:
        passport = await self._repo.get_by_user_id(user_id)
        if passport is None:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Career Passport Not Found",
                detail="Career Passport does not exist for this user.",
            )

        removed = False
        updates: dict[str, list[Any]] = {}
        for category in _CATEGORIES:
            items = list(getattr(passport, category) or [])
            filtered = [
                item for item in items if not (isinstance(item, dict) and item.get("id") == item_id)
            ]
            if len(filtered) != len(items):
                removed = True
                updates[category] = filtered

        if not removed:
            raise ProblemDetailError(
                status_code=404,
                problem_type="urn:problem:not_found",
                title="Career Passport Item Not Found",
                detail="Requested Career Passport item was not found.",
            )

        updated = await self._repo.upsert_for_user(user_id, **updates)
        assert updated is not None
        await self._sync_embedding(user_id)
        await self._session.commit()
        return self._to_response(updated)

    @staticmethod
    def _ensure_ids(items: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for entry in items or []:
            if isinstance(entry, dict):
                normalized.append({**entry, "id": str(entry.get("id") or uuid4())})
        return normalized

    @classmethod
    def _build_canonical_response(
        cls,
        profile: Profile,
        student: StudentProfile | None,
        passport: CareerPassport | None,
        edu_rows: list[Education],
        resumes: list[Resume],
    ) -> CanonicalCareerPassportResponse:
        from app.services.profiles import StudentProfileService

        score, missing = compute_passport_completeness(
            profile, student, passport, edu_rows, resumes
        )
        return CanonicalCareerPassportResponse(
            user_id=profile.id,
            email=profile.email,
            full_name=profile.full_name,
            avatar_url=profile.avatar_url,
            preferred_language=profile.preferred_language or "en",
            user_role=profile.user_role or "student",
            onboarding_completed=bool(getattr(profile, "onboarding_completed", False)),
            onboarding_completed_at=getattr(profile, "onboarding_completed_at", None),
            student_profile=StudentProfileService._to_response(student) if student else None,
            education=[
                EducationItemResponse(
                    id=ed.id,
                    institution=ed.institution,
                    degree=ed.degree,
                    field_of_study=ed.field_of_study,
                    start_year=ed.start_year,
                    end_year=ed.end_year,
                    score=ed.score,
                )
                for ed in edu_rows
            ],
            career_passport=cls._to_response(passport) if passport else None,
            resumes=[
                CanonicalResumeSummary(
                    id=r.id,
                    title=r.title,
                    updated_at=r.updated_at or r.created_at,
                )
                for r in resumes
            ],
            completeness_score=score,
            missing_sections=missing,
        )

    @staticmethod
    def _to_response(passport: CareerPassport) -> CareerPassportResponse:
        return CareerPassportResponse(
            id=passport.id,
            student_id=passport.student_id,
            verified_achievements=list(passport.verified_achievements or []),
            coursework=list(passport.coursework or []),
            certifications=list(passport.certifications or []),
            projects=list(passport.projects or []),
            work_experience=list(getattr(passport, "work_experience", None) or []),
            last_updated=passport.last_updated,
        )
