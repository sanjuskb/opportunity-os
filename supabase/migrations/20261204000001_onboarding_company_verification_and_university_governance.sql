-- =============================================================================
-- Migration 20261204000001:
--   1. Server-backed Student Onboarding Completion State (public.profiles)
--   2. RBAC Admin / Authorized Verifier Role Support (public.profiles)
--   3. Verified Company Registration, Indian Entity Identifiers, Documents & Audit
--   4. University Institutions (BVRIT Demo), Admin Memberships, Consent & Audit
-- =============================================================================

SET LOCAL search_path = public, extensions;

-- -----------------------------------------------------------------------------
-- 1. Student Onboarding Completion State & Authorized Verifier Role on Profiles
-- -----------------------------------------------------------------------------
ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS onboarding_completed BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS onboarding_completed_at TIMESTAMPTZ;

-- Keep onboarding completion and role columns strictly backend/service_role controlled.
REVOKE UPDATE (onboarding_completed, onboarding_completed_at) ON public.profiles FROM authenticated;

ALTER TABLE public.profiles
    DROP CONSTRAINT IF EXISTS chk_profiles_user_role;

ALTER TABLE public.profiles
    ADD CONSTRAINT chk_profiles_user_role
    CHECK (user_role IN ('student', 'company', 'university', 'admin'));

-- Preserve existing students who already completed real academic onboarding data
-- so they are never forced to repeat onboarding.
UPDATE public.profiles p
SET onboarding_completed = TRUE,
    onboarding_completed_at = COALESCE(p.onboarding_completed_at, sp.updated_at, sp.created_at, NOW())
FROM public.student_profiles sp
WHERE sp.user_id = p.id
  AND COALESCE(p.user_role, 'student') = 'student'
  AND NULLIF(BTRIM(sp.college_name), '') IS NOT NULL
  AND sp.college_name <> 'Pending College Details'
  AND NULLIF(BTRIM(sp.degree), '') IS NOT NULL
  AND NULLIF(BTRIM(sp.branch), '') IS NOT NULL
  AND p.onboarding_completed = FALSE;

-- -----------------------------------------------------------------------------
-- 2. Company Verification Architecture (Indian Corporate Ecosystem Ready)
-- -----------------------------------------------------------------------------
ALTER TABLE public.organizations
    ADD COLUMN IF NOT EXISTS verification_status VARCHAR(32) NOT NULL DEFAULT 'NOT_SUBMITTED',
    ADD COLUMN IF NOT EXISTS company_type VARCHAR(60),
    ADD COLUMN IF NOT EXISTS cin VARCHAR(21),
    ADD COLUMN IF NOT EXISTS gstin VARCHAR(15),
    ADD COLUMN IF NOT EXISTS udyam_number VARCHAR(25),
    ADD COLUMN IF NOT EXISTS mca21_record_status VARCHAR(40) NOT NULL DEFAULT 'PLANNED_MANUAL_REVIEW',
    ADD COLUMN IF NOT EXISTS website_url TEXT,
    ADD COLUMN IF NOT EXISTS official_domain TEXT,
    ADD COLUMN IF NOT EXISTS domain_verified BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS registered_address TEXT,
    ADD COLUMN IF NOT EXISTS authorized_rep_name TEXT,
    ADD COLUMN IF NOT EXISTS authorized_rep_designation TEXT,
    ADD COLUMN IF NOT EXISTS authorized_rep_email TEXT,
    ADD COLUMN IF NOT EXISTS authorized_rep_phone TEXT,
    ADD COLUMN IF NOT EXISTS verification_notes TEXT,
    ADD COLUMN IF NOT EXISTS verification_review_notes TEXT,
    ADD COLUMN IF NOT EXISTS rejection_reason TEXT,
    ADD COLUMN IF NOT EXISTS verification_submitted_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS verification_reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS verification_reviewed_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS owner_user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'chk_organizations_verification_status'
    ) THEN
        ALTER TABLE public.organizations
            ADD CONSTRAINT chk_organizations_verification_status
            CHECK (
                verification_status IN (
                    'NOT_SUBMITTED',
                    'PENDING_REVIEW',
                    'UNDER_REVIEW',
                    'VERIFIED',
                    'REJECTED',
                    'NEEDS_MORE_INFORMATION'
                )
            );
    END IF;
