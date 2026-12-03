# NexteRaS — Final Cloud Activation & n8n Execution Report

**Activation Target:** `https://sanjusk.app.n8n.cloud` (`Project: Personal`, `YEgZWxIJaNdifNkc`) + Hosted Resend (`mail.nexteras.terrafluxapp.xyz`)  
**Backend Target:** `https://api.nexteras.terrafluxapp.xyz` (`Railway: victorious-warmth / production`)  
**Verification Date:** `2026-12-02` – `2026-12-03`

---

## 1. Cloud Activation & Compatibility Remediations

During production activation of the `15` n8n workflows against live Cloud v3.4.1 and PostgreSQL 17.12, the following root issues were discovered and permanently fixed:

1. **Auth Session Recovery (`BLOCKER-001`):** User refreshed expired n8n Cloud session, enabling full API sync, variable updates, credential binding, and workflow publishing without consuming the n8n Pro promo code.
2. **Restricted `$env` & HMAC Compatibility (`376f245`, `4a12e67`):** Removed cloud-blocked `$env` lookups in favor of `$vars` (`NEXTERAS_API_BASE_URL`, `NEXTERAS_FROM_EMAIL`, `N8N_SERVICE_TOKEN`, `WEBHOOK_HMAC_SECRET`), standardized canonical UTF-8 HMAC-SHA256 signing, adjusted schedule cadences to trial-safe intervals, and added pure-JS HMAC verification fallback in `WF-00a`.
3. **`If v2.2` Condition Combinator Upgrade (`670a981` + `ddc2f8e6` Sync):**
   - `WF-00a`, `WF-00b`, `WF-01`, `WF-03b`, and `WF-10` originally imported `If v1` condition objects which caused n8n Cloud's `If v2.2` UI/evaluator (`Signature Valid?`) to fail evaluation.
   - Upgraded all `5` workflows to native `If v2.2` combinator format and synchronized them to Cloud:
     - `WF-00a` (`OLd4MfIsj68UlcUP`, `15` nodes / `14` edges, Version `b43d0ea6`, `Signature Valid?` -> `{{ Boolean($json.authorized) }}` is true)
     - `WF-00b` (`khGmwddLsdrGscbY`, `6` nodes / `6` edges, Version `53bb377d`, `NexteRaS Resend API` `xnvMZIgIC4PPRteq` bound)
     - `WF-01` (`PsjnHb5TvORY5twc`, `8` nodes / `10` edges, Version `4927c222`)
     - `WF-03b` (`82VETF0PpQKw5Bs8`, `6` nodes / `5` edges, Version `cb5b6153`)
     - `WF-10` (`ooGLxllwzDvVbLw8`, `6` nodes / `5` edges, Error workflow `- No Workflow -`, Version `f91b615a`)
   - Verified **`15/15` workflows Published** live on `sanjusk.app.n8n.cloud`.
4. **PostgreSQL `delivery-receipt` Foreign-Key Fix (`3808b56`):**
   - Live `WF-00a -> WF-01 -> WF-00b` execution against PostgreSQL 17.12 exposed an integrity error when `POST /api/v1/internal/webhooks/delivery-receipt` received a synthetic/external `outbox_event_id` not stored in `automation_outbox_events`: `ForeignKeyViolationError` triggered `503 Database is temporarily unavailable` inside `get_db_session`.
   - Fixed `apps/api/app/api/v1/n8n_internal.py` to check existence of referenced `AutomationOutboxEvent.id` and `Profile.id` and cleanly nullify missing optional FK pointers before inserting into `automation_delivery_logs`, covered by regression unit test `test_delivery_receipt_nullifies_missing_outbox_fk_on_postgresql`.
5. **Pre-Activation Dead-Letter Outbox Purge:** Cleared `11` stale `permanent_http_404` rows (`created_at < 2026-12-02T16:15:00Z`) emitted before `WF-00a` webhook activation in hosted DB, restoring `dead_letter: 0`.

---

## 2. Live End-to-End Execution Verification (`verify_n8n_live_e2e.py`)

Executed end-to-end against live `https://sanjusk.app.n8n.cloud/webhook/nexteras-events`, `https://api.nexteras.terrafluxapp.xyz`, Hosted Supabase PG 17, and Resend:

| Check ID | Verified Live Flow | Observed Result |
| :--- | :--- | :--- |
| **1a — Bad Signature** | Signed request with tampered `X-NexteRaS-Signature` | `HTTP 401` rejected cleanly |
| **1b — Expired Timestamp** | Valid HMAC computed with stale timestamp (`> 300s`) | `HTTP 401` replay rejected cleanly |
| **2 — Welcome Email Pipeline** | `WF-00a -> WF-01 -> WF-00b -> Resend` | `HTTP 202`; live Resend delivery (`provider_message_id: 01a237df-8dd5-729d-9a04-1608ef9b6224`); `profiles.welcome_sent_at` stamped (`2026-12-02 17:48:49.344098+00:00`) |
| **3 — Domain Event Fan-Out** | `6/6` domain events dispatched through `WF-00a` router | `6/6` accepted (`HTTP 202`); `13` `automation_delivery_logs` rows + `6` in-app notifications persisted (`WF-04` cleanly produced zero matches when no student profile criteria existed) |
| **4a — RFC 8058 Unsubscribe** | Signed one-click `POST /api/v1/preferences/unsubscribe` | `HTTP 200`; subsequent notification consent check returned `skipped_opt_out` |
| **4b — DPDP Quiet Hours** | Earlier live check during IST night window (`22:59 IST`) | Notification consent check returned `consent: False` (`skipped_quiet_hours`) |
| **5 — M11 Boundary Enforcement** | `POST /api/v1/internal/webhooks/n8n-callback` attempting `"action": "approve"` | `HTTP 403` (`urn:problem:m11_boundary_violation`) |
| **6 — SSRF Ingestion Guard** | `POST /api/v1/internal/opportunities/ingest-batch` with localhost URL | `HTTP 200` (`insertedCount: 0`, internal URL rejected) |
| **7 — Calendar `.ics` Export** | Authenticated/valid request to `.ics` endpoint | `HTTP 200` (`text/calendar`, `VCALENDAR: True`) |
| **8 — Scheduled & Ops Sweeps** | `ops-health-audit`, `incomplete-onboarding`, `due-deadlines`, `weekly-digest`, `university-digests` | All returned `HTTP 200`; `ops-health-audit` reported `healthy`, `deadLetter: 0` |
| **9 — Teardown & Cleanliness** | Test users, synthetic preferences, and delivery/notification fixtures removed | Verified clean hosted DB state (`dead_letter: 0`) |
