# NexteRaS — Final Browser Audit Blockers, Boundaries & Deferred Items

**Audited Release:** `a6b8b6aaaa3de32b8edabaff3e4982c4fdb463c0` (`a6b8b6a`)  
**Policy:** Zero fabricated pass claims; every untested or human-gated boundary is explicitly isolated below.

---

## 1. Human-Action Blockers / Participatory Boundaries

| Item | Affected Checks | What Was Verified Autonomously | Exact Blocker / What Requires User Action |
|---|---|---|---|
| **n8n Cloud Tab 12 Re-Login** | `SYS-03`, `AUT-01`, `DEF-BR-021` | Baseline `15/15` workflows active (`f387c69`) and Phase 12 live `Executions` `#155`–`#179` (`Success`, `101/1000` quota, `84` prod, `3` early failures `3.6%`) verified cleanly | Browser read-only `fetch('/rest/workflows')` lacked n8n's `browser-id` header -> `401` redirected Tab 12 to `/signin`. User must sign back in on `pageId: 12` to inspect the current `Workflows` tab (`BUG-013` cloud sync check) and the `3` historical error details. |
| **Live Voice AI Microphone Stream** | `VOI-01` | Switched to Hindi (`HI`) drawer (`"इंडिक वॉइस कोपायलट"`), issued WS ticket (`POST /voice/tickets` `200`, `ttlSeconds: 30`), verified text copilot (`VOI-02` `200`) | Triggering live `Start Microphone` requires user browser mic permission (`getUserMedia`) and genuine spoken audio over `WS /voice/stream` to Gemini Live. |
| **New-User Email Registration DB Creation** | `AUTH-01` | Verified `/register` role tabs, toggles, 9-language selector, and `<8`-char password block (`0` Supabase calls) | Skipped creating a synthetic Supabase Auth account in production DB per user preference against duplicate/fake user creation; testing real signup requires an authorized test inbox + user confirmation. |
| **Company & University Role Portal Write Flows** | `PRT-01`, `PRT-02` | Verified student `403` RFC 7807 API enforcement + UI role banners across all `7` routes (`/company/{dashboard,create,candidates,applicants}`, `/university/{dashboard,students,verification}`, including `/company/create` fix `a6b8b6a`) + `/role-selection` modals | Synthetic role escalation and fabricated institutional verification are prohibited; positive Company CRUD and University student verification writes require user-authorized verified `company` and `university` accounts. |

---

## 2. External / Architecture Runtime Notes (Not Product Bugs)

1. **Slim API vs Worker Split (`OPP-06`):** `nexteras-api` (`Dockerfile.api`) intentionally excludes `torch` and heavy models to stay inside Railway API RAM limits. Authenticated `GET /api/v1/ml/health` returns `200 degraded_api_only`, `/ml/extract-resume` returns clean CORS `503`, unauthenticated `/ml/health` returns `401`, while Railway `nexteras-worker` (`Dockerfile.worker`) & `ml/.venv` (`25/25 passed`) host the full ML runtime. *(Running `ml/tests` inside slim `apps/api/.venv` intentionally fails 2 `torch`-dependent cache tests for the same architectural reason.)*
2. **Third-Party Landing Console Logs:** Spline external asset (`cdn.spline.design`) logs 1 upstream `Missing property` error and `@react-three/fiber` emits 1 `THREE.Clock` deprecation warning on `/`; NexteRaS application bundles emit `0` console errors.
3. **Ephemeral Railway Container Disk (`DEF-BR-019`):** Pre/post Playwright screenshots stored under `test-results/screenshots/*.png` reset across backend container redeploys (old `b43d278` PNG `8e21f2a4...` rendered graceful `404` fallback notice after `a6b8b6a` deploy, while new `a6b8b6a` PNG `517bfcea...` rendered `200 image/png`).
4. **Reused Already-`submitted` Application Card (`DEF-BR-020`):** Re-running dry-run M11 on `Kaveri` (`9ca3a523...`) kept `status="submitted"` on the reused application row so `/applications` suppressed duplicate CTA display; direct `execute-approved` returned `200` with `NX-SBX-9755FC7C`.

---

## 3. Deferred by Design (`DEF-01`–`DEF-05`)

- **`DEF-01` DigiLocker / NAD Credential Pull (`M07`):** Institutional `university_verifications` active in v1.
- **`DEF-02` Supervised GBDT Opportunity Ranker (`LightGBM`/`XGBoost`):** Awaits `500–1000` real labeled student sessions; `DeterministicOpportunityRanker` active.
- **`DEF-03` WhatsApp Business Cloud Urgent Alerts:** Awaits Meta WABA provisioning; Email (Resend) + In-App active.
- **`DEF-04` Two-Way Google Calendar OAuth (`WF-08`):** RFC 5545 `.ics` calendar exports active (`200 text/calendar`).
- **`DEF-05` Pretrained DeBERTa NLI in Live API:** `ENABLE_PRETRAINED_NLI=False`; lexical NLI consistency guardrail active in live API (`50%` grounded / `1` rejected claim verified live).
