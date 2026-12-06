"""Authoritative fail-closed runtime feature control and bounded run coordinator for Olostep."""

from __future__ import annotations

import contextlib
import logging
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Literal
from uuid import UUID, uuid4

from redis.exceptions import RedisError
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, settings
from app.core.errors import ProblemDetailError
from app.models.entities import OlostepResearchRun, PlatformRuntimeSetting, Profile
from app.schemas.common import (
    OlostepControlStatusLiteral,
    OlostepControlStatusResponse,
    OlostepManualRunRequest,
    OlostepResearchRunSummary,
)

logger = logging.getLogger("opportunity_os.olostep_control")

OLOSTEP_SETTING_KEY = "olostep_live_intelligence"
OLOSTEP_REDIS_LOCK_KEY = "nexteras:olostep:active_run_lock"

_SECRET_PATTERN = re.compile(
    r"(?:Bearer\s+[A-Za-z0-9._\-]+|olo_[A-Za-z0-9._\-]+|sk-[A-Za-z0-9._\-]+|://[^@\s]+@)",
    re.IGNORECASE,
)


def sanitize_failure_reason(raw: str | None) -> str | None:
    """Strip any secret-like tokens or URL credentials and bound error length."""
    if not raw:
        return None
    cleaned = _SECRET_PATTERN.sub("[REDACTED]", str(raw))
    cleaned = " ".join(cleaned.split()).strip()
    return cleaned[:300] or None


def _is_olostep_key_configured(cfg: Settings) -> bool:
    key = (cfg.OLOSTEP_API_KEY or "").strip()
    if len(key) < 12:
        return False
    low = key.lower()
    return not any(
        marker in low for marker in ("placeholder-", "your-", "<your", "changeme", "dummy")
    )


async def require_admin_profile(session: AsyncSession, user_id: UUID) -> Profile:
    """Enforce server-side platform administrator role via PostgreSQL public.profiles."""
    stmt = select(Profile).where(Profile.id == user_id)
    profile = (await session.execute(stmt)).scalar_one_or_none()
    if profile is None or (profile.user_role or "student") != "admin":
        raise ProblemDetailError(
            status_code=403,
            problem_type="urn:problem:forbidden",
            title="Administrator Access Required",
            detail="Only authenticated platform administrators may manage or activate Olostep Live Web Intelligence.",
        )
    return profile


async def check_olostep_runtime_active(
    session: AsyncSession,
    *,
    app_settings: Settings | None = None,
    run_id: UUID | None = None,
) -> bool:
    """Return True ONLY when server permission, DB runtime flag, and optional run state are active."""
    cfg = app_settings or settings
    if not bool(getattr(cfg, "OLOSTEP_ALLOWED", False)):
        return False
    try:
        setting = (
            await session.execute(
                select(PlatformRuntimeSetting).where(
                    PlatformRuntimeSetting.setting_key == OLOSTEP_SETTING_KEY
                )
            )
        ).scalar_one_or_none()
        if setting is None or not bool(setting.is_enabled):
            return False

        if run_id is not None:
            if setting.active_run_id is not None and setting.active_run_id != run_id:
                return False
            run = (
                await session.execute(
                    select(OlostepResearchRun).where(OlostepResearchRun.id == run_id)
                )
            ).scalar_one_or_none()
            if run is None:
                return False
            if run.status not in ("QUEUED", "RUNNING") or run.cancel_requested_at is not None:
                return False
        return True
    except (SQLAlchemyError, OSError, TimeoutError, ValueError) as exc:
        logger.warning("Olostep runtime state query failed closed (%s).", type(exc).__name__)
        return False


