# NexteRaS × n8n — Free Trial & Pro Upgrade Checklist

Observed directly against live n8n Cloud workspace `https://sanjusk.app.n8n.cloud` (`v3.4.1`, `0/1000 Executions`, `14 days left`).

## Phase A — Current 14-Day Free Trial Operating Mode (Zero Billing Changes)

- [x] Export all 15 sanitized workflows under `infra/n8n/workflows/` (`sanitizedExport: true`, `active: false`).
- [x] Confirm n8n Cloud `Variables` (`/projects/YEgZWxIJaNdifNkc/variables`) and `Credentials` (`540` types including `httpBearerAuth`, `whatsAppApi`, `googleCalendarOAuth2Api`, `googlePalmApi`, `sentryIoApi`, `postHogApi`) are unlocked on trial.
- [x] Consolidate webhooks through `WF-00a_Shared_HMAC_Router` (`/webhook/nexteras-events`) and shared dispatch through `WF-00b_Resend_Notification_Dispatcher` (`httpBearerAuth`) to conserve trial execution budget (`1,000` executions max).
- [x] Set conservative trial polling cadences (`WF-03a`: `0 */4 * * *`, `WF-07`: `0 */2 * * *`).
- [ ] **Human Sign-In Action Required:** Sign in to `https://sanjusk.app.n8n.cloud/signin` (session timed out cleanly during headless browser audit) -> import `WF-00a`, `WF-00b`, `WF-01`, `WF-06a`, `WF-10` via UI **Import from File**, populate `$vars` (`NEXTERAS_API_BASE_URL`, `WEBHOOK_HMAC_SECRET`, `N8N_SERVICE_TOKEN`, `RESEND_FROM_EMAIL`), and activate only priority flows during trial.

## Phase B — Post-Pro Upgrade Activation Steps (After User Upgrades Manually)

1. Verify `/settings/api` unlocks on Pro and issue a scoped CI/sync API key (stored strictly in local/secret manager, never committed).
2. Import and activate remaining scheduled workflows (`WF-02`, `WF-03a`, `WF-03b`, `WF-04`, `WF-05`, `WF-06b`, `WF-07`, `WF-08`, `WF-09a`, `WF-09b`).
3. Bind global **Error Workflow = `WF-10_Platform_Ops_And_Recovery`** on `WF-00a`..`WF-09b` (`WF-10` keeps `errorWorkflow: null`).
4. Once Resend `.xyz` DNS verification completes (deferred per scope), switch `N8N_WEBHOOK_BASE_URL` to HTTPS production endpoint (`https://sanjusk.app.n8n.cloud`) and point `N8N_WORKFLOW_WEBHOOK_PATHS` to per-workflow webhook URLs or consolidated `WF-00a` ingress.
5. Upgrade `WF-07` cron (`0 */2 * * *` → `0 * * * *`) and `WF-03a` cron (`0 */4 * * *` → `*/30 * * * *`) safely under Pro execution limits.
