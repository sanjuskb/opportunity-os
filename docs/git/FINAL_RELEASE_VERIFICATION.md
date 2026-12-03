# NexteRaS (`sanjuskb/opportunity-os`) — Final Release Verification

**Verification Date:** `2026-12-03`  
**Target Release Branch:** `develop` -> `main`  
**Component Tracks Verified:** `frontend`, `backend`, `ml`, `automation`, `database`

---

## 1. Subsystem & CI Verification Checklist

All automated checks below were executed directly against the consolidated `develop` codebase (and will be re-verified after committing `docs/git/*`):

| Subsystem | Verification Command | Scope & Results |
|---|---|---|
| **Frontend Lint** | `pnpm -r run lint` | `5/5` workspace packages pass (`next lint` reports 0 warnings/errors). |
| **Frontend Type-Check** | `pnpm -r run type-check` | `5/5` workspace packages pass `tsc --noEmit`. |
| **Frontend Unit Tests** | `pnpm -r run test` | `6/6` passed in `@opportunity-os/api-client`; `26/26` passed in `@opportunity-os/web`. |
| **Frontend Production Build** | `pnpm --filter @opportunity-os/web build` | Next.js `15.5.29` build compiles `34/34` routes + `154 kB` middleware cleanly. *(Note: `apps/web/next-env.d.ts` local build side-effect reverted so clean-checkout CI `tsc --noEmit` passes before `next build`.)* |
| **Backend Ruff Lint** | `apps/api/.venv/Scripts/ruff.exe check .` | `All checks passed!`. |
| **Backend Ruff Format** | `apps/api/.venv/Scripts/ruff.exe format --check .` | `116 files already formatted` (fixed 8 previously unformatted files in `b6ae331`). |
| **Backend MyPy** | `apps/api/.venv/Scripts/mypy.exe app` | `Success: no issues found in 73 source files`. |
| **Backend Unit & Security** | `apps/api/.venv/Scripts/pytest.exe tests/unit` | `129/129` passed (JWT auth, RBAC, IDOR, migrations static, n8n static + security, LangGraph WS8 orchestrator, voice WebSocket/Gemini failover, resumes, embeddings, worker). |
| **Backend Integration (Offline / Non-DB)** | `apps/api/.venv/Scripts/pytest.exe tests/integration` | `15 passed, 18 skipped` (`test_ml_routes.py` 4/4, `test_protected_routes_and_voice.py` 9/9, `test_automation_jobs_ws7_ws9.py` 1/2, `test_intelligence_live.py` 1/2; 18 live PostgreSQL/Redis tests skipped cleanly because local Docker Postgres `127.0.0.1:54332` and Redis `127.0.0.1:6379` are not running). |
| **ML Full Offline Suite** | `HF_HUB_OFFLINE=1 PYTHONPATH=. ml/.venv/Scripts/pytest.exe ml/tests` | `32/32` passed (MiniLM v1 fine-tuned inference, multilingual MiniLM-L12, DeBERTa NLI, extraction, eligibility, ranking, verification, LangGraph/FastAPI E2E). |
| **Git Hygiene & Secrets** | `git diff --check` + `.gitleaks.toml` + `security-checks.yml` | Clean (`0` whitespace errors; `.env`, `apps/web/.env.local`, and backups remain untracked/ignored; `.gitleaks.toml` strictly scopes synthetic n8n test literals in `71845e9`). |

---

## 2. Critical NexteRaS Security Invariants Preserved

1. **Environment A vs Environment B Boundary:** Environment A (`opportunity_environment = 'real'`, `is_simulated = FALSE`) blocks autonomous Playwright submission (`403 urn:problem:real_external_submission_forbidden`); Environment B (`simulation`, `/sandbox/`) requires approved `ApprovalRequest` + HMAC `X-Sandbox-Approval-Token` + allowed hosts (`test_automation_jobs_ws7_ws9.py`, `test_agents_ws8_orchestrator.py`).
2. **M11 Human-in-the-Loop Gate:** `m08_human_approval_gate` pauses via `langgraph.types.interrupt(...)` and resumes only via authenticated student decision (`POST /api/v1/agents/approvals/{id}/decision`).
3. **n8n Isolation:** All 15 blueprints under `infra/n8n/workflows/` remain `active: false`, `sanitizedExport: true`, zero secrets, and blocked from calling `/execute-approved`, `/approvals/*/decision`, or role-escalation endpoints (`test_n8n_workflows_static.py`, `test_n8n_automation_security.py`).
4. **DigiLocker / NAD:** Remains explicitly deferred (`M07` uses internal `public.university_verifications`), not fabricated.
5. **RLS, Tenant Isolation & Secret Scrubbing:** All 14 Supabase migrations and RLS checks (`test_migrations_static.py`) plus Sentry/PostHog scrubbers (`test_observability.py`, `observability.test.js`) verified intact.
