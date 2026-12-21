"""Sentry error tracking and PostHog product analytics with strict PII/secret scrubbing."""

from __future__ import annotations

import contextlib
import logging
import os
import re
from typing import Any
from urllib.parse import parse_qsl, urlencode
from uuid import UUID

from app.core.config import Settings
from app.core.errors import ProblemDetailError

logger = logging.getLogger("opportunity_os.observability")

_posthog_client: Any | None = None
_active_environment: str = "development"
_sentry_config_key: tuple[str, str, str, bool] | None = None

_SENSITIVE_HEADER_KEYS = frozenset(
    {
        "authorization",
        "cookie",
        "set-cookie",
        "x-api-key",
        "api-subscription-key",
        "apikey",
        "x-olostep-secret",
        "x-supabase-auth",
        "x-forwarded-for",
        "x-real-ip",
        "forwarded",
    }
)

_SENSITIVE_FIELD_MARKERS = (
    "password",
    "passwd",
    "secret",
    "access_token",
    "refresh_token",
    "id_token",
    "api_key",
    "apikey",
    "authorization",
    "cookie",
    "otp",
    "handoff",
    "service_role",
    "jwt",
    "private_key",
    "raw_text",
    "rawtext",
    "master_content",
    "mastercontent",
    "tailored_content",
    "tailoredcontent",
    "resume_text",
    "resumetext",
    "transcript",
    "answer_text",
    "answertext",
    "applicant_notes",
    "applicantnotes",
    "questionnaire_answers",
    "questionnaireanswers",
    "email",
    "phone",
    "full_name",
    "fullname",
)

_SENSITIVE_QUERY_KEYS = frozenset(
    {
        "token",
        "access_token",
        "refresh_token",
        "code",
        "ticket",
        "otp",
        "password",
        "secret",
        "key",
        "apikey",
        "api_key",
        "automationtoken",
    }
)

_SECRET_VALUE_PATTERNS = (
    re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE),
    re.compile(r"\bsntry[a-z]?_[A-Za-z0-9_\-]{10,}\b"),
    re.compile(r"\bph[cx]_[A-Za-z0-9_\-]{10,}\b"),
    re.compile(r"\bAIza[0-9A-Za-z\-_]{20,}\b"),
    re.compile(r"\bre_[0-9A-Za-z_]{16,}\b"),
    re.compile(r"\bsk_[A-Za-z0-9_\-]{12,}\b"),
    re.compile(r"\beyJ[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\.[A-Za-z0-9\-_]+\b"),
    re.compile(r"(?:postgres(?:ql)?(?:\+\w+)?|redis|rediss)://[^@\s]+@[^\s]+", re.IGNORECASE),
    re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b"),
)

_REDACTED = "[Filtered]"


def _is_sensitive_key(key: str) -> bool:
    low = key.strip().lower()
    if low in ("token", "tokens", "dsn"):
        return True
    return any(marker in low for marker in _SENSITIVE_FIELD_MARKERS)


def _scrub_string(value: str) -> str:
    cleaned = value
    for pattern in _SECRET_VALUE_PATTERNS:
        cleaned = pattern.sub(_REDACTED, cleaned)
    return cleaned


