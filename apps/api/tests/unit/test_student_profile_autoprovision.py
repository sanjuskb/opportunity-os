"""Unit tests ensuring Career Passport, Education & Resume generation auto-provision student profiles cleanly."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest

from app.core.errors import ProblemDetailError
from app.schemas.common import (
    CareerPassportItemCreateRequest,
    EducationCreateRequest,
)
from app.services.career_passports import CareerPassportService
from app.services.profiles import StudentProfileService
from app.services.resumes import ResumeService


class _FakeScalarResult:
    def scalar_one_or_none(self) -> None:
        return None

    def scalars(self) -> _FakeScalarResult:
        return self

    def all(self) -> list[object]:
        return []


class _FakeSession:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1

    async def flush(self) -> None:
        return None

    async def execute(self, *_args: object, **_kwargs: object) -> _FakeScalarResult:
        return _FakeScalarResult()


class _FakeProfileRepo:
    def __init__(self, profiles: set[UUID]) -> None:
        self.profiles = profiles

    async def get_by_user_id(self, user_id: UUID) -> SimpleNamespace | None:
        if user_id not in self.profiles:
            return None
        return SimpleNamespace(id=user_id, email="student@bvrit.ac.in", full_name="Sanjay")


class _FakeStudentRepo:
    def __init__(self) -> None:
        self.students: dict[UUID, SimpleNamespace] = {}
        self.education: dict[UUID, list[SimpleNamespace]] = {}

    async def get_by_user_id(self, user_id: UUID) -> SimpleNamespace | None:
        return self.students.get(user_id)

    async def ensure_for_user(self, user_id: UUID) -> SimpleNamespace:
        existing = self.students.get(user_id)
        if existing is not None:
            return existing
        created = SimpleNamespace(
            id=uuid4(),
            user_id=user_id,
            college_name="Pending College Details",
            degree="B.Tech",
            branch="Computer Science",
            graduation_year=2027,
            cgpa=None,
            skills=[],
            preferred_locations=[],
            preferred_roles=[],
            languages=[],
            career_goals=None,
            phone=None,
            linkedin_url=None,
            github_url=None,
            portfolio_url=None,
            bio=None,
            state=None,
            current_academic_year=None,
            active_backlogs=0,
            experience_months=0,
            citizenship="IN",
            open_to_relocate=True,
            interests=[],
            preferred_industries=[],
        )
        self.students[user_id] = created
        return created

    async def upsert_for_user(self, user_id: UUID, **kwargs: object) -> SimpleNamespace:
        record = await self.ensure_for_user(user_id)
        for key, value in kwargs.items():
            if value is not None:
                setattr(record, key, value)
        return record

    async def list_education_for_user(self, user_id: UUID) -> list[SimpleNamespace]:
        return list(self.education.get(user_id, []))

    async def add_education_for_user(
        self,
        user_id: UUID,
        *,
        institution: str,
        degree: str,
        field_of_study: str,
        start_year: int,
        end_year: int | None = None,
        score: str | None = None,
    ) -> SimpleNamespace | None:
        if user_id not in self.students:
            return None
        row = SimpleNamespace(
            id=uuid4(),
            student_id=self.students[user_id].id,
            institution=institution,
            degree=degree,
            field_of_study=field_of_study,
            start_year=start_year,
            end_year=end_year,
            score=score,
        )
        self.education.setdefault(user_id, []).append(row)
        return row


class _FakePassportRepo:
    def __init__(self) -> None:
        self.passports: dict[UUID, SimpleNamespace] = {}

    async def get_by_user_id(self, user_id: UUID) -> SimpleNamespace | None:
        return self.passports.get(user_id)

    async def upsert_for_user(self, user_id: UUID, **kwargs: object) -> SimpleNamespace:
        record = self.passports.get(user_id)
        if record is None:
            record = SimpleNamespace(
                id=uuid4(),
                student_id=uuid4(),
                user_id=user_id,
                projects=[],
                certifications=[],
                coursework=[],
                verified_achievements=[],
                work_experience=[],
                digilocker_verified=False,
                university_verified=False,
                completeness_score=35,
                last_updated=None,
            )
            self.passports[user_id] = record
        for key, value in kwargs.items():
            setattr(record, key, value)
        return record


def test_career_passport_add_item_autoprovisions_student_profile_and_passport() -> None:
    user_id = uuid4()
    session = _FakeSession()
    svc = CareerPassportService(session)  # type: ignore[arg-type]
    svc._profile_repo = _FakeProfileRepo({user_id})  # type: ignore[assignment]
    svc._student_repo = _FakeStudentRepo()  # type: ignore[assignment]
    svc._repo = _FakePassportRepo()  # type: ignore[assignment]

    res = asyncio.run(
        svc.add_item(
            user_id,
            CareerPassportItemCreateRequest(
                category="projects",
                data={"title": "Telemetry Test", "description": "Synthetic"},
            ),
        )
    )
    assert len(res.projects) == 1
    assert res.projects[0]["title"] == "Telemetry Test"
    assert session.commits == 1


def test_student_profile_add_education_autoprovisions_student_profile() -> None:
    user_id = uuid4()
    session = _FakeSession()
    svc = StudentProfileService(session)  # type: ignore[arg-type]
    svc._profile_repo = _FakeProfileRepo({user_id})  # type: ignore[assignment]
    svc._repo = _FakeStudentRepo()  # type: ignore[assignment]

    row = asyncio.run(
        svc.add_education(
            user_id,
            EducationCreateRequest(
                institution="BVRIT",
                degree="B.Tech",
                field_of_study="CSE",
                start_year=2023,
                end_year=2027,
                score="8.8",
            ),
        )
    )
    assert row.institution == "BVRIT"
    assert session.commits == 1


def test_missing_base_profile_still_returns_404() -> None:
    user_id = uuid4()
    session = _FakeSession()
    svc = CareerPassportService(session)  # type: ignore[arg-type]
    svc._profile_repo = _FakeProfileRepo(set())  # type: ignore[assignment]
    svc._student_repo = _FakeStudentRepo()  # type: ignore[assignment]
    svc._repo = _FakePassportRepo()  # type: ignore[assignment]

    with pytest.raises(ProblemDetailError) as exc:
        asyncio.run(svc.get_passport(user_id))
    assert exc.value.status_code == 404


def test_resume_generate_autoprovisions_student_profile_when_missing() -> None:
    user_id = uuid4()
    session = _FakeSession()
    svc = ResumeService(session)  # type: ignore[arg-type]
    svc._profile_repo = _FakeProfileRepo({user_id})  # type: ignore[assignment]
    student_repo = _FakeStudentRepo()
    svc._student_repo = student_repo  # type: ignore[assignment]
    svc._passport_repo = _FakePassportRepo()  # type: ignore[assignment]

    created_calls: list[dict[str, object]] = []

    class _FakeResumeRepo:
        async def create_for_user(self, uid: UUID, **kwargs: object) -> SimpleNamespace:
            created_calls.append({"uid": uid, **kwargs})
            return SimpleNamespace(
                id=uuid4(),
                user_id=uid,
                title=kwargs["title"],
                master_content=kwargs["master_content"],
                ats_score=85,
                ats_audit={},
                storage_bucket="resumes",
                storage_path=None,
                original_filename=None,
                mime_type=None,
                file_size_bytes=None,
                file_sha256=None,
                extraction_status=None,
                extraction_confidence=None,
                created_at=None,
                updated_at=None,
            )

        async def create_version(self, *args: object, **kwargs: object) -> None:
            return None

    svc._repo = _FakeResumeRepo()  # type: ignore[assignment]
    res = asyncio.run(svc.generate_from_passport(user_id, title="Auto Provisioned Resume"))
    assert res.title == "Auto Provisioned Resume"
    assert user_id in student_repo.students
    assert len(created_calls) == 1


def test_sync_extracted_profile_merges_resume_skills_case_insensitively() -> None:
    user_id = uuid4()
    session = _FakeSession()
    svc = ResumeService(session)  # type: ignore[arg-type]
    student_repo = _FakeStudentRepo()
    existing = asyncio.run(student_repo.ensure_for_user(user_id))
    existing.skills = ["Python", "Docker"]
    svc._student_repo = student_repo  # type: ignore[assignment]

    asyncio.run(
        svc._sync_extracted_profile(
            user_id,
            {
                "profile": {"degree": "B.Tech", "branch_or_specialization": "CSE", "cgpa": 9.2},
                "normalized_skills": ["python", "FastAPI", "PostgreSQL"],
            },
        )
    )
    updated = student_repo.students[user_id]
    assert updated.skills == ["Python", "Docker", "FastAPI", "PostgreSQL"]
    assert updated.branch == "CSE"


def test_sync_extracted_profile_reads_nested_profile_skills_and_safe_sentry_extra(
    monkeypatch: object,
) -> None:
    import sys
    from unittest.mock import MagicMock

    from app.core import observability

    user_id = uuid4()
    session = _FakeSession()
    svc = ResumeService(session)  # type: ignore[arg-type]
    student_repo = _FakeStudentRepo()
    svc._student_repo = student_repo  # type: ignore[assignment]

    asyncio.run(
        svc._sync_extracted_profile(
            user_id,
            {
                "profile": {
                    "technical_skills": ["LangGraph"],
                    "frameworks": ["FastAPI", "langgraph"],
                    "programming_languages": ["Python"],
                }
            },
        )
    )
    assert student_repo.students[user_id].skills == ["LangGraph", "FastAPI", "Python"]

    recorded_extras: list[tuple[str, object]] = []

    class _FakeScope:
        def __enter__(self) -> _FakeScope:
            return self

        def __exit__(self, *args: object) -> None:
            return None

        def set_tag(self, k: str, v: str) -> None:
            return None

        def set_extra(self, k: str, v: object) -> None:
            recorded_extras.append((k, v))

    fake_sentry = MagicMock()
    fake_sentry.is_initialized.return_value = True
    fake_sentry.new_scope.return_value = _FakeScope()
    fake_sentry.capture_exception.return_value = "evt-extra-1"
    monkeypatch.setattr(observability, "_sentry_config_key", "test-key")  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentry_sdk", fake_sentry)  # type: ignore[attr-defined]

    ev_id = observability.capture_exception_safe(
        RuntimeError("noop"),
        tags={"t": "1"},
        extra={"k": "v", "password": "secret"},
    )
    assert ev_id == "evt-extra-1"
    assert ("k", "v") in recorded_extras
    assert all(k != "password" for k, _ in recorded_extras)
