# Gemini — Verification & Test Report (`GEMINI_TEST_REPORT.md`)

## 1. Unit & WebSocket Contract Verification

| Test Suite / Check | Scope Covered | Result Basis |
| --- | --- | --- |
| `apps/api/tests/unit/test_gemini_voice_ws6.py` | Setup payload (`mr`, tools), function calling loop with `x-goog-api-key` header guarantee, offline fallback `/api/v1/ai/chat`, ticket auth & `WS /api/v1/voice/stream` text turn | Automated `pytest tests/unit` suite |
| `apps/api/tests/unit/test_architecture_completion.py` (`test_gemini_multi_key_and_exact_model_attribution`) | Multi-model fallback on `HTTP 429`, verification that returned `GeminiChatResult.model` reflects the actual fallback responder | Automated `pytest tests/unit` suite |
| `apps/api/tests/integration/test_intelligence_live.py` (`test_gemini_live_rest_smoke_when_configured`) | Synthetic non-PII live `GeminiClient().generate_text("Reply with the single word: READY")` probe | Executed directly in live verification pass |

## 2. Live Provider Key Diagnostics (Observed Session Run)

- Probed all configured API keys against `https://generativelanguage.googleapis.com/v1beta/models`:
  - `key#0` (`GEMINI_API_KEY`): **HTTP `200`**
  - `key#1` (`GEMINI_FALLBACK_API_KEYS[0]`): **HTTP `200`**
  - `key#2` (`GEMINI_FALLBACK_API_KEYS[1]`): **HTTP `200`**
- Confirmed available models include `models/gemini-2.5-flash`, `models/gemini-3-flash-preview`, `models/gemini-3.1-flash-lite-preview`, `models/gemini-2.5-flash-lite`.
- Vertex AI `aiplatform.googleapis.com` probe returned `HTTP 403` as expected for AI Studio API keys.
