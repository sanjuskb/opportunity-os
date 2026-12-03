# NexteRaS — Security, Authentication & RBAC Plan

## 1. Authentication & Redirect Hardening

- **Supabase PKCE + OTP Flow:**
  - `/register` supports Password + Email Confirmation AND Passwordless Magic Link / 6-digit OTP (`verifyOtp` + cross-tab `onAuthStateChange` redirect directly to `/onboarding`).
  - `/login` redirects authenticated users cleanly via `sanitizeNextPath(next, '/overview')` (blocking open redirects like `//evil.com`).
  - `/auth/callback` handles both `?code=` PKCE OAuth exchange (`exchangeCodeForSession`) and `?token_hash=&type=` email verification links (`verifyOtp`).
- **Google OAuth Configuration:** Credentials stored strictly in untracked runtime `.env` / cloud secret manager; **rotate exposed development secrets prior to public production cutover**.

## 2. RBAC & Institutional Role Governance (`G4` Fix)

Previously, `20261127000004` granted direct `UPDATE (user_role) ON public.profiles TO authenticated`, and `PUT /api/v1/users/me` allowed any student to elevate themselves to `'company'` or `'university'` and view student PII in recruiter/university endpoints.

**Enforced Architecture:**
1. **Database Layer (`20261128000001`):**
   - `REVOKE UPDATE (user_role) ON public.profiles FROM authenticated;` prevents PostgREST clients from mutating `user_role` directly.
   - `public.role_upgrade_requests` table tracks every elevation request with RLS (`SELECT`/`INSERT` scoped to `auth.uid() = user_id` and `WITH CHECK (status = 'pending')`).
2. **Backend Service (`ProfileService` in [profiles.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/profiles.py)):**
   - `PUT /api/v1/users/me` permits switching back to `'student'` anytime, but raises **HTTP `403`** (`urn:problem:role_verification_required`) if an unverified account tries to set `user_role` to `'company'` or `'university'`.
   - `POST /api/v1/users/me/role-request` validates:
     - Rejects free webmail domains (`gmail.com`, `yahoo.com`, `outlook.com`, `hotmail.com`, `icloud.com`, `proton.me`) with HTTP `422` unless a matching `PORTAL_INVITE_CODE` is verified.
     - Unlocks `'university'` only for verified accredited domains (`.ac.in`, `.edu.in`, `.edu`, `.res.in`, `.ernet.in`) or valid invite code.
     - Unlocks `'company'` only after corporate domain verification and links `verified_organization_id` in `public.organizations`.
3. **Frontend UI:** `DashboardLayout.tsx` & `/role-selection` route unverified role switches cleanly to the verification form instead of issuing failing privilege requests.

## 3. Webhook & Environment Guardrails

- Olostep monitor webhook `POST /api/v1/research/olostep/webhook` fails closed (`HTTP 403`) unless `OLOSTEP_WEBHOOK_SECRET` is configured and matches header `X-Olostep-Secret`.
- `Settings.enforce_production_safety` enforces `DEBUG=false`, `SUPABASE_URL`/`SUPABASE_JWT_ISSUER`, and `REDIS_URL` whenever `ENVIRONMENT=production`.
