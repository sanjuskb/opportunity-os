# NexteRaS — Multilingual Voice & Autonomous Agent Completion Plan

## 1. Bidirectional Voice Pipeline Completion (`G5`, `G6`)

- **Browser WebAudio Capture ([pcm-worklet-processor.js](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/public/pcm-worklet-processor.js), [audioStreamer.ts](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/lib/voice/audioStreamer.ts)):**
  - Uses modern `AudioWorkletNode` (`pcm-capture-worklet`) for low-jitter 16kHz PCM capture with automatic graceful fallback to `ScriptProcessorNode` if blocked.
  - Decodes 24kHz PCM `audio_delta` frames with interruptible playback queue (`interrupt()` -> sends `{"event": "interrupted"}` and stops queued audio nodes).
- **UI Controls ([VoiceDrawer.tsx](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/components/dashboard/VoiceDrawer.tsx), [voice-ai/page.tsx](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/web/src/app/voice-ai/page.tsx)):**
  - Added visible **Interrupt AI Playback** control when streaming or microphone active.
  - Routed text turns directly through active WebSocket (`sendTextTurn`) when live, falling back cleanly to `POST /api/v1/ai/chat`.
  - Converted `/voice-ai` into an interactive launcher displaying all 9 regional languages and persisted PostgreSQL `voice_sessions` logs.
- **Backend Auto-Persistence ([voice.py](file:///d:/ai%20career%20intelligence%20autonomous%20system/apps/api/app/api/v1/voice.py)):**
  - Automatically logs dialogue transcripts and session duration into `public.voice_sessions` on WebSocket close/disconnect whenever conversation turns occurred.

## 2. LangGraph M01-M11 & Playwright Sandbox Completion (`G1`, `G8`)

- **Strict Environment Enforcement:** `AgentOrchestratorService` enforces server-side PostgreSQL lookup before allowing Playwright execution (`M07_PLAYWRIGHT_PREPARED` -> `M08_APPROVAL_GATE` `interrupt()` -> `M09_POST_APPROVAL`).
- **Real-World Protection:** Running agents on Environment A `'real'` opportunities generates eligibility audits, skill gaps, and NLI-grounded tailored ATS resumes (`M06_RESUME_NLI`) cleanly while rejecting autonomous Playwright submission (`HTTP 403` when `runPlaywright=True`).
- **Missing UI Controls Closed:** Added Education History CRUD in `/career-passport`, Watchtower Monitor CRUD in `/notifications`, and Sandbox Portal links in `DashboardLayout` + `/sandbox/companies`.
