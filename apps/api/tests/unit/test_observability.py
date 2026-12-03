"""Unit tests for Sentry & PostHog observability configuration and PII/secret scrubbing."""

from __future__ import annotations

import sys
import types
from typing import Any
from uuid import uuid4

import pytest
import sentry_sdk

from app.core.config import Settings
from app.core.errors import ProblemDetailError
from app.core.observability import (
    capture_exception_safe,
    configure_observability,
    scrub_posthog_event,
    scrub_sentry_event,
    shutdown_observability,
    track_product_event,
)


def test_scrub_sentry_event_drops_4xx_problem_detail_and_redacts_secrets_and_pii() -> None:
    err_404 = ProblemDetailError(
        status_code=404,
        problem_type="urn:problem:not_found",
        title="Not Found",
        detail="Missing",
    )
    assert (
        scrub_sentry_event({"message": "not found"}, {"exc_info": (type(err_404), err_404, None)})
        is None
    )

    err_503 = ProblemDetailError(
        status_code=503,
        problem_type="urn:problem:unavailable",
        title="Unavailable",
        detail="DB down",
    )
    raw_event: dict[str, Any] = {
        "request": {
            "url": "https://api.nexteras.app/api/v1/voice/stream?ticket=secret-ws-ticket&page=1",
            "headers": {
                "authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.payload.sig",
                "cookie": "sb-auth=supersecret",
                "x-api-key": "olo_secret_123",
                "content-type": "application/json",
            },
            "cookies": {"session": "secret"},
            "data": {"password": "MySecretPassword123!", "raw_text": "Confidential resume body"},
            "query_string": "token=abc123&otp=654321&q=fastapi",
        },
        "user": {
            "id": "user-uuid-123",
            "email": "student@iitb.ac.in",
            "ip_address": "10.0.0.1",
            "username": "student",
        },
        "extra": {
            "password": "hidden",
            "master_content": {"summary": "Private resume"},
            "transcript": "Private interview transcript",
            "safe_count": 3,
            "note": "Authorization Bearer abc.def.ghi and sntryh_secret_token_value",
        },
        "exception": {
            "values": [
                {
                    "type": "RuntimeError",
                    "value": "Failed connecting postgres://postgres:supersecret@db.internal:5432/postgres for leak@example.com",
                    "stacktrace": {
                        "frames": [{"filename": "app.py", "vars": {"secret": "leaked"}}]
                    },
                }
            ]
        },
    }

    scrubbed = scrub_sentry_event(raw_event, {"exc_info": (type(err_503), err_503, None)})
    assert scrubbed is not None
    assert "data" not in scrubbed["request"]
    assert "cookies" not in scrubbed["request"]
    assert scrubbed["request"]["headers"]["authorization"] == "[Filtered]"
    assert scrubbed["request"]["headers"]["cookie"] == "[Filtered]"
    assert scrubbed["request"]["headers"]["x-api-key"] == "[Filtered]"
    assert scrubbed["request"]["headers"]["content-type"] == "application/json"
    assert "abc123" not in scrubbed["request"]["query_string"]
    assert "654321" not in scrubbed["request"]["query_string"]
    assert "q=fastapi" in scrubbed["request"]["query_string"]
    assert scrubbed["user"] == {"id": "user-uuid-123"}
    assert scrubbed["extra"]["password"] == "[Filtered]"
    assert scrubbed["extra"]["master_content"] == "[Filtered]"
    assert scrubbed["extra"]["transcript"] == "[Filtered]"
    assert scrubbed["extra"]["safe_count"] == 3
    assert "sntryh_" not in scrubbed["extra"]["note"]
    assert "supersecret" not in scrubbed["exception"]["values"][0]["value"]
    assert "leak@example.com" not in scrubbed["exception"]["values"][0]["value"]
    assert "vars" not in scrubbed["exception"]["values"][0]["stacktrace"]["frames"][0]


def test_scrub_posthog_event_strips_pii_and_credentials() -> None:
    raw = {
        "event": "resume_generation_completed",
        "distinct_id": "11111111-1111-1111-1111-111111111111",
        "properties": {
            "$ip": "203.0.113.5",
            "email": "student@nitk.edu.in",
            "phone": "+919999999999",
            "raw_text": "Full resume content",
            "transcript": "Full voice transcript",
            "token": "phc_should_not_appear",
            "format": "pdf",
            "$set": {"email": "leak@example.com", "role": "student"},
        },
    }
    cleaned = scrub_posthog_event(raw)
    assert cleaned is not None
    props = cleaned["properties"]
    assert "$ip" not in props
    assert props["email"] == "[Filtered]"
    assert props["phone"] == "[Filtered]"
    assert props["raw_text"] == "[Filtered]"
    assert props["transcript"] == "[Filtered]"
    assert props["token"] == "[Filtered]"
    assert props["format"] == "pdf"
    assert props["$set"]["email"] == "[Filtered]"
    assert props["$set"]["role"] == "student"


def test_configure_observability_initializes_sentry_worker_and_posthog_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured_envelopes: list[Any] = []
    captured_ph_events: list[dict[str, Any]] = []

    from sentry_sdk.transport import Transport

    class _RecordingTransport(Transport):
        def __init__(self) -> None:
            super().__init__()

        def capture_envelope(self, envelope: Any) -> None:
            captured_envelopes.append(envelope)

        def flush(self, timeout: float = 0.0, callback: Any = None) -> None:
            return None

        def kill(self) -> None:
            return None

    class _FakePosthog:
        def __init__(self, **kwargs: Any) -> None:
            self.kwargs = kwargs

        def capture(self, **kwargs: Any) -> str:
            captured_ph_events.append(kwargs)
            return "evt-1"

        def shutdown(self) -> None:
            return None

    fake_ph_mod = types.ModuleType("posthog")
    fake_ph_mod.Posthog = _FakePosthog  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "posthog", fake_ph_mod)

    cfg = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SUPABASE_URL="https://example.supabase.co",
        REDIS_URL="redis://localhost:6379/0",
        SENTRY_DSN="https://public1234567890@o1.ingest.de.sentry.io/999999",
        POSTHOG_API_KEY="phc_test_project_token_123",
        POSTHOG_HOST="https://us.i.posthog.com",
    )

    try:
        configure_observability(
            cfg,
            service_name="worker",
            include_arq=True,
            force_in_tests=True,
            sentry_transport=_RecordingTransport(),
        )
        client = sentry_sdk.get_client()
        assert client.options["data_collection"]["user_info"] is False
        assert client.options["data_collection"]["http_bodies"] == []
        assert client.options["data_collection"]["cookies"] == {"mode": "off"}
        assert client.options["data_collection"]["stack_frame_variables"] == {"mode": "off"}
        assert client.options["max_request_body_size"] == "never"
        assert client.options["environment"] == "production"
        assert str(client.options["release"]).startswith("nexteras-worker@")

        event_id = capture_exception_safe(
            RuntimeError("Controlled worker failure"),
            tags={"component": "arq"},
        )
        assert event_id is not None
        assert len(captured_envelopes) >= 1

        uid = uuid4()
        track_product_event(
            uid,
            "resume_exported",
            {"format": "pdf", "email": "sensitive@example.com"},
        )
        assert len(captured_ph_events) == 1
        assert captured_ph_events[0]["distinct_id"] == str(uid)
        assert captured_ph_events[0]["event"] == "resume_exported"
        assert captured_ph_events[0]["properties"]["format"] == "pdf"
        assert captured_ph_events[0]["properties"]["email"] == "[Filtered]"
    finally:
        shutdown_observability()
        sentry_sdk.init(dsn="")
