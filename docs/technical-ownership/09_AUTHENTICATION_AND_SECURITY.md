# 09 — Authentication, Authorization & Multi-Layer Security

NexteRaS defends identity, tenant boundaries, secrets, and user privacy across every hop: **Browser -> Vercel Edge Middleware -> FastAPI Security Middleware -> JWT Verifier -> Service RBAC -> PostgreSQL RLS -> Supabase Storage**.

---

## 1. Identity Provider: Supabase Auth & Complete Email OTP Lifecycle

Supabase Auth (`bmaousfsdtqudvmbbhmb` in production, `http://127.0.0.1:54321` locally) is NexteRaS's **sole identity provider** supporting Email/Password, **6-digit Email OTP / Magic Link**, and OAuth (**Google**, **GitHub**, **LinkedIn OIDC**).

### 1.1 Complete Step-by-Step Email OTP Lifecycle `[VERIFIED IMPLEMENTED]` `[VERIFIED CONFIGURED]` `[VERIFIED TESTED]`
1. **Student Enters Email:** On `/login` or `/register`, the student chooses OTP/Magic Link (or Email+Password signup requiring confirmation).
2. **Frontend Calls Supabase Auth (`@supabase/ssr`):** `apps/web/src/app/login/page.tsx` / `register/page.tsx` calls `supabase.auth.signInWithOtp({ email, options: { shouldCreateUser: true, emailRedirectTo: '${origin}/auth/callback?next=...' } })` (with a 60s client resend cooldown).
3. **Supabase Generates 6-Digit OTP:** Controlled by `supabase/config.toml` (`otp_length = 6`, `otp_expiry = 3600` seconds) and custom HTML templates (`supabase/templates/magic_link.html` and `confirmation.html` containing `{{ .Token }}` and `{{ .ConfirmationURL }}`).
4. **Supabase Connects to Configured SMTP:** Production Supabase sends email via custom SMTP host **`smtp.resend.com`** on Port **`465`** using sender `notifications@mail.nexteras.terrafluxapp.xyz`.
5. **Resend Delivers Email:** Authenticated DNS (`SPF`, `DKIM`, `Return-Path` on `mail.nexteras.terrafluxapp.xyz`, isolated from root `terrafluxapp.xyz`) ensures inbox delivery (`last_event=delivered` verified live in `FINAL_DEPLOYMENT_REPORT.md`).
6. **Student Enters 6-Digit Code (or Clicks Link):**
   - *Code path:* Browser calls `supabase.auth.verifyOtp({ email, token, type: needsConfirmEmail ? 'signup' : 'email' })`.
   - *Link path:* Lands on `/auth/callback?token_hash=...&type=...` where `apps/web/src/app/auth/callback/route.ts` calls server-side `supabase.auth.verifyOtp({ token_hash, type })`.
7. **Session & Cookies Established:** `@supabase/ssr` stores session cookies on the browser domain; PostgreSQL trigger `on_auth_user_created` fires `handle_new_user()` to insert the user's `public.profiles` row (assigning default `user_role = 'student'`).
8. **JWT Issued & Used End-to-End:**
   - **Next.js Edge Middleware (`src/middleware.ts`):** Reads cookies and calls `supabase.auth.getUser()` on every protected route (redirecting unauthenticated traffic to `/login?next=...`).
   - **`AuthProvider.tsx`:** Injects `session.access_token` into `OpportunityApiClient`, automatically ensures backend DB profile via `GET /users/me`, and handles single-flight 401 refresh via `supabase.auth.refreshSession()`.
   - **FastAPI Backend (`core/security.py`):** Validates the `Authorization: Bearer <JWT>` signature on every protected API call.

### 1.2 OAuth + PKCE Flow (`lib/auth/oauth.ts`, `OAuthButtons.tsx`, `auth/callback/route.ts`)
- Clicking **Google**, **GitHub**, or **LinkedIn** calls `supabase.auth.signInWithOAuth({ provider, options: { redirectTo: '${origin}/auth/callback?next=...' } })`.
- `@supabase/ssr` automatically initiates **PKCE** (Proof Key for Code Exchange), storing a short-lived code verifier in browser cookies before redirecting to the external OAuth provider.
- Provider returns `?code=...` to `/auth/callback`, which verifies PKCE via `supabase.auth.exchangeCodeForSession(code)` server-side, looks up `profiles.user_role`, and redirects via `sanitizeNextPath()` (blocking open redirects like `//evil.com` or `/\evil`).

---

## 2. Backend JWT Verification, RBAC & Multi-Tenant Isolation

### 2.1 Stateless JWT Verification (`apps/api/app/core/security.py`) `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]`
- `SupabaseJWTVerifier` supports BOTH:
  - Asymmetric **`ES256` / `RS256`** via Supabase JWKS (`{SUPABASE_URL}/auth/v1/.well-known/jwks.json`, `PyJWKClient` with 5-minute TTL cache & automatic `kid` key rotation).
  - Symmetric **`HS256`** via `SUPABASE_JWT_SECRET` (rejects weak/placeholder keys `< 16` chars).
