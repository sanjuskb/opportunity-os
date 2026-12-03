# NexteRaS (Opportunity OS) — Cost, Scale, Prioritization & Implementation Roadmap

**Document Status:** Architecture Research & Planning Proposal *(Planning Numbers Only — Not Usage Claims)*  
**Platform Constraint Anchor:** Baseline assumptions reference official n8n Cloud Pro specifications (~`10,000` production executions/month baseline & `50` concurrent executions; confirm exact account quota inside n8n Cloud billing before production launch).

---

## 1. Hypothetical Cost, Execution Volume & Scaling Scenarios

### Monthly Execution Volume Formula
Why optimization matters immediately: if an anti-pattern triggers **1 separate n8n execution per `(student × new_opportunity)` pair**, `1,000` students × `20` daily opportunities = `600,000` executions/month (60× over Cloud Pro quota!). Conversely, **batching fan-out lookups inside FastAPI SQL/ML and triggering 1 n8n workflow per scheduled digest batch or critical single-user event** compresses volume dramatically:

| Scaling Parameter *(Hypothetical Scenarios)* | Scenario 1: Early Prototype (`100` Students) | Scenario 2: Growing Product (`1,000` Students) | Scenario 3: Larger Platform (`10,000` Students) | Architectural Consequence |
|---|---|---|---|---|
| **Daily Active Students (~30–40%)** | `35` / day | `350` / day | `3,500` / day | Drives onboarding (`WF-01/02`) and M11 runs (`WF-06`). |
| **WF-03 Discovery & Link Hygiene Crons** | `~200` runs / mo | `~250` runs / mo | `~400` runs / mo | Fixed cadence regardless of user count! Use batched ingest (`1` run per schedule, looping arrays cleanly). |
| **WF-01/02/05 Lifecycle Events** (`welcome`, `resume`, `passport`) | `~150` runs / mo | `~1,500` runs / mo | `~15,000` runs / mo | Burst-safe via immediate Webhook ack + Outbox throttle. |
| **WF-04 / WF-07 / WF-09 Match & Deadline Digests** *(Per-Student Mode vs Batched Sub-Workflow)* | `~1,800` / mo *(single student triggers fine)* | `~12,000` / mo *(nearing Pro 10k! -> **Batch pages of 50 in n8n** -> drops to **`~600` runs/mo!**)* | **Per-user exceeds 100k/mo -> Page Batching in ARQ/FastAPI + n8n batch triggers drops to `~3,500` runs/mo!** | **Mandatory Design Rule:** `WF-04`/`07`/`09` iterate batches of `50–100` user digests inside 1 execution (`SplitInBatches` -> Resend batch API), NOT 1 execution per user once >500 students! |
| **WF-06 M11 HITL & Submit Receipts** | `~300` / mo | `~3,000` / mo | `~30,000` / mo | Always `1:1` event per real application (`cannot batch`); scales cleanly until >3k active applicants/mo, then upgrade execution tier or offload non-critical receipts. |
| **WF-10 Ops Probes & Error Recovery** | `~3,000` / mo *(5-min probe = 8,640 runs/mo!!)* | `~450` / mo | `~450` / mo | **CRITICAL QUOTA TRAP:** A naive `5-min` n8n Schedule health ping burns **`8,640` of `10,000` Pro executions/mo alone!** Move routine HTTP `/health` uptime checks to UptimeRobot / Cloud Run native probes, letting `WF-10` run only on **Error Triggers + hourly audit (`720/mo`)**! |
| **Total Optimized Monthly n8n Executions** | **`~2,900 / mo`** *(Well inside Cloud Pro 10k!)* | **`~6,500 / mo`** *(Fits Pro 10k w/ Page Batching & External Health Probes!)* | **`~50,000+ / mo`** *(Requires Higher n8n Cloud Execution Tier or Self-Hosted Queue Workers + Resend Direct Batch API)* | Early batching discipline multiplies Cloud Pro headroom by ~10×. |
| **External API Consumption Estimate** *(Gemini 3.1 Flash Lite + Resend + Olostep + Crustdata)* | `~20k` Gemini calls (use deterministic templates for transactional emails to cut LLM cost 70%), `~3k` emails (Resend Free tier `3k/mo`), `~500` Olostep searches, `~150` unique Crustdata cache enrichments | `~80k` Gemini calls, `~25k` emails (Resend Pro `\$20/mo` 50k limit), `~1.5k` Olostep, `~300` Crustdata (24h cache hits 90%!) | `~500k` Gemini calls (template personalization on templates only), `~250k` emails (SES/Resend Scale), `~3k` Olostep + shared cache | **Avoid unnecessary LLM calls on standard transactional alerts (`WF-06`/`07`/`01` English):** reserve Gemini for weekly AI synthesis (`WF-09`), interview feedback (`WF-08`), and non-English translation (`WF-04`). |

