-- =============================================================================
-- Migration 20261221000001:
--   1. Verifiable Submission Receipts Ledger (public.submission_receipts)
--   2. Server-Side Application Receipt Integrity & State Constraints
--   3. Idempotent Active Receipt Uniqueness (No duplicate successful receipts)
-- =============================================================================

SET LOCAL search_path = public, extensions;

-- -----------------------------------------------------------------------------
-- 1. Submission Receipts Ledger
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.submission_receipts (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    receipt_code VARCHAR(80) NOT NULL UNIQUE,
    application_id UUID NOT NULL REFERENCES public.applications(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    opportunity_id UUID NOT NULL REFERENCES public.opportunities(id) ON DELETE CASCADE,
    environment VARCHAR(20) NOT NULL CHECK (environment IN ('real_manual', 'simulation')),
    portal_identifier TEXT NOT NULL,
    submission_status VARCHAR(40) NOT NULL CHECK (
        submission_status IN (
            'submitted',
            'receipt_verified',
            'failed',
            'requires_manual_completion'
        )
    ),
    evidence_reference TEXT,
    integrity_hash VARCHAR(64) NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verified_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Enforce idempotent single verified/submitted receipt per application
CREATE UNIQUE INDEX IF NOT EXISTS uq_submission_receipts_active_app
    ON public.submission_receipts (application_id)
    WHERE submission_status IN ('submitted', 'receipt_verified');

CREATE INDEX IF NOT EXISTS idx_submission_receipts_user_id
    ON public.submission_receipts (user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_submission_receipts_application_id
    ON public.submission_receipts (application_id);

ALTER TABLE public.submission_receipts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.submission_receipts FROM anon, authenticated;
GRANT SELECT ON public.submission_receipts TO authenticated;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'submission_receipts'
          AND policyname = 'submission_receipts_select_own'
    ) THEN
        CREATE POLICY submission_receipts_select_own
            ON public.submission_receipts
            FOR SELECT
            TO authenticated
            USING (user_id = auth.uid());
    END IF;
END $$;

-- -----------------------------------------------------------------------------
-- 2. Additive Integrity Columns & Guardrail Constraint on public.applications
-- -----------------------------------------------------------------------------
ALTER TABLE public.applications
    ADD COLUMN IF NOT EXISTS receipt_id UUID REFERENCES public.submission_receipts(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS receipt_verified_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_error TEXT;

CREATE INDEX IF NOT EXISTS idx_applications_receipt_id
    ON public.applications (receipt_id)
    WHERE receipt_id IS NOT NULL;

DO $$
BEGIN
    -- Downgrade any legacy unreceipted 'submitted' / 'accepted' rows safely before adding invariant
    UPDATE public.applications
    SET
        status = 'failed',
        last_error = COALESCE(
            last_error,
            'Legacy unverified submission downgraded by receipt-integrity migration 20261221000001'
        )
    WHERE status IN ('submitted', 'receipt_verified', 'accepted')
      AND receipt_id IS NULL
      AND (confirmation_code IS NULL OR length(trim(confirmation_code)) < 6);

    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_applications_successful_requires_receipt'
    ) THEN
        ALTER TABLE public.applications
            ADD CONSTRAINT chk_applications_successful_requires_receipt
            CHECK (
                status NOT IN ('submitted', 'receipt_verified', 'accepted')
                OR receipt_id IS NOT NULL
                OR (confirmation_code IS NOT NULL AND length(trim(confirmation_code)) >= 6)
            );
    END IF;
END $$;
