# Gemini — Live Bidirectional Audio & Tool-Calling Integration

## 1. End-to-End Session Flow

1. **Ticket Issuance (`POST /api/v1/voice/tickets`):** Requires valid Supabase JWT (`require_supabase_role("authenticated")`) and mints a Redis-backed single-use opaque ticket (`ttl = 30s`) so long-lived bearer tokens never appear in WebSocket query URLs.
2. **Capture Pipeline (`apps/web/src/lib/voice/audioStreamer.ts`):**
   - Opens microphone at `16000 Hz`, mono, echo cancellation + noise suppression.
   - Prefers `AudioWorkletNode` (`/pcm-worklet-processor.js`) converting Float32 frames to 16-bit PCM little-endian binary WebSocket frames; falls back cleanly to `ScriptProcessorNode` if AudioWorklet initialization fails.
3. **Relay & Tool Execution (`apps/api/app/api/v1/voice.py` & `GeminiLiveRelay`):**
   - `session_init` connects upstream `BidiGenerateContent` with `responseModalities: ["AUDIO"]`, Kore prebuilt voice, 9-language system prompt, and `CAREER_TOOL_DECLARATIONS` (`search_opportunities`, `check_eligibility`, `get_career_passport`, `list_my_applications`, `list_opportunities`).
   - Function calls received over WebSocket are executed server-side via `execute_career_tool(db_session, user_id, name, args)` strictly scoped to the ticket owner's UUID.
4. **Barge-In / Playback Interrupt & Session Archival:**
   - Clicking **Interrupt AI Playback** invokes `streamer.interrupt()` -> stops active `AudioBufferSourceNode` instances and transmits `{"event": "interrupted"}`.
   - On socket close/disconnect, non-empty dialogue automatically persists to `public.voice_sessions`.
