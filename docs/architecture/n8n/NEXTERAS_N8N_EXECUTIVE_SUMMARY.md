# NexteRaS (Opportunity OS) — n8n Cloud Pro Executive Summary

**Document Status:** Architecture Research & Planning Proposal *(Read-Only Research Deliverable; Zero Source Code Modified)*  
**Audience:** Engineering Team (Team SyNtRax), Product Owners & Hackathon / IEC Reviewers

---

## 1. The One-Sentence Strategic Conclusion

**NexteRaS should adopt n8n Cloud Pro strictly as its event-driven integration, multi-channel student communication, external feed orchestration, and operational recovery plane — keeping authentication, database integrity, ML models, Playwright execution, and LangGraph multi-agent reasoning cleanly inside FastAPI, Supabase PG17, ARQ, and Python.**

---

## 2. Why n8n Cloud Pro Unlocks Immediate Product Value Today

Our forensic audit and live Chrome end-to-end tests proved that NexteRaS already executes its core career intelligence internally:
- **83 FastAPI HTTP endpoints + WebSocket `/api/v1/voice/stream`** across **33 PostgreSQL tables**.
- **9-node LangGraph orchestrator (`orchestrator.py`)** persisting real checkpoints in PG17 and enforcing mandatory **M11 Human-in-the-Loop approval** before **Playwright Chromium** submits any application.
- **Olostep web search, Crustdata `2025-11-01` company enrichment, fine-tuned `minilm-nexteras-v1` matching, NLI resume grounding, and Gemini rubric coaching (`gemini-3.1-flash-lite` fallback)**.

**What is missing right now is everything that reaches the student outside an active browser tab:**
1. Zero personalized welcome emails, onboarding nudges, or resume-completion reminders (`Supabase` sends bare verification links today).
2. Zero email, WhatsApp, or `.ics` calendar notifications when high-match opportunities arrive, deadlines cross `72h/24h`, Playwright halts for a human CAPTCHA, or LangGraph stops at `M11` awaiting approval.
3. Zero weekly AI progress digests, interview preparation packs, dead-link pruning automation, or dead-letter error recovery alerts.

---

## 3. Clean Architectural Division (`The Non-Duplication Rule`)

| System | Exclusive Ownership |
|---|---|
| **Next.js 15 Frontend** | UI, 3D Showcase, Supabase SSR Cookies, Consent/Approval Interaction UX |
| **FastAPI + Supabase PG17** | JWT Auth, RBAC, 33 Tables + RLS, `pgvector` Queries, **HMAC Outbox Emission** |
| **ML Services & ARQ Worker (`[ml]`)** | 384-d Embeddings, Eligibility Rules, NLI Entailment, PDF/DOCX Parsing, Chromium Playwright |
| **LangGraph (`orchestrator.py`)** | Cyclic AI Agent Reasoning (`m01..m09`), `PostgresSaver`, M11 `interrupt()` / `Command(resume=...)` |
| **n8n Cloud Pro (`WF-01`..`WF-10`)** | **Webhooks, Scheduled Feeds, Resend Email, Opt-In WhatsApp, `.ics`/GCal Invites, Lifecycle Drips & Error Recovery** |

---

## 4. High-ROI Quick Wins First (Top 6 Immediate Builds)

1. **`WF-01` Unified Welcome & Onboarding Sequence:** Trigger once on verified `user.first_login` (covers Email Link, OTP, and Google OAuth uniformly without duplicate spam) + 24h/72h incomplete onboarding nudges (`WF-02`).
2. **`WF-03` Multi-Source Opportunity Harvester & Dead-Link Cleaner:** Scheduled Olostep/RSS ingestion feeding deduplicated postings into FastAPI + nightly HTTP `404` listing expiration.
3. **`WF-04` High-Match Personalized Alerts (`>= 85%` Match):** Notifies eligible students in their preferred Indic/English language (`preferred_language`) respecting quiet hours and consent.
4. **`WF-06` M11 Approval & CAPTCHA Handoff Alerts:** Pings the student out-of-band immediately when LangGraph pauses at `M11` (`approval_requests`) or hits a portal CAPTCHA — guaranteeing zero lost applications while preserving strict human authorization (`never auto-submits via AI`).
5. **`WF-07` Deadline Watchtower (`72h`/`24h` + `.ics`):** Prevents missed deadlines on bookmarked/draft applications and nudges 7-day post-application follow-ups.
6. **`WF-10` Ops Health & Outbox Error Recovery:** Catches webhook/worker failures automatically (such as API `429` quota bursts or missing `[ml]` embedding crons) without wasting Pro execution quota on noisy 5-minute health loops.