END $$;

-- Preserve existing verified catalog organizations cleanly.
UPDATE public.organizations
SET verification_status = 'VERIFIED',
    official_domain = COALESCE(official_domain, domain),
    verification_reviewed_at = COALESCE(verification_reviewed_at, last_enriched_at, created_at, NOW())
WHERE is_verified IS TRUE
  AND verification_status = 'NOT_SUBMITTED';

CREATE INDEX IF NOT EXISTS idx_organizations_verification_status
    ON public.organizations (verification_status, updated_at DESC);

-- Prevent direct PostgREST reads/mutations of statutory identifiers, rep PII, or verification bypass fields
REVOKE ALL ON public.organizations FROM anon, authenticated;
GRANT SELECT (
    id, name, domain, official_domain, industry, headcount_range,
    funding_stage, description, hiring_velocity_score,
    is_verified, verification_status, company_type, website_url,
    domain_verified, last_enriched_at, created_at, updated_at
) ON public.organizations TO authenticated;
GRANT SELECT (
    id, name, domain, industry, headcount_range, funding_stage,
    description, hiring_velocity_score, is_verified,
    verification_status, website_url, domain_verified
) ON public.organizations TO anon;

-- Private Supabase Storage bucket for supporting company verification documents
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES (
    'company-documents',
    'company-documents',
    FALSE,
    5242880,
    ARRAY[
        'application/pdf',
        'image/png',
        'image/jpeg',
        'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    ]
)
ON CONFLICT (id) DO UPDATE
SET public = EXCLUDED.public,
    file_size_limit = EXCLUDED.file_size_limit,
    allowed_mime_types = EXCLUDED.allowed_mime_types;

DROP POLICY IF EXISTS "Users can view own company doc objects" ON storage.objects;
CREATE POLICY "Users can view own company doc objects"
    ON storage.objects
    FOR SELECT
    TO authenticated
    USING (
        bucket_id = 'company-documents'
        AND split_part(name, '/', 1) = auth.uid()::text
    );

DROP POLICY IF EXISTS "Users can upload own company doc objects" ON storage.objects;
CREATE POLICY "Users can upload own company doc objects"
    ON storage.objects
    FOR INSERT
    TO authenticated
    WITH CHECK (
        bucket_id = 'company-documents'
        AND split_part(name, '/', 1) = auth.uid()::text
    );

DROP POLICY IF EXISTS "Users can delete own company doc objects" ON storage.objects;
CREATE POLICY "Users can delete own company doc objects"
    ON storage.objects
    FOR DELETE
    TO authenticated
    USING (
        bucket_id = 'company-documents'
        AND split_part(name, '/', 1) = auth.uid()::text
    );

CREATE TABLE IF NOT EXISTS public.company_verification_documents (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    uploaded_by_user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    document_type VARCHAR(60) NOT NULL CHECK (
        document_type IN (
            'COI_MCA21',
            'GST_CERTIFICATE',
            'UDYAM_CERTIFICATE',
            'DOMAIN_PROOF',
            'AUTHORIZED_REP_ID',
            'OTHER'
        )
    ),
    original_filename VARCHAR(255) NOT NULL,
    mime_type VARCHAR(150) NOT NULL,
    file_size_bytes BIGINT NOT NULL CHECK (file_size_bytes > 0),
    file_sha256 VARCHAR(64) NOT NULL,
    storage_bucket TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_company_verification_docs_org
    ON public.company_verification_documents (organization_id, created_at DESC);

ALTER TABLE public.company_verification_documents ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Company owners and admins view verification docs" ON public.company_verification_documents;
CREATE POLICY "Company owners and admins view verification docs"
    ON public.company_verification_documents
    FOR SELECT
    TO authenticated
    USING (
        uploaded_by_user_id = auth.uid()
        OR EXISTS (
            SELECT 1 FROM public.profiles p
            WHERE p.id = auth.uid()
              AND (
                  p.user_role = 'admin'
                  OR (p.user_role = 'company' AND p.verified_organization_id = company_verification_documents.organization_id)
              )
        )
    );

CREATE TABLE IF NOT EXISTS public.company_verification_audit_logs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    organization_id UUID NOT NULL REFERENCES public.organizations(id) ON DELETE CASCADE,
    actor_user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    previous_status VARCHAR(32),
    new_status VARCHAR(32) NOT NULL,
    action VARCHAR(60) NOT NULL,
    notes TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_company_verification_audit_org
    ON public.company_verification_audit_logs (organization_id, created_at DESC);

ALTER TABLE public.company_verification_audit_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Company owners and admins view verification audit logs" ON public.company_verification_audit_logs;
CREATE POLICY "Company owners and admins view verification audit logs"
    ON public.company_verification_audit_logs
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.profiles p
            WHERE p.id = auth.uid()
              AND (
                  p.user_role = 'admin'
                  OR (p.user_role = 'company' AND p.verified_organization_id = company_verification_audit_logs.organization_id)
              )
        )
    );

