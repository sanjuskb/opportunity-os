-- =============================================================================
-- Opportunity OS (NexteRaS) - Strict Environment A vs B Isolation,
-- Verification Freshness Lifecycle, Olostep Telemetry, Fictional Sandbox
-- Partner Companies & RBAC Governance Hardening
-- Version: 20261128000001
-- =============================================================================

SET LOCAL search_path = public, extensions;

-- -----------------------------------------------------------------------------
-- 1. Fictional Controlled Sandbox Partner Companies (Environment B)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.simulation_companies (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    tagline TEXT NOT NULL,
    description TEXT NOT NULL,
    industry TEXT NOT NULL,
    headquarters TEXT NOT NULL,
    logo_svg_url TEXT,
    banner_color TEXT DEFAULT '#0EA5E9',
    hiring_announcements JSONB NOT NULL DEFAULT '[]'::jsonb,
    simulation_badge TEXT NOT NULL DEFAULT 'CONTROLLED SANDBOX SIMULATION',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);

DROP TRIGGER IF EXISTS trg_simulation_companies_updated_at ON public.simulation_companies;
CREATE TRIGGER trg_simulation_companies_updated_at
    BEFORE UPDATE ON public.simulation_companies
    FOR EACH ROW
    EXECUTE FUNCTION public.set_updated_at();

ALTER TABLE public.simulation_companies ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Simulation companies are publicly readable" ON public.simulation_companies;
CREATE POLICY "Simulation companies are publicly readable"
    ON public.simulation_companies
    FOR SELECT
    TO anon, authenticated
    USING (true);