def sanitize_telemetry_value(value: Any, *, key_hint: str = "", depth: int = 0) -> Any:
    """Recursively strip secrets, credentials, resumes, transcripts, and PII."""
    if key_hint and _is_sensitive_key(key_hint):
        return _REDACTED
    if depth > 6:
        return _REDACTED
    if isinstance(value, dict):
        return {
            str(k): sanitize_telemetry_value(v, key_hint=str(k), depth=depth + 1)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [sanitize_telemetry_value(item, depth=depth + 1) for item in value[:50]]
    if isinstance(value, tuple):
        return [sanitize_telemetry_value(item, depth=depth + 1) for item in value[:50]]
    if isinstance(value, str):
        return _scrub_string(value)
    return value


def _scrub_request_dict(req: dict[str, Any]) -> dict[str, Any]:
    cleaned = dict(req)
    cleaned.pop("data", None)
    cleaned.pop("cookies", None)

    headers = cleaned.get("headers")
    if isinstance(headers, dict):
        cleaned["headers"] = {
            str(k): (
                _REDACTED if str(k).lower() in _SENSITIVE_HEADER_KEYS else _scrub_string(str(v))
            )
            for k, v in headers.items()
        }

    query_string = cleaned.get("query_string")
    if isinstance(query_string, str) and query_string:
        pairs = parse_qsl(query_string, keep_blank_values=True)
        sanitized_pairs = [
            (
                k,
                _REDACTED
                if k.lower() in _SENSITIVE_QUERY_KEYS or _is_sensitive_key(k)
                else _scrub_string(v),
            )
            for k, v in pairs
        ]
        cleaned["query_string"] = urlencode(sanitized_pairs)
    elif isinstance(query_string, dict):
        cleaned["query_string"] = sanitize_telemetry_value(query_string)

    env = cleaned.get("env")
    if isinstance(env, dict):
        cleaned["env"] = {
            k: v
            for k, v in env.items()
            if not _is_sensitive_key(str(k)) and str(k).upper() != "REMOTE_ADDR"
        }

    if isinstance(cleaned.get("url"), str):
        cleaned["url"] = _scrub_string(cleaned["url"])
    return cleaned


def _scrub_common_sentry_payload(event: dict[str, Any]) -> dict[str, Any]:
    req = event.get("request")
    if isinstance(req, dict):
        event["request"] = _scrub_request_dict(req)

    user = event.get("user")
    if isinstance(user, dict):
        safe_user = {k: v for k, v in user.items() if k == "id"}
        if safe_user:
            event["user"] = safe_user
        else:
            event.pop("user", None)

    for section in ("extra", "contexts", "tags"):
        if isinstance(event.get(section), dict):
            event[section] = sanitize_telemetry_value(event[section])

    breadcrumbs = event.get("breadcrumbs")
    if isinstance(breadcrumbs, dict) and isinstance(breadcrumbs.get("values"), list):
        breadcrumbs["values"] = [
            sanitize_telemetry_value(item) for item in breadcrumbs["values"][:50]
        ]

    exc_block = event.get("exception")
    if isinstance(exc_block, dict) and isinstance(exc_block.get("values"), list):
        for exc_val in exc_block["values"]:
            if not isinstance(exc_val, dict):
                continue
            if isinstance(exc_val.get("value"), str):
                exc_val["value"] = _scrub_string(exc_val["value"])
            stack = exc_val.get("stacktrace")
            if isinstance(stack, dict) and isinstance(stack.get("frames"), list):
                for frame in stack["frames"]:
                    if isinstance(frame, dict) and "vars" in frame:
                        frame.pop("vars", None)

    logentry = event.get("logentry")
    if isinstance(logentry, dict):
        if isinstance(logentry.get("message"), str):
            logentry["message"] = _scrub_string(logentry["message"])
        if isinstance(logentry.get("formatted"), str):
            logentry["formatted"] = _scrub_string(logentry["formatted"])
    return event


def scrub_sentry_event(
    event: dict[str, Any],
    hint: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Drop expected 4xx domain errors and scrub PII/secrets from Sentry error events."""
    if hint and isinstance(hint.get("exc_info"), tuple) and len(hint["exc_info"]) >= 2:
        exc = hint["exc_info"][1]
        if isinstance(exc, ProblemDetailError) and exc.status_code < 500:
            return None
    return _scrub_common_sentry_payload(event)


def scrub_sentry_transaction(
    event: dict[str, Any],
    hint: dict[str, Any] | None = None,
) -> dict[str, Any] | None:
    """Scrub PII/secrets from Sentry performance transaction payloads."""
    _ = hint
    return _scrub_common_sentry_payload(event)


def scrub_posthog_event(event: dict[str, Any]) -> dict[str, Any] | None:
    """Ensure PostHog payloads never transmit PII, credentials, resumes, or transcripts."""
    if not isinstance(event, dict):
        return None
    cleaned = dict(event)
    props = cleaned.get("properties")
    if isinstance(props, dict):
        safe_props = sanitize_telemetry_value(props)
        if isinstance(safe_props, dict):
            safe_props.pop("$ip", None)
            if isinstance(safe_props.get("$set"), dict):
                safe_props["$set"] = sanitize_telemetry_value(safe_props["$set"])
            if isinstance(safe_props.get("$set_once"), dict):
                safe_props["$set_once"] = sanitize_telemetry_value(safe_props["$set_once"])
            cleaned["properties"] = safe_props
    return cleaned


def _running_under_pytest() -> bool:
    return bool(os.environ.get("PYTEST_CURRENT_TEST"))


def configure_observability(
    cfg: Settings,
    *,
    service_name: str = "api",
    include_arq: bool = False,
    force_in_tests: bool = False,
    sentry_transport: Any | None = None,
) -> None:
    """Initialize Sentry and PostHog only when DSN/API key are configured."""
    global _posthog_client, _active_environment, _sentry_config_key

    _active_environment = cfg.ENVIRONMENT.strip() or "development"
    if _running_under_pytest() and not force_in_tests:
        return

    dsn = cfg.SENTRY_DSN.strip()
    if dsn:
        desired_key = (dsn, _active_environment, service_name, include_arq)
        if _sentry_config_key != desired_key or sentry_transport is not None:
            try:
                import sentry_sdk
                from sentry_sdk.integrations.fastapi import FastApiIntegration
                from sentry_sdk.integrations.httpx import HttpxIntegration

                integrations: list[Any] = [FastApiIntegration(), HttpxIntegration()]
                if include_arq:
                    try:
                        from sentry_sdk.integrations.arq import ArqIntegration

                        integrations.append(ArqIntegration())
                    except Exception as arq_exc:
                        logger.warning(
                            "Sentry ArqIntegration skipped (%s).", type(arq_exc).__name__
                        )

                commit_sha = (
                    os.environ.get("RAILWAY_GIT_COMMIT_SHA") or os.environ.get("GITHUB_SHA") or ""
                ).strip()
                release = (os.environ.get("APP_RELEASE") or "").strip() or (
                    f"nexteras-{service_name}@{commit_sha[:12]}"
                    if commit_sha
                    else f"nexteras-{service_name}@0.1.0"
                )
                init_kwargs: dict[str, Any] = {
                    "dsn": dsn,
                    "environment": _active_environment,
                    "release": release,
                    "data_collection": {
                        "user_info": False,
                        "cookies": {"mode": "off"},
                        "http_headers": {
                            "request": {
                                "mode": "denylist",
                                "terms": sorted(_SENSITIVE_HEADER_KEYS),
                            }
                        },
                        "http_bodies": [],
                        "url_query_params": {
                            "mode": "denylist",
                            "terms": sorted(_SENSITIVE_QUERY_KEYS),
                        },
                        "gen_ai": {"inputs": False, "outputs": False},
                        "mcp": {"inputs": False, "outputs": False},
                        "database_query_data": False,
                        "queues": False,
                        "stack_frame_variables": {"mode": "off"},
                    },
                    "max_request_body_size": "never",
                    "traces_sample_rate": 0.1 if cfg.is_production else 0.0,
                    "integrations": integrations,
                    "before_send": scrub_sentry_event,
                    "before_send_span": scrub_sentry_transaction,
                }
                if sentry_transport is not None:
                    init_kwargs["transport"] = sentry_transport

                sentry_sdk.init(**init_kwargs)
                sentry_sdk.set_tag("service", service_name)
                _sentry_config_key = desired_key
                logger.info(
                    "Sentry observability enabled (service=%s, env=%s).",
                    service_name,
                    _active_environment,
                )
            except Exception as exc:
                logger.warning("Sentry initialization skipped (%s).", type(exc).__name__)

    posthog_key = cfg.POSTHOG_API_KEY.strip()
    if posthog_key:
        try:
            from posthog import Posthog

            if _posthog_client is not None:
                shutdown_posthog_only()
            _posthog_client = Posthog(
                project_api_key=posthog_key,
                host=cfg.POSTHOG_HOST.strip() or "https://us.i.posthog.com",
                disable_geoip=True,
                enable_exception_autocapture=False,
                before_send=scrub_posthog_event,
                sync_mode=bool(force_in_tests),
            )
            logger.info("PostHog analytics enabled (env=%s).", _active_environment)
        except Exception as exc:
            _posthog_client = None
            logger.warning("PostHog initialization skipped (%s).", type(exc).__name__)
    else:
        _posthog_client = None


def capture_exception_safe(
    exc: BaseException,
    *,
    tags: dict[str, str] | None = None,
    extra: dict[str, Any] | None = None,
) -> str | None:
    """Capture an exception into Sentry with optional safe tags/extra when Sentry is enabled."""
    if _running_under_pytest() and _sentry_config_key is None:
        return None
    try:
        import sentry_sdk

        if not sentry_sdk.is_initialized():
            return None
        with sentry_sdk.new_scope() as scope:
            if tags:
                for k, v in tags.items():
                    scope.set_tag(k, v)
            if extra:
                for k, v in extra.items():
                    if not _is_sensitive_key(k):
                        scope.set_extra(k, sanitize_telemetry_value(v, key_hint=k))
            event_id = sentry_sdk.capture_exception(exc)
            return str(event_id) if event_id is not None else None
    except Exception:
        return None


def add_observability_breadcrumb(
    category: str,
    message: str,
    *,
    data: dict[str, Any] | None = None,
    level: str = "info",
) -> None:
    """Record a sanitized diagnostic breadcrumb when Sentry is initialized."""
    if _running_under_pytest() and _sentry_config_key is None:
        return
    try:
        import sentry_sdk

        if not sentry_sdk.is_initialized():
            return
        safe_data = sanitize_telemetry_value(data or {})
        sentry_sdk.add_breadcrumb(
            category=category,
            message=_scrub_string(message),
            data=safe_data if isinstance(safe_data, dict) else {},
            level=level,
        )
    except Exception:
        return


def track_product_event(
    user_id: UUID | str,
    event_name: str,
    properties: dict[str, Any] | None = None,
) -> None:
    """Emit anonymized product telemetry to PostHog when configured (safe no-op otherwise)."""
    if _posthog_client is None:
        return
    raw_props = dict(properties or {})
    raw_props.setdefault("environment", _active_environment)
    raw_props.setdefault("source", "backend")
    safe_props = sanitize_telemetry_value(raw_props)
    with contextlib.suppress(Exception):
        _posthog_client.capture(
            distinct_id=str(user_id),
            event=event_name,
            properties=safe_props if isinstance(safe_props, dict) else {},
        )


def shutdown_posthog_only() -> None:
    """Flush and tear down PostHog client cleanly."""
    global _posthog_client
    if _posthog_client is not None:
        with contextlib.suppress(Exception):
            _posthog_client.shutdown()
        _posthog_client = None


def shutdown_observability() -> None:
    """Flush PostHog and Sentry queues cleanly during application shutdown."""
    global _sentry_config_key
    shutdown_posthog_only()
    with contextlib.suppress(Exception):
        import sentry_sdk

        if sentry_sdk.is_initialized():
            sentry_sdk.flush(timeout=2.0)
    _sentry_config_key = None
