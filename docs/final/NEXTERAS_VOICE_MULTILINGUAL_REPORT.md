# NexteRaS — Multilingual & Voice AI Architecture Verification Report

**Supported Languages (`9`):** `en` (English), `hi` (हिन्दी), `te` (తెలుగు), `ta` (தமிழ்), `kn` (ಕನ್ನಡ), `ml` (മലയാളം), `bn` (বাংলা), `mr` (मराठी), `gu` (ગુજરાતી)
**Backend Modules:** `apps/api/app/api/v1/voice.py`, `apps/api/app/voice/tickets.py`, `apps/api/app/services/voice_sessions.py`, `apps/api/app/integrations/gemini.py`
**Frontend Modules:** `apps/web/src/components/dashboard/VoiceDrawer.tsx`, `apps/web/src/lib/voice/audioStreamer.ts`, `apps/web/src/app/voice-ai/page.tsx`

---

## 1. Real-Time Audio & Text Transport Architecture

1. **Ticket-Authenticated WebSocket Gateway (`/api/v1/voice/stream`)**:
   - Browser requests a single-use cryptographic ticket from `POST /api/v1/voice/tickets` (`32`-byte `secrets.token_urlsafe`, `VOICE_TICKET_TTL_SECONDS = 30`, rate-limited `30 req/min`).
   - `VoiceTicketStore` stores tickets atomically in Redis (`voice:ticket:{token}`) in production (fail-closed `503` if Redis is unavailable when `ENVIRONMENT=production`; in-memory fallback permitted in dev/tests).
   - WebSocket enforces `VOICE_MAX_MESSAGE_BYTES = 65,536` per frame for both binary PCM chunks and control JSON frames.
2. **Gemini Live Bidirectional Audio Relay (`GeminiLiveRelay`)**:
   - Connects to `GEMINI_LIVE_WEBSOCKET_URL` targeting `GEMINI_LIVE_MODEL = "gemini-2.5-flash-native-audio-preview-12-2025"` with `"responseModalities": ["AUDIO"]`, input/output audio transcription, and `9` declared career tools.
   - `AudioStreamingService` (`audioStreamer.ts`) streams `16kHz` PCM microphone frames and plays incoming `24kHz` PCM `audio_delta` chunks, supporting `activityEnd` barge-in cancellation (`interrupted` -> `playback_cancelled`).
   - If the upstream Gemini Live socket closes or degrades (`live_degraded`), `voice_stream` automatically bridges `text_turn` events through `GeminiClient.chat_with_tools` while preserving active session language and tools.

---

## 2. Gemini Model Routing, Latency Budget & Tool Calling

- **9 Career Copilot Function Declarations (`CAREER_TOOL_DECLARATIONS`):**
  `search_opportunities`, `check_eligibility`, `get_career_passport`, `list_applications`, `generate_resume_from_passport`, `tailor_resume`, `prepare_application`, `start_mock_interview`, `create_watchtower_monitor`.
- **Resilient REST Fallback Matrix (`config.py` & `gemini.py`):**
  - Primary model: `GEMINI_MODEL = "gemini-3-flash-preview"`.
  - Live probe during audit revealed `gemini-2.5-flash`, `gemini-2.0-flash`, and `gemini-2.5-flash-lite` currently return HTTP `404`, while `gemini-3-flash-preview` returned `429`/`ReadTimeout`, and `gemini-3.1-flash-lite` returned **`200 OK`**.
  - Updated `GEMINI_FALLBACK_MODELS` to `"gemini-3.1-flash-lite,gemini-3.1-flash-lite-preview,gemini-2.5-flash"` and updated `generate_content_with_meta` to abort remaining keys immediately upon HTTP `404` (`model_not_found`), cap per-call timeout at `8.0s`, cap total budget (`max_budget_seconds = max(timeout * 2.0, 20.0)`), and fall back to grounded `_offline_fallback_reply` tool execution only if every live model/key fails.
- **UI Sanitization (`VoiceDrawer.tsx`)**: strips internal reasoning `<thought>` / `**Choosing...` fragments before displaying AI replies (`S12` asserted zero leakage).

---

## 3. Verification Results & Honest Findings

| Check | Scope & Evidence | Outcome |
| :--- | :--- | :--- |
| **`S12` Voice Copilot Drawer (`POST /api/v1/ai/chat`)** | Executed Career Passport & opportunity query in Chrome on `/voice-ai`; FastAPI returned `200 OK` without degradation warning; persisted to `conversations` & `conversation_messages` | **PASS** |
| **`N09` Live Hindi WebSocket Turn (`/api/v1/voice/stream`)** | Connected via single-use ticket (`language="hi"`), sent Hindi prompt `"Mujhe Python backend internship ke liye guide kijiye."`, streamed `253` AI transcript characters cleanly | **PASS** |
| **Multilingual & Voice Pytest Suites** | `tests/unit/test_gemini_voice_ws6.py` + `tests/integration/test_protected_routes_and_voice.py` + `test_gemini_live_rest_smoke_when_configured` + `ml/tests/test_multilingual.py` (`32` ML tests passed) | **PASS** |
| **Observed Persistence Timing Gap (`voice_sessions`)** | In `e2e_trace_report.json`, `db_verification.user_a_counts.voice_sessions` recorded `0`: (1) `VoiceDrawer` persists to `conversations`/`conversation_messages` rather than `voice_sessions`, and (2) during `N09`, `voice.py` `finally` attempted `_persist_ws_voice_session()` concurrently as the test script deleted temporary `auth.users` (`Voice session persistence skipped (ProblemDetailError)`). Text/chat transcripts persist synchronously (`200 OK`), while REST `POST /api/v1/voice/sessions` works independently; synchronous persistence on `ws` disconnect should precede user cleanup in tests. | **Observed / Documented** |
