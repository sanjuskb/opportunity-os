# NexteRaS — Final Production Security & Privacy Report

**Audit Date:** `2026-12-03`  
**Audit Target:** Deployed Production Environment (`https://nexteras.terrafluxapp.xyz`, `https://api.nexteras.terrafluxapp.xyz`, Hosted Supabase `bmaousfsdtqudvmbbhmb`, `sanjusk.app.n8n.cloud`, Sentry EU, PostHog US) & Repository `sanjuskb/opportunity-os`.

---

## 1. Vulnerability, Header & Dependency Remediation

| Security Area | Finding / Control | Production State & Evidence |
| :--- | :--- | :--- |
| **React2Shell & Web Supply Chain** | Critical React/Next.js CVE class | Upgraded to **`Next.js 15.5.29`** and **`React 19.0.9`** (`ac7b990`, `1d2d031`), rebuilt and deployed to Vercel Production (`Ready`). |
| **Browser Security Headers** | Production response headers on `nexteras.terrafluxapp.xyz` | Verified HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options`, and `Referrer-Policy` present cleanly. |
| **CSP Telemetry Compatibility** | Production Content-Security-Policy vs telemetry hosts | Confirmed zero CSP violations on `/login` when emitting to `us.i.posthog.com` (`HTTP 200`) and `o4512526480834560.ingest.de.sentry.io` (`HTTP 200`). |
| **Browser Secret Hygiene** | Client `localStorage` & DOM inspection | Verified zero backend API keys, service-role keys, SMTP credentials, or HMAC secrets in `localStorage`. |

---

## 2. Authentication, Multi-Tenant & Storage Isolation

- **Fail-Closed Route Protection:** Live unauthenticated API probes returned `HTTP 401` (`4/4` protected endpoints), unauthenticated `/overview` browser requests redirected to `/login?next=%2Foverview`, and unauthenticated `.ics` requests returned `HTTP 401`.
- **Cross-Tenant Ownership Isolation:** Verified live on hosted Supabase + Railway API that Student B attempting `GET`, `DELETE`, or `PATCH` on Student A resources receives `HTTP 404` across all three operations (`404`/`404`/`404`).
- **Private Resume Storage (`resumes` Bucket):**
  - Bucket `Public bucket` confirmed **OFF** (Private) with `5 MB` max upload limit, strict MIME allowlist (`pdf`, `docx`, `txt`, `md`, `json`), and `4` RLS policies.
  - Owner upload (`HTTP 201`) -> owner signed URL (`HTTP 200`), cross-tenant Student B access (`HTTP 404`), and anonymous public object access (`HTTP 400`).
- **Privilege Escalation Prevention:** Verified both via automated tests (`BUG-001`–`BUG-003`) and live probes that portal role requests and tenant endpoints fail closed (`HTTP 403`) without verified organization/institution status.

---

## 3. Automation, Webhook, SSRF & M11 Human-Approval Controls

- **M11 Human-In-The-Loop Boundary:**
  - Verified live against `api.nexteras.terrafluxapp.xyz`: both direct autonomous application submission bypasses and signed `n8n-callback` requests attempting `"action": "approve"` fail closed with **`HTTP 403` (`urn:problem:m11_boundary_violation`)**.
  - Static workflow verification confirms all `15` n8n JSON exports contain zero calls to approval/execution bypass routes.
- **HMAC-SHA256 & Replay Protection:**
  - Verified live against `https://sanjusk.app.n8n.cloud/webhook/nexteras-events`: invalid signatures return `HTTP 401`, expired timestamps return `HTTP 401`, and `WF-00a` `Signature Valid?` (`If v2.2`) strictly checks `{{ Boolean($json.authorized) }}`.
  - Inbound internal API routes require `N8N_SERVICE_TOKEN` (rejecting non-matching or `SUPABASE_SERVICE_ROLE_KEY` tokens with `HTTP 403`).
- **SSRF Prevention:** Verified live `POST /api/v1/internal/opportunities/ingest-batch` with localhost SSRF payload cleanly rejects internal addresses (`insertedCount: 0`).
- **PostgreSQL Row-Level Security (RLS):** Verified `rowsecurity=true` across core user tables, `automation_outbox_events`, `automation_delivery_logs`, and `user_preferences`, with live PG integration validation.
- **DPDP Consent & Quiet Hours:** Verified live RFC 8058 one-click unsubscribe (`POST /api/v1/preferences/unsubscribe` -> `HTTP 200` -> subsequent dispatch yields `skipped_opt_out`) and quiet-hours enforcement (`skipped_quiet_hours`).

---

## 4. Telemetry Privacy & Secret Hygiene

- **IP Address Stripping:**
  - Sentry **`Prevent Storing of IP Addresses`**: Enabled (`ON`) on both `nexteras-frontend` (`4512526832435280`) and `nexteras-backend` (`4512526832631888`).
  - PostHog **`Discard client IP data`**: Enabled (`ON`) on `project/781302`; Session Recording **DISABLED**; Web Autocapture **DISABLED** (`OFF`).
- **PII & Credential Scrubbing:**
  - `observability.py` and `sentry-scrub.ts` strip sensitive headers/keys, token prefixes (`phc_`, `sntry*`, `re_`, `AIza`, `sb_secret_`), and embedded email literals inside exception message strings (`[REDACTED]` / `[Filtered]`).
  - PostHog production events verified free of `$ip`, email addresses, transcripts, and resume text.
- **Repository & Environment Cleanliness:**
  - `.env`, `apps/api/.env`, and `apps/web/.env.local` remain strictly gitignored; tracked files hold only sanitized `.example` templates.
  - All temporary test users, synthetic Storage objects, and live test DB records were cleaned up (`0` residual synthetic data, `dead_letter: 0` in `ops-health-audit`).
