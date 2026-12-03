# NexteRaS — Final Infrastructure Inventory

**Inventory Date:** `2026-12-03`  
**Owner Account:** `25211a****@bvrit.ac.in`  
**Domain Isolation Guarantee:** Zero shared or overwritten application hostnames with existing hackathon project `terrafluxapp.xyz`.

---

## 1. DNS Inventory (`gen.xyz` — Domain `terrafluxapp.xyz`, `domainid=126365`)

Verified `10` active DNS records live in `gen.xyz` with strict isolation between Terraflux and NexteRaS:

| Group | Host / Name | Type | Destination / Value (Sanitized) | Purpose |
| :--- | :--- | :--- | :--- | :--- |
| **Terraflux (Protected)** | `@` | `A` | `216.198.79.1` | Existing Terraflux apex web (Vercel `terraflux`) — **UNTOUCHED** |
| **Terraflux (Protected)** | `www` | `CNAME` | `a9c9b70491e5a537.vercel-dns-017.com` | Existing Terraflux `www` web (Vercel `terraflux`) — **UNTOUCHED** |
| **Terraflux (Protected)** | `api` | `CNAME` | `seu42bpg.up.railway.app` | Existing Terraflux API route — **UNTOUCHED** |
| **Terraflux (Protected)** | `_railway-verify.api` | `TXT` | `railway-verify=6a29e8fd198a...4f9e4d8d` | Existing Terraflux Railway verification — **UNTOUCHED** |
| **NexteRaS (Added)** | `nexteras` | `CNAME` | `847095b9d6f3c4c5.vercel-dns-017.com` | NexteRaS frontend (`https://nexteras.terrafluxapp.xyz`) |
| **NexteRaS (Added)** | `api.nexteras` | `CNAME` | `gh24e9f5.up.railway.app` | NexteRaS FastAPI API (`https://api.nexteras.terrafluxapp.xyz`) |
| **NexteRaS (Added)** | `_railway-verify.api.nexteras` | `TXT` | `railway-verify=0744df1abf31...803a6e8491a5` | Railway custom domain TXT proof for `api.nexteras` |
| **Resend (Added)** | `rsend.mail.nexteras` | `CNAME` | `rsend-apne1.forge.rmta.net` | Resend Return-Path / SPF bounce domain (`ap-northeast-1`) |
| **Resend (Added)** | `send.mail.nexteras` | `CNAME` | `send.forge.rmta.net` | Resend SPF/sending routing |
| **Resend (Added)** | `resend._domainkey.mail.nexteras` | `TXT` | `p=MIGfMA0GCSqGSIb3...` *(public DKIM key)* | DKIM signature verification for `mail.nexteras.terrafluxapp.xyz` |

---

## 2. Hosting & Compute Services

### 2.1 Vercel Frontend (`sanjus-projects-ad03de60`)
- **Project Name / ID:** `nexteras` / `prj_SHemqApIDG3nRaD6fptj8n6h5sK7`
- **Production URLs:** `https://nexteras.terrafluxapp.xyz` (**Valid Configuration**), `https://nexteras-eosin.vercel.app`
- **Root Directory / Config:** `apps/web` (`apps/web/vercel.json`)
- **GitHub Integration:** `sanjuskb/opportunity-os`, Production branch `main`
- **Active Verified Build:** `Ready` (`FDXLqREa2W2mzoz4JGYAXnUjBcWU`, commit `6b547e9`)
- **Configured Env Var Keys (Values Masked):** `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_APP_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `NEXT_PUBLIC_SENTRY_DSN`, `NEXT_PUBLIC_POSTHOG_KEY`, `NEXT_PUBLIC_POSTHOG_HOST`, `SENTRY_ENVIRONMENT=production`

### 2.2 Railway Backend, Worker & Redis (`victorious-warmth` — Project `c5d8e9d9-...` / `production`)
- **`nexteras-api` (Service `734abd17-...`):**
  - Status: **`Online`** (`Active`, deployment `0d184317`, commit `6b547e9`)
  - Domains: `https://api.nexteras.terrafluxapp.xyz` and `https://nexteras-api-production.up.railway.app`
  - Health Endpoints: `GET /api/v1/health` (`200 OK`), `GET /api/v1/health/ready` (`200 OK`)
