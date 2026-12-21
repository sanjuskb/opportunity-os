"""Voice Gateway endpoints using single-use WebSocket tickets and Gemini Live relay."""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
from collections.abc import AsyncIterator
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    Request,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ProblemDetailError
from app.core.observability import track_product_event
from app.core.security import AuthenticatedUser, require_supabase_role
from app.core.security_middleware import rate_limit
from app.db.session import get_db_session
from app.integrations.gemini import GeminiClient, GeminiLiveRelay
from app.integrations.voice_providers import VoiceProviderError, get_stt_provider, get_tts_provider
from app.models.entities import VoiceSession
from app.schemas.common import (
    PassportTranslateRequest,
    PassportTranslateResponse,
    VoicePassportTurnRequest,
    VoicePassportTurnResponse,
    VoiceSessionCreateRequest,
    VoiceSessionResponse,
    VoiceSynthesizeRequest,
    VoiceSynthesizeResponse,
    VoiceTicketResponse,
    VoiceTranscribeResponse,
)
from app.services.career_passports import CareerPassportService
from app.services.voice_passport import VoicePassportService
from app.services.voice_sessions import VoiceSessionService, execute_career_tool
from app.voice.tickets import VoiceTicketStore, get_voice_ticket_store

logger = logging.getLogger("opportunity_os.voice.gateway")
voice_router = APIRouter(prefix="/voice", tags=["Voice"])

_AuthenticatedUser = Annotated[AuthenticatedUser, Depends(require_supabase_role("authenticated"))]
_DbSession = Annotated[AsyncSession, Depends(get_db_session)]


@voice_router.get(
    "/sessions",
    response_model=list[VoiceSessionResponse],
)
async def list_voice_sessions(
    current_user: _AuthenticatedUser,
    session: _DbSession,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
) -> list[VoiceSessionResponse]:
    """List persisted voice interaction telemetry records for the authenticated user."""
    return await VoiceSessionService(session).list_sessions(
        current_user.user_id, limit=limit, offset=offset
    )


