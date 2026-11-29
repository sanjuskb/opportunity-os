# Gemini — Security, Privacy & Prompt-Safety Architecture

## 1. API Key Isolation

- Gemini API keys (`GEMINI_API_KEY`, `GEMINI_FALLBACK_API_KEYS`) exist **only on the server** inside gitignored `.env` / secret managers and are **never** exposed via `NEXT_PUBLIC_*` variables or browser bundles.
- REST calls authenticate via `x-goog-api-key` HTTP headers (never query-string `?key=`, enforced cleanly in [test_gemini_voice_ws6.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/tests/unit/test_gemini_voice_ws6.py)).
- Any credential temporarily pasted during development debugging MUST be rotated in Google AI Studio prior to production cutover.

## 2. PII & Test Hygiene Guards

- Automated Gemini REST/Live smoke tests (`test_intelligence_live.py` / verification probes) use **strictly synthetic inputs** (`"Reply with the single word: READY"`) — never sending student resumes, real student PII, or private database rows to free-tier test harnesses.
- Tool execution inside AI Copilot and Live Voice strips/scopes queries cleanly by `user_id` derived from the verified Supabase JWT or single-use ticket (client payloads cannot forge another user's `user_id`).
- Frame size & rate guards enforce `VOICE_MAX_MESSAGE_BYTES = 65536` per WebSocket binary/control frame and `rate_limit("ai_chat", limit=40, window_seconds=60)`.
