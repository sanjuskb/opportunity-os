# 07 — LLM, Gemini API, Voice AI & AI Concepts Architecture

NexteRaS separates **Generative LLM tasks** (conversation, voice tutoring, tool calling, interview scoring, optional extraction) from **Dense Vector Retrieval** (`MiniLM-L6-v2`) and **Deterministic Verification** (eligibility & numeric claim checking). This document covers every LLM/Voice integration in `apps/api/app/integrations/gemini.py`, `apps/api/app/services/voice_sessions.py`, `apps/api/app/services/interview.py`, `apps/api/app/api/v1/voice.py`, and `apps/api/app/voice/tickets.py`.

---

## 1. Fundamental Concepts for Your Pitch (Do Not Confuse These!)

If a judge asks how AI works inside NexteRaS, explain how these 7 distinct layers differ:
1. **Traditional ML / Rule Engines:** Deterministic code and mathematical scoring formulas (`DeterministicEligibilityEngine`, `DeterministicOpportunityRanker`). Zero neural weights; 100% explainable (`exact CGPA >= min_cgpa`).
2. **Deep Learning:** Neural networks with learned layers—like BERT transformers (`all-MiniLM-L6-v2`, `DeBERTa-v3`) trained by adjusting millions of weights via backpropagation.
3. **Embedding Models:** A specialized deep-learning encoder (`all-MiniLM-L6-v2`) that turns text into a fixed array of numbers (`384` floats) capturing semantic meaning—it does **not** generate chat replies.
4. **Vector Databases (`pgvector`):** Storage + specialized similarity indexes (HNSW) inside PostgreSQL that find nearest-meaning vectors quickly using cosine distance (`<=>`).
5. **Large Language Models (LLMs — Gemini):** Autoregressive generative transformer APIs (`gemini-3-flash-preview`, `gemini-2.5-flash-native-audio-preview-12-2025`) that read context, reason across instructions, invoke tools, and generate natural-language or native-audio responses.
6. **AI Agents (`M01`–`M14`):** Autonomous goal-oriented workers that maintain state, call external tools/APIs/DBs, and make decisions (some deterministic like `M04`/`M06`, some LLM/browser-backed like `M01`/`M12`/`M13`).
7. **Agent Orchestration (`LangGraph StateGraph`):** The state-machine traffic controller connecting agents (`nodes`) via conditional edges, persisting checkpoints to PostgreSQL, and pausing safely for human approval (`M11`).

---

## 2. Gemini REST Integration (`apps/api/app/integrations/gemini.py`)

### 2.1 Transport, Models & Resilience `[VERIFIED IMPLEMENTED]` `[VERIFIED TESTED]`
- **Direct HTTPX Client (Important Detail):** Although `google-genai>=0.1.1` is declared in `apps/api/pyproject.toml`, `GeminiClient` does **not** import the Google SDK—it talks directly to Google Generative Language REST endpoints (`https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`) via `httpx.AsyncClient` for deterministic timeout/retry/key-rotation control.
- **Configured Model Priority (`app/core/config.py:76-78` & `gemini.py:204-216`):**
  - Primary model: `GEMINI_MODEL = "gemini-3-flash-preview"`
  - Configured fallback string: `GEMINI_FALLBACK_MODELS = "gemini-3.1-flash-lite,gemini-3.1-flash-lite-preview,gemini-2.5-flash"`
  - Code-level fallback candidates appended: `gemini-3.1-flash-lite`, `gemini-flash-lite-latest`, `gemini-flash-latest`, `gemini-3.5-flash-lite`, `gemini-3.5-flash`, `gemini-3.1-flash-lite-preview`, `gemini-3-flash-preview` (first `7` unique models tried, max `10` total attempts, `8s` per-request timeout, `20s` total call budget).
  - **Unused Constant:** `GEMINI_EMBEDDING_MODEL = "gemini-embedding-001"` is configured in `Settings` but **[DEPRECATED / UNUSED]** (embeddings run locally on MiniLM-L6-v2).
