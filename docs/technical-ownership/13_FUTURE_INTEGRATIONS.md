# 13 — Planned & Future Integrations (Explicitly Separated from Implemented Code)

To maintain **100% honesty before hackathon judges and technical evaluators**, NEVER imply the features below are live today unless explicitly marked `[PARTIALLY IMPLEMENTED]`. Always distinguish what exists today from what is intentionally planned next.

---

## 1. DigiLocker & National Academic Depository (NAD) Integration (`[PLANNED / NOT IMPLEMENTED]`)

- **What UI/Docs Mention Today:** Frontend copy on `/login`, `/onboarding`, and `/career-passport` references AICTE/UGC accreditation, and M07 logs `agent-digilocker:task_completed` in LangGraph (`apps/api/app/agents/orchestrator.py:614-648`).
- **What Actually Runs Today (`VERIFIED IMPLEMENTED` Alternative):**
  - `m07_credential_attestation` docstring explicitly admits: *`(external DigiLocker/NAD bridge deferred)`*.
  - Today, attestation queries `public.university_verifications`, populated when a verified campus Placement Officer clicks **Verify Student** in `/university/verification` (`POST /api/v1/university/students/{id}/verify`).
  - Also `apps/web/src/app/career-passport/page.tsx:604` states honestly: `"University Portal Attestation + Student Academic Records (DigiLocker integration planned post-hackathon)"`.
- **Planned Architecture (Phase Post-Hackathon):** OAuth2 API Setu / DigiLocker puller verifying signed XML/JSON academic transcripts & CGPA marksheets cryptographically, eliminating manual placement-officer verification bottlenecks.

---

## 2. Supervised Learning-to-Rank (`LightGBM` / `XGBoost` GBDT Pipeline) (`[PLANNED / NOT IMPLEMENTED]`)

- **What Exists in Repo Today:** `ml/src/ranking/supervised_pipeline.py` declares training pipeline abstractions (`MIN_LABELED_SESSIONS_FOR_GBDT = 500`, `1,000` in `ml/model_configs/ml_registry.yaml`) alongside the live active `DeterministicOpportunityRanker` (`baseline_ranker.py`).
- **Why Deferred:** Training a GBDT ranker without real student click/save/apply/reject behavioral logs would require fabricating synthetic click logs—which NexteRaS engineers explicitly refused (`NEXTERAS_COMPLETE_ML_ENGINEERING_REPORT.md:16,77`).
- **Future Trigger:** Once PostHog + `public.analytics_events` accumulate `>= 500–1,000` de-identified real student engagement sessions, train a pointwise/pairwise LambdaRank GBDT re-ranker over the 6 existing features (`semantic_similarity`, `skill_ratio`, `preference_fit`, `days_to_deadline`, `is_verified_source`, `compensation_fit`) while keeping `DeterministicEligibilityEngine` as a strict pre-filter.

---

## 3. WhatsApp Business Cloud Urgent Alerts (`[PARTIALLY IMPLEMENTED]`)

- **What Exists Today:**
  - Database columns in `public.user_preferences` (`whatsapp_urgent`, `whatsapp_phone`, `whatsapp_verified`).
  - Frontend toggles & phone input in `/settings` (`apps/web/src/app/settings/page.tsx`) + backend consent evaluator (`evaluate_delivery_consent(..., channel="whatsapp")`).
- **What Is Missing (`BLOCKED_BY_EXTERNAL_CONFIGURATION`):** No Meta Business WABA API token, registered WhatsApp Business phone ID, or approved Meta utility message templates exist yet. All live notifications currently dispatch over **Resend Email** and **In-App Notifications**.

---

## 4. Google Calendar Native OAuth Sync (`[PARTIALLY IMPLEMENTED]`)

- **What Exists Today:** RFC 5545 **`.ics` calendar file downloads** (`GET /api/v1/opportunities/{id}/calendar.ics` and `GET /api/v1/interview/sessions/{id}/calendar.ics`) work cleanly without OAuth secrets (`[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]`).
- **What Is Planned:** Direct two-way Google Calendar event insertion via `googleCalendarOAuth2Api` in n8n `WF-08`, currently deferred until Google Cloud Calendar OAuth client verification & user consent scopes (`user_preferences.calendar_invites`) are provisioned.

---

## 5. Pretrained DeBERTa NLI in Production & Multilingual Expansion

- **Pretrained DeBERTa NLI (`cross-encoder/nli-deberta-v3-small`):** Implemented (`[VERIFIED CONFIGURED]`) behind `ENABLE_PRETRAINED_NLI=False`. Enabling it on the dedicated `nexteras-worker` (via async ARQ queue rather than blocking HTTP sync requests) upgrades paraphrase NLI recall from `33.3%` (`LexicalConsistencyFallbackBackend`) to `100%` (`88.89%` overall on synthetic benchmark) once worker RAM allows `+850–1200 MB` model footprint.
- **Indic Multilingual Expansion (`bn, kn, ml, ta, te`):** Benchmark in `ml/evaluation/latest_evaluation_report.json` proved pretrained `paraphrase-multilingual-MiniLM-L12-v2` scores low on Telugu (`te`) & Malayalam (`ml`) dense @1 retrieval (`0.0`). Future roadmap plans domain fine-tuning on AI4Bharat IndicParaphrase / IndicCorp corpora + expanding full UI chrome translations (`next-intl`) across all 9 languages (replacing English-only navigation labels).

---

## 6. Other Planned Enhancements & Operational Upgrades

1. **n8n Cloud Pro Upgrade & REST CI Sync:** Currently running cleanly within 14-day Trial limits (`1,000` executions, REST `/settings/api` disabled on trial); future Pro upgrade enables automated CI workflow sync + higher cron frequencies (`WF-03a` every 30 min, `WF-07` every hour).
2. **Real-World Telemetry Replacement in `/agent-control-center`:** Replace remaining 3 static UI widgets (`avgLatencyMs: 64`, static sparkline heights, hardcoded `100.0%` NLI card) with server-computed latencies/verdict scores from `public.agent_events`, and add a password-update card on `/settings` completing the `/forgot-password` recovery flow.
3. **Production Backup Automation:** Upgrade from manual `pg_dump` snapshots (Supabase Free Plan limitation) to scheduled offsite backup storage or Supabase Pro PITR.
4. **Expanded Automated Coverage:** Add HTTP route tests for `POST /resumes/generate`, `PATCH /resumes/{id}`, `GET /resumes/{id}/docx`, `POST/GET /jobs`, `PATCH /career-passport/canonical`, and internal n8n endpoints, plus full automated E2E Playwright specs in GitHub Actions.