### Bottleneck Rules (When Offloading to Backend/ARQ Is Mandatory)
1. **Batch Digest Loops `> 100` Users:** Let FastAPI compute scores & group payloads via SQL/ARQ (`POST /internal/automation/weekly-career-digest?limit=100`); n8n acts as the delivery orchestrator sending batched chunks to Resend/WhatsApp.
2. **External Web Crawling / Heavy Parsing:** Olostep deep crawls, embedding generation, and PDF rendering NEVER wait inside synchronous n8n HTTP calls (`100s` Cloudflare webhook limit).
3. **Health Checks:** External uptime monitor (GCP Cloud Monitoring / UptimeRobot) pings `GET /api/v1/health/ready` and invokes `WF-10` webhook ONLY on outage state transitions (`0` wasted executions during healthy uptime!).

---

## 2. Prioritized Workflow Matrix & Top 15 Selection

**Scoring Key:** `P0` Essential Launch · `P1` High-Value Differentiation · `P2` Advanced Intelligence · `P3` Institutional / Enterprise · Scores: `1 (Low) -> 5 (Very High)`.

| Rank / ID | Workflow Name | Priority | Student Value | Auto Value | Impl Complexity | External Deps | Risk | Est. Freq | n8n Best Tool? |
|---|---|---|---|---|---|---|---|---|---|
| **1 (`WF-01`)** | Unified First-Verified Welcome Email (`user.first_login`) | **P0** | 5 | 5 | 2 | Resend, Outbox | Low | Per signup | **Yes (100%)** |
| **2 (`WF-06a`)** | M11 Approval Gate Notification (`application.approval.requested`) | **P0** | 5 | 5 | 2 | Outbox, Resend, Opt-in WA | High *(Auth)* | Per agent run | **Yes (Alerting)** |
| **3 (`WF-06b`)** | Submission Receipt & Manual CAPTCHA Handoff (`submitted` / `manual_required`) | **P0** | 5 | 5 | 2 | Outbox, Resend | Medium | Per submit | **Yes (100%)** |
| **4 (`WF-07a`)** | Deadline Watchtower (`72h` / `24h` Saved & Draft Alerts + `.ics`) | **P0** | 5 | 5 | 2 | ARQ `check_deadlines` + Resend | Low | Every 6h | **Yes (100%)** |
| **5 (`WF-03a`)** | Scheduled Opportunity Harvesting + Listicle Hygiene (`Olostep` -> Ingest) | **P0** | 5 | 5 | 3 | Olostep, FastAPI, Crustdata | Medium | Every 6h | **Yes (Co-pilot w/ ARQ)** |
| **6 (`WF-03b`)** | Dead-Link Freshness Sweep & Expired Listing Deactivation | **P0** | 4 | 5 | 2 | HTTP Check + FastAPI | Low | Daily | **Yes (100%)** |
| **7 (`WF-04a`)** | Eligible High-Match Instant Alert (`>= 85%` Match + Consent) | **P0** | 5 | 5 | 3 | FastAPI Match Engine + Gemini | Low | Event / Batch | **Yes (Orchestration)** |
| **8 (`WF-10a`)** | Error Trigger, Outbox DLQ Replay & API Quota Alerts | **P0** | 4 | 5 | 2 | n8n Error Trigger + Slack/Email | Low | On error / Hourly | **Yes (100%)** |
| **9 (`WF-02`)** | Incomplete Onboarding & Career Passport Nudge Sequence (`24h`/`72h`) | **P1** | 4 | 5 | 2 | FastAPI + Resend | Low | Daily cron | **Yes (100%)** |
| **10 (`WF-05`)** | Resume Processing Receipt, Parse Failure Help & Passport Diff Prompt | **P1** | 4 | 4 | 2 | Outbox + Resend | Low | Per upload | **Yes (100%)** |
| **11 (`WF-08a`)** | Interview Prep Dossier & `.ics` / Google Calendar Hold | **P1** | 5 | 4 | 3 | Crustdata + Gemini + Cal | Low | Per interview | **Yes (100%)** |
| **12 (`WF-08b`)** | Post-Interview Bilingual Rubric & English Readiness Feedback | **P1** | 5 | 4 | 3 | Outbox + Gemini + Resend | Low | Per session | **Yes (100%)** |
| **13 (`WF-09`)** | Weekly AI Career Intelligence & Readiness Digest (Batched Pages) | **P1** | 5 | 5 | 3 | FastAPI SQL Agg + Gemini | Low | Weekly | **Yes (100%)** |
| **14 (`WF-04b`)** | Daily Curated Opportunity Digest (Batch Opt-In, Quiet Hours) | **P1** | 4 | 5 | 3 | FastAPI Match + Resend | Low | Daily | **Yes (100%)** |
| **15 (`WF-07b`)** | 7-Day Post-Application Follow-Up Coach & Status Change Alert | **P1** | 4 | 4 | 2 | Outbox + Gemini + Resend | Low | Daily cron | **Yes (100%)** |
| *16 (`Cat I`)* | Skill-Gap 2-Week Learning & Mini-Project Blueprints | **P2** | 4 | 4 | 3 | FastAPI Eligibility + Gemini | Low | Weekly | **Yes** |
| *17 (`Cat K`)* | Post-Voice-Session Bilingual Recap & Task Extraction | **P2** | 4 | 3 | 3 | Outbox + Calendar/Email | Low | Post-session | **Yes** *(Live WS stays FastAPI)* |
| *18 (`Cat A6`)* | Suspicious Login / Security Alert (Non-Spam Heuristic) | **P2** | 4 | 3 | 3 | FastAPI Security Log + Resend | Medium | Security event | **Yes** |
| *19 (`Cat N1`)* | University Verification Queue Alert & Cohort Placement Digest | **P3** | 4 | 4 | 3 | `/university/*` APIs + Resend | Medium | Weekly/Monthly | **Yes** *(Post RBAC Hardening)* |
| *20 (`Cat N3`)* | Institutional Placement Readiness Executive Report | **P3** | 4 | 4 | 4 | `/university/overview` + PDF | Medium | Monthly | **Yes** *(Post RBAC Hardening)* |