async def check_olostep_runtime_fresh(
    *,
    app_settings: Settings | None = None,
    run_id: UUID | None = None,
) -> bool:
    """Open a short-lived PostgreSQL connection to verify runtime state (fail-closed on failure)."""
    cfg = app_settings or settings
    if not bool(getattr(cfg, "OLOSTEP_ALLOWED", False)):
        return False
    if not (cfg.DATABASE_URL or "").strip():
        return False

    from app.db.session import DatabaseManager

    db: DatabaseManager | None = None
    try:
        db = DatabaseManager(cfg)
        async with db.session_factory() as session:
            return await check_olostep_runtime_active(session, app_settings=cfg, run_id=run_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Fresh Olostep DB state check failed closed (%s).", type(exc).__name__)
        return False
    finally:
        if db is not None:
            with contextlib.suppress(Exception):
                await db.dispose()


def make_session_activation_checker(
    session: AsyncSession,
    *,
    app_settings: Settings | None = None,
    run_id: UUID | None = None,
) -> Callable[[], Awaitable[bool]]:
    """Build a fail-closed activation checker bound to an existing AsyncSession."""

    async def _check() -> bool:
        return await check_olostep_runtime_active(session, app_settings=app_settings, run_id=run_id)

    return _check


def make_session_factory_activation_checker(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    app_settings: Settings | None = None,
    run_id: UUID | None = None,
) -> Callable[[], Awaitable[bool]]:
    """Build a fail-closed checker opening fresh read transactions to observe immediate cancellation."""

    async def _check() -> bool:
        try:
            async with session_factory() as session:
                return await check_olostep_runtime_active(
                    session, app_settings=app_settings, run_id=run_id
                )
        except Exception as exc:  # noqa: BLE001
            logger.warning(
                "Worker Olostep activation check failed closed (%s).", type(exc).__name__
            )
            return False

    return _check


async def _get_or_create_setting_for_update(
    session: AsyncSession,
) -> PlatformRuntimeSetting:
    stmt = (
        select(PlatformRuntimeSetting)
        .where(PlatformRuntimeSetting.setting_key == OLOSTEP_SETTING_KEY)
        .with_for_update()
    )
    row = (await session.execute(stmt)).scalar_one_or_none()
    if row is None:
        row = PlatformRuntimeSetting(
            setting_key=OLOSTEP_SETTING_KEY,
            is_enabled=False,
            metadata_={"mode": "one_shot_admin_only", "scheduled_cron_allowed": False},
        )
        session.add(row)
        await session.flush()
    return row


def _run_to_summary(run: OlostepResearchRun) -> OlostepResearchRunSummary:
    status_val: Literal["QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"]
    if run.status in ("QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"):
        status_val = run.status  # type: ignore[assignment]
    else:
        status_val = "FAILED"
    return OlostepResearchRunSummary(
        id=run.id,
        job_id=run.job_id,
        status=status_val,
        query=run.query,
        initiated_by=run.initiated_by,
        activated_at=run.activated_at,
        started_at=run.started_at,
        completed_at=run.completed_at,
        cancel_requested_at=run.cancel_requested_at,
        provider_calls_count=int(run.provider_calls_count or 0),
        credits_consumed=run.credits_consumed,
        results_discovered=int(run.results_discovered or 0),
        results_accepted=int(run.results_accepted or 0),
        results_duplicate=int(run.results_duplicate or 0),
        results_rejected=int(run.results_rejected or 0),
        failure_reason=sanitize_failure_reason(run.failure_reason),
    )


def _compute_cooldown_remaining(last_run: OlostepResearchRun | None, cooldown_seconds: int) -> int:
    if last_run is None or cooldown_seconds <= 0 or last_run.completed_at is None:
        return 0
    completed = (
        last_run.completed_at
        if last_run.completed_at.tzinfo is not None
        else last_run.completed_at.replace(tzinfo=UTC)
    )
    elapsed = (datetime.now(UTC) - completed).total_seconds()
    remaining = int(cooldown_seconds - elapsed)
    return max(0, remaining)


async def _default_enqueue_olostep_job(
    *,
    redis_url: str,
    user_id: UUID,
    query: str,
    location: str | None,
    run_id: UUID,
    job_id: str,
) -> str:
    from arq.connections import create_pool

    from app.tasks.worker import parse_redis_settings

    pool = await create_pool(parse_redis_settings(redis_url))
    try:
        job = await pool.enqueue_job(
            "run_olostep_research_job",
            str(user_id),
            query,
            location,
            run_id_str=str(run_id),
            _job_id=job_id,
        )
        return str(job.job_id) if job is not None else job_id
    finally:
        await pool.aclose()


async def _best_effort_abort_arq_job(redis_url: str, job_id: str) -> None:
    if not (redis_url or "").strip():
        return
    try:
        from arq.connections import create_pool
        from arq.jobs import Job

        from app.tasks.worker import parse_redis_settings

        pool = await create_pool(parse_redis_settings(redis_url))
        try:
            job = Job(job_id, redis=pool)
            if hasattr(job, "abort"):
                await job.abort(timeout=1.0)
        finally:
            await pool.aclose()
    except Exception:  # noqa: BLE001
        logger.debug("Best-effort ARQ job abort skipped for %s.", job_id)


class OlostepControlService:
    """Admin-only, fail-closed, one-shot Live Web Intelligence controller."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        app_settings: Settings | None = None,
    ) -> None:
        self._session = session
        self._settings = app_settings or settings

    async def get_status(self, admin_user_id: UUID) -> OlostepControlStatusResponse:
        await require_admin_profile(self._session, admin_user_id)
        return await self._build_status_response()

    async def _build_status_response(self) -> OlostepControlStatusResponse:
        setting = (
            await self._session.execute(
                select(PlatformRuntimeSetting).where(
                    PlatformRuntimeSetting.setting_key == OLOSTEP_SETTING_KEY
                )
            )
        ).scalar_one_or_none()
        active_run = (
            await self._session.execute(
                select(OlostepResearchRun)
                .where(OlostepResearchRun.status.in_(("QUEUED", "RUNNING")))
                .order_by(desc(OlostepResearchRun.created_at))
                .limit(1)
            )
        ).scalar_one_or_none()
        last_run = (
            await self._session.execute(
                select(OlostepResearchRun).order_by(desc(OlostepResearchRun.created_at)).limit(1)
            )
        ).scalar_one_or_none()

        is_enabled = bool(setting.is_enabled) if setting is not None else False
        status: OlostepControlStatusLiteral = "OFF"
        if is_enabled and active_run is not None:
            status = "RUNNING" if active_run.status == "RUNNING" else "QUEUED"

        cooldown_rem = (
            0
            if active_run is not None
            else _compute_cooldown_remaining(
                last_run, int(getattr(self._settings, "OLOSTEP_COOLDOWN_SECONDS", 60))
            )
        )
        return OlostepControlStatusResponse(
            server_allowed=bool(getattr(self._settings, "OLOSTEP_ALLOWED", False)),
            provider_configured=_is_olostep_key_configured(self._settings),
            live_intelligence_enabled=is_enabled,
            scheduled_cron_enabled=bool(getattr(self._settings, "OLOSTEP_CRON_ENABLED", False)),
            status=status,
            cooldown_remaining_seconds=cooldown_rem,
            active_run=_run_to_summary(active_run) if active_run is not None else None,
            last_run=_run_to_summary(last_run) if last_run is not None else None,
            updated_at=setting.updated_at if setting is not None else None,
        )

    async def initiate_manual_run(
        self,
        *,
        admin_user_id: UUID,
        payload: OlostepManualRunRequest,
        redis_client: Any | None = None,
        arq_enqueuer: Callable[..., Awaitable[str]] | None = None,
    ) -> OlostepControlStatusResponse:
        """Atomically arm Olostep for one bounded manual run and enqueue it in ARQ."""
        await require_admin_profile(self._session, admin_user_id)

        if not bool(getattr(self._settings, "OLOSTEP_ALLOWED", False)):
            raise ProblemDetailError(
                status_code=403,
                problem_type="urn:problem:olostep_not_allowed",
                title="Live Web Intelligence Disabled",
                detail="Server policy OLOSTEP_ALLOWED is disabled. Live Olostep runs cannot be initiated.",
            )

        if not _is_olostep_key_configured(self._settings):
            raise ProblemDetailError(
                status_code=503,
                problem_type="urn:problem:external_provider_unconfigured",
                title="Olostep API Unconfigured",
                detail="OLOSTEP_API_KEY is not configured on the backend.",
            )

        if payload.target_url:
            from app.integrations.olostep import validate_public_http_url

            try:
                validate_public_http_url(payload.target_url)
            except ValueError as exc:
                raise ProblemDetailError(
                    status_code=422,
                    problem_type="urn:problem:validation_failed",
                    title="Invalid Target URL",
                    detail=str(exc),
                ) from exc

        # Fail closed if Redis queue is unavailable unless a test enqueuer is injected
        if arq_enqueuer is None:
            if redis_client is None or not (self._settings.REDIS_URL or "").strip():
                raise ProblemDetailError(
                    status_code=503,
                    problem_type="urn:problem:queue_unavailable",
                    title="Background Queue Unavailable",
                    detail="Redis queue is unavailable; Olostep live intelligence remains OFF (fail-closed).",
                )
            try:
                pong = await redis_client.ping()
                if not pong:
                    raise RuntimeError("Redis ping returned falsy")
            except (RedisError, OSError, TimeoutError, RuntimeError) as exc:
                raise ProblemDetailError(
                    status_code=503,
                    problem_type="urn:problem:queue_unavailable",
                    title="Background Queue Unavailable",
                    detail="Redis connectivity check failed; Olostep live intelligence remains OFF.",
                ) from exc

        try:
            setting = await _get_or_create_setting_for_update(self._session)
        except SQLAlchemyError as exc:
            raise ProblemDetailError(
                status_code=503,
                problem_type="urn:problem:database_unavailable",
                title="Database Unavailable",
                detail="Unable to lock runtime control flag; Olostep remains OFF.",
            ) from exc

        if payload.idempotency_key:
            dup_stmt = select(OlostepResearchRun).where(
                OlostepResearchRun.idempotency_key == payload.idempotency_key
            )
            existing_idem = (await self._session.execute(dup_stmt)).scalar_one_or_none()
            if existing_idem is not None:
                raise ProblemDetailError(
                    status_code=409,
                    problem_type="urn:problem:duplicate_activation_request",
                    title="Duplicate Activation Request",
                    detail="This manual run idempotency key has already been submitted.",
                )

        existing_active = (
            await self._session.execute(
                select(OlostepResearchRun)
                .where(OlostepResearchRun.status.in_(("QUEUED", "RUNNING")))
                .limit(1)
            )
        ).scalar_one_or_none()
        if existing_active is not None or bool(setting.is_enabled):
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:olostep_run_active",
                title="Live Research Run Already Active",
                detail="Only one manual Olostep research run may execute at a time.",
            )

        last_run = (
            await self._session.execute(
                select(OlostepResearchRun).order_by(desc(OlostepResearchRun.created_at)).limit(1)
            )
        ).scalar_one_or_none()
        cooldown_rem = _compute_cooldown_remaining(
            last_run, int(getattr(self._settings, "OLOSTEP_COOLDOWN_SECONDS", 60))
        )
        if cooldown_rem > 0:
            raise ProblemDetailError(
                status_code=429,
                problem_type="urn:problem:olostep_cooldown_active",
                title="Cooldown Active",
                detail=f"Please wait {cooldown_rem}s before starting another Olostep run.",
                headers={"Retry-After": str(cooldown_rem)},
            )

        run_id = uuid4()
        job_id = f"olostep_manual:{run_id}"
        max_limit = int(getattr(self._settings, "OLOSTEP_MAX_RESULTS_PER_RUN", 12))
        bounded_limit = max(1, min(payload.limit, max_limit))
        now = datetime.now(UTC)

        run = OlostepResearchRun(
            id=run_id,
            job_id=job_id,
            idempotency_key=payload.idempotency_key,
            initiated_by=admin_user_id,
            status="QUEUED",
            query=payload.query.strip(),
            request_params={
                "targetUrl": payload.target_url,
                "country": payload.country,
                "state": payload.state,
                "city": payload.city,
                "category": payload.category,
                "workMode": payload.work_mode,
                "limit": bounded_limit,
                "enrichCompanies": payload.enrich_companies,
            },
            activated_at=now,
        )
        self._session.add(run)
        try:
            await self._session.flush()
            setting.is_enabled = True
            setting.active_run_id = run.id
            setting.updated_by = admin_user_id
            await self._session.flush()
        except IntegrityError as exc:
            await self._session.rollback()
            raise ProblemDetailError(
                status_code=409,
                problem_type="urn:problem:olostep_run_active",
                title="Concurrent Activation Rejected",
                detail="Another Olostep run or duplicate activation key already exists.",
            ) from exc

        enqueuer = arq_enqueuer or _default_enqueue_olostep_job
        try:
            enqueued_job_id = await enqueuer(
                redis_url=self._settings.REDIS_URL,
                user_id=admin_user_id,
                query=run.query,
                location=payload.city or payload.country,
                run_id=run.id,
                job_id=job_id,
            )
            if enqueued_job_id:
                run.job_id = enqueued_job_id
        except Exception as exc:  # noqa: BLE001
            run.status = "FAILED"
            run.completed_at = datetime.now(UTC)
            run.failure_reason = sanitize_failure_reason(
                f"Failed to enqueue background job ({type(exc).__name__}); reset to OFF."
            )
            setting.is_enabled = False
            setting.active_run_id = None
            await self._session.commit()
            raise ProblemDetailError(
                status_code=503,
                problem_type="urn:problem:queue_unavailable",
                title="Background Queue Unavailable",
                detail="Could not enqueue Olostep job onto Redis; activation reset to OFF.",
            ) from exc

        await self._session.commit()
        return await self._build_status_response()

    async def cancel_or_disable(
        self,
        *,
        admin_user_id: UUID,
        redis_client: Any | None = None,
    ) -> OlostepControlStatusResponse:
        """Immediately turn Olostep OFF and cancel any QUEUED or RUNNING manual run."""
        await require_admin_profile(self._session, admin_user_id)
        now = datetime.now(UTC)
        setting = await _get_or_create_setting_for_update(self._session)
        setting.is_enabled = False
        setting.active_run_id = None
        setting.updated_by = admin_user_id

        active_runs = list(
            (
                await self._session.execute(
                    select(OlostepResearchRun).where(
                        OlostepResearchRun.status.in_(("QUEUED", "RUNNING"))
                    )
                )
            )
            .scalars()
            .all()
        )
        job_ids_to_abort: list[str] = []
        for run in active_runs:
            run.status = "CANCELLED"
            run.cancel_requested_at = now
            run.cancelled_by = admin_user_id
            run.completed_at = now
            run.failure_reason = "Cancelled by administrator."
            job_ids_to_abort.append(run.job_id)

        await self._session.commit()

        for jid in job_ids_to_abort:
            await _best_effort_abort_arq_job(self._settings.REDIS_URL, jid)
        if redis_client is not None:
            with contextlib.suppress(Exception):
                await redis_client.delete(OLOSTEP_REDIS_LOCK_KEY)

        return await self._build_status_response()