- **`nexteras-worker` (Service `599c98e8-...`):**
  - Status: **`Online`** (`Active`, deployment `afde1e53`, commit `6b547e9`)
  - Image Optimization: `infra/docker/Dockerfile.worker` (`3.6GB`, CPU PyTorch + Playwright headless shell + `libatomic1`)
  - Runtime Role: ARQ background worker (`app.tasks.worker`) draining `automation_outbox_events` and running ML/scraping background tasks
- **`Redis` (Service `9a8d05ce-...`, volume `redis-volume`):**
  - Status: **`Online`** (ARQ queue + readiness probe `healthy`)
- **Configured Backend Env Var Keys (Values Masked):** `ENVIRONMENT=production`, `DATABASE_URL` (hosted Supabase), `REDIS_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `FRONTEND_URL` (`https://nexteras.terrafluxapp.xyz`), `PUBLIC_API_URL` (`https://api.nexteras.terrafluxapp.xyz`), `ALLOWED_ORIGINS`, `N8N_WEBHOOK_URL`, `N8N_SERVICE_TOKEN`, `WEBHOOK_HMAC_SECRET`, `GEMINI_API_KEY`, `SENTRY_DSN`, `SENTRY_ENVIRONMENT=production`, `POSTHOG_API_KEY`, `POSTHOG_HOST`, `RESEND_API_KEY`

---

## 3. Data, Auth & Email Platform

### 3.1 Hosted Supabase (`bmaousfsdtqudvmbbhmb`, Region `ap-northeast-1`, Plan `Free`)
- **Database Engine:** PostgreSQL `17.12` with `pgvector` extension
- **Applied Schema Migrations (`14/14` synced with `supabase/migrations/`):**
  1. `20261123000001_initial_schema.sql`
  2. `20261125000001_add_minilm_384_embeddings.sql`
  3. `20261126000001_harden_rls_and_auth_trigger.sql`
  4. `20261126000002_constraints_and_vector_alignment.sql`
  5. `20261126000003_security_audit_remediation.sql`
  6. `20261126000004_embedding_pipeline_metadata.sql`
  7. `20261127000001_resume_storage_and_metadata.sql`
  8. `20261127000002_eligibility_columns_and_student_embeddings.sql`
  9. `20261127000003_organizations_and_research_provenance.sql`
  10. `20261127000004_role_portals_interview_and_analytics.sql`
  11. `20261128000001_environments_sandbox_verification_governance.sql`
  12. `20261128000002_canonical_passport_and_application_meta.sql`
  13. `20261130000001_harden_langgraph_checkpoints_and_parity.sql`
  14. `20261201000001_n8n_automation_outbox_and_consent.sql`
- **Auth Providers (`auth/providers`):** `Email` (**ENABLED**), `GitHub` (**ENABLED**), `Google` (**ENABLED**), `LinkedIn (OIDC)` (**ENABLED**); `Allow new users to sign up` = ON, `Allow manual linking` = ON, `Confirm email` = ON, `Allow anonymous sign-ins` = OFF; `0` custom OAuth/OIDC providers.
- **Auth Redirect Allow-List:** Includes `https://nexteras.terrafluxapp.xyz/**`, `https://nexteras-eosin.vercel.app/**`, and preserved `http://localhost:3000/**` development URLs.
- **Custom SMTP (`auth/smtp`):** Enabled (`smtp.resend.com`, Port `465`, Username `resend`, Sender `notifications@mail.nexteras.terrafluxapp.xyz`, Sender Name `NexteRaS`).
- **Storage (`storage/files/buckets/resumes`):** Private bucket (`Public bucket` = OFF), `5 MB` max upload size, MIME allowlist (`application/pdf`, `application/vnd.openxmlformats-officedocument.wordprocessingml.document`, `text/plain`, `text/markdown`, `application/json`), `4` RLS access policies.

