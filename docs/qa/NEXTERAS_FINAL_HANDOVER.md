# NexteRaS — Final Production Handover & Operations Runbook

**System:** NexteRaS (AI Career Operating System)  
**Primary Account:** `25211a****@bvrit.ac.in`  
**Repository:** `sanjuskb/opportunity-os` (`main`, `develop`, `feat/nexteras-complete-architecture`)

---

## 1. Quick-Access Production Console & Endpoint Directory

| System | Production URL / Console Location | Notes |
| :--- | :--- | :--- |
| **Student Web App** | `https://nexteras.terrafluxapp.xyz` | Primary Vercel custom subdomain (fallback `https://nexteras-eosin.vercel.app`) |
| **FastAPI Backend** | `https://api.nexteras.terrafluxapp.xyz` | Railway `nexteras-api` (`/api/v1/health`, `/api/v1/health/ready`) |
| **Vercel Dashboard** | `https://vercel.com/sanjus-projects-ad03de60/nexteras` | Auto-deploys on pushes to `main` (Root Directory: `apps/web`) |
| **Railway Dashboard** | `https://railway.com/project/c5d8e9d9-18c2-452d-abdd-add606e4eacb` | `victorious-warmth` / `production` (`nexteras-api`, `nexteras-worker`, `Redis`) |
| **Supabase Dashboard** | `https://supabase.com/dashboard/project/bmaousfsdtqudvmbbhmb` | Region `ap-northeast-1`, PG `17.12`, Private `resumes` bucket, Auth SMTP |
| **n8n Cloud** | `https://sanjusk.app.n8n.cloud` | Project `Personal` (`YEgZWxIJaNdifNkc`), `15/15` Published workflows |
| **Resend** | `https://resend.com/domains/df645cb9-affd-4886-8fd3-780dd6af54cb` | Verified subdomain `mail.nexteras.terrafluxapp.xyz` |
| **Sentry (EU DE)** | `https://b-v-raju-institute-of-technolo.sentry.io/issues/` | Projects: `nexteras-frontend` (`4512526832435280`), `nexteras-backend` (`4512526832631888`) |
| **PostHog (US)** | `https://us.posthog.com/project/781302/dashboard` | `5` production dashboards (`2448546`, `2448556`, `2448560`, `2448565`, `2448571`) |
| **Gen.xyz DNS** | `https://gen.xyz/account/clientarea.php?action=domaindns&domainid=126365` | Shared zone `terrafluxapp.xyz` — see non-interference warning below |
| **Legacy Terraflux** | `https://terrafluxapp.xyz/login` | Previous hackathon app — intact (`HTTP 200` / `www` `HTTP 307`) |

---

## 2. Critical Protection Rules (DNS, Billing & Data Separation)

1. **NEVER Edit/Delete Legacy Terraflux DNS Records:** In `gen.xyz` (`domainid=126365`), keep the `4` original records untouched: `@` (`A 216.198.79.1`), `www` (`CNAME a9c9b70491e5a537.vercel-dns-017.com`), `api` (`CNAME seu42bpg.up.railway.app`), and `_railway-verify.api`. Only touch `nexteras`, `api.nexteras`, `_railway-verify.api.nexteras`, `rsend.mail.nexteras`, `send.mail.nexteras`, and `resend._domainkey.mail.nexteras` if modifying NexteRaS.
2. **Trial / Free-Tier Awareness:**
   - **n8n Cloud:** Running cleanly on Trial (`v3.4.1`). The user's n8n Pro promo code was intentionally left unused.
   - **Supabase Free Plan:** Does not include automated daily platform backups. Before applying any future schema changes to `bmaousfsdtqudvmbbhmb`, take a logical backup using `pg_dump` against `HOSTED_DATABASE_URL`.
3. **Local vs Hosted Database Isolation:** Keep local Docker PG (`opportunity-os-postgres` on `127.0.0.1:54332` / `DATABASE_URL`) strictly isolated from `HOSTED_DATABASE_URL` when running integration suites (`tests/integration/test_n8n_outbox_postgres_live.py`).

---

## 3. Day-2 Operations & Maintenance Runbook

- **Releasing Code Updates:** Merge cleanly to `main` (and keep `develop` / `feat/nexteras-complete-architecture` synced). Both Vercel (`nexteras`) and Railway (`nexteras-api` + `nexteras-worker`) automatically build and roll out commits pushed to `main`.
- **Health & Outbox Checks:**
  - Verify `GET https://api.nexteras.terrafluxapp.xyz/api/v1/health/ready` returns `200` (`database: healthy`, `redis: healthy`).
  - Query `/api/v1/internal/automation/ops-health-audit` (authenticated with `X-NexteRaS-Service-Token`) to monitor `deadLetter` count (`0` baseline).
  - Monitor Supabase `Logs -> Auth Logs` for `Severity = Error` (`0` baseline) and Sentry email alerts (`1561626`, `1561627`).
- **Zero-Downtime Secret Rotation:**
  - NexteRaS supports dual-secret rotation via `WEBHOOK_HMAC_SECRET_PREVIOUS` and `N8N_SERVICE_TOKEN_PREVIOUS`. Populate `*_PREVIOUS` with the retiring secret on Railway, deploy new primary secrets across Railway + n8n Cloud `$vars`, verify live dispatch, then clear `*_PREVIOUS`.

---

## 4. Transparent Environment & Configuration Notes

- **API vs ML Virtual Environments:** `apps/api/.venv` is intentionally slim (omits heavy `torch` packages), so `test_ws2d4_pipeline_live.py` skips `1` test when running `apps/api/tests` locally, whereas `ml/.venv/Scripts/pytest.exe -q ml/tests` runs the full ML inference suite (`32/32` passing) and production `nexteras-worker` packages CPU PyTorch in `infra/docker/Dockerfile.worker`.
- **Supabase Auth Email Branding:** `Confirm sign up` (`{{ .Token }}` OTP) and `Magic link or OTP` (`{{ .Token }}`) use custom NexteRaS-branded HTML templates; `Reset password` uses a clean standard link template (`{{ .ConfirmationURL }}`). All three send cleanly over `notifications@mail.nexteras.terrafluxapp.xyz` via `smtp.resend.com:465`.
- **Companion Reports in `docs/qa/`:**
  - [FINAL_AUTONOMOUS_EXECUTION_REPORT.md](file:///d:/ai career intelligence autonomous system/docs/qa/FINAL_AUTONOMOUS_EXECUTION_REPORT.md)
  - [FINAL_INFRASTRUCTURE_INVENTORY.md](file:///d:/ai career intelligence autonomous system/docs/qa/FINAL_INFRASTRUCTURE_INVENTORY.md)
  - [FINAL_CLOUD_ACTIVATION_AND_EXECUTION_REPORT.md](file:///d:/ai career intelligence autonomous system/docs/qa/FINAL_CLOUD_ACTIVATION_AND_EXECUTION_REPORT.md)
  - [FINAL_SENTRY_POSTHOG_VERIFICATION.md](file:///d:/ai career intelligence autonomous system/docs/qa/FINAL_SENTRY_POSTHOG_VERIFICATION.md)
  - [FINAL_DEPLOYMENT_REPORT.md](file:///d:/ai career intelligence autonomous system/docs/qa/FINAL_DEPLOYMENT_REPORT.md)
  - [FINAL_PRODUCTION_SECURITY_REPORT.md](file:///d:/ai career intelligence autonomous system/docs/qa/FINAL_PRODUCTION_SECURITY_REPORT.md)
