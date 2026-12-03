# NexteRaS — Final Sentry & PostHog Verification Report

**Verification Date:** `2026-12-03`  
**Observability Scope:** Production Frontend (`nexteras.terrafluxapp.xyz`), Production Backend (`api.nexteras.terrafluxapp.xyz`), Sentry EU DE (`b-v-raju-institute-of-technolo`), and PostHog US (`project/781302`).

---

## 1. Sentry Live Configuration & Verification

### 1.1 Project Inventory & Privacy Posture
| Project | Sentry Project ID | Ingest Endpoint | Environment / Verified Release Tag | Privacy / Alerting State |
| :--- | :--- | :--- | :--- | :--- |
| **`nexteras-frontend`** | `4512526832435280` | `o4512526480834560.ingest.de.sentry.io` | `production` (`nexteras-web@3808b56d4908`) | `Prevent Storing of IP Addresses`: **ON** (`PUT [200]`); Alert rule `1561626` enabled |
| **`nexteras-backend`** | `4512526832631888` | `o4512526480834560.ingest.de.sentry.io` | `production` (`nexteras-api@3808b56d4908`) | `Prevent Storing of IP Addresses`: **ON** (`PUT [200]`); Alert rules `1561627` & `1561292` enabled |

### 1.2 Live Telemetry Verification
- **Frontend Browser Check (`/login`):** Chrome DevTools confirmed `0` console errors, `0` CSP violations, and live Sentry envelope delivery (`HTTP 200`, event `648555ce2a45467888992936aea1d130`) to `https://o4512526480834560.ingest.de.sentry.io/`. Verification test issue `NEXTERAS-FRONTEND-2` (`165340575`) was confirmed captured and resolved cleanly.
- **Backend Production API Check:** Verified live PII-scrubbed event delivery (`b56266e7fce548788ea05ceed9b8f1f2`) to `nexteras-backend` with `environment=production` and release `nexteras-api@3808b56d4908`. Verification test issue `NEXTERAS-BACKEND-F` (`165345111`) was inspected and resolved cleanly.

### 1.3 Exception-String Email Redaction Hardening
- **Finding:** During live payload review of verification issue `NEXTERAS-BACKEND-F` (`165345111`), structured key/value fields were scrubbed as intended, while an inline literal `email=leak@example.com` substring inside an exception message remained unmasked because earlier patterns only stripped tokens (`Bearer`, `phc_`, `sntry*`, `re_`, `AIza`, `sb_secret_`) and structured email dictionary keys.
- **Fix Implemented & Regression-Tested:**
  - Added standard email regex scrubbing (`\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b`) to `_SECRET_VALUE_PATTERNS` in [observability.py](file:///d:/ai career intelligence autonomous system/apps/api/app/core/observability.py#L99) and `SECRET_PATTERNS` in [sentry-scrub.ts](file:///d:/ai career intelligence autonomous system/apps/web/src/lib/observability/sentry-scrub.ts#L74).
  - Updated unit assertions in [test_observability.py](file:///d:/ai career intelligence autonomous system/apps/api/tests/unit/test_observability.py#L73-L100) and [observability.test.js](file:///d:/ai career intelligence autonomous system/apps/web/tests/observability.test.js#L57-L77).

---

## 2. PostHog Live Configuration & Verification (`project/781302`)

### 2.1 Privacy & Capture Settings
- **`Discard client IP data`:** **ON** (confirmed enabled).
- **Session Recording / Replays:** **DISABLED** (`OFF`, protecting student resume, interview, and career passport content).
- **`Enable autocapture for web`:** **DISABLED** (`OFF`, confirmed persisted across reload via `PATCH https://us.posthog.com/api/projects/781302/` returning `HTTP 200`).
- **CSP & Network Delivery:** Verified `POST https://us.i.posthog.com/e/` returning `HTTP 200` on live `https://nexteras.terrafluxapp.xyz/login` with zero CSP violations.

### 2.2 Live Event Payload Hygiene
Inspected live PostHog events emitted from production deployments (`environment: production`):
- **Frontend (`web 1.456.2`):** Verified `$pageview` events containing `environment: production` without `$ip`, email addresses, transcripts, or resume text.
- **Backend (`posthog-python 8.3.0`):** Verified `resume_generated_from_passport` emitted during live resume generation without `$ip` or PII fields.

### 2.3 Configured Dashboards & Pinned Insights (`project/781302`)

| Dashboard Name | PostHog ID | Pinned Insights / Purpose |
| :--- | :--- | :--- |
| **`NexteRaS — Acquisition & Activation`** | `2448546` | Pinned `Pageview count` (`$pageview`, insight `2xT1O6Hx`, `31` events observed Nov 26–Dec 3) |
| **`NexteRaS — Career Intelligence & Discovery`** | `2448556` | Discovery ingestion, search, and eligibility telemetry |
| **`NexteRaS — Resume & Application Funnel`** | `2448560` | Pinned `resume_generated_from_passport count` (insight `BPoQXgPL`, `2` events observed Dec 2) |
| **`NexteRaS — AI Copilot & Voice Sessions`** | `2448565` | Copilot orchestration, Gemini failover health, and Voice session tickets |
| **`NexteRaS — System Reliability & Errors`** | `2448571` | Automation outbox, M11 gate audits, and error tracking |