### 3.2 Resend Domain (`df645cb9-affd-4886-8fd3-780dd6af54cb`)
- **Sending Subdomain:** `mail.nexteras.terrafluxapp.xyz` (`notifications@mail.nexteras.terrafluxapp.xyz`)
- **Region & DNS:** `ap-northeast-1`; SPF/DKIM/Return-Path verified without touching root `terrafluxapp.xyz`.

---

## 4. Automation & Observability

### 4.1 n8n Cloud (`https://sanjusk.app.n8n.cloud`, v3.4.1 Trial, Project `Personal` `YEgZWxIJaNdifNkc`)
- **Published Status:** `15/15` workflows Published (matching `infra/n8n/workflows/WF-00a..WF-10_*.json`).
- **Verified Production Entrypoint:** `https://sanjusk.app.n8n.cloud/webhook/nexteras-events`
- **Verified Workflow IDs:** `WF-00a` (`OLd4MfIsj68UlcUP`, `15` nodes / `14` edges), `WF-00b` (`khGmwddLsdrGscbY`, `6` nodes / `6` edges), `WF-01` (`PsjnHb5TvORY5twc`, `8` nodes / `10` edges), `WF-03b` (`82VETF0PpQKw5Bs8`, `6` nodes / `5` edges), `WF-10` (`ooGLxllwzDvVbLw8`, `6` nodes / `5` edges), alongside `WF-02`, `WF-03a`, `WF-04`, `WF-05`, `WF-06a`, `WF-06b`, `WF-07`, `WF-08`, `WF-09a`, `WF-09b`.
- **Credential Binding:** `NexteRaS Resend API` (`xnvMZIgIC4PPRteq`) bound cleanly in `WF-00b`.
- **Billing Integrity:** Operating cleanly within existing trial allocation; n8n Pro promo code untouched.

### 4.2 Sentry (`b-v-raju-institute-of-technolo.sentry.io`, EU DE Ingest)
- **Ingest Host:** `o4512526480834560.ingest.de.sentry.io`
- **Projects:** `nexteras-frontend` (`4512526832435280`, DSN masked `https://***@o4512526480834560.ingest.de.sentry.io/4512526832435280`) and `nexteras-backend` (`4512526832631888`, DSN masked `https://***@o4512526480834560.ingest.de.sentry.io/4512526832631888`).
- **Privacy & Alerting:** `Prevent Storing of IP Addresses` **ON** for both projects; email alert rules `1561626` (frontend), `1561627` (backend), and `1561292` enabled.

### 4.3 PostHog US (`https://us.posthog.com/project/781302`)
- **Ingest Host:** `https://us.i.posthog.com` (public project key `phc_***` configured cleanly)
- **Privacy Settings:** `Discard client IP data` = **ON**, Session Recording = **OFF**, `Enable autocapture for web` = **OFF**.
- **Dashboards (`5`):**
  1. `NexteRaS — Acquisition & Activation` (`2448546`, pinned `Pageview count` insight `2xT1O6Hx`)
  2. `NexteRaS — Career Intelligence & Discovery` (`2448556`)
  3. `NexteRaS — Resume & Application Funnel` (`2448560`, pinned `resume_generated_from_passport count` insight `BPoQXgPL`)
  4. `NexteRaS — AI Copilot & Voice Sessions` (`2448565`)
  5. `NexteRaS — System Reliability & Errors` (`2448571`)

---

## 5. Git Repository (`sanjuskb/opportunity-os`)
- **Primary Branches Synced:** `feat/nexteras-complete-architecture`, `main`, and `develop`
- **Tracked Configuration Safety:** `.env`, `apps/api/.env`, and `apps/web/.env.local` are strictly gitignored; only `.env*.example` templates exist in Git history.
