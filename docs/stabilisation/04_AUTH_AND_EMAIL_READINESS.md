# NexteRaS — Phase 3: Hosted Supabase Auth, OAuth & Resend Email Readiness

**Audited:** 2026-11-30  
**Target Supabase Auth Endpoint:** `${SUPABASE_URL}/auth/v1`

---

## 1. Live Verification Results

| Component / Check | Method / Source | Observed State | Status |
| :--- | :--- | :--- | :--- |
| Supabase Auth `/auth/v1/settings` | Non-mutating HTTP GET (`apikey`) | HTTP `200`; `email: true`, `google: true`, `github: true`, `linkedin_oidc: true`, `anonymous_users: false`, `mailer_autoconfirm: false`, `disable_signup: false` | **Verified** |
| Supabase JWKS Endpoint (`/.well-known/jwks.json`) | Non-mutating HTTP GET | HTTP `200`; active asymmetric EC `P-256` (`ES256`, `kid: 2dc78c79-e0de-49d9-bc58-4b82f8a63b53`) | **Verified** |
| Backend JWT Verifier (`apps/api/app/core/security.py`) | `pytest tests\unit\test_auth_jwt.py -v` | **`12 passed in 0.56s`** — validates `ES256`/`RS256` JWKS & `HS256` secret, `exp`/`iat`/`aud`/`iss`/`sub` UUID & `role` claims, rejects `alg=none` & placeholders | **Verified** |
| Frontend Auth Middleware & Fail-Closed Guard (`apps/web/src/middleware.ts`, `route-guard.ts`, `redirect.ts`, `oauth.ts`) | `node --test tests\auth.test.js` | **`6 passed, 0 failed`** — fail-closed in `production` or when `NEXT_PUBLIC_ALLOW_DEV_BYPASS !== 'true'`, open-redirect protection via `sanitizeNextPath`, PKCE code + Email OTP `verifyOtp` exchange, OAuth metadata extraction | **Verified** |
| Resend API `/domains` (`https://api.resend.com/domains`) | Non-mutating HTTP GET (`Bearer RESEND_API_KEY`) | HTTP `200`; **`"data": []` (`0` domains registered or verified yet)** | **Pending Manual Domain & DNS** |

---

## 2. Codebase Auth Safety Assessment

- **No weakened local auth or dev token leakage:** `apps/web/src/lib/supabase/client.ts` and `server.ts` throw immediately if `NEXT_PUBLIC_SUPABASE_URL` / publishable key is missing (`middleware.ts` enforces fail-closed redirect to `/login`). `register/page.tsx` and `login/page.tsx` display honest delivery status messages via `formatAuthDeliveryError()` without exposing dev OTP codes.
- **OAuth Redirect Path:** `OAuthButtons.tsx` sends `redirectTo = ${window.location.origin}/auth/callback?next=${encodeURIComponent(nextPath)}` using `route.ts` PKCE exchange (`exchangeCodeForSession`) + fallback Email OTP verification (`verifyOtp`).
- **Role-Aware Landing Note (Addressed in Phase 6):** Currently `login/page.tsx` and `middleware.ts` default `?next` fallback to `/overview` even when signed-in Company or University users navigate directly to `/login` without a `?next` query parameter; Phase 6 updates `/login` post-auth redirect using the verified profile `userRole`.

---

## 3. Honest Email Delivery Status & Manual Action Checklist (`.xyz` Domain + Resend + Supabase SMTP)

**Status:** Resend API authentication succeeds (`200 OK`), **but zero sending domains exist yet in Resend (`[]`) and the user's `.xyz` domain DNS is not connected.** Live transactional email delivery (`signup` / `OTP` / `recovery`) MUST NOT be reported as verified until the following steps are executed manually in Resend, DNS Registrar, and Supabase Dashboard:

1. **Add `.xyz` domain in Resend:** Resend Dashboard -> **Domains** -> **Add Domain** -> recommend subdomain `mail.<yourdomain>.xyz` (isolates root web reputation).
2. **Publish DNS records at registrar (`Hostinger` / `Cloudflare` / `Namecheap`):**
   - `TXT` (`DKIM` key provided by Resend, e.g., `resend._domainkey.mail.<yourdomain>.xyz`)
   - `TXT` (`SPF` record on `send.mail` / bounce subdomain provided by Resend)
   - `MX` (`SPF/bounce` feedback subdomain provided by Resend)
   - Recommended `TXT` (`DMARC` on `_dmarc.<yourdomain>.xyz`: `v=DMARC1; p=none; rua=mailto:postmaster@<yourdomain>.xyz` initially)
3. **Wait for Resend Domain Status -> `Verified`** (`GET /domains` confirms `status: "verified"`).
4. **Configure Hosted Supabase Custom SMTP:** Supabase Dashboard -> **Authentication** -> **SMTP Settings** -> Enable Custom SMTP:
   - Host: `smtp.resend.com`
   - Port: `465` (`SMTPS`) or `587` (`STARTTLS`)
   - Username: `resend`
   - Password: `<RESEND_API_KEY>` (never commit to Git)
   - Sender email: `noreply@mail.<yourdomain>.xyz`, Sender name: `NexteRaS`
5. **Verify Supabase Auth URL Configuration:**
   - **Site URL:** production domain `https://<yourdomain>.xyz`
   - **Additional Redirect URLs:** `https://<yourdomain>.xyz/**`, `http://localhost:3000/**` (remove localhost before strict production lockdown if desired)
6. **Verify External OAuth Dashboards:**
   - **GitHub OAuth App & Google Cloud OAuth & LinkedIn OIDC:** ensure authorized callback URL points strictly to `${SUPABASE_URL}/auth/v1/callback` and Client ID/Secret in Supabase Providers match active OAuth apps.
7. **Live Email Smoke Test:** After DNS verification & SMTP update, test Password Signup, Email OTP (`6`-digit / Magic Link), and Password Reset against a real inbox and inspect Resend **Logs** (`Delivered`).
