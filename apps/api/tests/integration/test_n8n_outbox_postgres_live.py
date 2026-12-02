"""Live PostgreSQL 17 integration tests for n8n transactional outbox, RLS, consent & ICS."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings, settings
from app.core.security import SupabaseJWTVerifier, get_jwt_verifier
from app.core.security_middleware import reset_local_rate_limits
from app.db.session import DatabaseManager, check_db_health
from app.main import create_application
from app.services.automation_outbox import (
    create_unsubscribe_token,
    dispatch_pending_outbox_events,
    enqueue_outbox_event,
)

TEST_JWT_SECRET = "live-pg-test-jwt-secret-min-32-chars-ok"


def _make_jwt(user_id: str, email: str) -> str:
    now = int(datetime.now(UTC).timestamp())
    return jwt.encode(
        {
            "sub": user_id,
            "email": email,
            "role": "authenticated",
            "aud": "authenticated",
            "iss": "https://demo-project.supabase.co/auth/v1",
            "iat": now,
            "exp": now + 3600,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )


@pytest.mark.asyncio
async def test_live_pg_outbox_idempotency_rls_preferences_unsubscribe_and_ics() -> None:
    dsn = os.getenv("TEST_DATABASE_URL", settings.DATABASE_URL)
    cfg = Settings(
        ENVIRONMENT="development",
        DATABASE_URL=dsn,
        REDIS_URL="",
        SENTRY_DSN="",
        POSTHOG_PROJECT_TOKEN="",
        SUPABASE_URL="https://demo-project.supabase.co",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        N8N_SERVICE_TOKEN="live-test-n8n-service-token-32chars-ok",
        WEBHOOK_HMAC_SECRET="live-test-hmac-secret-key-32-chars-ok",
        UNSUBSCRIBE_SIGNING_SECRET="live-test-unsub-secret-key-32chars",
        N8N_WEBHOOK_BASE_URL="https://n8n.example.com",
    )
    db = DatabaseManager(cfg)
    if not await check_db_health(db):
        await db.dispose()
        pytest.skip("Live PostgreSQL instance unavailable for n8n outbox integration tests")

    uid = uuid4()
    opp_id = uuid4()
    email = f"n8n-live-{uid}@example.com"
    idem_key = f"live:test:{uid}"

    try:
        async with db.session_factory() as session:
            # 1. Verify RLS is enabled on outbox, delivery logs, and user_preferences
            rls_rows = (
                await session.execute(
                    text(
                        """
                        SELECT tablename, rowsecurity
                        FROM pg_tables
                        WHERE schemaname = 'public'
                          AND tablename IN ('automation_outbox_events', 'automation_delivery_logs', 'user_preferences')
                        ORDER BY tablename
                        """
                    )
                )
            ).all()
            assert {r[0]: bool(r[1]) for r in rls_rows} == {
                "automation_delivery_logs": True,
                "automation_outbox_events": True,
                "user_preferences": True,
            }

            await session.execute(
                text("INSERT INTO auth.users (id, email) VALUES (:uid, :email)"),
                {"uid": uid, "email": email},
            )
            await session.execute(
                text(
                    "INSERT INTO public.profiles (id, email, full_name, user_role) "
                    "VALUES (:uid, :email, 'Live QA Student', 'student') ON CONFLICT (id) DO NOTHING"
                ),
                {"uid": uid, "email": email},
            )
            await session.execute(
                text(
                    """
                    INSERT INTO public.opportunities
                        (id, title, organization, type, location, description, source_url, source_provider, deadline, is_active)
                    VALUES
                        (:oid, 'Live QA Intern', 'NexteRaS QA Lab', 'internship', 'Remote',
                         'Test description', :url, 'olostep', :deadline, true)
                    """
                ),
                {
                    "oid": opp_id,
                    "url": f"https://example.com/jobs/{opp_id}",
                    "deadline": datetime.now(UTC) + timedelta(days=5),
                },
            )
            await session.commit()

            # 2. Outbox ON CONFLICT DO NOTHING idempotency
            first_id = await enqueue_outbox_event(
                session,
                event_type="user.first_login",
                aggregate_type="profile",
                aggregate_id=uid,
                user_id=uid,
                idempotency_key=idem_key,
                payload={"email": "should-be-stripped@example.com", "userRole": "student"},
            )
            dup_id = await enqueue_outbox_event(
                session,
                event_type="user.first_login",
                aggregate_type="profile",
                aggregate_id=uid,
                user_id=uid,
                idempotency_key=idem_key,
                payload={"userRole": "student"},
            )
            await session.commit()
            assert first_id is not None
            assert dup_id is None

            stored_payload = (
                await session.execute(
                    text("SELECT payload FROM public.automation_outbox_events WHERE id = :id"),
                    {"id": first_id},
                )
            ).scalar_one()
            assert "email" not in stored_payload

            # 3. Real PG FOR UPDATE SKIP LOCKED dispatch to mocked webhook target
            dispatched_hdrs: list[dict[str, str]] = []

            def _mock_transport(req: httpx.Request) -> httpx.Response:
                dispatched_hdrs.append(dict(req.headers))
                return httpx.Response(202, json={"accepted": True})

            async with httpx.AsyncClient(transport=httpx.MockTransport(_mock_transport)) as hc:
                stats = await dispatch_pending_outbox_events(
                    session, cfg=cfg, limit=200, http_client=hc
                )
            assert stats["dispatched"] >= 1
            status_after = (
                await session.execute(
                    text("SELECT status FROM public.automation_outbox_events WHERE id = :id"),
                    {"id": first_id},
                )
            ).scalar_one()
            assert status_after == "dispatched"

        # 4. API layer tests against live PG17
        reset_local_rate_limits()
        app = create_application(cfg)
        app.dependency_overrides[get_jwt_verifier] = lambda: SupabaseJWTVerifier(cfg)
        tok = _make_jwt(str(uid), email)
        unsub_tok = create_unsubscribe_token(uid, "all", cfg=cfg)

        from app.api.v1 import n8n_internal as n8n_mod

        orig_settings = n8n_mod.settings
        n8n_mod.settings = cfg
        try:
            with TestClient(app) as client:
                put_r = client.put(
                    "/api/v1/users/me/preferences",
                    headers={"Authorization": f"Bearer {tok}"},
                    json={
                        "notificationFrequency": "weekly",
                        "emailDigest": True,
                        "emailUrgent": False,
                        "calendarInvites": True,
                        "quietHoursStart": 21,
                        "quietHoursEnd": 8,
                    },
                )
                assert put_r.status_code == 200
                assert put_r.json()["notificationFrequency"] == "weekly"

                unsub_r = client.post(f"/api/v1/preferences/unsubscribe?token={unsub_tok}")
                assert unsub_r.status_code == 200 and unsub_r.json()["unsubscribed"] is True

                get_r = client.get(
                    "/api/v1/users/me/preferences",
                    headers={"Authorization": f"Bearer {tok}"},
                )
                assert get_r.status_code == 200 and get_r.json()["unsubscribedAll"] is True

                ics_r = client.get(f"/api/v1/opportunities/{opp_id}/calendar.ics")
                assert ics_r.status_code == 200
                assert "text/calendar" in ics_r.headers["content-type"]
                assert (
                    "BEGIN:VCALENDAR" in ics_r.text
                    and f"UID:opp-{opp_id}@nexteras.app" in ics_r.text
                )

                audit_r = client.get(
                    "/api/v1/internal/automation/ops-health-audit",
                    headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
                )
                assert audit_r.status_code == 200

                ing_r = client.post(
                    "/api/v1/internal/opportunities/ingest-batch",
                    headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
                    json={
                        "items": [
                            {
                                "title": f"PG Constraint Check Role {uid}",
                                "organization": "NexteRaS PG Check",
                                "description": "Validates PG check constraints on ingested opportunities.",
                                "sourceUrl": f"https://jobs.example.com/pg-check/{uid}",
                            }
                        ]
                    },
                )
                assert ing_r.status_code == 200 and ing_r.json()["insertedCount"] == 1
                new_oid = ing_r.json()["insertedIds"][0]

                exp_r = client.patch(
                    f"/api/v1/internal/opportunities/{new_oid}/expire?reason=dead_link_404_sweep",
                    headers={"Authorization": f"Bearer {cfg.N8N_SERVICE_TOKEN}"},
                )
                assert exp_r.status_code == 200
                assert exp_r.json()["verificationStatus"] == "expired_or_removed"
        finally:
            n8n_mod.settings = orig_settings
    finally:
        async with db.session_factory() as cleanup:
            await cleanup.execute(
                text(
                    "DELETE FROM public.automation_outbox_events WHERE idempotency_key = :k OR user_id = :u "
                    "OR aggregate_id IN (SELECT id FROM public.opportunities WHERE source_url = :surl)"
                ),
                {"k": idem_key, "u": uid, "surl": f"https://jobs.example.com/pg-check/{uid}"},
            )
            await cleanup.execute(
                text(
                    "DELETE FROM public.analytics_events WHERE event_metadata->>'opportunityId' IN "
                    "(SELECT id::text FROM public.opportunities WHERE source_url = :surl)"
                ),
                {"surl": f"https://jobs.example.com/pg-check/{uid}"},
            )
            await cleanup.execute(
                text("DELETE FROM public.user_preferences WHERE user_id = :u"), {"u": uid}
            )
            await cleanup.execute(
                text("DELETE FROM public.opportunities WHERE id = :o OR source_url = :surl"),
                {"o": opp_id, "surl": f"https://jobs.example.com/pg-check/{uid}"},
            )
            await cleanup.execute(text("DELETE FROM public.profiles WHERE id = :u"), {"u": uid})
            await cleanup.execute(text("DELETE FROM auth.users WHERE id = :u"), {"u": uid})
            await cleanup.commit()
        await db.dispose()