*(High-frequency vector generation & live voice turns deliberately excluded from n8n — handled cleanly by ARQ `[ml]` workers and FastAPI `WS /voice/stream`.)*

---

## 3. Six-Phase Implementation Roadmap

### Phase 1: Account, Onboarding, Transactional Email & Ops Recovery (`P0` Foundation)
- **Builds:** Outbox tables (`automation_outbox_events`, `automation_delivery_logs`), HMAC dispatcher in FastAPI, Resend verified sender domain, `WF-01` (Welcome), `WF-02` (Onboarding Nudges), `WF-10` (Error Trigger & Ops Alerts).
- **Parallel Supabase Dashboard Tasks:** Add `{{ .Token }}` OTP snippets to Supabase Auth email templates & apply Postgres migrations cleanly to hosted Supabase.

### Phase 2: Opportunity Discovery, Hygiene & High-Match Alerting (`P0`)
- **Builds:** Scoped FastAPI `/internal/opportunities/ingest-batch` & `/match-students`, `WF-03a/b` (Scheduled Discovery + Dead-Link Expiry), `WF-04a/b` (High-Match Instant & Daily Digests), **RBAC Fix** preventing self-elevation via `PUT /users/me`.

### Phase 3: Resume & Career Intelligence Automation (`P1`)
- **Builds:** Production `Dockerfile.worker` deploying `[ml]` extras so `cron:backfill_missing_embeddings` & `process_uploaded_resume` compute live `student_embeddings` & 384-d `opportunity_embeddings` cleanly, `WF-05` (Resume Receipt & Passport Sync Prompt), Category I Skill-Gap Roadmap.

### Phase 4: Application Preparation & M11 Approval Alerts (`P0`/`P1`)
- **Builds:** `WF-06a/b` out-of-band Email & Opt-In Meta WhatsApp Business Cloud notifications for LangGraph `M11` approvals, Playwright submission receipts, and immediate CAPTCHA `manual_required` alerts (`requires_manual_completion`).

### Phase 5: Watchtower, Interview Prep, English Coaching & Weekly Digests (`P1`/`P2`)
- **Builds:** `WF-07a/b` (`72h`/`24h` deadline alerts w/ `.ics` + 7-day follow-up coach), `WF-08a/b` (Company Research Dossiers, `.ics`/Google Calendar holds, English progression coaching), `WF-09` (Weekly AI Digest), Category K Voice Post-Session Recaps, and Sentry/PostHog key activation.

### Phase 6: University & Institutional Ecosystem Automation (`P3`)
- **Builds:** Verified campus domain governance, Placement Officer verification alerts, department/batch internship digests, and monthly Placement Readiness reports (`Cat N`).
