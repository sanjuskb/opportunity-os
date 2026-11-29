# Gemini — Current State Audit (`docs/implementation/gemini/GEMINI_CURRENT_STATE_AUDIT.md`)

## 1. Audited Components

- [apps/api/app/integrations/gemini.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/integrations/gemini.py): `GeminiClient` (REST `generateContent` + function calling loop) and `GeminiLiveRelay` (`v1beta` `BidiGenerateContent` WebSocket relay).
- [apps/api/app/api/v1/voice.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/voice.py): `POST /voice/tickets`, `GET/POST /voice/sessions`, `WS /voice/stream`.
- [apps/web/src/components/dashboard/VoiceDrawer.tsx](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/components/dashboard/VoiceDrawer.tsx) & [audioStreamer.ts](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/lib/voice/audioStreamer.ts).
- [apps/api/app/services/interview.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/services/interview.py) & `ml/src/integration/gemini_backends.py`.

## 2. Issues Found During Live Audit & Verification

1. **Stale Fallback Model Slug:** `gemini.py` previously tried `"gemini-3.1-flash-lite"`, whereas Google AI Studio `/v1beta/models` exposes `"gemini-3.1-flash-lite-preview"` alongside `"gemini-2.5-flash"` and `"gemini-3-flash-preview"`.
2. **Inaccurate Model Telemetry:** `chat_with_tools` always recorded `model=self._model` even when a fallback model answered after an HTTP `429`/`404`.
3. **Single-Key Bottleneck:** No rotation existed across supplied secondary AI Studio API keys (`GEMINI_FALLBACK_API_KEYS`) on `429` quota limits or `403` key restrictions.
4. **Live WebSocket Persistence & UI Gap:** `WS /voice/stream` did not auto-save completed sessions into `public.voice_sessions`, and `VoiceDrawer` lacked an exposed Interrupt playback control and `AudioWorkletNode` capture.

## 3. Probe Results on Configured Keys

Probing `/v1beta/models` confirmed all three configured API keys authenticate (`HTTP 200` on Google AI Studio REST endpoint) with access to `gemini-2.5-flash`, `gemini-3-flash-preview`, `gemini-3.1-flash-lite-preview`, and `gemini-2.5-flash-native-audio-preview-12-2025` (Vertex AI endpoints return `403`, confirming these are AI Studio keys).
