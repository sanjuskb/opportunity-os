# NexteRaS — Supabase & Authentication Audit Report

**Identity Provider:** Supabase Auth (`@supabase/ssr`, PKCE OAuth, Password, OTP/Magic Link)
**Auth Modules:** `apps/web/src/components/auth/{AuthProvider.tsx,OAuthButtons.tsx}`, `apps/web/src/app/auth/callback/route.ts`, `apps/web/src/lib/auth/{oauth.ts,route-guard.ts,redirect.ts}`, `apps/web/src/middleware.ts`, `apps/api/app/core/security.py`, `apps/api/app/api/v1/auth.py`

---

## 1. Authentication Provider & Token Hygiene Verification

1. **Multi-Provider OAuth Integration (`OAUTH_PROVIDERS`):**
   - Rendered across `/login` and `/register` via `OAuthButtons`: `google` (`Google`), `github` (`GitHub`), and `linkedin_oidc` (`LinkedIn`).
   - Browser E2E `S02` confirmed all 3 provider buttons render on `/register`.
   - Redirect callback (`apps/web/src/app/auth/callback/route.ts`) exchanges PKCE `code` via `supabase.auth.exchangeCodeForSession` and verifies email `token_hash` across `signup`, `invite`, `magiclink`, `recovery`, `email_change`, and `email` while sanitizing `next` redirects via `sanitizeNextPath` (`/`-anchored, rejecting `//` and `/\`).
2. **Elimination of Development OTP / Verification Leak:**
   - `/api/v1/auth/dev-email-fallback` returns **`404 Not Found`** (verified in `S01` and FastAPI access logs).
   - Zero development OTP codes or fallback verification banners are exposed in `/register` or `/login` (`S02` DOM assertions + `apps/web/tests/auth.test.js`).
3. **Honest Error Handling (`formatAuthDeliveryError`):**
   - Preserves exact credential errors such as `"Invalid login credentials"` (`negative_paths.invalid_login_password` PASS in Chrome E2E) by restricting `invalid`-token rewrites strictly to messages mentioning `otp`, `token`, or `code`.
   - Surfaces upstream SMTP / mailer rejections and 60-second email cooldown limits cleanly without silently falling back to insecure code exposure.

---

## 2. Database Parity & Storage Security: Local PG17 vs Hosted Supabase PostgreSQL

Verified directly against live instances on 2026-11-29 (`127.0.0.1:54332` Local PG17 and `HOSTED_DATABASE_URL` Hosted Supabase):

| Metric / Object | Local PG17 (`127.0.0.1:54332`) | Hosted Supabase (`HOSTED_DATABASE_URL`) | Parity Status |
| :--- | :---: | :---: | :--- |
| `public` Domain Tables | `32` | `32` | **Aligned** |
| LangGraph Checkpoint Tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_migrations`, `checkpoint_writes`) | `4` | `0` | On-demand via `PostgresSaver.setup()` when cutting hosted runtime over |
| RLS-Enabled `public` Tables | `32` | `32` | **Aligned** |
| `public` Schema RLS Policies | `65` | `65` | **Aligned** |
| `storage.objects` RLS Policies | `4` | `4` | **VERIFIED COMPLETE**: `relrowsecurity: true`; `SELECT`/`INSERT`/`UPDATE`/`DELETE` policies (`nexteras_resumes_*_own`) active for `{authenticated}` checking `bucket_id = 'resumes'::text` and `(storage.foldername(name))[1] = (auth.uid())::text` |
| Extensions Installed | `pgcrypto`, `plpgsql`, `uuid-ossp`, `vector` | `pg_stat_statements`, `pgcrypto`, `plpgsql`, `supabase_vault`, `uuid-ossp`, `vector` | **Aligned** (`vector(384)` active on both) |
| Seeded `simulation_companies` | `3` | `3` | **Aligned** |
| Environment B Opportunities | `3` | `3` (`3/3` embeddings `ready`) | **Aligned** |
| Environment A External Opportunities | `133` active after discovery (baseline `112`; `101` ready embeddings at parity snapshot) | `0` | Local populated; hosted awaits external ingestion cron/job |
| Private `resumes` Storage Bucket | N/A (local sandbox dir) | Exists (`public: false`, `5MB` limit, 5 allowed MIME types) | **VERIFIED COMPLETE** |
| `supabase_migrations.schema_migrations` | Tracked locally | `9` rows (`20261127000001` & `20261128000002` absent from tracking table although columns already exist in `public.*`) | **Schema aligned; migration history backfill recommended** |
| Residual Audit Test Users | `0` | `0` | **Clean** |

### Independent Hosted Storage RLS Functional Verification (2026-11-29)

Executed live HTTP REST storage checks using two ephemeral authenticated Supabase users (immediately purged via Admin API):
- Owner upload, download (`45` bytes), update, and delete on own `auth.uid()` folder prefix -> **HTTP 200 OK**.
- Owner upload targeting another user's folder prefix -> **HTTP 400 / 403 `AccessDenied`** (`new row violates row-level security policy`).
- Anonymous requests to `/storage/v1/object/public/resumes/...` and `/storage/v1/object/resumes/...` -> **HTTP 400 / 404** (`NoSuchBucket` / `NoSuchKey`).
- Cross-user download -> **HTTP 400 / 404 `NoSuchKey`**; cross-user update and delete -> **HTTP 400 / 403 `AccessDenied`**.

---

## 3. External Account / Dashboard Actions Owned by Project Maintainer

Verification updated 2026-11-29:

1. **Hosted `storage.objects` RLS Policies — RESOLVED & VERIFIED**: All four owner-level policies (`nexteras_resumes_select_own`, `nexteras_resumes_insert_own`, `nexteras_resumes_update_own`, `nexteras_resumes_delete_own`) are active and functionally enforced on Hosted Supabase.
2. **OAuth Authorize Endpoints — VERIFIED AT AUTHORIZE HANDOFF (`302`/`303`)**: Probes to Supabase `/auth/v1/authorize` for `google`, `github` (`client_id=Ov23li...EHeo`), and `linkedin_oidc` (`app_id=265170279`) redirect cleanly to provider sign-in URLs with `error_hint_detected: false`. Interactive third-party OAuth consent completion remains a manual browser login step.
3. **Resend API Keys & Hosted Supabase Auth SMTP — EXTERNAL CONFIGURATION PENDING**:
   - Both maintainer-supplied Resend keys (`key_1`, `key_2`) validated **HTTP 200 OK** against `https://api.resend.com/domains` with `domains: []` (replacing the earlier invalid `.env` key that returned `HTTP 400`), and local `.env` was updated to `key_1`.
   - Because Resend reports `domains: []` (no verified sending domain yet) and Hosted Supabase Auth SMTP settings still need updating in the Supabase Dashboard, `POST /auth/v1/signup` and `/auth/v1/otp` still return **HTTP 500 `Error sending confirmation email`** in live `S01` testing. Verify a custom sender domain DNS in Resend and configure Supabase Dashboard Auth SMTP credentials with that verified sender to enable live email OTP delivery.
4. **Hosted `schema_migrations` Bookkeeping (Low Risk)**: Reconcile `supabase_migrations.schema_migrations` for `20261127000001_resume_storage_and_metadata` and `20261128000002_canonical_passport_and_application_meta` (whose DDL columns are already present in Hosted PostgreSQL) before running automated `supabase db push`.