@voice_router.post(
    "/sessions",
    response_model=VoiceSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_voice_session(
    payload: VoiceSessionCreateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> VoiceSessionResponse:
    """Persist a voice interaction telemetry session owned by the authenticated user."""
    created = await VoiceSessionService(session).create_session(current_user.user_id, payload)
    track_product_event(
        current_user.user_id,
        "voice_session_completed",
        {
            "language": payload.detected_language,
            "durationSeconds": float(payload.audio_duration_seconds),
            "status": payload.status,
            "mode": "api_log",
        },
    )
    return created


@voice_router.post(
    "/tickets",
    response_model=VoiceTicketResponse,
    dependencies=[Depends(rate_limit("voice_tickets", limit=30, window_seconds=60))],
)
async def create_voice_ticket(
    current_user: _AuthenticatedUser,
    ticket_store: Annotated[VoiceTicketStore, Depends(get_voice_ticket_store)],
) -> VoiceTicketResponse:
    """Issue a short-lived, single-use WebSocket ticket bound to the authenticated user."""
    payload = await ticket_store.issue_ticket(current_user.user_id)
    return VoiceTicketResponse(
        ticket=payload.ticket,
        expires_at=payload.expires_at,
        ttl_seconds=settings.VOICE_TICKET_TTL_SECONDS,
    )


@voice_router.post(
    "/transcribe",
    response_model=VoiceTranscribeResponse,
    dependencies=[Depends(rate_limit("voice_transcribe", limit=40, window_seconds=60))],
)
async def transcribe_speech_clip(
    current_user: _AuthenticatedUser,
    file: Annotated[UploadFile, File(...)],
    language: Annotated[str, Form()] = "en",
    mode: Annotated[
        Literal["transcribe", "translate", "verbatim", "translit", "codemix"], Form()
    ] = "transcribe",
) -> VoiceTranscribeResponse:
    """Transcribe multilingual Indian speech via Sarvam AI STT without exposing credentials."""
    _ = current_user.user_id
    audio_bytes = await file.read()
    provider = get_stt_provider()
    try:
        res = await provider.transcribe(
            audio_bytes,
            filename=file.filename or "recording.webm",
            content_type=file.content_type or "audio/webm",
            language=language,
            mode=mode,
        )
    except VoiceProviderError as exc:
        raise ProblemDetailError(
            status_code=exc.status_code or 502,
            problem_type="urn:problem:voice_provider_error",
            title="Speech Transcription Failed",
            detail=str(exc),
        ) from exc
    return VoiceTranscribeResponse(
        transcript=res.transcript,
        detected_language=res.detected_language,
        sarvam_language_code=res.sarvam_language_code,
        provider=res.provider,
        model=res.model,
        mode=res.mode,
        latency_ms=res.latency_ms,
        request_id=res.request_id,
    )


@voice_router.post(
    "/synthesize",
    response_model=VoiceSynthesizeResponse,
    dependencies=[Depends(rate_limit("voice_synthesize", limit=60, window_seconds=60))],
)
async def synthesize_speech_clip(
    payload: VoiceSynthesizeRequest,
    current_user: _AuthenticatedUser,
) -> VoiceSynthesizeResponse:
    """Synthesize spoken responses in 9 Indian languages + English via Sarvam AI TTS."""
    _ = current_user.user_id
    provider = get_tts_provider()
    try:
        res = await provider.synthesize(
            payload.text,
            language=payload.language,
            speaker=payload.speaker,
            sample_rate=payload.sample_rate,
        )
    except VoiceProviderError as exc:
        raise ProblemDetailError(
            status_code=exc.status_code or 502,
            problem_type="urn:problem:voice_provider_error",
            title="Speech Synthesis Failed",
            detail=str(exc),
        ) from exc
    return VoiceSynthesizeResponse(
        audio_base64=res.audio_base64,
        mime_type=res.mime_type,
        sample_rate=res.sample_rate,
        language=res.language,
        sarvam_language_code=res.sarvam_language_code,
        provider=res.provider,
        model=res.model,
        speaker=res.speaker,
        latency_ms=res.latency_ms,
    )


@voice_router.post(
    "/passport-turn",
    response_model=VoicePassportTurnResponse,
    dependencies=[Depends(rate_limit("voice_passport", limit=60, window_seconds=60))],
)
async def voice_passport_turn(
    request: Request,
    payload: VoicePassportTurnRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> VoicePassportTurnResponse:
    """Conversational Career Passport builder turn supporting extraction, confirmation & DB save."""
    adapter = getattr(request.app.state, "embedding_adapter", None)
    svc = VoicePassportService(session, embedding_adapter=adapter)
    outcome = await svc.process_turn(
        current_user.user_id,
        user_message=payload.message,
        language=payload.language,
        email=current_user.email,
        history=payload.history,
        pending_updates=payload.pending_updates,
        pending_items=payload.pending_items,
        confirm_pending=payload.confirm_pending,
        auto_save=payload.auto_save,
        include_audio=payload.include_audio,
    )
    if outcome.saved_to_database:
        track_product_event(
            current_user.user_id,
            "voice_passport_updated",
            {"language": outcome.language, "fieldsCount": len(outcome.extracted_updates)},
        )
    return VoicePassportTurnResponse(
        assistant_reply=outcome.assistant_reply,
        language=outcome.language,
        extracted_updates=outcome.extracted_updates,
        pending_updates=outcome.pending_updates,
        pending_items=outcome.pending_items,
        saved_to_database=outcome.saved_to_database,
        needs_confirmation=outcome.needs_confirmation,
        clarification_needed=outcome.clarification_needed,
        missing_fields=outcome.missing_fields,
        canonical_passport=outcome.canonical_passport,
        audio_base64=outcome.audio_base64,
        audio_mime_type=outcome.audio_mime_type,
        tts_provider=outcome.tts_provider,
    )


@voice_router.post(
    "/translate-passport",
    response_model=PassportTranslateResponse,
    dependencies=[Depends(rate_limit("voice_translate_passport", limit=40, window_seconds=60))],
)
async def translate_canonical_passport(
    payload: PassportTranslateRequest,
    current_user: _AuthenticatedUser,
    session: _DbSession,
) -> PassportTranslateResponse:
    """Render the single canonical Career Passport in any of the 9 supported languages without mutating DB data."""
    cp_svc = CareerPassportService(session)
    canonical = await cp_svc.get_canonical_passport(
        current_user.user_id, email=current_user.email
    )
    vp_svc = VoicePassportService(session)
    translated = await vp_svc.translate_passport_display(canonical, payload.language)
    return PassportTranslateResponse(
        language=translated["language"],
        translated=bool(translated["translated"]),
        display_content=dict(translated.get("displayContent") or {}),
        canonical_passport=canonical,
    )


@voice_router.websocket("/stream")
async def voice_stream(
    websocket: WebSocket,
    ticket_store: Annotated[VoiceTicketStore, Depends(get_voice_ticket_store)],
    ticket: str = Query(default=""),
) -> None:
    """Authenticate WebSocket via atomic single-use ticket and bridge PCM audio + text turns."""
    if not ticket:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Missing voice ticket")
        return

    ticket_payload = await ticket_store.consume_ticket(ticket)
    if ticket_payload is None:
        await websocket.close(
            code=status.WS_1008_POLICY_VIOLATION,
            reason="Invalid, expired, or already used voice ticket",
        )
        return

    await websocket.accept()
    user_id = ticket_payload.user_id
    await websocket.send_json(
        {
            "event": "session_ready",
            "userId": str(user_id),
        }
    )

    live_queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()
    live_task: asyncio.Task[None] | None = None
    active_language = "en"
    ws_send_lock = asyncio.Lock()
    transcript_lines: list[str] = []
    started_monotonic = asyncio.get_running_loop().time()
    persisted_session_id: UUID | None = None
    persist_lock = asyncio.Lock()
    turn_completed_seen = False
    was_interrupted = False

    valid_langs: dict[str, Literal["en", "hi", "te", "ta", "kn", "ml", "bn", "mr", "gu"]] = {
        "en": "en",
        "hi": "hi",
        "te": "te",
        "ta": "ta",
        "kn": "kn",
        "ml": "ml",
        "bn": "bn",
        "mr": "mr",
        "gu": "gu",
    }

    @contextlib.asynccontextmanager
    async def _open_persist_session() -> AsyncIterator[AsyncSession | None]:
        db_override = getattr(websocket.app, "dependency_overrides", {}).get(get_db_session)
        if db_override is not None:
            async for db_session in db_override():
                yield db_session
                return
        db_mgr = getattr(websocket.app.state, "db", None)
        if db_mgr is None or getattr(db_mgr, "session_factory", None) is None:
            yield None
            return
        async with db_mgr.session_factory() as db_session:
            yield db_session

    async def _persist_ws_voice_session(
        status_override: Literal["completed", "interrupted", "failed"] | None = None,
    ) -> None:
        nonlocal persisted_session_id
        if not transcript_lines:
            return
        elapsed = max(0.0, asyncio.get_running_loop().time() - started_monotonic)
        safe_lang = valid_langs.get(active_language, "en")
        transcript_text = "\n".join(transcript_lines)[:19000]
        duration_val = Decimal(str(round(elapsed, 2)))
        target_status: Literal["completed", "interrupted", "failed"] = status_override or (
            "completed" if (turn_completed_seen and not was_interrupted) else "interrupted"
        )
        async with persist_lock:
            try:
                async with _open_persist_session() as db_session:
                    if db_session is None:
                        return
                    if persisted_session_id is None:
                        created = await VoiceSessionService(db_session).create_session(
                            user_id,
                            VoiceSessionCreateRequest(
                                detected_language=safe_lang,
                                audio_duration_seconds=duration_val,
                                transcript=transcript_text,
                                status=target_status,
                            ),
                        )
                        persisted_session_id = created.id
                        track_product_event(
                            user_id,
                            "voice_session_completed",
                            {
                                "language": safe_lang,
                                "durationSeconds": float(duration_val),
                                "status": target_status,
                                "mode": "websocket",
                            },
                        )
                    else:
                        row = await db_session.get(VoiceSession, persisted_session_id)
                        if row is not None and row.user_id == user_id:
                            row.detected_language = safe_lang
                            row.audio_duration_seconds = duration_val
                            row.transcript = transcript_text
                            row.status = target_status
                            await db_session.commit()
            except Exception as exc:
                logger.warning("Voice session persistence skipped (%s).", type(exc).__name__)

    async def _send_json_safe(payload: dict[str, Any]) -> None:
        nonlocal turn_completed_seen, was_interrupted
        ev = payload.get("event")
        tx_text = payload.get("text")
        if ev == "user_transcript" and isinstance(tx_text, str) and tx_text.strip():
            transcript_lines.append(f"User: {tx_text.strip()}")
        elif ev == "ai_transcript" and isinstance(tx_text, str) and tx_text:
            if transcript_lines and transcript_lines[-1].startswith("AI: "):
                transcript_lines[-1] = f"{transcript_lines[-1]}{tx_text}"
            elif tx_text.strip():
                transcript_lines.append(f"AI: {tx_text.lstrip()}")
        elif ev == "playback_cancelled":
            was_interrupted = True
        if ev == "turn_complete":
            turn_completed_seen = True
            await _persist_ws_voice_session("completed")
        async with ws_send_lock:
            await websocket.send_json(payload)

    async def _tool_exec(name: str, args: dict[str, Any]) -> dict[str, Any]:
        db_override = getattr(websocket.app, "dependency_overrides", {}).get(get_db_session)
        if db_override is not None:
            try:
                async for db_session in db_override():
                    return await execute_career_tool(db_session, user_id, name, args)
            except Exception:
                return {"note": "Database unavailable during WebSocket session"}
        db_mgr = getattr(websocket.app.state, "db", None)
        if db_mgr is None or getattr(db_mgr, "session_factory", None) is None:
            return {"note": "Database unavailable during WebSocket session"}
        try:
            async with db_mgr.session_factory() as db_session:
                return await execute_career_tool(db_session, user_id, name, args)
        except Exception:
            return {"note": "Database unavailable during WebSocket session"}

    try:
        while True:
            frame = await websocket.receive()
            frame_type = frame.get("type")
            if frame_type == "websocket.disconnect":
                return

            raw_bytes = frame.get("bytes")
            if raw_bytes is not None:
                if len(raw_bytes) > settings.VOICE_MAX_MESSAGE_BYTES:
                    await websocket.close(
                        code=status.WS_1009_MESSAGE_TOO_BIG,
                        reason="Audio frame exceeds maximum allowed size",
                    )
                    return
                if live_task is not None and not live_task.done():
                    await live_queue.put({"kind": "pcm", "bytes": raw_bytes})
                else:
                    await _send_json_safe({"event": "audio_received", "bytes": len(raw_bytes)})
                continue

            raw_text = frame.get("text")
            if raw_text is not None:
                if len(raw_text.encode("utf-8")) > settings.VOICE_MAX_MESSAGE_BYTES:
                    await websocket.close(
                        code=status.WS_1009_MESSAGE_TOO_BIG,
                        reason="Control message exceeds maximum allowed size",
                    )
                    return
                try:
                    message = json.loads(raw_text)
                except json.JSONDecodeError:
                    await _send_json_safe({"event": "error", "code": "invalid_json"})
                    continue

                if not isinstance(message, dict):
                    await _send_json_safe({"event": "error", "code": "invalid_payload"})
                    continue

                event_type = message.get("event")
                if event_type == "session_init":
                    active_language = str(message.get("language", "en"))
                    requested_live = message.get("mode") == "live"
                    if requested_live and settings.gemini_api_keys and live_task is None:
                        relay = GeminiLiveRelay()
                        live_task = asyncio.create_task(
                            relay.stream_session(
                                client_send_json=_send_json_safe,
                                client_queue=live_queue,
                                language=active_language,
                                tool_executor=_tool_exec,
                            )
                        )
                    await _send_json_safe(
                        {
                            "event": "session_acknowledged",
                            "userId": str(user_id),
                            "language": active_language,
                        }
                    )
                elif event_type == "text_turn":
                    turn_text = str(message.get("text", "")).strip()
                    turn_lang = str(message.get("language", active_language))
                    if not turn_text:
                        await _send_json_safe({"event": "error", "code": "empty_text"})
                        continue
                    if live_task is not None and not live_task.done():
                        transcript_lines.append(f"User: {turn_text}")
                        await live_queue.put({"kind": "text", "text": turn_text})
                    else:
                        transcript_lines.append(f"User: {turn_text}")
                        result = await GeminiClient().chat_with_tools(
                            user_message=turn_text,
                            language=turn_lang,
                            tool_executor=_tool_exec,
                        )
                        await _send_json_safe({"event": "ai_transcript", "text": result.reply})
                        await _send_json_safe({"event": "turn_complete"})
                elif event_type == "interrupted":
                    was_interrupted = True
                    if live_task is not None and not live_task.done():
                        await live_queue.put({"kind": "interrupt"})
                    await _send_json_safe({"event": "playback_cancelled"})
                    await _persist_ws_voice_session("interrupted")
                elif event_type == "end_session":
                    final_status: Literal["completed", "interrupted", "failed"] = (
                        "completed"
                        if (turn_completed_seen and not was_interrupted)
                        else "interrupted"
                    )
                    await _persist_ws_voice_session(final_status)
                    await _send_json_safe(
                        {
                            "event": "session_persisted",
                            "sessionId": str(persisted_session_id)
                            if persisted_session_id
                            else None,
                            "status": final_status,
                        }
                    )
                elif event_type == "ping":
                    await _send_json_safe({"event": "pong"})
                else:
                    await _send_json_safe({"event": "error", "code": "unknown_event"})
    except WebSocketDisconnect:
        return
    finally:
        if live_task is not None:
            await live_queue.put(None)
            live_task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await live_task
        await _persist_ws_voice_session()
