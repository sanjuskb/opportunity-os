# 15 — Hackathon Technical Pitch & Defense Reference

Use this cheat sheet to answer sharp judge, professor, and investor questions concisely, accurately, and without hype or fabricated claims.

---

## 1. 30-Second Architecture Pitch

"NexteRaS is a production-deployed, voice-first career intelligence operating system for Indian students across **9 Indian languages**, built on **Next.js 15 / React 19 (Vercel)**, **FastAPI + LangGraph + ARQ (Railway)**, **Supabase PostgreSQL 17 with `pgvector`**, **Google Gemini REST & Live Native Audio**, and **n8n Cloud**. Unlike ordinary chatbots that hallucinate job eligibility or auto-spam employers, NexteRaS separates **dense semantic retrieval** (our CPU fine-tuned 384-dim `all-MiniLM-L6-v2` inside PostgreSQL HNSW) from **100% deterministic eligibility rules**, **grounded NLI claim verification**, and a **checkpointed LangGraph Human-in-the-Loop (`M11`) approval gate** backed by strict **Environment A (real external manual) vs. Environment B (controlled Playwright sandbox)** isolation."

---

## 2. Hard Judge Q&A (With Verified Engineering Answers)

**Q1: Why didn't you just use ChatGPT / Gemini prompts to match students to jobs?**
- *Answer:* LLMs are slow, expensive per query, and terrible at strict numeric constraints—an LLM might tell a student with 6.8 CGPA or 2 backlogs they are eligible for a 7.0 CGPA / 0-backlog role. NexteRaS uses a **3-stage hybrid pipeline**: (1) **MiniLM 384-dim vectors** in PostgreSQL `pgvector` for fast semantic recall, (2) **`DeterministicEligibilityEngine`** for zero-hallucination hard constraint auditing (`eligible` / `ineligible` / `needs_more_info`), and (3) **Gemini + NLI verification** only where language reasoning helps, while blocking invented resume metrics.

**Q2: Did you actually train any ML model, or is everything an API wrapper?**
- *Answer:* Be completely transparent:
  - **What we actually fine-tuned:** We fine-tuned **`sentence-transformers/all-MiniLM-L6-v2`** into `ml/artifacts/minilm-nexteras-v1` on CPU using `MultipleNegativesRankingLoss` over **48 curated synthetic Indian student-opportunity triplets** (`matching_curriculum_v2`), raising held-out synthetic `Recall@1` from **`0.7917` to `1.0000`** (`mean_pos_neg_margin +0.0982 -> +0.2357`).
  - **What is pretrained / rule-based / planned:** Our multilingual encoder (`paraphrase-multilingual-MiniLM-L12-v2`) and optional NLI cross-encoder (`cross-encoder/nli-deberta-v3-small`) are pretrained inference models; active sync verification uses our fast lexical/numeric guardrail (`LexicalConsistencyFallbackBackend`) in slim containers; eligibility & baseline ranking are 100% deterministic; and our LightGBM GBDT ranker (`supervised_pipeline.py`) is intentionally gated (`PLANNED`) until 500–1,000 real student interaction sessions exist so we never train on fake click logs.

**Q3: Isn't autonomous job-application Playwright bots dangerous / against employer Terms of Service?**
- *Answer:* Yes—that is why NexteRaS enforces **4 server-side defense layers** separating **Environment A (`real`)** from **Environment B (`simulation` Sandbox)**:
  1. PostgreSQL `CHECK` constraints lock environment flags.
  2. `AgentOrchestratorService` rejects Playwright runs on real opportunities upfront (`403`).
  3. `assert_sandbox_opportunity_allowed()` blocks all non-sandbox domains and loopback hosts in production (`403 urn:problem:real_external_submission_forbidden`).
  4. Every automated sandbox prepare pauses at LangGraph `M11` (`interrupt()` persisted in PostgreSQL `checkpoints`), detects CAPTCHA/OTP gates and halts instead of bypassing, and requires explicit student approval + a 300s HMAC token before submitting inside our 3 fictional Sandbox partner portals (`Kaveri Cloud Labs`, `Nalanda AI & FinOps Labs`, `Deccan Robotics`).

