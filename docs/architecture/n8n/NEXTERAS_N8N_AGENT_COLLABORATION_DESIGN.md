# NexteRaS (Opportunity OS) — n8n, LangGraph & Multi-Agent Collaboration Design

**Document Status:** Architecture Research & Planning Proposal *(Zero Code Changed)*  
**Core Principle:** **NexteRaS NEVER rebuilds LangGraph agents inside n8n AI Agent loops.** LangGraph owns stateful, checkpointed reasoning and tool loops (`orchestrator.py`); n8n owns external triggers, scheduling, cross-channel delivery, and lifecycle coordination around those agent runs.

---

## 1. Honest Reconciliation: Product Agents vs. UI Cards vs. LangGraph vs. Proposed n8n Role

Inspection of the repository shows **three distinct representations** of agents today:
1. **Frontend Visualization ([agentData.ts](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/components/agent-control/agentData.ts)):** Renders **14 named UI cards (`M01..M14`)** synced to PostgreSQL session telemetry via `AgentLiveBridge` + `useAgentControlStore`.
2. **Backend LangGraph Orchestrator ([orchestrator.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/agents/orchestrator.py)):** Compiles **9 executable Python graph nodes (`m01_supervisor_router` .. `m09_post_approval_monitor`)** backed by PostgreSQL checkpoints (`checkpoints`, `checkpoint_blobs`, `checkpoint_writes` via `AsyncPostgresSaver` / `_SyncPostgresAsyncAdapter`).
3. **Background Workers ([worker.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/worker.py), [jobs.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/tasks/jobs.py)) & Standalone Services:** Execute async embedding/deadline/sync jobs and real-time interview/voice calls.

| Logical Agent Capability | Exact UI / Code Anchor & Status Today | True Backend Execution Owner | Collaborating n8n Cloud Pro Role (`[PROPOSED]`) |
|---|---|---|---|
| **Supervisor Intent Router (`M01` / `m01`)** & Workflow Coordinator (`M02`) | `[IMPLEMENTED]` (`m01_supervisor_router` in `orchestrator.py` + UI `M01`, `M02`) | **LangGraph + FastAPI** | Dispatches `POST /api/v1/agents/runs` ONLY when external async schedule or student-opted auto-prepare trigger fires. |
| **Opportunity Discovery & Research (`M03`)** | `[IMPLEMENTED]` (`m03_opportunity_research` + `OlostepClient` + ARQ `run_olostep_research_job`) | **FastAPI / ARQ / LangGraph** (`pgvector` + Olostep) | **`WF-03` Scheduler & Harvester:** Pulls diverse RSS/campus/web feeds, strips listicles, calls `/internal/opportunities/ingest-batch`. |
| **Vector Dedup / Semantic Indexer (`M04` UI)** | `[PARTIAL]` (`CanonicalEmbeddingAdapter` in `embeddings.py`; `[ml]` missing from slim `.venv`!) | **ARQ Worker** (`Dockerfile.worker` w/ `[ml]`) | **`WF-10` Audit:** Detects un-embedded rows & alerts Ops when `cron:backfill_missing_embeddings` fails; never runs embeddings itself. |
| **Company Intel & Watchtower (`M05` UI / `m04` Graph)** | `[IMPLEMENTED]` (`m04_company_watchtower` + `CrustdataClient` `24h` cache + `check_opportunity_deadlines`) | **FastAPI / ARQ / LangGraph** | **`WF-07` Watchtower Notifier:** Converts internal deadline detections & Olostep monitor diffs into Email/Opt-in WhatsApp/`.ics` alerts. |
| **Eligibility & Skill-Gap Reasoning (`M06` UI / `m05` Graph)** | `[IMPLEMENTED]` (`m05_eligibility_skillgap` + `EligibilityEngine` 10-rule evaluator) | **ML / FastAPI / LangGraph** | **`WF-04` Match Alerts & Category I Coach:** Sends match digests & triggers 2-week learning roadmaps when recurring `skill_gap.detected` fires. |
| **Career Passport & Verification (`M07` UI / `m02` Graph)** | `[IMPLEMENTED Internal Portal]` (`m02_passport_intake` + `/university/students/{id}/verify`; External DigiLocker/NAD = **`[PLANNED PHASE 3]`**) | **FastAPI + University Portal** | **`WF-02` Passport Completeness:** Nudges missing projects/education, proposes resume-to-passport diffs cleanly without auto-editing credentials. |
| **Resume Intelligence & NLI Grounding (`M08`, `M09` UI / `m06` Graph)** | `[IMPLEMENTED]` (`m06_resume_tailor_nli` + `ResumesService` + NLI verifier + `fpdf2`) | **FastAPI / ML / ARQ** | **`WF-05` Post-Parse Alerts:** Emails extraction results, failure help, and ATS delta links cleanly post-processing. |
| **Form Mapper & Playwright Runner (`M10`, `M12` UI / `m07` Graph)** | `[IMPLEMENTED]` (`m07_playwright_prepare` + `playwright_runner.py` Chromium v1255) | **FastAPI / ARQ Playwright Sandbox** | **ZERO execution in n8n.** n8n only receives CAPTCHA halts (`application.manual_required`) and sends urgent student handoff links. |
| **Human Approval Gate (`M11` UI / `m08` Graph)** | `[IMPLEMENTED]` (`m08_human_approval_gate` + `interrupt()` + `approval_requests` `403` lock) | **LangGraph `PostgresSaver` + FastAPI** | **`WF-06` Out-of-Band Gate Ping:** Delivers immediate Email/Opt-in WhatsApp summary + `/applications` deep link when graph halts at `M11`. |
| **Voice Copilot (`M13` UI)** | `[IMPLEMENTED]` (`WS /api/v1/voice/stream` + `GeminiLiveRelay` + `/ai/chat`) | **FastAPI Direct WebSocket** (Sub-second latency) | **Async Post-Session Only (Category K):** Emails session summary, generates reminders, or logs follow-up tasks after session closes. |
| **Interview & Career Coach (`M14` UI / `m09` Graph)** | `[IMPLEMENTED]` (`m09_post_approval_monitor` + `interview.py` Gemini rubric scoring) | **FastAPI / Gemini / LangGraph** | **`WF-08` & `WF-09`:** Generates company prep packets + `.ics` calendar holds on interview invite, sends English-readiness progression feedback & Sunday growth digests. |
| **Student Notification & Analytics Coordinator** | `[PARTIAL]` (`notifications.py` SQL only; `analytics_events` SQL only; `Sentry`/`PostHog` empty) | **FastAPI Analytics + n8n Delivery** | **Owned cleanly by n8n (`WF-01`–`WF-10`):** Multi-channel Email/WhatsApp/Calendar orchestration + consent + quiet hours + PostHog/Sentry routing. |

