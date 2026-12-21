# NexteRaS — Final Security, RBAC & Privacy Regression Report

**Audited Release:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**Policy:** Non-destructive production verification only; zero brute-force, zero credential leakage, zero Env A external submits.

---

## 1. Security Boundary Matrix (Live Production Verified)

| Security Control | Probe / Verification Performed | Observed Result | Status |
|---|---|---|---|
| **SSR Route Protection** | Unauthenticated requests across `15` protected Next.js routes (`/overview`, `/applications`, `/agent-control-center`, `/company/*`, `/university/*`, etc.) | All **`15/15`** returned **`307 -> /login?next=...`** (`AUTH-08`) | **PASS** |
| **Open-Redirect Sanitization** | Tested `/login?next=//evil.com` & `sanitizeNextPath` + `/auth/callback` malformed/error code flows | Blocked `//evil.com`; `3/3` `/auth/callback` error states degraded safely to `/login` or `/reset-password` | **PASS** |
| **CORS Enforcement** | Cross-origin API probe from unauthorized evil origin & `/ml/extract-resume` `503` response | Unauthorized origin rejected (**`400`**); allowed origin receives valid CORS headers even on `503` (`5a8e981`) | **PASS** |
| **Unauthenticated API Block** | Probed `8` `/api/v1/*` protected routes (`users/me`, `career-passport`, `resumes`, `applications`, `agents/*`, etc.) + `/ml/health` (`13:43:57Z`) without Bearer JWT | All **`9/9`** returned **`401 Unauthorized`** (`urn:problem:unauthorized`) | **PASS** |
| **Multi-Tenant / Role Escalation (`PRT-01`, `PRT-02`, `STU-09`)** | Accessed `/company/{dashboard,create,candidates,applicants}`, `/university/{dashboard,students,verification}`, and role-request APIs as verified `student` (`demo.student@example.com`) | Backend returned **`403`** across all protected Company/University endpoints (`0` cross-tenant leakage). **Fixed `/company/create` missing UI guard in `79bdd23` -> `a6b8b6a`:** all `7` restricted portal routes now surface role banners & block/disable submission CTAs. | **RETEST PASSED** (Student RBAC) |
| **Private Resume Storage & Signed URLs** | Inspected Supabase `resumes` bucket (`5 MB` private, `4` policies), uploaded `.exe`, fetched real PDF `signedUrl` | `.exe` rejected (**`422`**); private bucket requires signed URL (`200`) | **PASS** |
| **SSRF Protection (`Watchtower`)** | Submitted `.local` internal hostname to `/api/v1/watchtower/monitors` | Blocked with **`422 Unprocessable Entity`** | **PASS** |
| **Webhook Secret Hygiene** | Reviewed `X-Olostep-Secret` comparison in `apps/api/app/api/v1/router.py` | Replaced string `!=` with constant-time **`hmac.compare_digest`** (`21d5573` -> `b43d278`) | **FIXED & VERIFIED** |
| **Environment A Real-Portal Block & M11 Gate** | Attempted `runPlaywright: true` & `prepare-automation` on Env A `19bdda09...`; inspected unpinned `full_pipeline` (`21d5573` fix); checked pinned Env A & unapproved M11 queue | Direct Env A automation returned **`403 urn:problem:real_external_submission_forbidden`**; unpinned `full_pipeline` restricts discovery to `simulation`; pinned Env A exits at `requires_manual_completion` (`approvalRequestId: null`); n8n workflows cannot approve M11 | **RETEST PASSED** |
| **Password Reset Email-Scanner Protection** | Fixed single-use recovery pre-consumption on `@bvrit.ac.in` (`f5eba6d` -> `031e78f` + Supabase template) | Zero automatic token consumption on `GET /reset-password`; confirmation action + 6-digit OTP fallback active | **RETEST PASSED** |
| **PostHog & Sentry PII Scrubbing** | Audited live PostHog (`781302`) events & Sentry (`nexteras-backend`, `nexteras-frontend`) post-`b43d278` | PostHog `anonymize_ips: true`, **`$ip: null`**, pseudonymous IDs, zero email/phone/name props. Sentry `scrubIPAddresses: true` & `dataScrubber: true` (`Authorization: "[Filtered]"`, `user.ip_address: null` on latest backend event; `1` historical Dec-01 `NEXTERAS-FRONTEND-1` test event retains legacy IP prior to current setting). | **PASS** (w/ Dec-01 historical IP note) |
| **Repository Secret Scan** | GitHub CI `secret-scan` (`gitleaks`) on commit `a6b8b6a` (`main` & `develop`) | Passed (`completed / success`) | **PASS** |
