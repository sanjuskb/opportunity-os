"""Multilingual speech provider abstraction and Sarvam AI STT/TTS integration."""

from __future__ import annotations

import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

import httpx

from app.core.config import Settings, settings

logger = logging.getLogger("opportunity_os.integrations.voice_providers")

_PLACEHOLDER_MARKERS = ("placeholder-", "your-", "<your", "changeme", "dummy")

# Canonical 9 NexteRaS languages + hinglish mapped to Sarvam AI BCP-47 tags.
SARVAM_LANGUAGE_MAP: dict[str, str] = {
    "en": "en-IN",
    "hi": "hi-IN",
    "te": "te-IN",
    "ta": "ta-IN",
    "kn": "kn-IN",
    "ml": "ml-IN",
    "bn": "bn-IN",
    "mr": "mr-IN",
    "gu": "gu-IN",
    "hinglish": "hi-IN",
}

BCP47_TO_NEXTERAS_LANG: dict[str, str] = {
    "en-in": "en",
    "hi-in": "hi",
    "te-in": "te",
    "ta-in": "ta",
    "kn-in": "kn",
    "ml-in": "ml",
    "bn-in": "bn",
    "mr-in": "mr",
    "gu-in": "gu",
}

DEFAULT_CAREER_KEYTERMS: list[str] = [
    "NexteRaS",
    "Career Passport",
    "BVRIT",
    "IIT",
    "NIT",
    "IIIT",
    "B.Tech",
    "M.Tech",
    "MCA",
    "BCA",
    "CGPA",
    "Python",
    "Java",
    "C++",
    "JavaScript",
    "TypeScript",
    "React",
    "Next.js",
    "FastAPI",
    "Django",
    "PostgreSQL",
    "pgvector",
    "PyTorch",
    "Docker",
    "Kubernetes",
    "AWS",
    "Machine Learning",
    "Data Analytics",
    "Computer Science",
    "Bengaluru",
    "Hyderabad",
]

MAX_AUDIO_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB safety ceiling for short REST clips
MAX_TTS_CHUNK_CHARS = 2200


