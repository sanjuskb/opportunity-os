# NexteRaS — Final Production Deployment Report

**Deployment Date:** `2026-12-03`  
**Live Frontend:** `https://nexteras.terrafluxapp.xyz` (+ `https://nexteras-eosin.vercel.app`)  
**Live Backend API:** `https://api.nexteras.terrafluxapp.xyz` (+ `https://nexteras-api-production.up.railway.app`)  
**Legacy Hackathon Protection:** `https://terrafluxapp.xyz/login` (`HTTP 200`), `https://www.terrafluxapp.xyz/` (`HTTP 307`)

---

## 1. Platform Deployment Verification

| Platform | Target / Service | Deployed State | Live Health & Verification |
| :--- | :--- | :--- | :--- |
| **Vercel** | `nexteras` (`sanjus-projects-ad03de60`) | Production **`Ready`** (`FDXLqREa2W2mzoz4JGYAXnUjBcWU`, `6b547e9`) | `https://nexteras.terrafluxapp.xyz` (`Valid Configuration`, TLS active, `HTTP 200`, `34` routes compiled with `Next.js 15.5.29` / `React 19.0.9`) |
| **Railway API** | `nexteras-api` (`victorious-warmth`) | **`Online`** / **`Active`** (`0d184317`, `6b547e9`) | `GET /api/v1/health` -> `200` (`healthy`, `production`); `GET /api/v1/health/ready` -> `200` (`ready`, DB & Redis `healthy`) |
| **Railway Worker** | `nexteras-worker` (`Dockerfile.worker` `3.6GB`) | **`Online`** / **`Active`** (`afde1e53`, `6b547e9`) | ARQ worker connected cleanly to hosted PG + Railway `Redis` (`Online`) |
| **Hosted Supabase** | `bmaousfsdtqudvmbbhmb` (`ap-northeast-1`) | PostgreSQL `17.12`, `14/14` migrations | Auth providers (`Email`, `GitHub`, `Google`, `LinkedIn OIDC`), custom NexteRaS OTP templates, Private `resumes` bucket (`5 MB`), `0` 24h auth/email errors |
| **Resend** | `mail.nexteras.terrafluxapp.xyz` | Verified SPF / DKIM / Return-Path | Live `last_event=delivered` verified for Signup Confirmation, Password Reset, Magic Sign-In Link, and `WF-00b` welcome email |
| **n8n Cloud** | `https://sanjusk.app.n8n.cloud` | **`15/15` Workflows Published** | `WF-00a` router + `WF-01..WF-10` live E2E verified with Resend & Supabase PG (`dead_letter: 0`) |
| **Gen.xyz DNS** | `terrafluxapp.xyz` (`domainid=126365`) | `10` active records (`4` Terraflux, `3` NexteRaS, `3` Resend) | Zero modification to Terraflux `@`, `www`, `api`, `_railway-verify.api` |

---

## 2. Live Production Deployment Matrix (`verify_deployed_prod_matrix.py`)

Verified directly against live production URLs (`https://nexteras.terrafluxapp.xyz`, `https://api.nexteras.terrafluxapp.xyz`, Hosted Supabase Auth/DB/Storage, and Resend API):

1. **Legacy Non-Interference:** `terrafluxapp.xyz/login` (`HTTP 200`), `www.terrafluxapp.xyz/` (`HTTP 307`).
2. **Public Frontend Security & Availability:** `nexteras.terrafluxapp.xyz/` and `/login` (`HTTP 200`, HSTS, `X-Content-Type-Options: nosniff`, `X-Frame-Options`, `Referrer-Policy`); `nexteras-eosin.vercel.app` (`HTTP 200`).
3. **API Health & Fail-Closed Auth:** `/api/v1/health` (`200`), `/api/v1/health/ready` (`200`, DB + Redis `healthy`), unauthenticated protected routes (`4/4` `HTTP 401`).
4. **Supabase Auth + Resend Transactional Emails:**
   - Hosted Supabase `POST /auth/v1/otp`, `/auth/v1/signup`, `/auth/v1/recover` all returned `200`.
   - Resend API (`GET /emails?limit=10`) verified `last_event=delivered` from `notifications@mail.nexteras.terrafluxapp.xyz`.
   - Supabase `auth-logs` (last 24h) showed `100` `INFO` events, `0` `"Error sending confirmation email"` matches, and `0` `Severity = Error` logs.
5. **Student Core Flows & Storage:**
   - Student A profile upsert (`200`), opportunities list (`200`), resume generation (`201`, triggered live `resume_generated_from_passport` PostHog event), draft application (`201`), analytics event ingestion (`201`), internal endpoint denied externally (`403`), M11 bypass blocked (`403`).
   - Private `resumes` bucket upload (`201`), owner signed URL (`200`), cross-tenant Student B access (`404`), direct public object access (`400`), Student B cross-tenant `GET`/`DEL`/`PATCH` on Student A records (`404`/`404`/`404`).
   - Clean teardown: all synthetic Storage objects, DB rows, and Auth test users deleted (`HTTP 200`).

---

## 3. Deployed Browser UI & Responsive Matrix (`verify_deployed_web_playwright.py`)

Verified against live `https://nexteras.terrafluxapp.xyz` using real headless Chromium + real Supabase password authentication (`0` mock servers):

- **Auth Redirect & Real UI Login:** Unauthenticated request to `/overview` cleanly redirected to `/login?next=%2Foverview`; real password sign-in navigated cleanly to `/overview`.
- **Public Responsive Matrix:** **`28/28` passed** (`7` routes: `/`, `/about`, `/features`, `/how-it-works`, `/login`, `/register`, `/forgot-password` × `4` viewports `1440`, `1280`, `768`, `390`).
- **Authenticated Responsive Matrix:** **`56/56` passed** (`14` routes: `/overview`, `/onboarding`, `/opportunities`, `/career-passport`, `/resume`, `/applications`, `/interview`, `/analytics`, `/settings`, `/notifications`, `/agent-control-center`, `/ai-agents`, `/voice-ai`, `/role-selection` × `4` viewports).
- **Runtime Cleanliness:** `0` console errors, `0` server `500` responses, `localStorage` verified free of backend secrets, synthetic UI test user deleted cleanly (`200`).

---

## 4. AI / Gemini Upstream Reliability Fix (`6b547e9`)

Live integration testing (`test_gemini_live_rest_smoke_when_configured`) detected upstream `HTTP 503` congestion on `gemini-3.1-flash-lite-preview` causing key-rotation retries to exhaust all configured API keys (`attempts=8`) before trying fallback models. Updated `apps/api/app/integrations/gemini.py` to immediately `break` into the fallback model sequence (`gemini-flash-lite-latest`, `gemini-flash-latest`, `gemini-3.5-flash-lite`, `gemini-3.5-flash`, `candidates[:7]`, `max_attempts=10`) on upstream `500`/`503`/timeout, validated via `test_gemini_client_failover_immediately_on_upstream_503` and live Gemini REST smoke verification.
