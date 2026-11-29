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

## 2. Database Parity: Local PG17 vs Hosted Supabase PostgreSQL

Measured directly against live instances via `inspect_runtime_facts.py`:

| Metric / Object | Local PG17 (`127.0.0.1:15432`) | Hosted Supabase (`HOSTED_DATABASE_URL`) | Parity Status |
| :--- | :---: | :---: | :--- |
| `public` Domain Tables | `32` | `32` | **Aligned** |
| LangGraph Checkpoint Tables (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`) | `4` | `0` | On-demand via `PostgresSaver.setup()` when cutting hosted runtime over |
| RLS-Enabled `public` Tables | `32` | `32` | **Aligned** |
| `public` Schema RLS Policies | `65` | `65` | **Aligned** |
| `storage.objects` RLS Policies | `4` | `0` | **Action Required**: Non-owner DB role raises `InsufficientPrivilegeError`; apply owner SQL in Dashboard SQL Editor |
| Extensions Installed | `pgcrypto`, `plpgsql`, `uuid-ossp`, `vector` | `pg_stat_statements`, `pgcrypto`, `plpgsql`, `supabase_vault`, `uuid-ossp`, `vector` | **Aligned** (`vector` active on both) |
| Seeded `simulation_companies` | `3` | `3` | **Aligned** |
| Environment B Opportunities | `3` | `3` (`3/3` embeddings `ready`) | **Aligned** |
| Environment A External Opportunities | `112` (`101` ready embeddings total) | `0` | Local populated; hosted awaits external ingestion cron/job |
| Private `resumes` Storage Bucket | N/A (local sandbox dir) | Exists (`public: false`, HTTP `200`) | **Configured** |
| Residual Test Users | `0` | `0` (`2` stale interrupted users purged + verified) | **Clean** |

---

## 3. External Account / Dashboard Actions Owned by Project Maintainer

These 3 items live outside application source control and require maintainer dashboard credentials:

1. **Resend / Supabase Auth SMTP Key**: `.env` contains an invalid `RESEND_API_KEY` (Resend API rejects with HTTP `400 API key is invalid`), causing Hosted Supabase email OTP / signup delivery to return HTTP `500 Error sending confirmation email`. Supplying a valid verified-domain Resend API key in Supabase Auth SMTP settings resolves email OTP delivery without code changes.
2. **GitHub OAuth Client ID**: External Supabase Auth Provider settings carry an incorrect GitHub Client ID; Google and LinkedIn (`linkedin_oidc`) are active.
3. **Hosted `storage.objects` RLS Policies**: Run the 4 owner-level `CREATE POLICY` statements for bucket `'resumes'` (`auth.uid()` folder prefix isolation) inside the Supabase Dashboard SQL Editor as the database owner role.
