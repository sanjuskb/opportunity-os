# NexteRaS — Final Maintainer Manual Action Checklist

Actions outside application code that remain owned by the project maintainer before public production cutover:

---

## 1. Completed Since Previous Audit
- [x] **Hosted `storage.objects` RLS Policies Applied & Verified:** All 4 policies (`nexteras_resumes_{select,insert,update,delete}_own`) active on private bucket `resumes`, verified via live cross-user isolation tests (`200` owner / `403` & `404` denied).
- [x] **Resend API Key Replaced Locally:** Replaced invalid `.env` key (`400`) with verified `key_1` (`200 OK` on Resend API).
- [x] **GitHub & LinkedIn OAuth Client Configuration Fixed in Supabase:** Authorize probes for Google, GitHub (`Ov23li...EHeo`), and LinkedIn (`265170279`) all redirect cleanly (`302`/`303`) with zero `invalid client` hints.

---

## 2. Pending External Actions Required for Production Cutover

- [ ] **P0 — Verify Sending Domain in Resend & Configure Supabase Auth SMTP:**
  - Currently `https://api.resend.com/domains` returns `domains: []` for both keys (`key_1` & `key_2`), and Hosted Supabase `POST /auth/v1/signup` / `/auth/v1/otp` returns **`HTTP 500 Error sending confirmation email`**.
  - Action: Add and verify your sending domain DNS records (DKIM/SPF) in the Resend Dashboard, then enter `smtp.resend.com`, port `465` (or `587`), user `resend`, and your Resend API key in **Supabase Dashboard -> Authentication -> SMTP Settings**, and re-test `/register` Email OTP delivery.

- [ ] **P1 — Complete Interactive OAuth Consent Verification:**
  - Sign in once in a real browser via **Continue with Google**, **Continue with GitHub**, and **Continue with LinkedIn** against production redirect URLs to confirm external provider consent screens and callback exchange end-to-end.

- [ ] **P1 — Initialize Hosted Runtime Database Objects for Production Cutover:**
  - When pointing FastAPI / ARQ worker at `HOSTED_DATABASE_URL`:
    1. Run `PostgresSaver.setup()` (creates the `4` LangGraph checkpoint tables currently `0` on Hosted).
    2. Trigger initial Environment A `research_opportunities` / ARQ sync job (Hosted currently has `0` Environment A real listings vs `112–133` local).
    3. Backfill `supabase_migrations.schema_migrations` for `20261127000001` & `20261128000002` (schema columns already exist in Hosted DB) before automated `supabase db push`.

- [ ] **P2 — Configure Production Environment Secrets & Telemetry:**
  - Set `ENVIRONMENT=production`, `DEBUG=false`, production `CORS_ORIGINS`, restricted `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS` (loopback hosts already blocked automatically when `ENVIRONMENT=production`), `SENTRY_DSN` (currently unset), and `PORTAL_INVITE_CODE` for self-service role requests if enabled.

- [ ] **P2 (Intentionally Deferred Next Phase) — n8n Cloud Pro & DigiLocker/NAD:**
  - Build downstream n8n workflows and optional DigiLocker/NAD integration cleanly after production launch.
