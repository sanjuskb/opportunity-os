-- Phase 2: Canonical Career Passport single-source-of-truth fields & Environment B application metadata
ALTER TABLE public.student_profiles
    ADD COLUMN IF NOT EXISTS phone text,
    ADD COLUMN IF NOT EXISTS linkedin_url text,
    ADD COLUMN IF NOT EXISTS github_url text,
    ADD COLUMN IF NOT EXISTS portfolio_url text,
    ADD COLUMN IF NOT EXISTS interests text[] NOT NULL DEFAULT '{}'::text[],
    ADD COLUMN IF NOT EXISTS career_goals text,
    ADD COLUMN IF NOT EXISTS preferred_roles text[] NOT NULL DEFAULT '{}'::text[],
    ADD COLUMN IF NOT EXISTS preferred_industries text[] NOT NULL DEFAULT '{}'::text[],
    ADD COLUMN IF NOT EXISTS languages text[] NOT NULL DEFAULT '{}'::text[];

ALTER TABLE public.career_passports
    ADD COLUMN IF NOT EXISTS work_experience jsonb NOT NULL DEFAULT '[]'::jsonb;

ALTER TABLE public.applications
    ADD COLUMN IF NOT EXISTS resume_id uuid REFERENCES public.resumes(id) ON DELETE SET NULL,
    ADD COLUMN IF NOT EXISTS applicant_notes text,
    ADD COLUMN IF NOT EXISTS questionnaire_answers jsonb NOT NULL DEFAULT '{}'::jsonb,
    ADD COLUMN IF NOT EXISTS confirmation_code text;