**Q4: How does your Multi-Agent system handle a server restart while waiting for student approval?**
- *Answer:* Each LangGraph execution saves its complete `AutonomousWorkflowState` after every node inside **4 PostgreSQL checkpoint tables** (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes`, `checkpoint_migrations`). When `M11` calls `langgraph.types.interrupt()`, Python memory is released completely. When the student clicks Approve hours later, `POST /api/v1/agents/approvals/{id}/decision` wakes the exact `thread_id` with `Command(resume=...)`. On Windows dev environments where Chromium requires `ProactorEventLoop`, our custom `_SyncPostgresAsyncAdapter` bridges synchronous `PostgresSaver` cleanly via `asyncio.to_thread`.

**Q5: How do you prevent PII leaks across external providers (n8n, Sentry, PostHog, scrapers)?**
- *Answer:* Five concrete controls:
  - n8n holds **zero DB passwords, zero `service_role` keys, zero student resumes**, authenticates via dedicated `N8N_SERVICE_TOKEN` + HMAC-SHA256 webhooks with `300s` replay protection, and is blocked from M11 approval routes (`403`).
  - Sentry (`Prevent Storing of IP Addresses` ON) and PostHog (`Discard client IP data` ON, Replay OFF, Autocapture OFF) run custom regex/recursive scrubbers stripping tokens, request bodies, headers, and inline email strings (`[REDACTED]`).
  - Resumes live in a **private** Supabase Storage bucket (`5 MB`, magic-byte verified, owner RLS + short-lived signed URLs).
  - Olostep research and Watchtower monitors block private/metadata IPs (SSRF) and strip `<script>` tags.
  - Notifications obey DPDP opt-out (`unsubscribed_all`), RFC 8058 1-click unsubscribe, `Asia/Kolkata` quiet hours (`22:00–07:00`), and daily caps.

**Q6: How did you authenticate across Next.js SSR, WebSockets, and FastAPI without exposing JWTs in URLs?**
- *Answer:* Supabase Auth sets cookies via `@supabase/ssr` (supporting Password, 6-digit Resend Email OTP, and Google/GitHub/LinkedIn PKCE OAuth). Next.js Edge middleware validates sessions via `getUser()`. FastAPI verifies `Authorization: Bearer <JWT>` via PyJWT (JWKS `ES256`/`RS256` with `HS256` fallback). For Voice WebSockets (where browsers cannot send custom Bearer headers cleanly), NexteRaS mints a **30-second single-use ticket** (`POST /api/v1/voice/tickets`) stored in Redis and popped atomically via `GETDEL`—keeping JWTs completely out of WebSocket query strings and logs.

---

## 3. Numbers & Facts You Can Quote With 100% Confidence

- **API Surface:** `119` endpoints under `/api/v1` (`118` HTTP/SSE + `1` WebSocket).
- **Frontend Pages:** `33` App Router pages/handlers across Student, Company, University, Auth, Sandbox, and Marketing views.
- **Database Schema:** `38` `public` tables (`34` domain + `4` LangGraph checkpoint tables), `14` ordered SQL migrations, `pgvector` HNSW indexes on `384`-d MiniLM columns, `100%` RLS enabled.
- **Automation Workflows:** `15` n8n workflows (`WF-00a` through `WF-10`), all `15/15` published on `sanjusk.app.n8n.cloud` alongside verified Resend subdomain `mail.nexteras.terrafluxapp.xyz`.
- **Agents:** `M01`–`M14` logical agents compiled into an `11`-node LangGraph `StateGraph` + out-of-graph Gemini Live/REST Copilot (`M13`) + Interview Lab (`M14`).
- **Docker Worker Optimization:** Stripped GPU CUDA dependencies and full browser bloat -> shrunk `Dockerfile.worker` image from `8.68 GB` down to **`3.6 GB`**.
- **Production URLs:** Frontend `https://nexteras.terrafluxapp.xyz`, API `https://api.nexteras.terrafluxapp.xyz` (strictly isolated from legacy `terrafluxapp.xyz`).