---

## 5. Master System Flow

```mermaid
flowchart LR
    DB[("PostgreSQL 17\n+ Transactional Outbox")] -->|"HMAC-SHA256 Signed\nWebhook"| n8n["n8n Cloud Pro\n(Respond Immediate 200 OK)"]
    n8n -->|"Read Summary /\nIngest Feeds\n(Scoped Service JWT)"| API["FastAPI + LangGraph + ARQ"]
    API -->|"Heavy ML / Embeddings /\nPlaywright (Post-M11)"| DB
    n8n -->|"Templates / Gemini Format"| Channels["Resend Email + .ics\nOpt-In WhatsApp\nGoogle Calendar\nOps Slack/Alerts"]
    Channels --> Student["Student Returns Authenticated to NexteRaS (/applications, /interview, /opportunities)"]
```

---

## 6. Scale Discipline & Prerequisites Before Building

- **Cloud Pro Headroom:** Staying cleanly within n8n Cloud Pro's baseline **`10,000`/month execution** & **`50` concurrent run** guardrails requires **(1) batching `WF-04`/`WF-07`/`WF-09` digests in groups of 50–100 users per execution**, **(2) moving health uptime checks to native Cloud Monitoring/UptimeRobot** (calling `WF-10` only on incidents), and **(3) keeping 384-d embeddings cleanly inside FastAPI/ARQ** (never n8n Code nodes, which use sandboxed Pyodide).
- **Mandatory Pre-Implementation Gates (Requires User Sign-Off):**
  1. Fix RBAC privilege elevation on `PUT /api/v1/users/me` (`userRole`) before multi-tenant rollout.
  2. Add `automation_outbox_events` & `automation_delivery_logs` tables + `/api/v1/internal/automation/*` FastAPI endpoints (never put `SUPABASE_SERVICE_ROLE_KEY` into n8n).
  3. Configure Supabase Email Templates (`{{ .Token }}`), verified Resend sending domain (`SPF/DKIM/DMARC`), and explicit notification consent preferences (`user_preferences`).

---

## 7. Complete Documentation Suite (`docs/architecture/n8n/`)

1. [NEXTERAS_N8N_MASTER_ARCHITECTURE.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_MASTER_ARCHITECTURE.md) — Core architecture, codebase reality matrix & 8-layer responsibility boundary.
2. [NEXTERAS_N8N_WORKFLOW_CATALOG.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_WORKFLOW_CATALOG.md) — Full use-case discovery (Categories A–O) & detailed specs for `WF-01`–`WF-10`.
3. [NEXTERAS_N8N_INTEGRATION_MATRIX.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_INTEGRATION_MATRIX.md) — n8n Cloud Pro constraints & 15-service integration matrix.
4. [NEXTERAS_N8N_EVENT_AND_WEBHOOK_SPECIFICATION.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_EVENT_AND_WEBHOOK_SPECIFICATION.md) — Transactional Outbox design, 20-event taxonomy & proposed API endpoints.
5. [NEXTERAS_N8N_SECURITY_AND_RELIABILITY.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_SECURITY_AND_RELIABILITY.md) — 20 security/privacy controls, prompt-injection firewall & M11 enforcement.
6. [NEXTERAS_N8N_AGENT_COLLABORATION_DESIGN.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_AGENT_COLLABORATION_DESIGN.md) — Collaboration between `M01..M14` UI, `m01..m09` LangGraph, ARQ & n8n.
7. [NEXTERAS_N8N_IMPLEMENTATION_ROADMAP.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_IMPLEMENTATION_ROADMAP.md) — 100/1k/10k cost-volume math, Top 15 scored matrix & 6-phase rollout.
8. [NEXTERAS_N8N_EXECUTIVE_SUMMARY.md](file:///d:/ai%20career%20intelligence%20autonomous%20system/docs/architecture/n8n/NEXTERAS_N8N_EXECUTIVE_SUMMARY.md) — Executive summary & strategic recommendations (this document).
