# Gemini — Model Catalog & Multi-Key Fallback Strategy

## 1. Verified Model Mapping

| Workload | Primary Model | Verified Fallback Sequence | Rationale |
| --- | --- | --- | --- |
| **Multilingual Chat, Tool Calling & Interview Eval** | `GEMINI_MODEL` (`gemini-3-flash-preview`) | `gemini-2.5-flash` -> `gemini-3.1-flash-lite-preview` -> `gemini-2.5-flash-lite` -> `gemini-flash-latest` | Balances reasoning & tool calling accuracy with low-latency quota resilience |
| **Live Bidirectional Voice (`BidiGenerateContent`)** | `GEMINI_LIVE_MODEL` (`gemini-2.5-flash-native-audio-preview-12-2025`) | Automatic `live_degraded` downgrade to REST text/tool turn (`chat_with_tools`) | Guarantees students never lose conversational access if WS upstream is rate-limited |
| **pgvector Catalog Embeddings** | Local `minilm-nexteras-v1` / `all-MiniLM-L6-v2` (`384`-d) | Pretrained `sentence-transformers/all-MiniLM-L6-v2` (`384`-d) | Keeps DB `vector(384)` HNSW geometry 100% uniform (`gemini-embedding-001` is not mixed into 384-d MiniLM space) |

## 2. Multi-Key Rotation & Error Classification

In [gemini.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/integrations/gemini.py):
- `Settings.gemini_api_keys` builds a deduplicated ordered key ring from `GEMINI_API_KEY` + `GEMINI_FALLBACK_API_KEYS` (while explicitly returning `[]` if test overrides clear `GEMINI_API_KEY=""`).
- On **HTTP `401`/`403` (`auth_forbidden`)**, `generate_content_with_meta()` breaks cleanly out of the current key and rotates immediately to the next key.
- On **HTTP `429` (`rate_limited_429`)** or **`404`/`500`/`503`**, it steps through fallback models and keys before falling back gracefully to grounded deterministic database search summaries (`provider="fallback-after-<category>"`).
- Every successful turn returns `(data, served_model)` so conversation analytics always record the real serving model.
