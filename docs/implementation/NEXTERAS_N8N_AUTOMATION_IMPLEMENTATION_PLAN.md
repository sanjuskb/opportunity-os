# NexteRaS — n8n Automation Implementation Plan (Explicitly Deferred Architecture Blueprint)

> **DEFERRED STATUS:** Per NexteRaS Governance Directive, **zero n8n workflows, outbox webhook dispatchers, or n8n runtime code** have been implemented in this milestone. This document records the approved future integration plan for implementation only after core architecture verification is complete and approved.

## 1. Future Event-Driven Integration Boundary

Detailed architecture specifications reside in [docs/architecture/n8n/](../architecture/n8n/NEXTERAS_N8N_MASTER_ARCHITECTURE.md). Once enabled in a dedicated future sprint, n8n Cloud Pro will serve strictly as the external orchestration layer for asynchronous reminders and scheduled digest fan-out:

1. **Future Transactional Outbox (`public.n8n_event_outbox` — NOT yet created):** API/ARQ services emit signed event envelopes (`application.status_changed`, `deadline.approaching_72h`, `opportunity.newly_matched`, `watchtower.portal_changed`) rather than embedding workflow retry logic in request handlers.
2. **FastAPI Signed Ingress (`/api/v1/webhooks/n8n/*` — NOT yet mounted):** Future webhook endpoints protected by HMAC-SHA256 `X-NexteRaS-Signature` + timestamp anti-replay window.
3. **Human Approval Preserved:** n8n will NEVER trigger autonomous external job submission or bypass M11 `ApprovalRequest` checkpoints.

## 2. Deferred Prerequisites Before Enabling n8n

- Domain DNS & custom Resend email sending verified on `x.xyz`.
- Hosted Supabase Storage `resumes` bucket & migrations verified end-to-end.
- Project owner explicitly triggers the dedicated n8n implementation sprint.
