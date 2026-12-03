# NexteRaS — Final Security, Environment Isolation & RBAC Audit Report

**Audit Date:** 2026-11-29  
**Backend Verified:** Live `uvicorn` (`127.0.0.1:8000`) + Local PG17 (`127.0.0.1:54332`) + Next.js Middleware (`127.0.0.1:3000`) + Hosted Supabase Storage RLS

---

## 1. Negative & Security Boundary Matrix (`N01`–`N10` — All PASS)

| ID | Security Control / Attack Vector Tested | Live Observed Result | Status |
| :--- | :--- | :--- | :--- |
| **N01** | Unauthenticated requests to 8 protected routes (`/users/me`, `/career-passport/canonical`, `/resumes`, `/applications`, `/watchtower/monitors`, `/company/candidates`, `/university/overview`, `/voice/tickets`, `/ml/health`) | All returned **HTTP 401 `urn:problem:unauthorized`** | **PASS** |
| **N02** | Student JWT (`user_role='student'`) calling Company & University portal endpoints (`/company/candidates`, `/company/applicants`, `/university/overview`, `/university/students`) | All returned **HTTP 403 `urn:problem:forbidden`** (`Role Access Restricted`) | **PASS** |
| **N03** | Cross-user resource access (User B reading/updating/deleting User A's resumes & Watchtower monitors) & Hosted Storage cross-user access | Backend REST returned **HTTP 404**; Hosted Storage returned **HTTP 400/404 `NoSuchKey`** / **403 `AccessDenied`** | **PASS** |
| **N04** | Environment A -> Environment B isolation bypass (`POST /applications/{real_id}/prepare-automation` & `POST /sandbox/submissions` with active Environment A `real` opportunity ID) | Both rejected with **HTTP 403 `urn:problem:real_external_submission_forbidden`** | **PASS** |
| **N05** | Manipulated `application_execution_mode` / external `source_url` & forged `X-NexteRaS-Approval-Token` | Forged header unauthenticated -> **HTTP 401**; unit regression verified manipulated `external_manual` mode & non-`/sandbox/` URL rejected with **HTTP 403** (`test_sandbox_submission_rejects_manipulated_execution_mode_or_external_url`) | **PASS** |
| **N06** | SSRF injection on Watchtower `POST` (`http://169.254.169.254/latest/meta-data/`) and `PATCH` (`http://127.0.0.1:8000/api/v1/health`) + production loopback sandbox URL (`127.0.0.1` alongside `localhost`) | Watchtower `POST`/`PATCH` rejected with **HTTP 422**; unit test `test_sandbox_production_blocks_both_localhost_and_127_loopback` confirmed **403** when `ENVIRONMENT=production` | **PASS** |
| **N07** | Elimination of legacy `/api/v1/auth/dev-email-fallback` endpoint & OTP leaks | Returned **HTTP 404 Not Found**; source search confirmed zero endpoint implementations remain | **PASS** |
| **N08** | Open redirect guard (`/auth/callback?next=//evil.com`) & Next.js middleware `/overview` auth gate | `/auth/callback?next=//evil.com` -> **307** to `/login?error=missing_oauth_code`; unauthenticated `/overview` -> **307** to `/login?next=%2Foverview` | **PASS** |
| **N09** | Invalid executable upload (`payload.exe`, `application/x-msdownload`) on `POST /api/v1/resumes/upload` | Rejected with **HTTP 422**; valid `.txt` accepted (`201`) | **PASS** |
| **N10** | WebSocket single-use ticket replay & session persistence | Second connection reusing `ticket1` rejected cleanly; `end_session` and `interrupted` persisted accurate statuses (`completed`, `interrupted`) | **PASS** |

---

## 2. Hardening Fixes Verified in This Audit

1. **Production Sandbox Loopback Guard ([playwright_runner.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/automation/playwright_runner.py#L160)):** Replaced static `allow_localhost_sandbox=True` with `allow_localhost_sandbox=(not settings.is_production)`, blocking both `localhost` and `127.0.0.1` in production mode.
2. **Defense-in-Depth Sandbox Submission Check ([sandbox.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/sandbox.py#L203-L218)):** Enforced `application_execution_mode == "sandbox_autonomous"` and `"/sandbox/" in source_url` on `POST /api/v1/sandbox/submissions` alongside `opportunity_environment == "simulation"` and `is_simulated == True`.
3. **Watchtower `PATCH` Strict Ownership & SSRF ([intelligence.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/intelligence.py#L1022-L1066)):** Scoped lookup strictly to `(monitor_id, current_user.user_id)` and applied `validate_public_http_url` on URL updates.
4. **Environment A UI Policy Check (Chrome S05):** Confirmed `/opportunities/[id]` displays the official external apply link and strictly omits autonomous submission actions for Environment A listings.
