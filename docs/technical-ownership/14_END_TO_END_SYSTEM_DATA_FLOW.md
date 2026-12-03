# 14 — End-to-End System Data Flows

This document traces the exact real code path for the **4 core workflows** in NexteRaS—showing every UI click, HTTP/WebSocket call, backend service, ML/LLM operation, database table, and safety gate.

---

## Flow 1: Onboarding & Career Passport -> Vector Student Embedding (`M02`)

```text
1. Student signs up / signs in (/register or /login) via Supabase Auth (Email OTP / Password / OAuth PKCE).
   -> Auth trigger creates public.profiles (default user_role='student').
   -> Middleware verifies session; AuthProvider pushes Bearer JWT into OpportunityApiClient.

2. Student completes 5-step wizard (/onboarding) or edits profile (/career-passport).
   -> Frontend calls PATCH /api/v1/career-passport/canonical.

3. FastAPI Profile/Passport Service (services/career_passports.py):
   -> Upserts public.profiles, public.student_profiles, public.education, and public.career_passports.
   -> Calls build_canonical_student_text() formatting degree, branch, batch, skills, projects, interests.
   -> Calls try_upsert_student_embedding(): encodes text via CanonicalEmbeddingAdapter (384-d MiniLM)
      and stores vector + content_hash inside public.student_embeddings.
   -> Atomically inserts 'onboarding.completed' & 'user.profile.updated' into public.automation_outbox_events.
   -> Commits SQL transaction; invalidates frontend React Query passport graph.
```

---

## Flow 2: Opportunity Discovery, Semantic Matching & Eligibility (`M03`, `M04`, `M06`)

```text
1. Option A — Web Research Refresh (Olostep + Crustdata):
   -> Student clicks Live Research on /opportunities -> POST /api/v1/research/discover.
   -> IntelligenceService validates URLs (SSRF check), queries Olostep (/searches or /scrapes) &
      Crustdata (/job/search), filters listicle noise/fees, deduplicates, inserts into:
      - public.opportunities (opportunity_environment='real', is_simulated=False, external_manual)
      - public.opportunity_eligibility
      - public.opportunity_embeddings (status='pending' -> ARQ backfill_missing_embeddings encodes 384-d)
      - public.organizations (cached 24h via Crustdata /company/enrich)

2. Option B — Hybrid Semantic + Deterministic Discovery:
   -> Student queries POST /api/v1/opportunities/discover.
   -> OpportunityService embeds student profile + query into 384-dim MiniLM vector.
   -> EmbeddingRepository.search_similar_by_vector() runs pgvector HNSW cosine distance (<=>)
      joined with active opportunities and opportunity_eligibility (similarity = 1 - distance).
   -> Fallback to keyword SQL if embedding adapter unavailable in slim container.
   -> EligibilityService.evaluate_loaded() checks hard rules:
      batch year, degree equivalence, branch, CGPA/percentage, backlogs, deadline, location, skills.
   -> Returns ranked matches with status ('eligible' / 'ineligible' / 'needs_more_info'),
      score (0-100), matched/missing skills, and human-readable reasons.
```

---

## Flow 3: Autonomous Agent Run (`M01`–`M14`), Resume Tailoring & Safe `M11` Execution

