-- Migration 20261201000001: n8n Transactional Outbox, Delivery Logs & DPDP Notification Consent
-- Additive-only schema supporting transactional event delivery, HMAC-signed n8n coordination,
-- idempotent delivery receipts, 90-day log retention, and explicit user communication consent.

-- 1. First-login welcome idempotency timestamp on profiles
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS welcome_sent_at TIMESTAMPTZ;

-- 2. Extend public.user_preferences with granular DPDP channel consent & quiet hours
ALTER TABLE public.user_preferences
    ADD COLUMN IF NOT EXISTS email_digest BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS email_urgent BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS whatsapp_urgent BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS whatsapp_phone TEXT,
    ADD COLUMN IF NOT EXISTS whatsapp_verified BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS calendar_invites BOOLEAN NOT NULL DEFAULT TRUE,
    ADD COLUMN IF NOT EXISTS timezone TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    ADD COLUMN IF NOT EXISTS quiet_hours_start SMALLINT NOT NULL DEFAULT 22,
    ADD COLUMN IF NOT EXISTS quiet_hours_end SMALLINT NOT NULL DEFAULT 7,
    ADD COLUMN IF NOT EXISTS unsubscribed_all BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW();

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_user_preferences_quiet_hours_start'
    ) THEN
        ALTER TABLE public.user_preferences
            ADD CONSTRAINT chk_user_preferences_quiet_hours_start
            CHECK (quiet_hours_start >= 0 AND quiet_hours_start <= 23);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_user_preferences_quiet_hours_end'
    ) THEN
        ALTER TABLE public.user_preferences
            ADD CONSTRAINT chk_user_preferences_quiet_hours_end
            CHECK (quiet_hours_end >= 0 AND quiet_hours_end <= 23);
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_user_preferences_notification_freq'
    ) THEN
        ALTER TABLE public.user_preferences
            ADD CONSTRAINT chk_user_preferences_notification_freq
            CHECK (notification_frequency IN ('instant', 'daily', 'weekly', 'none'));
    END IF;
END $$;

-- 3. Transactional Outbox Events (Service-Role / Backend Internal Only)
CREATE TABLE IF NOT EXISTS public.automation_outbox_events (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    event_type VARCHAR(100) NOT NULL,
    event_version VARCHAR(16) NOT NULL DEFAULT 'v1',
    aggregate_type VARCHAR(50) NOT NULL,
    aggregate_id UUID NOT NULL,
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'processing', 'dispatched', 'failed', 'dead_letter')),
    retry_count INT NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    max_retries INT NOT NULL DEFAULT 5 CHECK (max_retries >= 1),
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    last_error TEXT,
    last_error_classification VARCHAR(40),
    dispatched_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_outbox_pending_next_attempt
    ON public.automation_outbox_events (status, next_attempt_at)
    WHERE status IN ('pending', 'failed');

CREATE INDEX IF NOT EXISTS idx_outbox_event_type
    ON public.automation_outbox_events (event_type, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_outbox_created_at
    ON public.automation_outbox_events (created_at DESC);

ALTER TABLE public.automation_outbox_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.automation_outbox_events FROM anon, authenticated;

-- 4. Automation Delivery Logs (Idempotency & Channel Audit Trail)
CREATE TABLE IF NOT EXISTS public.automation_delivery_logs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    outbox_event_id UUID REFERENCES public.automation_outbox_events(id) ON DELETE SET NULL,
    workflow_name VARCHAR(120) NOT NULL,
    channel VARCHAR(30) NOT NULL
        CHECK (channel IN ('email', 'in_app', 'whatsapp', 'calendar', 'ops')),
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    idempotency_key TEXT NOT NULL UNIQUE,
    provider_message_id TEXT,
    status VARCHAR(30) NOT NULL
        CHECK (status IN ('sent', 'skipped_opt_out', 'skipped_quiet_hours', 'skipped_cap', 'failed', 'bounced')),
    error_code VARCHAR(80),
    delivered_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_delivery_logs_user_delivered
    ON public.automation_delivery_logs (user_id, delivered_at DESC);

CREATE INDEX IF NOT EXISTS idx_delivery_logs_workflow_delivered
    ON public.automation_delivery_logs (workflow_name, delivered_at DESC);

ALTER TABLE public.automation_delivery_logs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.automation_delivery_logs FROM anon, authenticated;
GRANT SELECT ON public.automation_delivery_logs TO authenticated;

DROP POLICY IF EXISTS "Users can view own automation delivery logs" ON public.automation_delivery_logs;
CREATE POLICY "Users can view own automation delivery logs"
    ON public.automation_delivery_logs
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- 5. Bounded 90-day Retention Cleanup Function (Service Role / Backend Worker Only)
CREATE OR REPLACE FUNCTION public.purge_expired_automation_records(retention_days INT DEFAULT 90)
RETURNS TABLE(deleted_outbox INT, deleted_delivery_logs INT)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_cutoff TIMESTAMPTZ := NOW() - make_interval(days => GREATEST(retention_days, 7));
    v_outbox INT := 0;
    v_logs INT := 0;
BEGIN
    DELETE FROM public.automation_outbox_events
    WHERE created_at < v_cutoff
      AND status IN ('dispatched', 'dead_letter');
    GET DIAGNOSTICS v_outbox = ROW_COUNT;

    DELETE FROM public.automation_delivery_logs
    WHERE delivered_at < v_cutoff;
    GET DIAGNOSTICS v_logs = ROW_COUNT;

    RETURN QUERY SELECT v_outbox, v_logs;
END;
$$;

REVOKE ALL ON FUNCTION public.purge_expired_automation_records(INT) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.purge_expired_automation_records(INT) TO service_role;
