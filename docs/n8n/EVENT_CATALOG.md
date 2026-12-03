# NexteRaS × n8n — Outbox Event Catalog (`EVENT_VERSION = "v1"`)

Every domain event is written atomically into `public.automation_outbox_events` (`sanitize_outbox_payload()` removes `email`, `phone`, secrets, raw resume text, and interview transcripts) and dispatched asynchronously via ARQ (`dispatch_outbox_events`) with `X-NexteRaS-Signature` (`sha256=<hex>`) and `X-NexteRaS-Timestamp`.

| Event Type | Aggregate | Producer Location | Idempotency Key Format | Default Webhook Path (`automation_outbox.py`) | Target Workflow |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `user.first_login` | `user` | `profiles.py:133` | `wf01:first_login:{profile.id}` | `/webhook/nexteras-user-welcome` | `WF-01` |
| `onboarding.completed` | `user` | `profiles.py:437` | `wf01:onboarding:{user_id}` | `/webhook/nexteras-passport-assistant` | `WF-02` |
| `user.profile.updated` | `user` | `profiles.py:451`, `career_passports.py:368` | `wf02:profile_updated:{user_id}:{ts}` / `wf02:passport_patch:{user_id}:{ts}` | `/webhook/nexteras-passport-assistant` | `WF-02` |
| `career_passport.completed` | `user` | `career_passports.py:382` | `wf02:cp_complete:{user_id}` | `/webhook/nexteras-passport-assistant` | `WF-02` |
| `opportunity.discovered` | `opportunity` | `intelligence.py:729`, `n8n_internal.py:676` | `wf03:discovered:{opp.id}` / `opp:opportunity.discovered:{opp.id}` | `/webhook/nexteras-opportunity-discovery` | `WF-03a` / `WF-04` |
| `opportunity.verified` | `opportunity` | `n8n_internal.py:676` | `opp:opportunity.verified:{opp.id}` | `/webhook/nexteras-personalized-matching` | `WF-04` |
| `opportunity.expiring` | `opportunity` | `embeddings.py:537` | `wf07:{tier}:{uid}:{oid}` | `/webhook/nexteras-watchtower-deadlines` | `WF-07` |
| `resume.uploaded` | `resume` | `resumes.py:351` | `wf05:uploaded:{created.id}` | `/webhook/nexteras-resume-coordinator` | `WF-05` |
| `resume.processed` | `resume` | `tasks/jobs.py:101` | `wf05:processed:{resume_id}:{sha}` | `/webhook/nexteras-resume-coordinator` | `WF-05` |
| `resume.processing_failed` | `resume` | `tasks/jobs.py:89` | `wf05:proc_fail:{resume_id}:{sha}` | `/webhook/nexteras-resume-coordinator` | `WF-05` |
| `resume.tailored` | `resume` | `resumes.py:645` | `wf05:tailored:{record.id}:{opp.id}:v{next_ver}` | `/webhook/nexteras-resume-coordinator` | `WF-05` |
| `application.approval.requested` | `approval` | `playwright_runner.py:485` | `wf06:appr:{approval.id}` | `/webhook/nexteras-m11-approval` | `WF-06a` |
| `application.manual_required` | `application` | `playwright_runner.py:364` | `wf06:manual:{agent_session.id}:{gate_detected}` | `/webhook/nexteras-m11-approval` | `WF-06a` |
| `application.approved` | `approval` | `approvals.py:128` | `wf06:decision:{decided.id}:{decision_label}` | `/webhook/nexteras-m11-approval` | `WF-06b` |
| `application.submitted` | `application` | `playwright_runner.py:669` | `wf06:sub:{application_id}` | `/webhook/nexteras-m11-approval` | `WF-06b` |
| `application.status.updated` | `application` | `approvals.py:128`, `applications.py:162`, `portals.py:722` | `wf07:app_status:...` / `wf07:recruiter_status:...` | `/webhook/nexteras-watchtower-deadlines` | `WF-06b` |
| `interview.scheduled` | `interview` | `portals.py:204` | `wf08:iv_sched:{row.id}` | `/webhook/nexteras-interview-prep` | `WF-08` |
| `interview.completed` | `interview` | `portals.py:326` | `wf08:iv_done:{row.id}` | `/webhook/nexteras-interview-prep` | `WF-08` |
| `voice_session.completed` | `interview` | `voice_sessions.py:72` | `wf_k:voice:{created.id}` | `/webhook/nexteras-voice-recap` | `WF-09b` |
| `system.ops.failed` | `system` | `n8n_internal.py:1396` | `wf10:sentry:{alert_id}` | `/webhook/nexteras-ops-recovery` | `WF-10` |

> Note: `N8N_WORKFLOW_WEBHOOK_PATHS` overrides allow routing every event cleanly to a single consolidated webhook ingress (`WF-00a` at `/webhook/nexteras-events`) during the n8n Cloud Free Trial without changing backend emission code.

## Envelope Shape Sent to n8n

```json
{
  "eventId": "uuid",
  "eventType": "string",
  "eventVersion": "v1",
  "aggregateType": "string",
  "aggregateId": "uuid",
  "userId": "uuid | null",
  "idempotencyKey": "string",
  "createdAt": "ISO-8601 UTC",
  "data": {}
}
```
