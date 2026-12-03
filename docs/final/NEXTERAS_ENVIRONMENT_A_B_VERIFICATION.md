# NexteRaS — Environment A (Real-World) vs Environment B (Controlled Sandbox) Verification Report

**Database Migration:** `supabase/migrations/20261128000001_environments_sandbox_verification_governance.sql`
**API & Automation Modules:** `apps/api/app/services/intelligence.py`, `apps/api/app/integrations/{olostep,crustdata}.py`, `apps/api/app/api/v1/sandbox.py`, `apps/api/app/automation/playwright_runner.py`

---

## 1. Strict Environment Parity Invariants

PostgreSQL enforces hard domain boundaries on `public.opportunities` so simulated records and external listings cannot bleed across workflows:

| Field / Constraint | Environment A (`real`) | Environment B (`simulation`) |
| :--- | :--- | :--- |
| `opportunity_environment` | `'real'` | `'simulation'` |
| `is_simulated` | `FALSE` | `TRUE` |
| `source_type` | `'external_web'` (or real partner) | `'simulation_sandbox'` |
| `application_execution_mode` | `'external_manual'` (Playwright blocked `403`) | `'sandbox_autonomous'` (Playwright allowed on sandbox hosts) |
| Check Constraints | `chk_opportunities_environment`, `chk_opportunities_env_sim_parity`, `chk_opportunities_execution_mode`, `chk_opportunities_verification_status` | Enforced symmetrically at DB insert/update time |
| Live Local PG17 Counts | `112` opportunities (`101` `ready` embeddings total) | `3` seeded sandbox opportunities (`3` `simulation_companies`) |
| Hosted Supabase Counts | `0` real external listings (pending hosted ingest run) | `3` seeded sandbox opportunities (`3` `ready` embeddings) |

---

## 2. Environment A — Real-World Discovery & Verification (`Olostep` + `Crustdata`)

1. **SSRF & Payload Hardening (`integrations/olostep.py`)**:
   - `validate_public_http_url` blocks non-HTTP(S) schemes, localhost/`.local`/`.internal` suffixes, metadata endpoints (`metadata.google.internal`, link-local `169.254.169.254`), and private/loopback/reserved/unspecified IP addresses including DNS resolution verification (`HTTP 422` verified in `test_intelligence_live.py`).
   - `sanitize_scraped_text` strips `<script>`, `<style>`, `<noscript>` tags and inline `on*=` event attributes.
2. **Noise Filtering, Canonicalization & Geo Normalization (`services/intelligence.py`)**:
   - `_is_noise_or_listicle` filters noisy blog/listicle aggregators (`_LISTICLE_TITLE_RE`, YouTube/Reddit/Quora/Instagram/Telegram domains) and `_canonicalize_url` removes tracking query params (`utm_*`, `fbclid`, `gclid`, `mc_*`).
   - `_extract_geo_and_mode` maps major Indian tech hubs via `_CITY_STATE_MAP` (`Bengaluru`/`Karnataka`, `Hyderabad`/`Telangana`, `Mumbai`/`Pune`/`Maharashtra`, `Chennai`/`Tamil Nadu`, `Gurugram`/`Haryana`, `Noida`/`Uttar Pradesh`, `New Delhi`/`Delhi`, `Kolkata`/`West Bengal`, `Ahmedabad`/`Gujarat`) and work mode classification.
   - `olostep_usage_logs` records search/scrape/monitor latency, filtered noise counts, and HTTP status per request (`GET /api/v1/research/olostep/metrics`).
3. **Crustdata Company Enrichment (`integrations/crustdata.py`)**:
   - Uses `x-api-version: 2025-11-01` and caches normalized `organizations` records in PostgreSQL for 24 hours (`test_intelligence_live.py` proves second enrich hits DB cache with `0` extra upstream calls).
4. **Hard Block on Autonomous External Apply**:
   - Negative check `N06` verified `POST /api/v1/applications/{real_opp_app_id}/prepare-automation` against an Environment A opportunity returns **`403 Forbidden`**.

---

## 3. Environment B — Controlled Sandbox Partner Portals

Three fictional Indian technology simulation partners are seeded idempotently with SVG logos (`/sandbox-logos/*.svg`), hiring announcements, and deterministic eligibility rubrics:

1. **Kaveri Cloud Labs (NexteRaS Sandbox)** — `/sandbox/apply/kaveri-cloud-backend-intern` (Bengaluru, Hybrid, Simulated INR 45,000/mo, `min_cgpa 7.00`)
2. **Nalanda AI & FinOps Labs (NexteRaS Sandbox)** — `/sandbox/apply/nalanda-applied-ml-intern` (Hyderabad, Onsite, Simulated INR 50,000/mo, `min_cgpa 7.50`)
3. **Deccan Robotics & Edge Systems (NexteRaS Sandbox)** — `/sandbox/apply/deccan-fullstack-intern` (Pune, Remote, Simulated INR 38,000/mo, `min_cgpa 6.50`)

**Verified End-to-End Execution:**
- **Browser Host Allowlist (`playwright_runner.py`):** Restricted exclusively to `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS` (`localhost,127.0.0.1`). Both pre-submit dry-run (`prepare_application_automation`) and post-M11 submission (`execute_approved_submission`) wait explicitly for Next.js SPA `<form>` hydration and `[data-testid='sandbox-receipt']` confirmation before screenshot capture and context teardown.
- **Direct Interactive Submission (`S11`) + LangGraph Submission (`S10`):** User A successfully completed both direct sandbox submission (including `.pdf` upload + questionnaire answers) and agent-driven approved submission, resulting in **`2` submitted `applications` rows with non-null `NX-*` confirmation codes**.
