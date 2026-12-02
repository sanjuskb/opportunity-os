"""Transactional n8n Outbox, HMAC-SHA256 Signing, Replay Guard, Consent & Calendar Service."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.observability import sanitize_telemetry_value
from app.models.entities import (
    AutomationDeliveryLog,
    AutomationOutboxEvent,
    UserPreferences,
)

logger = logging.getLogger("opportunity_os.automation_outbox")

EVENT_VERSION = "v1"

DEFAULT_WEBHOOK_PATHS: dict[str, str] = {
    "user.registered": "/webhook/nexteras-user-welcome",
    "user.first_login": "/webhook/nexteras-user-welcome",
    "user.profile.updated": "/webhook/nexteras-passport-assistant",
    "onboarding.completed": "/webhook/nexteras-passport-assistant",
    "career_passport.completed": "/webhook/nexteras-passport-assistant",
    "opportunity.discovered": "/webhook/nexteras-opportunity-discovery",
    "opportunity.verified": "/webhook/nexteras-personalized-matching",
    "opportunity.matched": "/webhook/nexteras-personalized-matching",
    "opportunity.expiring": "/webhook/nexteras-watchtower-deadlines",
    "resume.uploaded": "/webhook/nexteras-resume-coordinator",
    "resume.processed": "/webhook/nexteras-resume-coordinator",
    "resume.processing_failed": "/webhook/nexteras-resume-coordinator",
    "resume.tailored": "/webhook/nexteras-resume-coordinator",
    "application.preparation.started": "/webhook/nexteras-m11-approval",
    "application.approval.requested": "/webhook/nexteras-m11-approval",
    "application.approved": "/webhook/nexteras-m11-approval",
    "application.submitted": "/webhook/nexteras-m11-approval",
    "application.manual_required": "/webhook/nexteras-m11-approval",
    "application.failed": "/webhook/nexteras-m11-approval",
    "application.status.updated": "/webhook/nexteras-watchtower-deadlines",
    "interview.scheduled": "/webhook/nexteras-interview-prep",
    "interview.completed": "/webhook/nexteras-interview-prep",
    "voice_session.completed": "/webhook/nexteras-voice-recap",
    "skill_gap.detected": "/webhook/nexteras-career-intelligence",
    "career_milestone.completed": "/webhook/nexteras-career-intelligence",
    "system.ops.failed": "/webhook/nexteras-ops-recovery",
}


def sanitize_outbox_payload(payload: dict[str, Any] | None) -> dict[str, Any]:
    """Strip PII, auth secrets, raw resumes, and transcripts from outbox payloads."""
    if not payload or not isinstance(payload, dict):
        return {}
    cleaned = sanitize_telemetry_value(payload)
    if not isinstance(cleaned, dict):
        return {}
    cleaned.pop("email", None)
    cleaned.pop("phone", None)
    return cleaned


def _hmac_digest(secret: str, timestamp: str, raw_body: str) -> str:
    msg = f"{timestamp}.{raw_body}".encode()
    return hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()


def sign_webhook_payload(secret: str, timestamp: int | str, raw_body: bytes | str) -> str:
    """Compute X-NexteRaS-Signature (`sha256=<hex>`) over `{timestamp}.{raw_body}`."""
    body_str = raw_body.decode("utf-8") if isinstance(raw_body, bytes) else raw_body
    return f"sha256={_hmac_digest(secret, str(timestamp), body_str)}"


def verify_webhook_signature(
    *,
    secret: str,
    previous_secret: str = "",
    timestamp: str | None,
    signature: str | None,
    raw_body: bytes | str,
    max_age_seconds: int = 300,
    now_ts: int | None = None,
) -> bool:
    """Verify HMAC-SHA256 webhook signature and enforce replay-window tolerance."""
    if not secret.strip() or not timestamp or not signature:
        return False
    try:
        ts_int = int(str(timestamp).strip())
    except ValueError:
        return False

    current_ts = now_ts if now_ts is not None else int(datetime.now(UTC).timestamp())
    if abs(current_ts - ts_int) > max(1, max_age_seconds):
        return False

    sig_clean = signature.strip()
    if sig_clean.lower().startswith("sha256="):
        sig_clean = sig_clean.split("=", 1)[1].strip()
    if not sig_clean:
        return False

    body_str = raw_body.decode("utf-8") if isinstance(raw_body, bytes) else raw_body
    for candidate_secret in (secret.strip(), previous_secret.strip()):
        if not candidate_secret:
            continue
        expected = _hmac_digest(candidate_secret, str(ts_int), body_str)
        if hmac.compare_digest(sig_clean.lower(), expected.lower()):
            return True
    return False


def _unsubscribe_secrets(cfg: Settings | None = None) -> list[str]:
    active_cfg = cfg or settings
    candidates = [
        active_cfg.UNSUBSCRIBE_SIGNING_SECRET.strip(),
        active_cfg.WEBHOOK_HMAC_SECRET.strip(),
        active_cfg.WEBHOOK_HMAC_PREVIOUS_SECRET.strip(),
        active_cfg.SUPABASE_JWT_SECRET.strip(),
    ]
    out: list[str] = []
    for c in candidates:
        if c and c not in out:
            out.append(c)
    if not out and not active_cfg.is_production:
        out.append("nexteras-dev-unsubscribe-signing-key")
    return out


def create_unsubscribe_token(
    user_id: UUID,
    channel: str = "all",
    *,
    ttl_seconds: int = 30 * 86400,
    cfg: Settings | None = None,
) -> str:
    """Mint an HMAC-signed token for RFC 8058 login-free unsubscribe actions."""
    secrets_list = _unsubscribe_secrets(cfg)
    if not secrets_list:
        raise RuntimeError("No unsubscribe signing secret configured.")
    exp = int((datetime.now(UTC) + timedelta(seconds=ttl_seconds)).timestamp())
    payload = f"{user_id}:{channel}:{exp}".encode()
    b64 = base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")
    sig = hmac.new(secrets_list[0].encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_unsubscribe_token(token: str, *, cfg: Settings | None = None) -> tuple[UUID, str] | None:
    """Validate signature and expiry of an RFC 8058 unsubscribe token."""
    secrets_list = _unsubscribe_secrets(cfg)
    if not secrets_list or not token or "." not in token:
        return None
    try:
        b64, sig = token.strip().split(".", 1)
        matched = any(
            hmac.compare_digest(
                sig.lower(),
                hmac.new(sec.encode("utf-8"), b64.encode("ascii"), hashlib.sha256)
                .hexdigest()
                .lower(),
            )
            for sec in secrets_list
        )
        if not matched:
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        uid_str, channel, exp_str = decoded.split(":", 2)
        if int(exp_str) < int(datetime.now(UTC).timestamp()):
            return None
        return UUID(uid_str), channel
    except Exception:
        return None


def _safe_zoneinfo(tz_name: str | None) -> ZoneInfo:
    try:
        return ZoneInfo((tz_name or "Asia/Kolkata").strip() or "Asia/Kolkata")
    except (ZoneInfoNotFoundError, Exception):
        return ZoneInfo("Asia/Kolkata")


def is_within_quiet_hours(
    pref: UserPreferences | None,
    *,
    now_utc: datetime | None = None,
) -> bool:
    """Check whether local student clock falls within quiet_hours_start..quiet_hours_end."""
    start_h = int(getattr(pref, "quiet_hours_start", 22) if pref is not None else 22)
    end_h = int(getattr(pref, "quiet_hours_end", 7) if pref is not None else 7)
    if start_h == end_h:
        return False
    tz = _safe_zoneinfo(
        getattr(pref, "timezone", "Asia/Kolkata") if pref is not None else "Asia/Kolkata"
    )
    ref = (now_utc or datetime.now(UTC)).astimezone(tz)
    hour = ref.hour
    if start_h < end_h:
        return start_h <= hour < end_h
    return hour >= start_h or hour < end_h


async def evaluate_delivery_consent(
    session: AsyncSession,
    user_id: UUID,
    *,
    channel: str,
    urgency: str = "normal",
    workflow_name: str = "",
    now_utc: datetime | None = None,
) -> tuple[bool, str]:
    """Enforce DPDP channel consent, quiet hours, and per-day anti-spam caps."""
    pref = (
        await session.execute(select(UserPreferences).where(UserPreferences.user_id == user_id))
    ).scalar_one_or_none()

    if channel == "in_app":
        return True, "allowed"

    if pref is not None and bool(pref.unsubscribed_all):
        return False, "skipped_opt_out"

    if channel == "email":
        freq = str(getattr(pref, "notification_frequency", "daily") or "daily").lower()
        if urgency == "digest":
            if freq == "none" or (pref is not None and not bool(pref.email_digest)):
                return False, "skipped_opt_out"
        else:
            if pref is not None and not bool(pref.email_urgent):
                return False, "skipped_opt_out"

    elif channel == "whatsapp":
        if (
            pref is None
            or not bool(pref.whatsapp_urgent)
            or not bool(pref.whatsapp_verified)
            or not str(pref.whatsapp_phone or "").strip()
        ):
            return False, "skipped_opt_out"

    elif channel == "calendar" and pref is not None and not bool(pref.calendar_invites):
        return False, "skipped_opt_out"

    if urgency == "normal" and is_within_quiet_hours(pref, now_utc=now_utc):
        return False, "skipped_quiet_hours"

    # Daily anti-spam caps for instant high-match alerts (<= 2/day) & digests (<= 1/day)
    if workflow_name in {"WF-04", "WF-04a", "WF-04b", "WF-09"}:
        cutoff = (now_utc or datetime.now(UTC)) - timedelta(hours=24)
        cap = 2 if urgency == "normal" else 1
        sent_cnt = int(
            (
                await session.execute(
                    select(func.count(AutomationDeliveryLog.id)).where(
                        AutomationDeliveryLog.user_id == user_id,
                        AutomationDeliveryLog.workflow_name == workflow_name,
                        AutomationDeliveryLog.status == "sent",
                        AutomationDeliveryLog.delivered_at >= cutoff,
                    )
                )
            ).scalar()
            or 0
        )
        if sent_cnt >= cap:
            return False, "skipped_cap"

    return True, "allowed"


def build_ics_calendar_event(
    *,
    uid: str,
    title: str,
    description: str,
    start_utc: datetime,
    duration_minutes: int = 30,
    url: str = "",
) -> str:
    """Generate RFC 5545 iCalendar (.ics) string for deadlines or interview reminders."""

    def _esc(val: str) -> str:
        return (
            (val or "")
            .replace("\\", "\\\\")
            .replace(";", "\\;")
            .replace(",", "\\,")
            .replace("\r\n", "\\n")
            .replace("\n", "\\n")
        )

    dt_start = start_utc.astimezone(UTC)
    dt_end = dt_start + timedelta(minutes=max(15, duration_minutes))
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//NexteRaS//Career Intelligence Calendar//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{_esc(uid)}@nexteras.app",
        f"DTSTAMP:{stamp}",
        f"DTSTART:{dt_start.strftime('%Y%m%dT%H%M%SZ')}",
        f"DTEND:{dt_end.strftime('%Y%m%dT%H%M%SZ')}",
        f"SUMMARY:{_esc(title[:200])}",
        f"DESCRIPTION:{_esc(description[:1000])}",
    ]
    if url:
        lines.append(f"URL:{_esc(url[:500])}")
    lines.extend(["STATUS:CONFIRMED", "END:VEVENT", "END:VCALENDAR", ""])
    return "\r\n".join(lines)


async def enqueue_outbox_event(
    session: AsyncSession,
    *,
    event_type: str,
    aggregate_type: str,
    aggregate_id: UUID,
    user_id: UUID | None = None,
    idempotency_key: str,
    payload: dict[str, Any] | None = None,
) -> UUID | None:
    """Persist a sanitized transactional outbox event idempotently inside the caller transaction."""
    safe_payload = sanitize_outbox_payload(payload)
    safe_payload.setdefault("eventVersion", EVENT_VERSION)

    bind = session.get_bind() if hasattr(session, "get_bind") else None
    dialect_name = getattr(getattr(bind, "dialect", None), "name", "") if bind is not None else ""

    if dialect_name == "postgresql":
        stmt = (
            pg_insert(AutomationOutboxEvent)
            .values(
                event_type=event_type,
                event_version=EVENT_VERSION,
                aggregate_type=aggregate_type,
                aggregate_id=aggregate_id,
                user_id=user_id,
                idempotency_key=idempotency_key,
                payload=safe_payload,
                status="pending",
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(AutomationOutboxEvent.id)
        )
        return (await session.execute(stmt)).scalar_one_or_none()

    if not hasattr(session, "add"):
        return None

    row = AutomationOutboxEvent(
        event_type=event_type,
        event_version=EVENT_VERSION,
        aggregate_type=aggregate_type,
        aggregate_id=aggregate_id,
        user_id=user_id,
        idempotency_key=idempotency_key,
        payload=safe_payload,
        status="pending",
    )
    session.add(row)
    return getattr(row, "id", None)


def resolve_webhook_target(event_type: str, cfg: Settings | None = None) -> str | None:
    """Build target n8n webhook URL from N8N_WEBHOOK_BASE_URL and configured path mapping."""
    active_cfg = cfg or settings
    base = active_cfg.N8N_WEBHOOK_BASE_URL.strip().rstrip("/")
    if not base:
        return None
    parsed = urlparse(base)
    if parsed.scheme not in {"https", "http"} or not parsed.netloc:
        return None
    if active_cfg.is_production and parsed.scheme != "https":
        return None

    overrides: dict[str, str] = {}
    if active_cfg.N8N_WORKFLOW_WEBHOOK_PATHS.strip():
        try:
            loaded = json.loads(active_cfg.N8N_WORKFLOW_WEBHOOK_PATHS)
            if isinstance(loaded, dict):
                overrides = {str(k): str(v) for k, v in loaded.items()}
        except ValueError:
            overrides = {}

    path = overrides.get(event_type) or DEFAULT_WEBHOOK_PATHS.get(
        event_type, "/webhook/nexteras-event-router"
    )
    if not path.startswith("/"):
        path = f"/{path}"
    return f"{base}{path}"


def classify_webhook_error(
    status_code: int | None, exc: BaseException | None = None
) -> tuple[str, bool]:
    """Classify outbound webhook error into (label, is_retryable)."""
    if exc is not None:
        return f"network:{type(exc).__name__}", True
    if status_code is None:
        return "unknown", True
    if status_code in {408, 425, 429} or status_code >= 500:
        return f"transient_http_{status_code}", True
    return f"permanent_http_{status_code}", False


async def dispatch_pending_outbox_events(
    session: AsyncSession,
    *,
    cfg: Settings | None = None,
    limit: int | None = None,
    http_client: httpx.AsyncClient | None = None,
) -> dict[str, int]:
    """Claim due outbox events, send HMAC-signed webhooks to n8n, and handle retries/DLQ."""
    active_cfg = cfg or settings
    if not active_cfg.N8N_WEBHOOK_BASE_URL.strip() or not active_cfg.WEBHOOK_HMAC_SECRET.strip():
        return {"claimed": 0, "dispatched": 0, "retried": 0, "dead_lettered": 0}

    now = datetime.now(UTC)
    batch_size = limit or active_cfg.OUTBOX_DISPATCH_BATCH_SIZE
    stmt = (
        select(AutomationOutboxEvent)
        .where(
            or_(
                AutomationOutboxEvent.status == "pending",
                and_(
                    AutomationOutboxEvent.status == "failed",
                    AutomationOutboxEvent.next_attempt_at <= now,
                    AutomationOutboxEvent.retry_count < AutomationOutboxEvent.max_retries,
                ),
            )
        )
        .order_by(AutomationOutboxEvent.created_at.asc())
        .limit(batch_size)
    )
    bind = session.get_bind() if hasattr(session, "get_bind") else None
    if getattr(getattr(bind, "dialect", None), "name", "") == "postgresql":
        stmt = stmt.with_for_update(skip_locked=True)

    events = list((await session.execute(stmt)).scalars().all())
    if not events:
        return {"claimed": 0, "dispatched": 0, "retried": 0, "dead_lettered": 0}

    stats = {"claimed": len(events), "dispatched": 0, "retried": 0, "dead_lettered": 0}
    owns_client = http_client is None
    client = http_client or httpx.AsyncClient(timeout=10.0)
    try:
        for ev in events:
            target = resolve_webhook_target(ev.event_type, active_cfg)
            if not target:
                ev.status = "dead_letter"
                ev.last_error_classification = "invalid_webhook_target"
                ev.last_error = "Configured N8N_WEBHOOK_BASE_URL is invalid or insecure."
                stats["dead_lettered"] += 1
                continue

            envelope = {
                "eventId": str(ev.id),
                "eventType": ev.event_type,
                "eventVersion": ev.event_version,
                "aggregateType": ev.aggregate_type,
                "aggregateId": str(ev.aggregate_id),
                "userId": str(ev.user_id) if ev.user_id else None,
                "idempotencyKey": ev.idempotency_key,
                "createdAt": (ev.created_at or now).astimezone(UTC).isoformat(),
                "data": ev.payload or {},
            }
            raw_body = json.dumps(envelope, separators=(",", ":"), sort_keys=True)
            ts = str(int(datetime.now(UTC).timestamp()))
            sig = sign_webhook_payload(active_cfg.WEBHOOK_HMAC_SECRET.strip(), ts, raw_body)
            headers = {
                "Content-Type": "application/json",
                "X-NexteRaS-Event-Id": str(ev.id),
                "X-NexteRaS-Event-Type": ev.event_type,
                "X-NexteRaS-Event-Version": ev.event_version,
                "X-NexteRaS-Timestamp": ts,
                "X-NexteRaS-Signature": sig,
                "X-NexteRaS-Idempotency-Key": ev.idempotency_key,
            }

            try:
                resp = await client.post(target, content=raw_body.encode("utf-8"), headers=headers)
                if 200 <= resp.status_code < 300:
                    ev.status = "dispatched"
                    ev.dispatched_at = datetime.now(UTC)
                    ev.last_error = None
                    ev.last_error_classification = None
                    stats["dispatched"] += 1
                    continue
                label, retryable = classify_webhook_error(resp.status_code)
                err_msg = f"HTTP {resp.status_code}"
            except httpx.HTTPError as exc:
                label, retryable = classify_webhook_error(None, exc)
                err_msg = type(exc).__name__

            ev.retry_count = int(ev.retry_count or 0) + 1
            ev.last_error_classification = label
            ev.last_error = err_msg
            if retryable and ev.retry_count < int(ev.max_retries or 5):
                backoff_secs = min(3600, 30 * (2 ** (ev.retry_count - 1)))
                ev.status = "failed"
                ev.next_attempt_at = datetime.now(UTC) + timedelta(seconds=backoff_secs)
                stats["retried"] += 1
            else:
                ev.status = "dead_letter"
                stats["dead_lettered"] += 1

        await session.commit()
    finally:
        if owns_client:
            await client.aclose()
    return stats


async def purge_expired_automation_records(
    session: AsyncSession, *, retention_days: int = 90
) -> dict[str, int]:
    """Delete dispatched/dead-lettered outbox events and delivery logs past retention horizon."""
    cutoff = datetime.now(UTC) - timedelta(days=max(7, retention_days))
    del_outbox = await session.execute(
        delete(AutomationOutboxEvent).where(
            AutomationOutboxEvent.created_at < cutoff,
            AutomationOutboxEvent.status.in_(("dispatched", "dead_letter")),
        )
    )
    del_logs = await session.execute(
        delete(AutomationDeliveryLog).where(AutomationDeliveryLog.delivered_at < cutoff)
    )
    await session.commit()
    return {
        "deleted_outbox": int(getattr(del_outbox, "rowcount", 0) or 0),
        "deleted_delivery_logs": int(getattr(del_logs, "rowcount", 0) or 0),
    }