---

## 2. Collaborative Lifecycle Choreography Diagram

```mermaid
sequenceDiagram
    participant Cron as "n8n Cloud Pro\n(WF-03 Discovery / WF-04 Match)"
    participant API as "FastAPI Gateway"
    participant ARQ as "Redis + ARQ Worker\n([ml] Embeddings & Research)"
    participant LG as "LangGraph Orchestrator\n(m01..m09 + PostgresSaver)"
    participant PW as "Playwright Sandbox"
    participant Notify as "n8n Cloud Pro\n(WF-06 / WF-07 / WF-08)"
    actor Student

    Cron->>API: 1. Scheduled Feed Ingest (POST /internal/opportunities/ingest-batch)
    API->>ARQ: 2. Enqueue 384-d Vector Embedding + Org Cache
    API-->>Notify: 3. Emit opportunity.matched (>= 85% Eligible)
    Notify->>Student: 4. Personalized Match Digest (Email / In-App)

    Student->>API: 5. Clicks "Run Autonomous Agent" (/opportunities/[id])
    API->>LG: 6. Execute m01..m06 (Research, Eligibility, Tailor + NLI)
    LG->>PW: 7. m07 Dry-Run Form Fill + Screenshot (NO Submit)
    LG-->>API: 8. m08 LangGraph interrupt() + INSERT approval_requests(pending)
    API-->>Notify: 9. Outbox: application.approval.requested
    Notify->>Student: 10. Urgent Review Alert + Filled Summary + /applications Link

    Student->>API: 11. Authenticated Review -> Clicks "Approve & Resume"
    API->>LG: 12. Command(resume={approved: true})
    LG->>PW: 13. Submit & Verify Receipt (or halt safely on CAPTCHA)
    API-->>Notify: 14. Outbox: application.submitted -> Schedule 7d Follow-Up
    Notify->>Student: 15. Submission Receipt + Invite WF-08 Prep if Shortlisted
```

---

## 3. Strict Anti-Patterns to Avoid in Multi-Agent + n8n Integration

1. **NEVER run multi-agent tool-calling conversations inside an n8n AI Agent node when FastAPI LangGraph already owns it:** Duplicating tool chains (`search_opportunities`, `evaluate_eligibility`, `tailor_resume`) in n8n splits state away from PostgreSQL `checkpoints` and loses NLI verification + M11 safety guarantees.
2. **NEVER execute `Command(resume=...)` autonomously via n8n schedule or AI judgment:** M11 human approval is strictly a synchronous or cryptographically verified human act by the owning student.
3. **NEVER proxy WebSocket audio (`M13`) through n8n webhooks:** Adding HTTP queue hops introduces multi-second jitter that destroys barge-in voice responsiveness.
4. **NEVER reimplement ML logic in n8n:** Keep cosine vector search (`pgvector`), deterministic eligibility rules (`10`-rule engine), and NLI entailment inside FastAPI/ML services so explanations displayed in emails match `/opportunities/[id]` 100%.
