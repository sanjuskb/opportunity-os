# NexteRaS — Supabase Schema Alignment, Backup & Safe Cutover Plan

## 1. Pre-Cutover Audit & Saved Snapshot

Before modifying any hosted schema, a read-only audit and full JSON snapshot of hosted project `bmaousfsdtqudvmbbhmb` (`aws-1-ap-northeast-1.pooler.supabase.com:5432`) were captured cleanly outside Git (`scratch/hosted_supabase_backup_20261128.json`):

- **Existing Hosted Users/Profiles:** `3` rows in `auth.users` & `public.profiles` (all `24` other `public.*` tables currently hold `0` rows).
- **Hosted `storage.buckets`:** `[]` (missing private `resumes` bucket).
- **Hosted `supabase_migrations.schema_migrations`:** `20261123000001`, `20261126000001`, `20261126000002`, `20261126000003`, `20261126000004`.
- **Missing Migrations on Hosted vs. Local Docker Postgres:**
  - `20261125000001_add_minilm_384_embeddings.sql` *(redundant/already superseded idempotently by `20261126000002`)*
  - `20261127000001_resume_storage_and_metadata.sql`
  - `20261127000002_eligibility_columns_and_student_embeddings.sql`
  - `20261127000003_organizations_and_research_provenance.sql`
  - `20261127000004_role_portals_interview_and_analytics.sql`
  - `20261128000001_environments_sandbox_verification_governance.sql`

## 2. Key Managed Supabase Ownership Finding

Probing `pg_class` on hosted Supabase showed:
- `storage.objects` is owned by `supabase_storage_admin` and ALREADY has `relrowsecurity = true`.
- Running raw `ALTER TABLE storage.objects ENABLE ROW LEVEL SECURITY;` from `postgres` role raises `must be owner of table objects`, whereas creating buckets via the Storage REST API (`POST /storage/v1/bucket` with `service_role`) or guarded DDL (`storage.buckets` + RLS policies created via Supabase SQL Editor with owner privileges) succeeds cleanly.

## 3. Non-Destructive Cutover Procedure

1. **Zero Data Overwrite Guarantee:** Every migration (`20261127000001`–`20261128000001`) uses `CREATE TABLE IF NOT EXISTS`, `ADD COLUMN IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, and `INSERT ... ON CONFLICT DO NOTHING`. Zero `DROP TABLE`, `TRUNCATE`, or `DELETE FROM auth.users / public.profiles` statements exist.
2. **Apply Public Schema Migrations (`20261127000002`, `000003`, `000004`, `20261128000001`) + `public.resumes` columns from `20261127000001`:** Execute inside transaction blocks against `HOSTED_DIRECT_URL` (`postgresql://postgres.<ref>:<url-encoded-pw>@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres?sslmode=require`) and insert corresponding versions into `supabase_migrations.schema_migrations`.
3. **Provision `resumes` Private Storage Bucket:** Create `resumes` (`public=false`, 5 MB limit, PDF/DOCX/TXT/MD/JSON MIME types) via Supabase Dashboard or Storage Admin API, then apply the 4 owner-scoped RLS policies in `storage.objects` via Supabase SQL Editor (where elevated role applies cleanly).
4. **Configure URI Encoding Carefully:** Because the Supabase database password contains `@`, all `postgresql+asyncpg://` / `postgresql://` DSNs MUST URL-encode `@` as `%40`.

## 4. Rollback Plan

If any post-cutover verification fails:
1. Application traffic stays pointed to `LOCAL_DB_PORT=15432` Docker Postgres cleanly without affecting hosted `auth.users` / `public.profiles`.
2. Because all added tables (`simulation_companies`, `olostep_usage_logs`, `role_upgrade_requests`, `student_embeddings`, `organizations`, `interview_sessions`, `university_verifications`) and columns are additive and nullable/defaulted, `auth.users` and existing `public.profiles` rows remain intact and restorable cleanly from the pre-cutover snapshot.

## 5. Manual Supabase Dashboard Actions Required by Project Owner

1. **Auth Email Templates (`Authentication -> Email Templates`):** Ensure **Confirm signup** and **Magic Link** templates include `{{ .Token }}` (6-digit OTP code) alongside `{{ .ConfirmationURL }}` (pointing to `https://<app-domain>/auth/callback?token_hash={{ .TokenHash }}&type=signup&next=/onboarding`).
2. **Resend Custom SMTP (`Project Settings -> Auth -> SMTP Settings`):** Enable custom SMTP (`smtp.resend.com:465`, user `resend`, password = rotated Resend API key) **after verifying your sender domain (`x.xyz`) in Resend Dashboard** (currently Resend `GET /domains` reports `0` verified custom domains).
3. **Google OAuth Provider (`Authentication -> Providers -> Google`):** Confirm Google Client ID, rotated Client Secret, and add Authorized Redirect URIs (`https://bmaousfsdtqudvmbbhmb.supabase.co/auth/v1/callback` + `https://x.xyz/auth/callback` / `http://localhost:3000/auth/callback`).