-- -----------------------------------------------------------------------------
-- 3. University Institutions (BVRIT Demo), Tenant Memberships, Consent & Audit
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.university_institutions (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    name TEXT NOT NULL,
    short_name TEXT,
    domain TEXT NOT NULL UNIQUE,
    aliases TEXT[] NOT NULL DEFAULT '{}'::text[],
    city TEXT,
    state TEXT,
    is_demo_mode BOOLEAN NOT NULL DEFAULT TRUE,
    verification_status VARCHAR(40) NOT NULL DEFAULT 'DEMO_ACTIVE' CHECK (
        verification_status IN ('DEMO_ACTIVE', 'PENDING_OFFICIAL_VERIFICATION', 'OFFICIALLY_VERIFIED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_university_institutions_updated_at ON public.university_institutions;
CREATE TRIGGER trg_university_institutions_updated_at
    BEFORE UPDATE ON public.university_institutions
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.university_institutions ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Authenticated users can view university institutions" ON public.university_institutions;
CREATE POLICY "Authenticated users can view university institutions"
    ON public.university_institutions
    FOR SELECT
    TO authenticated
    USING (true);

INSERT INTO public.university_institutions (
    id,
    name,
    short_name,
    domain,
    aliases,
    city,
    state,
    is_demo_mode,
    verification_status
) VALUES (
    'c0000000-0000-0000-0000-000000000001',
    'B V Raju Institute of Technology (BVRIT)',
    'BVRIT',
    'bvrit.ac.in',
    ARRAY[
        'bvrit',
        'bvrit narsapur',
        'bvrit hyderabad',
        'b v raju institute of technology',
        'b.v. raju institute of technology'
    ],
    'Narsapur, Medak',
    'Telangana',
    TRUE,
    'DEMO_ACTIVE'
)
ON CONFLICT (domain) DO UPDATE
SET name = EXCLUDED.name,
    short_name = EXCLUDED.short_name,
    aliases = EXCLUDED.aliases,
    city = EXCLUDED.city,
    state = EXCLUDED.state,
    is_demo_mode = EXCLUDED.is_demo_mode;

CREATE TABLE IF NOT EXISTS public.university_admin_memberships (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    institution_id UUID NOT NULL REFERENCES public.university_institutions(id) ON DELETE CASCADE,
    admin_role VARCHAR(40) NOT NULL DEFAULT 'UNIVERSITY_ADMIN',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    authorized_email TEXT,
    granted_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_university_admin_memberships_inst
    ON public.university_admin_memberships (institution_id, is_active);

ALTER TABLE public.university_admin_memberships ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own university admin membership" ON public.university_admin_memberships;
CREATE POLICY "Users can view own university admin membership"
    ON public.university_admin_memberships
    FOR SELECT
    TO authenticated
    USING (
        auth.uid() = user_id
        OR EXISTS (
            SELECT 1 FROM public.profiles p
            WHERE p.id = auth.uid() AND p.user_role = 'admin'
        )
    );

CREATE TABLE IF NOT EXISTS public.student_institution_affiliations (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    student_profile_id UUID NOT NULL UNIQUE REFERENCES public.student_profiles(id) ON DELETE CASCADE,
    user_id UUID NOT NULL UNIQUE REFERENCES public.profiles(id) ON DELETE CASCADE,
    institution_id UUID REFERENCES public.university_institutions(id) ON DELETE SET NULL,
    declared_college_name TEXT NOT NULL,
    institutional_email_domain TEXT,
    affiliation_status VARCHAR(40) NOT NULL DEFAULT 'self_declared' CHECK (
        affiliation_status IN ('self_declared', 'domain_matched', 'institution_verified')
    ),
    consent_granted BOOLEAN NOT NULL DEFAULT FALSE,
    consent_scope VARCHAR(60) NOT NULL DEFAULT 'none' CHECK (
        consent_scope IN ('none', 'academic_only', 'academic_and_applications')
    ),
    consent_updated_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_student_institution_affiliations_updated_at ON public.student_institution_affiliations;
CREATE TRIGGER trg_student_institution_affiliations_updated_at
    BEFORE UPDATE ON public.student_institution_affiliations
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

CREATE INDEX IF NOT EXISTS idx_student_inst_affil_inst_consent
    ON public.student_institution_affiliations (institution_id, consent_granted);

ALTER TABLE public.student_institution_affiliations ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Students manage own institution affiliation" ON public.student_institution_affiliations;
CREATE POLICY "Students manage own institution affiliation"
    ON public.student_institution_affiliations
    FOR ALL
    TO authenticated
    USING (auth.uid() = user_id)
    WITH CHECK (auth.uid() = user_id);

DROP POLICY IF EXISTS "University admins view consented affiliated students" ON public.student_institution_affiliations;
CREATE POLICY "University admins view consented affiliated students"
    ON public.student_institution_affiliations
    FOR SELECT
    TO authenticated
    USING (
        consent_granted IS TRUE
        AND EXISTS (
            SELECT 1
            FROM public.university_admin_memberships uam
            JOIN public.profiles p ON p.id = uam.user_id
            WHERE uam.user_id = auth.uid()
              AND uam.is_active IS TRUE
              AND uam.institution_id = student_institution_affiliations.institution_id
              AND p.user_role = 'university'
        )
    );

-- Backfill non-consented affiliation links for existing students without fabricating consent
INSERT INTO public.student_institution_affiliations (
    student_profile_id,
    user_id,
    institution_id,
    declared_college_name,
    institutional_email_domain,
    affiliation_status,
    consent_granted,
    consent_scope
)
SELECT
    sp.id,
    sp.user_id,
    ui.id,
    sp.college_name,
    CASE WHEN POSITION('@' IN p.email) > 0 THEN lower(split_part(p.email, '@', 2)) ELSE NULL END,
    CASE
        WHEN ui.id IS NOT NULL AND lower(split_part(p.email, '@', 2)) = lower(ui.domain) THEN 'domain_matched'
        ELSE 'self_declared'
    END,
    FALSE,
    'none'
FROM public.student_profiles sp
JOIN public.profiles p ON p.id = sp.user_id
LEFT JOIN public.university_institutions ui
    ON lower(split_part(p.email, '@', 2)) = lower(ui.domain)
    OR lower(btrim(sp.college_name)) = ANY (ui.aliases)
    OR lower(btrim(sp.college_name)) = lower(ui.name)
    OR lower(btrim(sp.college_name)) = lower(COALESCE(ui.short_name, ''))
ON CONFLICT (student_profile_id) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.university_access_audit_logs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    institution_id UUID REFERENCES public.university_institutions(id) ON DELETE SET NULL,
    actor_user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    action VARCHAR(80) NOT NULL,
    target_student_profile_id UUID REFERENCES public.student_profiles(id) ON DELETE SET NULL,
    filters_used JSONB NOT NULL DEFAULT '{}'::jsonb,
    record_count INT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_university_access_audit_inst
    ON public.university_access_audit_logs (institution_id, created_at DESC);

ALTER TABLE public.university_access_audit_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "University admins and super admins view university audit logs" ON public.university_access_audit_logs;
CREATE POLICY "University admins and super admins view university audit logs"
    ON public.university_access_audit_logs
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1 FROM public.profiles p
            WHERE p.id = auth.uid() AND p.user_role = 'admin'
        )
        OR EXISTS (
            SELECT 1 FROM public.university_admin_memberships uam
            WHERE uam.user_id = auth.uid()
              AND uam.is_active IS TRUE
              AND uam.institution_id = university_access_audit_logs.institution_id
        )
    );
