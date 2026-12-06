"""Domain ARQ worker tasks for WS7 (resume processing, Olostep/Crustdata jobs, analytics)."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import settings
from app.core.errors import ProblemDetailError
from app.integrations.olostep import OlostepClient
from app.models.entities import (
    AnalyticsEvent,
    Application,
    Notification,
    OlostepResearchRun,
    Opportunity,
    PlatformRuntimeSetting,
    Profile,
    Resume,
)
from app.repositories.resumes import ResumeRepository
from app.schemas.common import CompanyEnrichRequest, ResearchDiscoverRequest
from app.services.intelligence import IntelligenceService
from app.services.olostep_control import (
    OLOSTEP_REDIS_LOCK_KEY,
    OLOSTEP_SETTING_KEY,
    check_olostep_runtime_active,
    make_session_factory_activation_checker,
    sanitize_failure_reason,
)

logger = logging.getLogger("opportunity_os.tasks.jobs")


async def process_uploaded_resume(
    ctx: dict[str, Any],
    resume_id_str: str,
    user_id_str: str,
) -> dict[str, Any]:
    """Process an uploaded resume in background, compute student vector if encoder is available."""
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    resume_id = UUID(resume_id_str)
    user_id = UUID(user_id_str)

    async with session_factory() as session:
        repo = ResumeRepository(session)
        resume: Resume | None = await repo.get_for_user(resume_id, user_id)
        if resume is None:
            return {"status": "not_found", "resume_id": resume_id_str}

        content = dict(resume.master_content or {})
        skills = [str(s) for s in content.get("skills", []) if isinstance(s, str)]
        raw_text = str(
            content.get("rawText") or f"{content.get('summary', '')} {' '.join(skills)}".strip()
        )
        content["workerProcessed"] = True
        content["skillsCount"] = len(skills)
        resume.master_content = content

        adapter = ctx.get("embedding_adapter")
        embedded = False
        if adapter is not None and raw_text.strip():
            try:
                vector = (
                    adapter.embed_texts([raw_text])[0].vectors[0]
                    if False
                    else adapter.embed_one(raw_text)[0]
                )
                from sqlalchemy.dialects.postgresql import insert as pg_insert

                from app.models.entities import StudentEmbedding

                stmt = (
                    pg_insert(StudentEmbedding)
                    .values(
                        user_id=user_id,
                        embedding_minilm_384=vector,
                        content_hash=resume.file_sha256,
                    )
                    .on_conflict_do_update(
                        index_elements=["user_id"],
                        set_={
                            "embedding_minilm_384": vector,
                            "content_hash": resume.file_sha256,
                            "updated_at": func.now(),
                        },
                    )
                )
                await session.execute(stmt)
                embedded = True
            except Exception as exc:
                logger.warning("Resume background embedding skipped (%s).", type(exc).__name__)
                from app.services.automation_outbox import enqueue_outbox_event

                await enqueue_outbox_event(
                    session,
                    event_type="resume.processing_failed",
                    aggregate_type="resume",
                    aggregate_id=resume_id,
                    user_id=user_id,
                    idempotency_key=f"wf05:proc_fail:{resume_id}:{resume.file_sha256 or 'na'}",
                    payload={"resumeId": resume_id_str, "reason": type(exc).__name__},
                )

        from app.services.automation_outbox import enqueue_outbox_event

        await enqueue_outbox_event(
            session,
            event_type="resume.processed",
            aggregate_type="resume",
            aggregate_id=resume_id,
            user_id=user_id,
            idempotency_key=f"wf05:processed:{resume_id}:{resume.file_sha256 or 'na'}",
            payload={
                "resumeId": resume_id_str,
                "skillsCount": len(skills),
                "studentEmbedded": embedded,
            },
        )
        await session.commit()
        return {
            "status": "processed",
            "resume_id": resume_id_str,
            "skills_count": len(skills),
            "student_embedded": embedded,
        }


async def run_olostep_research_job(
    ctx: dict[str, Any],
    user_id_str: str,
    query: str,
    location: str | None = None,
    *,
    run_id_str: str | None = None,
) -> dict[str, Any]:
    """Run one bounded, admin-initiated Olostep research job with fail-closed gates and auto-OFF reset."""
    cfg = ctx.get("settings") or settings
    if not bool(getattr(cfg, "OLOSTEP_ALLOWED", False)):
        logger.info("run_olostep_research_job blocked: OLOSTEP_ALLOWED=false.")
        return {"status": "blocked", "reason": "olostep_not_allowed", "provider_calls": 0}

    session_factory: async_sessionmaker[AsyncSession] | None = ctx.get("session_factory")
    if session_factory is None:
        logger.warning("run_olostep_research_job blocked: database session_factory unavailable.")
        return {"status": "failed", "reason": "database_unavailable", "provider_calls": 0}

    user_id = UUID(user_id_str)
    run_id = UUID(run_id_str) if run_id_str else None
    effective_query = f"{query} {location}".strip() if location else query

    # Verify Redis connectivity & acquire distributed lock (fail closed if Redis unavailable)
    redis_client = ctx.get("redis")
    owned_redis = None
    if redis_client is None:
        if not (getattr(cfg, "REDIS_URL", "") or "").strip():
            await _finalize_failed_run_without_execution(
                session_factory,
                run_id=run_id,
                reason="Redis unavailable; execution blocked fail-closed.",
            )
            return {"status": "failed", "reason": "redis_unavailable", "provider_calls": 0}
        try:
            from redis.asyncio import Redis

            owned_redis = Redis.from_url(cfg.REDIS_URL, decode_responses=True)
            redis_client = owned_redis
        except Exception:  # noqa: BLE001
            await _finalize_failed_run_without_execution(
                session_factory,
                run_id=run_id,
                reason="Redis connection initialization failed; execution blocked fail-closed.",
            )
            return {"status": "failed", "reason": "redis_unavailable", "provider_calls": 0}

    lock_token = str(run_id or uuid4())
    lock_ttl = int(getattr(cfg, "OLOSTEP_MAX_RUN_DURATION_SECONDS", 120)) + 30
    acquired_lock = False
    try:
        try:
            if hasattr(redis_client, "ping"):
                pong = await redis_client.ping()
                if not pong:
                    raise RuntimeError("Redis ping falsy")
            acquired_lock = bool(
                await redis_client.set(OLOSTEP_REDIS_LOCK_KEY, lock_token, nx=True, ex=lock_ttl)
            )
        except Exception:  # noqa: BLE001
            await _finalize_failed_run_without_execution(
                session_factory,
                run_id=run_id,
                reason="Redis unavailable or lock failure; execution blocked fail-closed.",
            )
            return {"status": "failed", "reason": "redis_unavailable", "provider_calls": 0}

        if not acquired_lock:
            await _finalize_failed_run_without_execution(
                session_factory,
                run_id=run_id,
                reason="Concurrent Olostep execution lock already held.",
                reset_flag=False,
            )
            return {"status": "blocked", "reason": "concurrent_lock_held", "provider_calls": 0}

        # Verify admin role, active runtime flag, and transition QUEUED -> RUNNING
        req_params: dict[str, Any] = {}
        run_query = effective_query
        try:
            async with session_factory() as init_session:
                prof = (
                    await init_session.execute(select(Profile).where(Profile.id == user_id))
                ).scalar_one_or_none()
                if prof is None or (prof.user_role or "student") != "admin":
                    await _reset_flag_and_mark_run(
                        init_session,
                        run_id=run_id,
                        status="FAILED",
                        failure_reason="Administrator authorization verification failed.",
                    )
                    await init_session.commit()
                    return {"status": "forbidden", "reason": "admin_required", "provider_calls": 0}

                setting = (
                    await init_session.execute(
                        select(PlatformRuntimeSetting)
                        .where(PlatformRuntimeSetting.setting_key == OLOSTEP_SETTING_KEY)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if setting is None or not bool(setting.is_enabled):
                    if run_id is not None:
                        await _reset_flag_and_mark_run(
                            init_session,
                            run_id=run_id,
                            status="CANCELLED",
                            failure_reason="Live Web Intelligence flag was OFF before job started.",
                        )
                        await init_session.commit()
                    return {
                        "status": "blocked",
                        "reason": "olostep_live_intelligence_off",
                        "provider_calls": 0,
                    }

                if run_id is not None:
                    run_row = (
                        await init_session.execute(
                            select(OlostepResearchRun)
                            .where(OlostepResearchRun.id == run_id)
                            .with_for_update()
                        )
                    ).scalar_one_or_none()
                    if (
                        run_row is None
                        or run_row.status in ("CANCELLED", "COMPLETED", "FAILED")
                        or run_row.cancel_requested_at is not None
                    ):
                        if setting.active_run_id == run_id or setting.active_run_id is None:
                            setting.is_enabled = False
                            setting.active_run_id = None
                        await init_session.commit()
                        return {"status": "cancelled", "provider_calls": 0}

                    run_row.status = "RUNNING"
                    run_row.started_at = datetime.now(UTC)
                    req_params = dict(run_row.request_params or {})
                    run_query = run_row.query or effective_query
                    await init_session.commit()
        except Exception as exc:  # noqa: BLE001
            await _finalize_failed_run_without_execution(
                session_factory,
                run_id=run_id,
                reason=f"Database gate error ({type(exc).__name__}); execution blocked fail-closed.",
            )
            return {"status": "failed", "reason": "database_error", "provider_calls": 0}

        # Execute bounded Olostep research run
        olostep_client: OlostepClient = ctx.get("olostep_client") or OlostepClient(cfg)
        activation_checker = make_session_factory_activation_checker(
            session_factory, app_settings=cfg, run_id=run_id
        )
        max_results = int(getattr(cfg, "OLOSTEP_MAX_RESULTS_PER_RUN", 12))
        bounded_limit = max(1, min(int(req_params.get("limit") or 10), max_results))
        discover_req = ResearchDiscoverRequest(
            query=run_query,
            target_url=req_params.get("targetUrl"),
            country=str(req_params.get("country") or "India"),
            state=req_params.get("state"),
            city=req_params.get("city"),
            category=req_params.get("category"),
            work_mode=req_params.get("workMode"),
            limit=bounded_limit,
            enrich_companies=bool(req_params.get("enrichCompanies", True)),
        )

        succeeded = False
        final_status = "FAILED"
        failure_reason: str | None = None
        accepted = 0
        duplicate = 0
        rejected = 0
        discovered_total = 0

        try:
            async with session_factory() as work_session:
                svc = IntelligenceService(
                    work_session,
                    olostep_client=olostep_client,
                    embedding_adapter=ctx.get("embedding_adapter"),
                    run_id=run_id,
                    activation_checker=activation_checker,
                    app_settings=cfg,
                )
                timeout_sec = float(getattr(cfg, "OLOSTEP_MAX_RUN_DURATION_SECONDS", 120))
                res = await asyncio.wait_for(
                    svc.research_opportunities(user_id, discover_req),
                    timeout=timeout_sec,
                )
                accepted = int(res.discovered_count)
                duplicate = int(res.deduplicated_count)
                rejected = int(res.filtered_noise_count)
                discovered_total = accepted + duplicate + rejected
                work_session.add(
                    Notification(
                        user_id=user_id,
                        title="Live Web Intelligence Run Complete",
                        message=(
                            f"Discovered {discovered_total} candidates: {accepted} new accepted, "
                            f"{duplicate} duplicates, {rejected} filtered for '{run_query}'."
                        ),
                        type="opportunity_match",
                    )
                )
                await work_session.commit()
                succeeded = True
        except TimeoutError:
            failure_reason = "Execution exceeded maximum allowed duration and was stopped."
        except ProblemDetailError as exc:
            failure_reason = sanitize_failure_reason(exc.detail) or exc.title
        except Exception as exc:  # noqa: BLE001
            failure_reason = sanitize_failure_reason(f"{type(exc).__name__}: {exc}")
        finally:
            provider_calls = int(olostep_client.usage_stats.get("requests", 0))
            credits_consumed = olostep_client.reported_credits_consumed
            try:
                async with session_factory() as cleanup_session:
                    setting = (
                        await cleanup_session.execute(
                            select(PlatformRuntimeSetting)
                            .where(PlatformRuntimeSetting.setting_key == OLOSTEP_SETTING_KEY)
                            .with_for_update()
                        )
                    ).scalar_one_or_none()
                    if setting is not None and (
                        run_id is None
                        or setting.active_run_id == run_id
                        or setting.active_run_id is None
                    ):
                        setting.is_enabled = False
                        setting.active_run_id = None

                    final_status = "COMPLETED" if succeeded else "FAILED"
                    if run_id is not None:
                        run_row = (
                            await cleanup_session.execute(
                                select(OlostepResearchRun)
                                .where(OlostepResearchRun.id == run_id)
                                .with_for_update()
                            )
                        ).scalar_one_or_none()
                        if run_row is not None:
                            run_row.provider_calls_count = provider_calls
                            run_row.credits_consumed = credits_consumed
                            run_row.results_discovered = discovered_total
                            run_row.results_accepted = accepted
                            run_row.results_duplicate = duplicate
                            run_row.results_rejected = rejected
                            run_row.completed_at = datetime.now(UTC)
                            if (
                                run_row.status == "CANCELLED"
                                or run_row.cancel_requested_at is not None
                            ):
                                run_row.status = "CANCELLED"
                                final_status = "CANCELLED"
                            elif succeeded:
                                run_row.status = "COMPLETED"
                                run_row.failure_reason = None
                            else:
                                run_row.status = "FAILED"
                                run_row.failure_reason = (
                                    failure_reason or "Olostep research execution failed."
                                )
                    await cleanup_session.commit()
            except Exception as cleanup_exc:  # noqa: BLE001
                logger.error("Failed during Olostep job cleanup (%s).", type(cleanup_exc).__name__)

        return {
            "status": final_status.lower(),
            "run_id": str(run_id) if run_id else None,
            "discovered": accepted,
            "deduplicated": duplicate,
            "rejected": rejected,
            "provider_calls": int(olostep_client.usage_stats.get("requests", 0)),
            "credits_consumed": olostep_client.reported_credits_consumed,
            "failure_reason": failure_reason,
        }
    finally:
        if acquired_lock and redis_client is not None:
            with contextlib.suppress(Exception):
                cur_val = await redis_client.get(OLOSTEP_REDIS_LOCK_KEY)
                if cur_val in (lock_token, lock_token.encode("utf-8")):
                    await redis_client.delete(OLOSTEP_REDIS_LOCK_KEY)
        if owned_redis is not None:
            with contextlib.suppress(Exception):
                await owned_redis.aclose()


async def _reset_flag_and_mark_run(
    session: AsyncSession,
    *,
    run_id: UUID | None,
    status: str,
    failure_reason: str,
) -> None:
    setting = (
        await session.execute(
            select(PlatformRuntimeSetting)
            .where(PlatformRuntimeSetting.setting_key == OLOSTEP_SETTING_KEY)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if setting is not None and (run_id is None or setting.active_run_id in (None, run_id)):
        setting.is_enabled = False
        setting.active_run_id = None
    if run_id is not None:
        run_row = (
            await session.execute(
                select(OlostepResearchRun).where(OlostepResearchRun.id == run_id).with_for_update()
            )
        ).scalar_one_or_none()
        if run_row is not None and run_row.status in ("QUEUED", "RUNNING"):
            run_row.status = status
            run_row.completed_at = datetime.now(UTC)
            run_row.failure_reason = sanitize_failure_reason(failure_reason)


async def _finalize_failed_run_without_execution(
    session_factory: async_sessionmaker[AsyncSession],
    *,
    run_id: UUID | None,
    reason: str,
    reset_flag: bool = True,
) -> None:
    try:
        async with session_factory() as session:
            if reset_flag:
                await _reset_flag_and_mark_run(
                    session, run_id=run_id, status="FAILED", failure_reason=reason
                )
            elif run_id is not None:
                run_row = (
                    await session.execute(
                        select(OlostepResearchRun)
                        .where(OlostepResearchRun.id == run_id)
                        .with_for_update()
                    )
                ).scalar_one_or_none()
                if run_row is not None and run_row.status in ("QUEUED", "RUNNING"):
                    run_row.status = "FAILED"
                    run_row.completed_at = datetime.now(UTC)
                    run_row.failure_reason = sanitize_failure_reason(reason)
            await session.commit()
    except Exception:  # noqa: BLE001
        pass


async def sync_crustdata_company(
    ctx: dict[str, Any],
    domain: str | None = None,
    company_name: str | None = None,
) -> dict[str, Any]:
    """Refresh organization firmographics and hiring velocity score via Crustdata."""
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    async with session_factory() as session:
        org = await IntelligenceService(session).enrich_company(
            CompanyEnrichRequest(domain=domain, company_name=company_name, force_refresh=True)
        )
        return {"status": "synced", "organization_id": str(org.id), "name": org.name}


async def aggregate_analytics_metrics(ctx: dict[str, Any]) -> dict[str, Any]:
    """Compute platform-wide funnel metrics into analytics_events for dashboards."""
    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    async with session_factory() as session:
        users_count = int((await session.execute(select(func.count(Profile.id)))).scalar() or 0)
        opps_count = int((await session.execute(select(func.count(Opportunity.id)))).scalar() or 0)
        apps_count = int((await session.execute(select(func.count(Application.id)))).scalar() or 0)
        snapshot = {
            "total_users": users_count,
            "total_opportunities": opps_count,
            "total_applications": apps_count,
        }
        session.add(
            AnalyticsEvent(
                user_id=None,
                event_name="platform_metrics_snapshot",
                event_metadata=snapshot,
            )
        )
        await session.commit()
        return {"status": "aggregated", **snapshot}


async def refresh_live_opportunities_and_monitors(ctx: dict[str, Any]) -> dict[str, Any]:
    """Scheduled Watchtower + Olostep cron task (strictly disabled unless explicitly enabled)."""
    cfg = ctx.get("settings") or settings
    if not bool(getattr(cfg, "OLOSTEP_CRON_ENABLED", False)) or not bool(
        getattr(cfg, "OLOSTEP_ALLOWED", False)
    ):
        logger.info(
            "Scheduled Olostep minute-10 cron exited cleanly without provider calls (disabled)."
        )
        return {
            "status": "skipped",
            "reason": "scheduled_olostep_cron_disabled",
            "discovered": 0,
            "monitors_checked": 0,
            "provider_calls": 0,
        }

    session_factory: async_sessionmaker[AsyncSession] | None = ctx.get("session_factory")
    if session_factory is None:
        return {
            "status": "skipped",
            "reason": "database_unavailable",
            "discovered": 0,
            "monitors_checked": 0,
            "provider_calls": 0,
        }

    try:
        async with session_factory() as session:
            if not await check_olostep_runtime_active(session, app_settings=cfg):
                return {
                    "status": "skipped",
                    "reason": "olostep_live_intelligence_off",
                    "discovered": 0,
                    "monitors_checked": 0,
                    "provider_calls": 0,
                }
            summary = await IntelligenceService(
                session,
                olostep_client=ctx.get("olostep_client"),
                embedding_adapter=ctx.get("embedding_adapter"),
                app_settings=cfg,
            ).sync_live_catalog_and_monitors(limit_per_query=8)
            return {"status": summary.get("status", "synced"), **summary}
    except Exception as exc:  # noqa: BLE001
        logger.warning("Scheduled Olostep cron blocked fail-closed (%s).", type(exc).__name__)
        return {
            "status": "skipped",
            "reason": "fail_closed_error",
            "discovered": 0,
            "monitors_checked": 0,
            "provider_calls": 0,
        }


async def dispatch_outbox_events(ctx: dict[str, Any]) -> dict[str, int]:
    """ARQ background task dispatching transactional outbox events to signed n8n webhooks."""
    from app.services.automation_outbox import dispatch_pending_outbox_events

    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    async with session_factory() as session:
        return await dispatch_pending_outbox_events(session)


async def purge_automation_logs(ctx: dict[str, Any]) -> dict[str, int]:
    """Daily ARQ retention purge for dispatched/dead-lettered outbox rows (>90 days)."""
    from app.services.automation_outbox import purge_expired_automation_records

    session_factory: async_sessionmaker[AsyncSession] = ctx["session_factory"]
    async with session_factory() as session:
        return await purge_expired_automation_records(session, retention_days=90)
