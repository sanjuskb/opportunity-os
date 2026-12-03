# NexteRaS × n8n — Master Architecture

## 1. Architectural Responsibilities & Boundaries

NexteRaS preserves strict layer isolation across FastAPI, LangGraph, PostgreSQL 17, Redis/ARQ, Next.js 15, and n8n Cloud:

| Layer | Responsibility | Strictly Prohibited |
| :--- | :--- | :--- |
| **FastAPI (`apps/api`)** | Authentication/JWT verification, RBAC & institution/company scoping, SQL transactions, deterministic eligibility rules (`EligibilityService.evaluate_loaded`), transactional outbox insertion, consent & quiet-hours gating (`evaluate_delivery_consent`), HMAC-SHA256 signing/verification, RFC 8058 unsubscribe, `.ics` generation, internal scoped endpoints (`/api/v1/internal/*`). | Delegating auth, M11 approval, or raw DB writes directly to n8n. |
| **PostgreSQL 17 (`supabase/migrations/`)** | Authoritative state (`profiles`, `user_preferences`, `automation_outbox_events`, `automation_delivery_logs`, RLS policies, unique idempotency constraints, `purge_expired_automation_records()`). | Direct Supabase Service-Role / Postgres credential exposure to n8n Cloud nodes. |
| **Redis 7 + ARQ Worker (`app/tasks/`)** | Heavy async compute: `process_uploaded_resume`, `embed_opportunity`, `backfill_missing_embeddings`, `check_opportunity_deadlines`, `refresh_live_opportunities_and_monitors`, `dispatch_outbox_events` (`minute={1,16,31,46}`), `purge_automation_logs` (`02:20` daily). | High-latency CPU/ML inference inside n8n nodes. |
| **LangGraph (`app/agents/orchestrator.py`)** | 9-node stateful reasoning workflow, checkpointing, M11 human-approval interrupt gate before sensitive actions, Playwright runner (`M11`/Env A safeguards). | Bypassing `ApprovalRequest` via external automation webhooks. |
| **n8n (`infra/n8n/workflows/*.json`)** | External workflow orchestration: signed webhook routing (`WF-00a`), localized Resend/in-app dispatch (`WF-00b`), onboarding/passport nudges (`WF-01`, `WF-02`), feed ingestion & dead-link sweeps (`WF-03a/b`), eligible match alerts (`WF-04`), resume coordination (`WF-05`), M11 escalation alerts & follow-ups (`WF-06a/b`), Watchtower reminders (`WF-07`), interview prep & calendar holds (`WF-08`), weekly student/university digests (`WF-09a/b`), global error & health bridge (`WF-10`). | Holding `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET`, passwords, OTPs, raw resumes, or interview transcripts; approving M11 gates; executing real Environment A submissions. |
| **Next.js 15 Frontend (`apps/web`)** | User settings UI for DPDP communication consent & quiet hours (`/settings`), opportunity `.ics` calendar downloads (`/opportunities/[id]`), Agent Control Center (`/agent-control-center`) M11 approvals. | Exposing private webhook secrets or `N8N_SERVICE_TOKEN` in client bundles. |

---

## 2. Transactional Outbox & Signed Callback Topology

```
FastAPI Transaction (commit)
  ├── Mutates domain entity (Profile, Resume, Opportunity, ApprovalRequest, Application, InterviewSession)
  └── Inserts row in public.automation_outbox_events (status='pending', UNIQUE idempotency_key)
          │
          ▼  ARQ Cron: dispatch_outbox_events (FOR UPDATE SKIP LOCKED, batch <= 25)
  FastAPI Outbox Dispatcher (`apps/api/app/services/automation_outbox.py`)
          │  Signs `X-NexteRaS-Timestamp` + `X-NexteRaS-Signature: sha256=...`
          ▼  POST -> N8N_WEBHOOK_BASE_URL + target path
  n8n Cloud (`WF-00a_Shared_HMAC_Router` / workflow webhook)
          │  Verifies HMAC-SHA256 + <= 300s replay window (dual-secret rotation aware)
          │  Calls scoped FastAPI `/api/v1/internal/automation/*` (`Bearer N8N_SERVICE_TOKEN`)
          ├── Dispatches consented alert (`WF-00b` Resend / In-App / `.ics` calendar URL)
          └── Reports idempotent receipt -> POST `/api/v1/internal/webhooks/delivery-receipt`
```

---

## 3. Data-Flow & Privacy Minimization

1. **Zero Secret Persistence:** `sanitize_outbox_payload()` reuses `sanitize_telemetry_value()` and explicitly removes `email`, `phone`, raw resume blobs, and interview transcripts before inserting `automation_outbox_events.payload`.
2. **Idempotent End-to-End Guarantee:**
   - Outbox insertion uses PostgreSQL `INSERT ... ON CONFLICT (idempotency_key) DO NOTHING`.
   - Delivery logging enforces `UNIQUE(idempotency_key)` on `public.automation_delivery_logs`.
   - `profiles.welcome_sent_at` prevents duplicate welcome flows per student.
3. **Free-Trial Consolidation:** `WF-00a` (single HMAC ingress switch) and `WF-00b` (shared notification dispatcher) allow running core event-driven flows cleanly under n8n's trial execution quota (`1,000` executions) while preserving modular Pro separation (`WF-01`–`WF-10`).