```text
1. Student clicks Launch Agent Workflow on /opportunities/[id] or /agent-control-center.
   -> Frontend calls POST /api/v1/agents/runs with optional targetOpportunityId & runPlaywright flag.
   -> Upfront Safety Check: AgentOrchestratorService.launch_workflow() rejects runPlaywright=True
      with HTTP 403 if target is Environment A ('real').

2. FastAPI creates public.agent_sessions row and runs LangGraph build_autonomous_career_graph()
   backed by AsyncPostgresSaver (or Windows _SyncPostgresAsyncAdapter) writing checkpoints to PG:
   -> m01_supervisor_router (M01): initializes stage trace & logs task_started.
   -> m02_passport_intake (M02): loads student summary from profiles/passports/resumes.
   -> m03_opportunity_research (M03): hybrid pgvector discovery (and optional Olostep research).
   -> m04_dedup_vector (M04): canonical URL deduplication + embedding readiness check.
   -> m04_company_watchtower (M05): Crustdata company enrichment + Watchtower monitor check.
   -> m05_eligibility_skillgap (M06): deterministic eligibility filter + picks best opportunity.
   -> m07_credential_attestation (M07): checks public.university_verifications (DigiLocker deferred).
   -> m06_resume_tailor_nli (M08+M09): generates/tailors resume sections & verifies claims against
      Career Passport via LexicalConsistencyFallbackBackend (blocking fabricated numbers/metrics).
   -> m07_playwright_prepare (M10):
      - If Environment B Sandbox + runPlaywright=True: Chromium opens /sandbox/apply/[slug],
        fills inputs, attaches ATS PDF (fpdf2), saves screenshot PNG, halts if CAPTCHA/OTP seen,
        otherwise stops BEFORE clicking Submit and inserts pending row in public.approval_requests.
      - Else: creates structured dry-run payload & pending ApprovalRequest (or manual instructions).
   -> m08_human_approval_gate (M11): calls langgraph.types.interrupt({...}) -> Graph FREEZES safely
      in PostgreSQL! Enqueues 'approval.requested' outbox event -> WF-06a notifies student.

3. Live Telemetry in UI:
   -> AgentLiveBridge polls GET /agents/sessions/{id}, streams SSE /agents/sessions/{id}/stream,
      and renders pending M11 approval cards + authenticated screenshot blobs.

4. Human Decision & Controlled Resume (M11 -> M12 -> M14):
   -> Student reviews tailored resume & screenshot on /applications or /agent-control-center and
      clicks Approve & Submit -> POST /api/v1/agents/approvals/{id}/decision.
   -> ApprovalService atomically transitions ApprovalRequest ('pending' -> 'approved', 409 on race).
   -> AgentOrchestratorService.resume_after_approval() wakes suspended thread_id via Command(resume=...).
   -> m09_post_approval_monitor runs:
      - If Environment B Sandbox + approved: executes Playwright submit with 300s HMAC
        X-Sandbox-Approval-Token -> POST /api/v1/sandbox/submissions -> confirmation code NX-SBX-...!
        (If Environment A: autonomous Playwright remains strictly blocked 403; student applies externally.)
      - Auto-creates starter Mock Interview session (M14) in public.interview_sessions.
      - Marks AgentSession inactive, writes notification + application.submitted outbox event.
```

---

## Flow 4: Real-Time Multilingual Voice AI (`M13` + Gemini Live) & Asynchronous n8n Outbox

```text
Voice AI Path:
1. Student opens VoiceDrawer -> selects one of 9 Indian languages -> clicks Mic.
2. Frontend fetches 30s single-use ticket (POST /api/v1/voice/tickets -> Redis SET EX).
3. Browser opens WSS /api/v1/voice/stream?ticket=... -> FastAPI consumes ticket (Redis GETDEL).
4. AudioWorklet captures 16kHz Float32 -> Int16 PCM binary chunks -> GeminiLiveRelay forwards
   to gemini-2.5-flash-native-audio-preview-12-2025.
5. Gemini speaks back (24kHz PCM audio_delta) OR emits toolCall (e.g., prepare_application -> M13
   launches LangGraph workflow!) -> Web Audio API schedules smooth audio playback + barge-in interrupt.
6. On turn/session end: transcript + duration saved to public.voice_sessions -> outbox event
   'voice_session.completed' triggers WF-09b post-voice action recap notification.

n8n Outbox Notification Path:
1. ARQ worker polls pending outbox rows every 15 minutes (cron) via SKIP LOCKED -> signs JSON
   payload with HMAC-SHA256 -> POSTs to WF-00a (sanjusk.app.n8n.cloud/webhook/nexteras-events).
2. WF-00a validates signature & 300s timestamp -> routes via Switch -> sub-workflow (e.g. WF-01)
   fetches privacy-minimized summary with N8N_SERVICE_TOKEN -> invokes WF-00b -> evaluates DPDP consent
   & IST quiet hours -> sends localized email via Resend (with RFC 8058 List-Unsubscribe headers)
   or in-app notification -> posts idempotent delivery receipt back to FastAPI.
```
