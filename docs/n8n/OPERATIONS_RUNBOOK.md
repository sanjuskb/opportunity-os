# NexteRaS × n8n — Operations Runbook

## 1. Secret & Token Rotation (Zero Downtime)

### Webhook HMAC Secret Rotation
1. Set `WEBHOOK_HMAC_PREVIOUS_SECRET` to the current `WEBHOOK_HMAC_SECRET` in both FastAPI `.env` / Railway and n8n `$vars.WEBHOOK_HMAC_PREVIOUS_SECRET`.
2. Generate a new 32+ byte secret and update `WEBHOOK_HMAC_SECRET` in FastAPI and `$vars.WEBHOOK_HMAC_SECRET` in n8n.
3. Restart FastAPI + ARQ worker cleanly so both old and new signatures pass during rollout (`verify_webhook_signature` & `WF-00a` both validate `[secret, previous_secret]`).
4. After 24h (`> 300s` replay window), clear `WEBHOOK_HMAC_PREVIOUS_SECRET`.

### Scoped `N8N_SERVICE_TOKEN` Rotation
1. Copy current token into `N8N_SERVICE_TOKEN_PREVIOUS`.
2. Issue new >= 32-char token in `N8N_SERVICE_TOKEN` (`require_n8n_service_caller` accepts both `[primary, previous]` while rejecting `SUPABASE_SERVICE_ROLE_KEY`).
3. Update `$vars.N8N_SERVICE_TOKEN` in n8n Cloud -> wait for active executions -> clear `N8N_SERVICE_TOKEN_PREVIOUS`.

---

## 2. Outbox Queue Health & Dead-Letter Replay

1. Inspect backlog & DLQ counts via authenticated service endpoint:
   - `GET /api/v1/internal/automation/ops-health-audit` (`Authorization: Bearer <N8N_SERVICE_TOKEN>`)
   - Returns `pendingOutboxCount`, `failedOutboxCount`, `deadLetterCount`, `recentDeliveryFailures24h`.
2. Inspect dead-lettered SQL rows safely in Postgres:
   ```sql
   SELECT id, event_type, retry_count, last_error_classification, last_error, created_at
   FROM public.automation_outbox_events
   WHERE status = 'dead_letter'
   ORDER BY created_at DESC LIMIT 25;
   ```
3. Replay a single repaired event (`+1` bounded retry increment):
   - `POST /api/v1/internal/automation/outbox/{event_id}/retry`
4. Automated outbox dispatch & 90-day retention run on ARQ schedules (`apps/api/app/tasks/worker.py`):
   - `dispatch_outbox_events`: `minute={1, 16, 31, 46}` (`FOR UPDATE SKIP LOCKED`, exponential backoff `30s * 2^(retry-1)` capped at 1h)
   - `purge_automation_logs`: `02:20` daily (`purge_expired_automation_records()`, 90-day cutoff)

---

## 3. Incident Response — Error Loops, Unsubscribe, & M11 Boundaries

- **Preventing `WF-10` Recursion:** `WF-10_Platform_Ops_And_Recovery.json` MUST retain `"errorWorkflow": null`. Do not assign any error workflow to `WF-10`.
- **RFC 8058 Unsubscribe Escalation:** Students clicking email unsubscribe hit `GET`/`POST /api/v1/preferences/unsubscribe?token=...` (login-free HMAC verified) or toggle preferences under `/settings`. Backend immediately sets `unsubscribed_all = true` / channel flag `false` and `evaluate_delivery_consent` suppresses subsequent alerts.
- **M11 Violation Alert (`403 urn:problem:m11_boundary_violation`):** Triggered if any external webhook posts `action` in `approve|execute_submission|change_role` to `/internal/webhooks/n8n-callback`. Rotate `N8N_SERVICE_TOKEN` & `WEBHOOK_HMAC_SECRET` immediately if unexpected.
