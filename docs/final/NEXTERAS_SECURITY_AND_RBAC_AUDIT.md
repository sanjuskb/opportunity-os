# NexteRaS — Security, Privacy & RBAC Audit Report

**Audit Scope:** JWT Verification, SSR Guarding, IDOR Prevention, Role Escalation Hardening, SSRF/HTML/Magic-Byte Sanitization, Rate Limiting & Row-Level Security
**Primary Files:** `apps/api/app/core/{security.py,security_middleware.py}`, `apps/api/app/integrations/olostep.py`, `apps/api/app/services/{applications.py,resume_parser.py}`, `apps/web/src/{middleware.ts,lib/auth/route-guard.ts,lib/auth/redirect.ts}`, `supabase/migrations/20261126000001*`, `20261128000001*`

---

## 1. Access Control, RBAC & Privilege Boundaries

| Control Surface | Implementation Mechanism | Verification Result |
| :--- | :--- | :--- |
| **JWT Signature & Identity** | `require_supabase_role("authenticated")` verifies Supabase signature, issuer, and `authenticated` audience; user UUID extracted strictly from `sub`. Dev-only `ensure_for_user` bridge disables cleanly when `ENVIRONMENT=production`. | Unit tested (`test_auth_jwt.py`) & live authenticated E2E (`S03`–`S15`) |
| **SSR Protected Routes** | `apps/web/src/middleware.ts` enforces Supabase cookie checks across `15` `PROTECTED_PREFIXES`; unauthenticated navigation returns HTTP `307` redirecting to `/login?next=...` (`shouldFailClosedWithoutConfig` fails closed in production). | **PASS** (`S01`: all protected routes redirected `307`) |
| **Open Redirect Prevention** | `sanitizeNextPath` (`redirect.ts` & `api/v1/auth.py`) permits single-leading-slash relative paths only, rejecting `//` and `/\`. | Verified (`auth/callback/route.ts` + unit tests) |
| **PostgreSQL Column & Table RBAC** | `REVOKE UPDATE (user_role) ON public.profiles FROM authenticated;` (`20261128000001`); `role_upgrade_requests` RLS enforces `status = 'pending'` and `auth.uid() = user_id`. | Applied & verified in PG17 & Hosted Supabase DB |
| **API Role Escalation Block** | `PUT /api/v1/users/me` rejects `userRole` elevation and email modification (`403` / `422`); `_require_workspace_role` enforces portal separation (`/company/*`, `/university/*`). | **PASS** (`N05`, `N06`, `N07`: all `403 Forbidden`) |
| **Application State Machine** | `ApplicationService.update_status_by_client` restricts direct client updates to pre-approval transitions and rejects `approved`, `submitted`, `rejected`, `accepted` with `403`. | Verified in `applications.py` + integration tests |

---

## 2. Cross-User IDOR & Input/Upload Security

1. **Cross-User Ownership Enforcement**:
   - Every user-owned query applies `WHERE user_id = current_user.user_id` AND PostgreSQL RLS enforces `auth.uid() = user_id` across `32` enabled tables (`65` policies in `public`).
   - Negative E2E tests confirmed User B receives **`404 Not Found`** when requesting User A's resume PDF (`/api/v1/resumes/{id}/pdf`, `N03`) or User A's LangGraph agent session (`/api/v1/agents/sessions/{id}`, `N04`).
2. **Resume Upload Binary Validation (`resume_parser.py`)**:
   - Enforces `MAX_RESUME_UPLOAD_BYTES = 5 MiB`, `MAX_DOCX_UNCOMPRESSED_BYTES = 20 MiB` (zip-bomb defense), `%PDF-` header check, `PK\x03\x04` + `[Content_Types].xml` + `word/document.xml` OOXML inspection, and rejects binary NUL bytes in text/JSON payloads.
3. **SSRF & XSS Prevention (`olostep.py`)**:
   - `validate_public_http_url` blocks non-HTTP(S) schemes, `.local`/`.internal`/cloud metadata hosts (`169.254.169.254`, `metadata.google.internal`), and DNS-resolved private/loopback/reserved IP ranges (`HTTP 422` verified in `test_intelligence_live.py`).
   - `sanitize_scraped_text` strips active `<script>`, `<style>`, `<noscript>`, and inline `on*` attributes.
4. **HTTP Headers & Rate Limiting (`security_middleware.py`)**:
   - `SecurityHeadersMiddleware` sets `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy: camera=(), geolocation=()`, `X-XSS-Protection: 0`, `Cache-Control: no-store` on all private `/api/v1/{users,resumes,applications,career-passport,voice,agents}` paths, and `Strict-Transport-Security` when non-development & `!DEBUG`.
   - `rate_limit` uses atomic Redis `INCR` + `EXPIRE` buckets with lock-protected in-memory fallback (`60 req/min` default, `40 req/min` AI chat, `30 req/min` voice tickets).

---

## 3. Summary of Negative & Security Verification Paths (`10/10` Pass in E2E)

- Invalid login credentials error integrity (`invalid_login_password`) — **PASS**
- Cross-user Resume PDF IDOR (`404`) — **PASS**
- Cross-user Agent Session IDOR (`404`) — **PASS**
- Student role self-escalation block (`403`) — **PASS**
- Student -> Company portal endpoint block (`403`) — **PASS**
- Student -> University portal endpoint block (`403`) — **PASS**
- Environment A Playwright automation block (`403`) — **PASS**
- M11 human rejection aborts submission (`0` submitted for User B) — **PASS**
- Missing sandbox payload validation (`422`) — **PASS**
- Hosted `storage.objects` SQL policy parity gap documented cleanly in [NEXTERAS_SUPABASE_AND_AUTH_AUDIT.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/final/NEXTERAS_SUPABASE_AND_AUTH_AUDIT.md).
