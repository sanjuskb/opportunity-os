-- =============================================================================
-- Migration 20261206000001:
--   1. Authoritative Persistent Runtime Feature Flag (public.platform_runtime_settings)
--   2. One-Shot Manual Olostep Research Run Audit & Concurrency Lock (public.olostep_research_runs)
--   3. Additive Run & Provider-Reported Credit Attribution on public.olostep_usage_logs
-- =============================================================================

SET LOCAL search_path = public, extensions;

-- -----------------------------------------------------------------------------
-- 1. One-Shot Olostep Manual Research Runs (Concurrency + Audit + Metrics)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.olostep_research_runs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    job_id TEXT NOT NULL UNIQUE,
    idempotency_key TEXT UNIQUE,
    initiated_by UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    status VARCHAR(20) NOT NULL DEFAULT 'QUEUED' CHECK (
        status IN ('QUEUED', 'RUNNING', 'COMPLETED', 'FAILED', 'CANCELLED')
    ),
    query TEXT NOT NULL,
    request_params JSONB NOT NULL DEFAULT '{}'::jsonb,
    activated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    cancel_requested_at TIMESTAMPTZ,
    cancelled_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    provider_calls_count INT NOT NULL DEFAULT 0 CHECK (provider_calls_count >= 0),
    credits_consumed INT CHECK (credits_consumed IS NULL OR credits_consumed >= 0),
    results_discovered INT NOT NULL DEFAULT 0 CHECK (results_discovered >= 0),
    results_accepted INT NOT NULL DEFAULT 0 CHECK (results_accepted >= 0),
    results_duplicate INT NOT NULL DEFAULT 0 CHECK (results_duplicate >= 0),
    results_rejected INT NOT NULL DEFAULT 0 CHECK (results_rejected >= 0),
    failure_reason TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enforce globally at the database level that at most one manual run may be QUEUED or RUNNING.
CREATE UNIQUE INDEX IF NOT EXISTS uq_olostep_research_runs_single_active
    ON public.olostep_research_runs ((1))
    WHERE status IN ('QUEUED', 'RUNNING');

CREATE INDEX IF NOT EXISTS idx_olostep_research_runs_created_at
    ON public.olostep_research_runs (created_at DESC);

CREATE INDEX IF NOT EXISTS idx_olostep_research_runs_initiator
    ON public.olostep_research_runs (initiated_by, created_at DESC);

DROP TRIGGER IF EXISTS trg_olostep_research_runs_updated_at ON public.olostep_research_runs;
CREATE TRIGGER trg_olostep_research_runs_updated_at
    BEFORE UPDATE ON public.olostep_research_runs
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.olostep_research_runs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.olostep_research_runs FROM anon, authenticated;

-- -----------------------------------------------------------------------------
-- 2. Authoritative Global Runtime Settings / Feature Flags (Fail-Closed Default)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.platform_runtime_settings (
    setting_key VARCHAR(80) PRIMARY KEY,
    is_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    active_run_id UUID REFERENCES public.olostep_research_runs(id) ON DELETE SET NULL,
    updated_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_platform_runtime_settings_updated_at ON public.platform_runtime_settings;
CREATE TRIGGER trg_platform_runtime_settings_updated_at
    BEFORE UPDATE ON public.platform_runtime_settings
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.platform_runtime_settings ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.platform_runtime_settings FROM anon, authenticated;

INSERT INTO public.platform_runtime_settings (setting_key, is_enabled, metadata)
VALUES (
    'olostep_live_intelligence',
    FALSE,
    '{"mode": "one_shot_admin_only", "scheduled_cron_allowed": false}'::jsonb
)
ON CONFLICT (setting_key) DO NOTHING;

-- -----------------------------------------------------------------------------
-- 3. Additive Run & Credit Attribution on Olostep Telemetry (Preserves History)
-- -----------------------------------------------------------------------------
ALTER TABLE public.olostep_usage_logs
    ADD COLUMN IF NOT EXISTS run_id UUID REFERENCES public.olostep_research_runs(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS credits_consumed INT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_olostep_usage_logs_credits_non_negative'
    ) THEN
        ALTER TABLE public.olostep_usage_logs
            ADD CONSTRAINT chk_olostep_usage_logs_credits_non_negative
            CHECK (credits_consumed IS NULL OR credits_consumed >= 0);
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_olostep_usage_logs_run_id
    ON public.olostep_usage_logs (run_id)
    WHERE run_id IS NOT NULL;
