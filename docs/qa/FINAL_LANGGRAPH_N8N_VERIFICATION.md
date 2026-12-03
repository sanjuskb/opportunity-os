# NexteRaS — Final LangGraph & n8n Cloud Automation Verification

**Audited Release:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**LangGraph Runtime:** FastAPI Orchestrator (`M01`–`M14`) + PostgreSQL `PostgresSaver` + SSE (`/api/v1/agents/sessions/{id}/stream`)  
**n8n Cloud Workspace:** `https://sanjusk.app.n8n.cloud` (`infra/n8n/workflows/*.json`, `15` workflows `WF-00a`–`WF-10`)

---

## 1. LangGraph Agentic Orchestration (`M01`–`M14`, `APP-04`, `APP-05`)

| Graph / UI Component | Tested Behavior | Live Evidence | Verdict |
|---|---|---|---|
| Graph Init, Discovery & Selection (`M01`–`M06`) | Unpinned `full_pipeline` (`20659752...`) & pinned Env B (`3fa64f6c...`, `215f54f1...`) | `M03 discoveredCount: 3` (Env B only on `b43d278`), `M06` selected Kaveri/Nalanda (`PostgresSaver` active) | **RETEST PASSED** |
| Resume Tailoring, NLI Gate & Packet Build (`M08`–`M10`) | Executed NLI claim check & Playwright/candidate packet generation | `M09 guardrail_triggered` logged `rejectedClaims: 1`; `M10` prepared form field mappings cleanly | **PASS** |
| Human Approval Interrupt Gate (`M11`) | Strict graph pause before submission (`awaiting_human_approval`) | Verified zero submissions pre-approval (`ready_for_review`); `Approve` (`executeSubmission: false`) -> `approved_ready_for_dispatch`; `Approve & Resume Agent` (`executeSubmission: true`) -> `submitted` (`NX-SBX-2B2BB338`); reject (`approved: false`) cleanly aborted test draft | **PASS** |
| Operator Commands (`pause`, `resume`, `query`) | Controlled running/paused session `26ba0740...` via API & ACC `QUERY`/`EXECUTE` bar | `pause` (`isActive: false`, `operator_paused`), `resume` (`isActive: true`, `operator_resumed`), `query` returned grounded Gemini response referencing approval `1e8fa569...` | **PASS** |
| Post-Approval Interview Handoff (`M14`) | Triggered `agent-interview-ai` after `M11` approval (`26ba0740...`) | Emitted `task_completed` with `interviewSessionId: 81180a1e-58a5-4989-b992-b31da39deb81` | **PASS** |
| Agent Control Center UI & Telemetry (`APP-05`) | Fixed 2 Chrome a11y errors, `BGE`/`LaTeX` copy drift, fake `API ONLINE` on M06, static `64ms`/`100.0%` NLI/`IN PROGRESS` (`8e057ec` -> `b43d278`) | Verified live on `b43d278`: `0` console/a11y errors (`#agent-search-input`, `#agent-command-input`), `MiniLM` & `ATS PDF & DOCX` copy, amber `API ONLY (DEGRADED)`, `68 ev/min`, measured `10883 ms`, `66.7%` session success, `0.0%` NLI, dynamic `COMPLETED`/`STANDBY`, idle `—` | **RETEST PASSED** |

---

## 2. n8n Cloud Workflows & Transactional Outbox (`AUT-01`)

- **Live Execution Audit (`sanjusk.app.n8n.cloud/home/executions` before Tab 12 redirect):**
  - Trial Quota: **`101/1000` executions (`899` remaining, `13` days left)**.
  - Aggregate Prod Metrics: **`84` Prod. executions**, **`3` Failed prod. executions** (`3.6%` historical failure rate), **`5.37s` avg run time**.
  - **Live Auditable Executions (`Dec 3`, `17:46`–`18:31 IST`, ALL `Success`):**
    - `WF-00a` (Shared HMAC-SHA256 Webhook Ingress & Router): `#156`, `#160`, `#161`, `#163`, `#167`, `#168`, `#170`, `#172`, `#174`, `#176`, `#178` (`65ms`–`6.29s`).
    - `WF-02` (Career Passport & Onboarding Nudges): `#164` (`3.06s`).
    - `WF-04` (Deterministic Eligibility & Consented Alerts): `#157` (`4.35s`).
    - `WF-05` (Resume Analysis, Tailoring & Export Alerts): `#162`, `#166`, `#173` (`3.72s`–`4.69s`).
    - `WF-06a` (M11 Human Approval Escalation — strictly read-only alerting, zero M11 bypass): `#175` (`3.62s`).
    - `WF-06b` (Post-Submission Status Changes & 7-Day Follow-Up Check-In): `#155`, `#169`, `#171`, `#177`, `#179` (`3.35s`–`4.30s`).
    - `WF-07` (Watchtower Deadline Escalation & Calendar Reminders): `#158` (`5.06s`).
    - `WF-10` (Global Error Trigger, Health Audit & DLQ Recovery): `#159` (`5.49s`).
- **M11 Non-Bypass Verification:** Confirmed n8n `WF-06a` and `WF-06b` only send advisory notifications; zero n8n workflow nodes hold approval or external submission endpoints.
- **Explicit Audit Gap / Human Boundary (`PARTIAL`):** During Phase 12 inspection, calling `/rest/workflows` via browser `fetch` without n8n's `browser-id` session header returned `401` and redirected Chrome Tab 12 to `/signin`. Because we did not log the user back in, current `Workflows` tab verification (`15/15` active + whether `BUG-013` sub-workflow trigger `inputSource: "passthrough"` was re-synced into Cloud drafts) and inspection of the `3` historical early failure error payloads remain **pending user re-login on Tab 12**.
