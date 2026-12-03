# NexteRaS — Production Deployment Plan for Domain `x.xyz` (Plan Only — Not Executed)

> **GOVERNANCE NOTICE:** Per explicit directive, this plan documents the complete architecture, provider comparison, DNS records, CI/CD secrets, and verification steps for `x.xyz`. **No production deployment has been executed.**

## 1. Hosting Option Comparison

| Layer | Recommended Stack (Optimal Cost/Speed for `x.xyz`) | Alternative Stack | Rationale |
| --- | --- | --- | --- |
| **Frontend (`x.xyz`, `www.x.xyz`)** | **Vercel (Pro / Hobby)** | AWS Amplify / Cloudflare Pages | Zero-config Next.js 15 App Router SSR, edge middleware (`middleware.ts`), preview deployments per PR, automatic SSL |
| **FastAPI Backend (`api.x.xyz`)** | **Railway or Google Cloud Run** (`Dockerfile.api`) | AWS ECS Fargate / Fly.io | Supports long-lived WebSockets (`/api/v1/voice/stream`), SSE (`/agents/sessions/*/stream`), low cold-start, private Redis URL |
| **ARQ Worker + Playwright Sandbox Runner** | **Railway Worker Service / Cloud Run Job** (`Dockerfile.worker`) | Render Background Worker | Runs CPU `torch` + `sentence-transformers` + Chromium cleanly with `--extra worker --extra automation` outside web request threads |
| **PostgreSQL + pgvector + Auth + Storage** | **Managed Supabase (`ap-northeast-1` / Mumbai `ap-south-1`)** | Self-hosted RDS + Keycloak | Already provisioned; native GoTrue OTP/OAuth, RLS, HNSW pgvector, signed resume buckets |
| **Redis Queue & Rate Limiting** | **Upstash Redis (`rediss://...`)** or Railway Managed Redis | AWS ElastiCache | Serverless TLS Redis supporting ARQ job queueing + sliding window rate limits |

## 2. DNS, TLS & Redirect Topology for `x.xyz`

- `A` / `ALIAS`: `x.xyz` -> Vercel Edge IP (`76.76.21.21` or Vercel CNAME flattening)
- `CNAME`: `www.x.xyz` -> `cname.vercel-dns.com`
- `CNAME`: `api.x.xyz` -> Railway / Cloud Run custom domain target (`wss://api.x.xyz` automatically enabled with TLS)
- **Resend Email Auth DNS Records on `x.xyz`:** Add DKIM `TXT`, SPF `TXT`/`MX` (`send` subdomain), and DMARC `_dmarc.x.xyz` records verbatim from Resend Dashboard -> Domains -> Add Domain (`x.xyz`).

## 3. Supabase, Google OAuth & Production Secret Checklist

Before toggling live traffic to `x.xyz`:
1. **Rotate All Credentials Shared in Dev Logs:** Regenerate Supabase DB password, Resend API Key, Google OAuth `Client Secret`, and Google AI Studio API keys in their respective consoles.
2. **Google Cloud Console OAuth:** Add Authorized JavaScript Origin `https://x.xyz` and Authorized Redirect URIs `https://bmaousfsdtqudvmbbhmb.supabase.co/auth/v1/callback` + `https://x.xyz/auth/callback`.
3. **Supabase Auth URLs & Templates:** Set Site URL = `https://x.xyz`, Redirect URLs = `https://x.xyz/auth/callback`, `https://www.x.xyz/auth/callback`, enable Resend custom SMTP after domain DNS verifies `Verified`, and ensure OTP email template prints `{{ .Token }}`.
4. **Production Environment Variables (`ENVIRONMENT=production`, `DEBUG=false`):**
   - Frontend: `NEXT_PUBLIC_APP_URL=https://x.xyz`, `NEXT_PUBLIC_API_BASE_URL=https://api.x.xyz/api/v1`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`
   - Backend API + Worker: `ENVIRONMENT=production`, `DEBUG=false`, `CORS_ORIGINS=["https://x.xyz","https://www.x.xyz"]`, `DATABASE_URL` (Session Pooler `%40`-encoded), `REDIS_URL`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, `GEMINI_API_KEY`, `GEMINI_FALLBACK_API_KEYS`, `OLOSTEP_API_KEY`, `OLOSTEP_WEBHOOK_SECRET`, `CRUSTDATA_API_KEY`, `PLAYWRIGHT_SANDBOX_ALLOWED_HOSTS=x.xyz,www.x.xyz`, `SANDBOX_PORTAL_BASE_URL=https://x.xyz`, `SENTRY_DSN`, `POSTHOG_API_KEY`, `PORTAL_INVITE_CODE`.

## 4. Cutover & Rollback Verification Gates

1. Apply non-destructive migrations (`20261127000001`–`20261128000001`) + provision `resumes` bucket -> confirm row counts preserved.
2. Hit `GET https://api.x.xyz/api/v1/health/ready` -> confirm `200 OK` (`database: "healthy"`, `redis: "healthy"`).
3. Verify `POST /api/v1/applications/{real_id}/prepare-automation` returns `403` (`real_external_submission_forbidden`) while Environment B `/sandbox/apply/...` completes cleanly.
4. Smoke test Google OAuth PKCE redirect + 6-digit OTP verification -> `/onboarding` -> `/opportunities`.
