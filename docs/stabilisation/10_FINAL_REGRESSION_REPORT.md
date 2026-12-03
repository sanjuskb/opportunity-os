# NexteRaS — Phase 10: Final Regression Report

**Verified:** 2026-11-30  
**Scope:** Post-final-edit test suites across Backend (`apps/api`), ML (`ml`), Workspace TypeScript/JS (`packages/*` & `apps/web`), Production Next.js Build, Hosted Supabase Parity & Security Probes, and Live Chromium E2E Verification.

---

## 1. Test & Build Matrix (Exact Latest Observed Runs)

| Suite / Check | Command & Exact Scope | Result | Timing / Notes |
| :--- | :--- | :---: | :--- |
| **Backend Unit Suite** | `apps\api\.venv\Scripts\python.exe -m pytest tests\unit -v` (run after final `db/session.py` & `security.py` edits) | **`109 passed, 0 failed`** | `72.60s`; includes `13` JWT auth tests (`+5s` leeway), `11` migration static tests, `4` asyncpg URL normalization tests |
| **Backend Live Integration Subset** | `apps\api\.venv\Scripts\python.exe -m pytest tests\integration\test_database_schema.py tests\integration\test_repositories_live.py tests\integration\test_agents_postgres_e2e.py tests\integration\test_task2_profile_passport_opportunities.py tests\integration\test_task3_applications_approvals_notifications.py -v` (against Local PG17 Docker) | **`7 passed, 0 failed`** | `104.18s` (subset covering DB schema, repositories, LangGraph PostgresSaver checkpoint E2E, passport/opportunities, applications/approvals/notifications; remaining 9 files in `tests/integration` not executed in this final sweep) |
| **ML Offline Test Suite** | `$env:HF_HUB_OFFLINE="1"; ml\.venv\Scripts\python.exe -m pytest ml\tests -v` | **`32 passed, 0 failed`** | `125.93s`; tests offline `minilm-nexteras-v1`, multilingual L12, NLI cross-encoder, eligibility, extraction, ranking, FastAPI/LangGraph adapters |
| **Monorepo Type-Check** | `pnpm -r run type-check` (`5/5` TS packages: `design-tokens`, `shared-config`, `shared-types`, `api-client`, `web`) | **Passed (`0` errors)** | Verified clean across updated `ApplicationRecord`, `panelLayout`, `SafeMarkdown`, `useStudentProfile` |
| **Monorepo JS/TS Tests** | `pnpm -r run test` (`packages/api-client` + `apps/web`) | **`26 passed, 0 failed`** | `6` `api-client` tests (`api-client.test.ts`) + `20` `apps/web` tests (`auth.test.js`, `agent-control-layout.test.js`, `basic.test.js`, `landing-hero.test.js`, `routes-and-adapters.test.js`) |
| **Frontend ESLint & Production Build** | `pnpm --filter @opportunity-os/web lint; pnpm --filter @opportunity-os/web build` | **Passed (`0` errors/warnings, `34/34` routes)** | Clean `.next` standalone/production build |
| **Hosted Supabase Parity & Integrity** | `phase1_db_deep_audit.py`, `phase2_integrity_check.py`, `phase10_hosted_api_smoke.py` | **Passed** | `36/36` public tables + `36/36` RLS, `13/13` migrations, `142/142` `ready` `384`-d embeddings, `0` orphans/synthetic profiles, `hosted_db_health: true`, `hosted_langgraph_checkpointer_read_ok: true` |
| **Hosted Security Probe** | `phase8_security_probe.py` | **Passed** | `4/4` LangGraph checkpoint tables return HTTP `401` on PostgREST `anon`; `resumes` bucket public access returns HTTP `400`; domain tables return `[]` |
| **Live Chromium E2E & Responsive Matrix** | `phase5_6_9_browser_e2e.py` against live `:8000` FastAPI + `:3000` `next start` | **Passed (`0` errors)** | `console_error_count: 0`, `404_urls: []`, `overflow_px: 0` across all 7 viewports, 4 Agent Control Center modes (`1094px` expanded widths + tab preservation), role-aware login redirects (`company -> /company/dashboard`, `student -> /overview`), `applications` sandbox resolution + receipt badge (`NX-SBX-QA9901`), `execute_fab_overlap: false` |