class VoiceProviderError(RuntimeError):
    """Typed speech provider error never exposing raw API keys."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool = False,
        provider: str = "sarvam",
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.retryable = retryable
        self.provider = provider


@dataclass(frozen=True)
class SpeechTranscriptionResult:
    transcript: str
    detected_language: str
    sarvam_language_code: str | None
    provider: str
    model: str
    mode: str
    latency_ms: int
    request_id: str | None = None
    words: list[dict[str, Any]] = field(default_factory=list)


@dataclass(frozen=True)
class SpeechSynthesisResult:
    audio_base64: str
    mime_type: str
    sample_rate: int
    language: str
    sarvam_language_code: str
    provider: str
    model: str
    speaker: str
    latency_ms: int
    request_id: str | None = None


class SpeechToTextProvider(Protocol):
    @property
    def configured(self) -> bool: ...

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.webm",
        content_type: str = "audio/webm",
        language: str = "en",
        mode: Literal["transcribe", "translate", "verbatim", "translit", "codemix"] = "transcribe",
        keyterms: list[str] | None = None,
    ) -> SpeechTranscriptionResult: ...


class TextToSpeechProvider(Protocol):
    @property
    def configured(self) -> bool: ...

    async def synthesize(
        self,
        text: str,
        *,
        language: str = "en",
        speaker: str | None = None,
        sample_rate: int = 16000,
    ) -> SpeechSynthesisResult: ...


def resolve_sarvam_language_code(language: str | None, *, allow_unknown: bool = False) -> str:
    clean = (language or "").strip().lower()
    if clean in ("unknown", "auto") and allow_unknown:
        return "unknown"
    if clean in SARVAM_LANGUAGE_MAP:
        return SARVAM_LANGUAGE_MAP[clean]
    if clean in BCP47_TO_NEXTERAS_LANG:
        return SARVAM_LANGUAGE_MAP[BCP47_TO_NEXTERAS_LANG[clean]]
    return "unknown" if allow_unknown else "en-IN"


def normalize_nexteras_language(bcp47_or_iso: str | None, fallback: str = "en") -> str:
    clean = (bcp47_or_iso or "").strip().lower()
    if clean in SARVAM_LANGUAGE_MAP:
        return "hi" if clean == "hinglish" else clean
    if clean in BCP47_TO_NEXTERAS_LANG:
        return BCP47_TO_NEXTERAS_LANG[clean]
    return fallback if fallback in SARVAM_LANGUAGE_MAP else "en"


class SarvamSpeechProvider:
    """Async Sarvam AI Speech-to-Text (saaras:v4) and Text-to-Speech (bulbul:v3) client."""

    def __init__(
        self,
        app_settings: Settings | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._settings = app_settings or settings
        self._transport = transport

    @property
    def configured(self) -> bool:
        key = (self._settings.SARVAM_API_KEY or "").strip()
        if len(key) < 12:
            return False
        low = key.lower()
        return not any(marker in low for marker in _PLACEHOLDER_MARKERS)

    def _base_url(self) -> str:
        return (self._settings.SARVAM_API_BASE_URL or "https://api.sarvam.ai").strip().rstrip("/")

    def _headers(self) -> dict[str, str]:
        return {"api-subscription-key": self._settings.SARVAM_API_KEY.strip()}

    async def transcribe(
        self,
        audio_bytes: bytes,
        *,
        filename: str = "audio.webm",
        content_type: str = "audio/webm",
        language: str = "en",
        mode: Literal["transcribe", "translate", "verbatim", "translit", "codemix"] = "transcribe",
        keyterms: list[str] | None = None,
    ) -> SpeechTranscriptionResult:
        if not self.configured:
            raise VoiceProviderError(
                "Sarvam AI speech recognition is not configured on the backend.",
                status_code=503,
                retryable=False,
            )
        if not audio_bytes:
            raise VoiceProviderError(
                "Audio payload must not be empty.", status_code=422, retryable=False
            )
        if len(audio_bytes) > MAX_AUDIO_UPLOAD_BYTES:
            raise VoiceProviderError(
                "Audio clip exceeds the 10 MB limit for instant transcription.",
                status_code=413,
                retryable=False,
            )

        stt_model = (self._settings.SARVAM_STT_MODEL or "saaras:v4").strip()
        lang_code = resolve_sarvam_language_code(language, allow_unknown=True)
        effective_mode = "codemix" if language == "hinglish" else mode
        form_data: dict[str, str] = {
            "model": stt_model,
            "language_code": lang_code,
        }
        if stt_model.startswith("saaras"):
            form_data["mode"] = effective_mode

        merged_terms = list(dict.fromkeys([*(keyterms or []), *DEFAULT_CAREER_KEYTERMS]))[:50]
        if stt_model == "saaras:v4" and merged_terms:
            form_data["keyterms"] = json.dumps(merged_terms)

        url = f"{self._base_url()}/speech-to-text"
        started = time.monotonic()
        last_exc: Exception | None = None

        async with httpx.AsyncClient(
            timeout=self._settings.SARVAM_TIMEOUT_SECONDS,
            transport=self._transport,
        ) as client:
            for attempt in range(2):
                try:
                    resp = await client.post(
                        url,
                        headers=self._headers(),
                        files={"file": (filename or "audio.webm", audio_bytes, content_type)},
                        data=form_data,
                    )
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                        await asyncio.sleep(0.5)
                        continue
                    if resp.status_code in (401, 402, 403):
                        raise VoiceProviderError(
                            f"Sarvam STT authentication/quota error (HTTP {resp.status_code}).",
                            status_code=503,
                            retryable=False,
                        )
                    if resp.status_code >= 400:
                        detail = ""
                        try:
                            err_json = resp.json()
                            detail = str(
                                (err_json.get("error") or {}).get("message")
                                or err_json.get("detail")
                                or ""
                            )[:160]
                        except Exception:
                            detail = resp.text[:160]
                        raise VoiceProviderError(
                            f"Sarvam STT returned HTTP {resp.status_code}: {detail}".strip(),
                            status_code=502 if resp.status_code >= 500 else 422,
                            retryable=False,
                        )

                    data = resp.json()
                    latency_ms = int((time.monotonic() - started) * 1000)
                    raw_lang = data.get("language_code")
                    detected_iso = normalize_nexteras_language(
                        str(raw_lang) if raw_lang else language,
                        fallback=normalize_nexteras_language(language),
                    )
                    return SpeechTranscriptionResult(
                        transcript=str(data.get("transcript") or "").strip(),
                        detected_language=detected_iso,
                        sarvam_language_code=str(raw_lang) if raw_lang else lang_code,
                        provider="sarvam",
                        model=stt_model,
                        mode=effective_mode,
                        latency_ms=latency_ms,
                        request_id=str(data.get("request_id")) if data.get("request_id") else None,
                        words=list(data.get("words") or [])
                        if isinstance(data.get("words"), list)
                        else [],
                    )
                except httpx.TimeoutException as exc:
                    last_exc = exc
                    if attempt == 0:
                        continue
                    raise VoiceProviderError(
                        "Sarvam STT request timed out.", status_code=504, retryable=True
                    ) from exc
                except httpx.HTTPError as exc:
                    last_exc = exc
                    if attempt == 0:
                        await asyncio.sleep(0.3)
                        continue
                    raise VoiceProviderError(
                        f"Sarvam STT transport error ({type(exc).__name__}).",
                        status_code=502,
                        retryable=True,
                    ) from exc

        raise VoiceProviderError(
            f"Sarvam STT failed: {last_exc}", status_code=502, retryable=True
        )

    async def synthesize(
        self,
        text: str,
        *,
        language: str = "en",
        speaker: str | None = None,
        sample_rate: int = 16000,
    ) -> SpeechSynthesisResult:
        if not self.configured:
            raise VoiceProviderError(
                "Sarvam AI speech synthesis is not configured on the backend.",
                status_code=503,
                retryable=False,
            )
        cleaned_text = " ".join((text or "").split()).strip()
        if not cleaned_text:
            raise VoiceProviderError(
                "Synthesis text must not be empty.", status_code=422, retryable=False
            )
        if len(cleaned_text) > MAX_TTS_CHUNK_CHARS:
            cleaned_text = cleaned_text[:MAX_TTS_CHUNK_CHARS].rsplit(" ", 1)[0]

        tts_model = (self._settings.SARVAM_TTS_MODEL or "bulbul:v3").strip()
        chosen_speaker = (speaker or self._settings.SARVAM_TTS_SPEAKER or "shubh").strip()
        target_code = resolve_sarvam_language_code(language, allow_unknown=False)
        safe_rate = sample_rate if sample_rate in (8000, 16000, 22050, 24000) else 16000
        payload = {
            "text": cleaned_text,
            "target_language_code": target_code,
            "model": tts_model,
            "speaker": chosen_speaker,
            "speech_sample_rate": safe_rate,
            "output_audio_codec": "wav",
        }

        url = f"{self._base_url()}/text-to-speech"
        started = time.monotonic()
        last_exc: Exception | None = None

        async with httpx.AsyncClient(
            timeout=self._settings.SARVAM_TIMEOUT_SECONDS,
            transport=self._transport,
        ) as client:
            for attempt in range(2):
                try:
                    resp = await client.post(url, headers=self._headers(), json=payload)
                    if resp.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                        await asyncio.sleep(0.5)
                        continue
                    if resp.status_code in (401, 402, 403):
                        raise VoiceProviderError(
                            f"Sarvam TTS authentication/quota error (HTTP {resp.status_code}).",
                            status_code=503,
                            retryable=False,
                        )
                    if resp.status_code >= 400:
                        raise VoiceProviderError(
                            f"Sarvam TTS returned HTTP {resp.status_code}.",
                            status_code=502 if resp.status_code >= 500 else 422,
                            retryable=False,
                        )
                    data = resp.json()
                    audios = data.get("audios") or []
                    if not audios or not isinstance(audios[0], str):
                        raise VoiceProviderError(
                            "Sarvam TTS response did not include audio output.",
                            status_code=502,
                            retryable=False,
                        )
                    latency_ms = int((time.monotonic() - started) * 1000)
                    return SpeechSynthesisResult(
                        audio_base64=audios[0],
                        mime_type="audio/wav",
                        sample_rate=safe_rate,
                        language=normalize_nexteras_language(language),
                        sarvam_language_code=target_code,
                        provider="sarvam",
                        model=tts_model,
                        speaker=chosen_speaker,
                        latency_ms=latency_ms,
                        request_id=str(data.get("request_id")) if data.get("request_id") else None,
                    )
                except httpx.TimeoutException as exc:
                    last_exc = exc
                    if attempt == 0:
                        continue
                    raise VoiceProviderError(
                        "Sarvam TTS request timed out.", status_code=504, retryable=True
                    ) from exc
                except httpx.HTTPError as exc:
                    last_exc = exc
                    if attempt == 0:
                        await asyncio.sleep(0.3)
                        continue
                    raise VoiceProviderError(
                        f"Sarvam TTS transport error ({type(exc).__name__}).",
                        status_code=502,
                        retryable=True,
                    ) from exc

        raise VoiceProviderError(
            f"Sarvam TTS failed: {last_exc}", status_code=502, retryable=True
        )


def get_stt_provider(app_settings: Settings | None = None) -> SarvamSpeechProvider:
    return SarvamSpeechProvider(app_settings=app_settings)


def get_tts_provider(app_settings: Settings | None = None) -> SarvamSpeechProvider:
    return SarvamSpeechProvider(app_settings=app_settings)