- Enforces `exp`, `iat` (`leeway = 5s` clock skew tolerance), `aud = "authenticated"`, `iss = effective_jwt_issuer` (strictly mandatory when `ENVIRONMENT=production`), required claims `["exp", "iat", "sub", "aud", "role"]`, `sub` UUID parsing, and `require_supabase_role("authenticated")` (rejecting `anon` tokens with `403`).

### 2.2 Workspace RBAC & Anti-Privilege-Escalation (`BUG-001`–`BUG-003` Fixes) `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]`
- Signup NEVER grants `company` or `university` access automatically (`register/page.tsx` stores `requested_role` safely while keeping `user_role = 'student'`).
- Calling `PUT /api/v1/users/me` with `{ "userRole": "company" }` fails with **`403`** unless `role_verification_status == "verified"` and `verified_organization_id` is already set.
- `POST /api/v1/users/me/role-request` auto-approves **only** if a valid `PORTAL_INVITE_CODE` is provided OR `current_user.email.lower() == work_email.lower()` against a non-consumer corporate / academic (`.ac.in`, `.edu.in`, `.edu`, `.res.in`, `.ernet.in`) domain. Otherwise requests stay `pending`.
- Company portal endpoints (`portals.py`) enforce `_require_verified_company_org` and `Opportunity.organization_id == org_id`. University portal endpoints enforce `_require_verified_university` and institution matching (`_college_matches_university`), returning `403` across institutions/tenants.

### 2.3 IDOR Protection & PostgreSQL Row-Level Security
- All user repositories (`applications.py`, `resumes.py`, `approvals.py`, `notifications.py`) scope SQL queries by `WHERE id = :id AND user_id = :uid` and return **`404 Not Found`** on cross-user access (`404`/`404`/`404` verified live across `GET`/`DELETE`/`PATCH` in `FINAL_PRODUCTION_SECURITY_REPORT.md`).
- **PostgreSQL RLS (`38/38` `public` tables + `storage.objects`):** Even if someone queries Supabase PostgREST directly with the public anon/user key, RLS restricts rows to `auth.uid()`, revokes client `UPDATE` on `public.applications`, restricts `profiles` `UPDATE` to `(full_name, avatar_url, preferred_language)`, and locks `checkpoints*`, `automation_outbox_events`, `opportunity_embeddings`, and `opportunity_sources` to `service_role` only.

---

## 3. Infrastructure, Webhook, Storage & Telemetry Security Controls

- **Security Headers & CORS (`apps/web/next.config.ts` & `apps/api/app/core/security_middleware.py`):**
  - `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, HSTS in production, `Cache-Control: no-store` on private API endpoints (`/users`, `/resumes`, `/applications`, `/career-passport`, `/voice`, `/agents`), and `CORSMiddleware` restricted to `cfg.CORS_ORIGINS`.
- **Rate Limiting:** Redis-backed per-token (`sha256[:16]`) or per-IP fixed-window rate limits with in-memory fallback (`429` + `Retry-After` RFC 7807).
- **SSRF & Scrape Sanitization (`olostep.py`):** `validate_public_http_url()` blocks private RFC1918/loopback/link-local/metadata IPs and non-HTTP schemes on both research discovery and Watchtower `POST`/`PATCH`.
- **Upload & Path Traversal Protection (`resumes.py`, `supabase_storage.py`, `playwright_runner.py`):** Enforces 5 MB limit, extension allowlist, magic-byte validation (`%PDF-`, `PK` ZIP/DOCX, UTF-8), UUID storage keys inside private `resumes` bucket, and `Path.resolve().relative_to()` traversal guards on screenshots and local dev files.
- **Webhook & Service Isolation (`n8n_internal.py`, `automation_outbox.py`):**
  - n8n routes accept only dedicated `N8N_SERVICE_TOKEN` (verified with `hmac.compare_digest`), explicitly rejecting `SUPABASE_SERVICE_ROLE_KEY` and `SUPABASE_JWT_SECRET` with `403`.
  - Webhooks verify `X-NexteRaS-Signature` HMAC-SHA256 + `300s` timestamp replay window and block M11 approval/role actions (`403`). *(Minor code note: `POST /api/v1/research/olostep/webhook` uses `!=` string compare rather than `hmac.compare_digest`.)*
- **Privacy & Secret Hygiene:**
  - Sentry (`Prevent Storing of IP Addresses` ON) & PostHog (`Discard client IP data` ON, Replay OFF, Autocapture OFF) scrub cookies, auth headers, `raw_text`, `master_content`, `transcript`, tokens (`phc_`, `sntry*`, `re_`, `AIza`, `sb_secret_`), and inline emails (`\b[A-Za-z0-9._%+\-]+@...`).
  - `.gitleaks.toml`, `.pre-commit-config.yaml`, and GitHub Actions (`security-checks.yml`) scan PRs/pushes continuously for leaked secrets and dependency CVEs.