-- -----------------------------------------------------------------------------
-- 2. Olostep Usage & Discovery Quality Telemetry
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS public.olostep_usage_logs (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    operation_type VARCHAR(30) NOT NULL CHECK (
        operation_type IN ('search', 'scrape', 'answer', 'crawl', 'map', 'batch', 'monitor', 'verify')
    ),
    query_or_url TEXT NOT NULL,
    country_code VARCHAR(10),
    location_filter TEXT,
    http_status INT,
    results_found INT DEFAULT 0,
    results_accepted INT DEFAULT 0,
    results_filtered_noise INT DEFAULT 0,
    latency_ms INT DEFAULT 0,
    error_message TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_olostep_usage_logs_created_at
    ON public.olostep_usage_logs (created_at DESC);

ALTER TABLE public.olostep_usage_logs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own olostep usage logs" ON public.olostep_usage_logs;
CREATE POLICY "Users can view own olostep usage logs"
    ON public.olostep_usage_logs
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

-- -----------------------------------------------------------------------------
-- 3. Strict Environment A (Real) vs Environment B (Simulation) Columns on Opportunities
-- -----------------------------------------------------------------------------
ALTER TABLE public.opportunities
    ADD COLUMN IF NOT EXISTS opportunity_environment VARCHAR(20) NOT NULL DEFAULT 'real',
    ADD COLUMN IF NOT EXISTS is_simulated BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS source_type VARCHAR(40) NOT NULL DEFAULT 'external_web',
    ADD COLUMN IF NOT EXISTS simulation_company_id UUID REFERENCES public.simulation_companies(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS application_execution_mode VARCHAR(30) NOT NULL DEFAULT 'external_manual',
    ADD COLUMN IF NOT EXISTS verification_status VARCHAR(40) NOT NULL DEFAULT 'newly_discovered',
    ADD COLUMN IF NOT EXISTS verification_checked_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS verification_http_status INT,
    ADD COLUMN IF NOT EXISTS verification_error TEXT,
    ADD COLUMN IF NOT EXISTS source_domain TEXT,
    ADD COLUMN IF NOT EXISTS country TEXT DEFAULT 'India',
    ADD COLUMN IF NOT EXISTS state TEXT,
    ADD COLUMN IF NOT EXISTS city TEXT,
    ADD COLUMN IF NOT EXISTS work_mode VARCHAR(20) DEFAULT 'onsite',
    ADD COLUMN IF NOT EXISTS experience_level VARCHAR(30) DEFAULT 'internship';

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_opportunities_environment') THEN
        ALTER TABLE public.opportunities
            ADD CONSTRAINT chk_opportunities_environment
            CHECK (opportunity_environment IN ('real', 'simulation'));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_opportunities_env_sim_parity') THEN
        ALTER TABLE public.opportunities
            ADD CONSTRAINT chk_opportunities_env_sim_parity
            CHECK (
                (opportunity_environment = 'simulation' AND is_simulated = TRUE)
                OR (opportunity_environment = 'real' AND is_simulated = FALSE)
            );
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_opportunities_execution_mode') THEN
        ALTER TABLE public.opportunities
            ADD CONSTRAINT chk_opportunities_execution_mode
            CHECK (application_execution_mode IN ('external_manual', 'sandbox_autonomous', 'internal_direct'));
    END IF;

    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'chk_opportunities_verification_status') THEN
        ALTER TABLE public.opportunities
            ADD CONSTRAINT chk_opportunities_verification_status
            CHECK (
                verification_status IN (
                    'newly_discovered',
                    'accessible_verified',
                    'potentially_expired',
                    'expired_or_removed',
                    'unable_to_verify'
                )
            );
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_opportunities_env_active_created
    ON public.opportunities (opportunity_environment, is_active, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_opportunities_verification
    ON public.opportunities (verification_status, verification_checked_at);

CREATE INDEX IF NOT EXISTS idx_opportunities_location_geo
    ON public.opportunities (country, state, city);

-- Backfill source_domain safely where missing
UPDATE public.opportunities
SET source_domain = lower(split_part(regexp_replace(source_url, '^https?://', ''), '/', 1))
WHERE source_domain IS NULL
  AND source_url ~* '^https?://';

-- -----------------------------------------------------------------------------
-- 4. RBAC Role Upgrade Requests & Profile Column Governance Hardening
-- -----------------------------------------------------------------------------
REVOKE UPDATE (user_role) ON public.profiles FROM authenticated;

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS role_verification_status VARCHAR(30) NOT NULL DEFAULT 'verified',
    ADD COLUMN IF NOT EXISTS verified_organization_id UUID REFERENCES public.organizations(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS verified_university_name TEXT;

CREATE TABLE IF NOT EXISTS public.role_upgrade_requests (
    id UUID PRIMARY KEY DEFAULT extensions.uuid_generate_v4(),
    user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
    requested_role VARCHAR(30) NOT NULL CHECK (requested_role IN ('company', 'university')),
    organization_name TEXT NOT NULL,
    work_email TEXT NOT NULL,
    verification_evidence TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
    reviewed_by UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

ALTER TABLE public.role_upgrade_requests ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can view own role upgrade requests" ON public.role_upgrade_requests;
CREATE POLICY "Users can view own role upgrade requests"
    ON public.role_upgrade_requests
    FOR SELECT
    TO authenticated
    USING (auth.uid() = user_id);

DROP POLICY IF EXISTS "Users can submit own role upgrade requests" ON public.role_upgrade_requests;
CREATE POLICY "Users can submit own role upgrade requests"
    ON public.role_upgrade_requests
    FOR INSERT
    TO authenticated
    WITH CHECK (auth.uid() = user_id AND status = 'pending');

-- -----------------------------------------------------------------------------
-- 5. Idempotent Seed of 3 Environment B Fictional Sandbox Companies & Internships
-- -----------------------------------------------------------------------------
INSERT INTO public.simulation_companies (
    id, slug, name, tagline, description, industry, headquarters, logo_svg_url, banner_color, hiring_announcements, simulation_badge
) VALUES
(
    'b0000000-0000-0000-0000-000000000101',
    'kaveri-cloud-labs-sandbox',
    'Kaveri Cloud Labs (NexteRaS Sandbox)',
    'Controlled Simulation Environment — Distributed Systems & Backend Internships',
    'Fictional simulation company built inside NexteRaS Sandbox to let Indian engineering students practice end-to-end eligibility verification, tailored ATS resumes, approval gates, and Chromium form automation safely without contacting any external employer.',
    'Cloud Infrastructure (Simulated)',
    'Bengaluru, Karnataka (Sandbox Campus)',
    '/sandbox-logos/kaveri-cloud.svg',
    '#0EA5E9',
    '["2026-27 Backend & SRE Simulation Cohort Open", "Includes live Playwright autofill & human-in-the-loop M11 approval testbench"]'::jsonb,
    'CONTROLLED SANDBOX SIMULATION'
),
(
    'b0000000-0000-0000-0000-000000000102',
    'nalanda-finops-sandbox',
    'Nalanda AI & FinOps Labs (NexteRaS Sandbox)',
    'Controlled Simulation Environment — Applied LLM & ML Engineering Internships',
    'Fictional AI & Quantitative Systems simulation partner hosted exclusively inside NexteRaS Sandbox. Supports multi-step LangGraph M01-M11 evaluation, NLI resume tailoring, and verifiable sandbox submission receipts.',
    'Applied AI & ML (Simulated)',
    'Hyderabad, Telangana (Sandbox Campus)',
    '/sandbox-logos/nalanda-finops.svg',
    '#8B5CF6',
    '["2026-27 Applied ML & LLM Simulation Fellowship Open", "Preconfigured eligibility rubric & sandbox interview preparation"]'::jsonb,
    'CONTROLLED SANDBOX SIMULATION'
),
(
    'b0000000-0000-0000-0000-000000000103',
    'deccan-robotics-sandbox',
    'Deccan Robotics & Edge Systems (NexteRaS Sandbox)',
    'Controlled Simulation Environment — Full-Stack TypeScript & Edge Telemetry Internships',
    'Fictional robotics & frontend telemetry simulation company in NexteRaS Sandbox. Enables safe automated form fill testing, screenshot inspection, and mock recruiter review workflows.',
    'Robotics & Edge Systems (Simulated)',
    'Pune, Maharashtra (Sandbox Campus)',
    '/sandbox-logos/deccan-robotics.svg',
    '#10B981',
    '["Frontend Telemetry & Edge Systems Sandbox Cohort Open", "Safe simulated ATS submission & recruiter shortlist pipeline"]'::jsonb,
    'CONTROLLED SANDBOX SIMULATION'
)
ON CONFLICT (slug) DO NOTHING;

INSERT INTO public.opportunities (
    id, title, organization, location, type, description, stipend_or_salary, deadline,
    source_url, source_provider, is_active,
    opportunity_environment, is_simulated, source_type, simulation_company_id, application_execution_mode,
    verification_status, verification_checked_at, source_domain, country, state, city, work_mode, experience_level
) VALUES
(
    'a0000000-0000-0000-0000-000000000101',
    'Distributed Systems Backend Intern (Sandbox)',
    'Kaveri Cloud Labs (NexteRaS Sandbox)',
    'Bengaluru, Karnataka / Hybrid',
    'internship',
    '[SANDBOX SIMULATION] Practice automated application workflows on a realistic Indian SaaS backend internship. Work on FastAPI microservices, PostgreSQL pgvector search, Redis queues, and container reliability inside the NexteRaS controlled sandbox.',
    'Simulated INR 45,000 / month',
    NOW() + INTERVAL '90 days',
    '/sandbox/apply/kaveri-cloud-backend-intern',
    'simulation_sandbox',
    TRUE,
    'simulation',
    TRUE,
    'simulation_sandbox',
    'b0000000-0000-0000-0000-000000000101',
    'sandbox_autonomous',
    'accessible_verified',
    NOW(),
    'sandbox.nexteras.local',
    'India',
    'Karnataka',
    'Bengaluru',
    'hybrid',
    'internship'
),
(
    'a0000000-0000-0000-0000-000000000102',
    'Applied ML & LLM Engineer Intern (Sandbox)',
    'Nalanda AI & FinOps Labs (NexteRaS Sandbox)',
    'Hyderabad, Telangana',
    'internship',
    '[SANDBOX SIMULATION] Simulated Applied AI role focusing on multilingual retrieval, sentence-transformers bi-encoders, and NLI hallucination verification. Supports full Playwright Chromium form fill & M11 human approval gate inside NexteRaS Sandbox.',
    'Simulated INR 50,000 / month',
    NOW() + INTERVAL '90 days',
    '/sandbox/apply/nalanda-applied-ml-intern',
    'simulation_sandbox',
    TRUE,
    'simulation',
    TRUE,
    'simulation_sandbox',
    'b0000000-0000-0000-0000-000000000102',
    'sandbox_autonomous',
    'accessible_verified',
    NOW(),
    'sandbox.nexteras.local',
    'India',
    'Telangana',
    'Hyderabad',
    'onsite',
    'internship'
),
(
    'a0000000-0000-0000-0000-000000000103',
    'Full-Stack TypeScript & Telemetry Intern (Sandbox)',
    'Deccan Robotics & Edge Systems (NexteRaS Sandbox)',
    'Pune, Maharashtra / Remote',
    'internship',
    '[SANDBOX SIMULATION] Simulated full-stack engineering internship building Next.js real-time observability dashboards and robot fleet telemetry UIs. Ideal for testing NexteRaS resume tailoring and sandbox application submission.',
    'Simulated INR 38,000 / month',
    NOW() + INTERVAL '90 days',
    '/sandbox/apply/deccan-fullstack-intern',
    'simulation_sandbox',
    TRUE,
    'simulation',
    TRUE,
    'simulation_sandbox',
    'b0000000-0000-0000-0000-000000000103',
    'sandbox_autonomous',
    'accessible_verified',
    NOW(),
    'sandbox.nexteras.local',
    'India',
    'Maharashtra',
    'Pune',
    'remote',
    'internship'
)
ON CONFLICT (id) DO NOTHING;

INSERT INTO public.opportunity_eligibility (
    opportunity_id,
    eligible_batches,
    eligible_degrees,
    eligible_branches,
    min_cgpa,
    required_skills,
    preferred_skills,
    allowed_locations,
    remote_allowed,
    max_active_backlogs
) VALUES
(
    'a0000000-0000-0000-0000-000000000101',
    ARRAY[2026, 2027, 2028],
    ARRAY['B.Tech', 'B.E.', 'M.Tech', 'MCA'],
    ARRAY['Computer Science', 'Information Technology'],
    7.00,
    ARRAY['Python', 'FastAPI', 'SQL'],
    ARRAY['PostgreSQL', 'Docker', 'Redis'],
    ARRAY['Bengaluru', 'Hybrid'],
    TRUE,
    0
),
(
    'a0000000-0000-0000-0000-000000000102',
    ARRAY[2026, 2027, 2028],
    ARRAY['B.Tech', 'B.E.', 'M.Tech', 'BSc', 'MSc'],
    ARRAY['Computer Science', 'AI & Data Science', 'Electronics and Communication'],
    7.50,
    ARRAY['Python', 'Machine Learning', 'SQL'],
    ARRAY['PyTorch', 'NLP'],
    ARRAY['Hyderabad'],
    FALSE,
    0
),
(
    'a0000000-0000-0000-0000-000000000103',
    ARRAY[2026, 2027, 2028],
    ARRAY['B.Tech', 'B.E.', 'BCA', 'MCA'],
    ARRAY['Computer Science', 'Information Technology', 'Electronics and Communication'],
    6.50,
    ARRAY['TypeScript', 'React', 'SQL'],
    ARRAY['Next.js', 'Tailwind'],
    ARRAY['Pune', 'Remote'],
    TRUE,
    1
)
ON CONFLICT (opportunity_id) DO NOTHING;