- **Failure & Quota Failover (`6b547e9` Production Fix):**
  - Cycles through `settings.gemini_api_keys` (`GEMINI_API_KEY` + comma-separated `GEMINI_FALLBACK_API_KEYS`).
  - `401`/`403`: blacklists bad key in-process and tries next key.
  - `429`: rotates to next API key cleanly.
  - `404`/`500`/`503`/timeout: **breaks immediately out of the key loop to the next fallback model** (added after live testing showed `gemini-3.1-flash-lite-preview` `503` storms exhausting all keys before failing over!).
  - If all Gemini keys/models fail or none are set: falls back gracefully to deterministic `_offline_fallback_reply()` returning localized Indian guidance (`meta.provider = "fallback"`).

### 2.2 Prompts, Structured Outputs & Context Management `[VERIFIED IMPLEMENTED]`
- **Multilingual Copilot Prompting (`ConversationService.chat` in `voice_sessions.py`):** Builds system instruction binding one of 9 Indian language codes (`en`, `hi`, `te`, `ta`, `kn`, `ml`, `bn`, `mr`, `gu`), loads the **last 8 persisted messages** from `public.conversation_messages`, and tells Gemini to cite real tool outputs rather than inventing deadlines/eligibilities.
- **Tool Calling (`CAREER_TOOL_DECLARATIONS`, `gemini.py:48-157`):** Exposes **9 Gemini `functionDeclarations`**:
  1. `search_opportunities`
  2. `check_eligibility`
  3. `get_career_passport`
  4. `list_applications`
  5. `generate_resume_from_passport`
  6. `tailor_resume`
  7. `prepare_application` *(launches LangGraph M01–M11 workflow & logs `M13` event!)*
  8. `start_mock_interview`
  9. `create_watchtower_monitor`
  - `GeminiClient.chat_with_tools()` executes up to **`3` tool-calling hops** per user turn inside a `22s` total timeout budget, passing tool results back as `functionResponse` parts before generating final natural-language output.
- **Structured Outputs (`services/interview.py`):** NexteRaS does **not** use Gemini native `responseSchema` JSON decoding yet (`[PARTIALLY IMPLEMENTED]`). Instead, `interview.py` instructs Gemini to emit strict JSON arrays/objects, strips markdown code fences, parses `json.loads()`, and falls back to deterministic question/rubric scoring if JSON parsing fails.
- **REST Chat Streaming:** **[PLANNED / NOT IMPLEMENTED]** (`POST /api/v1/ai/chat` returns complete `AiChatResponse` JSON, not token-by-token SSE; SSE is used only for `/api/v1/agents/sessions/{id}/stream`).

---

## 3. Real-Time Bidirectional Voice AI (`GeminiLiveRelay` & `WS /api/v1/voice/stream`)

```text
[1] Browser requests POST /api/v1/voice/tickets (Bearer JWT)
    -> FastAPI VoiceTicketStore stores 32-byte random ticket in Redis (TTL=30s)
[2] Browser opens wss://api.../api/v1/voice/stream?ticket=...
    -> FastAPI atomically pops single-use ticket via Redis GETDEL (fails closed 503 in prod if Redis down)
[3] Client sends JSON session_init {language: "te", mode: "live"}
    -> FastAPI replies session_ready + session_acknowledged and opens GeminiLiveRelay WebSocket
       to GEMINI_LIVE_MODEL (gemini-2.5-flash-native-audio-preview-12-2025)
[4] Binary audio path: Browser mic (16kHz Int16 PCM <= 64KB/frame) -> Gemini realtimeInput.mediaChunks
    <- Gemini streams audio_delta (base64 24kHz PCM), inputTranscription, outputTranscription,
       interrupted (playback_cancelled barge-in), toolCall -> FastAPI executes tool & replies toolResponse
[5] Clean degradation: If upstream Gemini Live WS errors or closes -> emits live_degraded event and
    automatically switches to REST GeminiClient.chat_with_tools() for typed turns.
[6] Persistence: Saves transcript, detected_language, audio_duration_seconds, and status ('completed'
    or 'interrupted') into public.voice_sessions and enqueues voice_session.completed outbox event.
```
- **Caveat Verified in Code:** `GeminiLiveRelay` connects using only the primary `GEMINI_API_KEY` (`self._api_key`) and does **not** perform multi-key rotation on Live WebSocket handshakes. Also live upstream Google `BidiGenerateContent` traffic was tested interactively (`Voice` works in manual/prod setup), while automated CI tests verify ticket security, WS frame limits (`64 KB`), REST fallback turns, and session persistence offline.
