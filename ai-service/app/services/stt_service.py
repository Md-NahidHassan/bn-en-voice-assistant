import asyncio
import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

import httpx

from app.config import ALLOWED_LANGUAGES, settings

logger = logging.getLogger(__name__)

_LANGUAGE_NAME_TO_ISO = {
    "bengali": "bn",
    "bangla": "bn",
    "bn": "bn",
    "english": "en",
    "en": "en",
}


class STTUpstreamError(RuntimeError):
    """Raised when an upstream STT provider (e.g. Groq Whisper API) fails."""


def _normalize_language_code(raw_language: Optional[str], fallback: str) -> str:
    if not raw_language:
        return fallback
    cleaned = raw_language.strip().lower()
    return _LANGUAGE_NAME_TO_ISO.get(cleaned, cleaned)


class STTService:
    """Supports Groq Whisper API (zero-RAM cloud inference) and local faster-whisper."""

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()

    @property
    def using_groq(self) -> bool:
        return bool(settings.groq_api_key)

    @property
    def is_loaded(self) -> bool:
        return self.using_groq or self._model is not None

    def load_model(self):
        if self.using_groq:
            return None
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                logger.info(
                    "Loading faster-whisper model=%s device=%s compute_type=%s",
                    settings.whisper_model_size,
                    settings.whisper_device,
                    settings.whisper_compute_type,
                )
                self._model = WhisperModel(
                    settings.whisper_model_size,
                    device=settings.whisper_device,
                    compute_type=settings.whisper_compute_type,
                )
                logger.info("faster-whisper model loaded successfully.")
        return self._model

    def _transcribe_local_sync(self, audio_bytes: bytes, suffix: str, language: str) -> dict:
        model = self.load_model()
        lang_arg = None if language == "auto" else language

        tmp_path: Optional[str] = None
        start_time = time.perf_counter()
        try:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp_file:
                tmp_file.write(audio_bytes)
                tmp_path = tmp_file.name

            segments, info = model.transcribe(
                tmp_path,
                language=lang_arg,
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 500},
            )
            transcript_parts = [segment.text.strip() for segment in segments if segment.text.strip()]
            transcript = " ".join(transcript_parts).strip()
            raw_lang = info.language if info and info.language else (lang_arg or "unknown")
            detected_language = _normalize_language_code(raw_lang, "unknown")
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    logger.warning("Failed to remove temporary audio file: %s", tmp_path)

        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        return {
            "transcript": transcript,
            "detected_language": detected_language,
            "processing_time_ms": elapsed_ms,
        }

    async def _transcribe_groq(self, audio_bytes: bytes, filename: str, language: str) -> dict:
        start_time = time.perf_counter()
        url = f"{settings.groq_api_base_url}/audio/transcriptions"
        headers = {"Authorization": f"Bearer {settings.groq_api_key}"}

        data = {
            "model": settings.groq_whisper_model,
            "response_format": "verbose_json",
        }
        if language != "auto":
            data["language"] = language

        files = {"file": (filename, audio_bytes, "application/octet-stream")}

        try:
            async with httpx.AsyncClient(timeout=90.0) as client:
                response = await client.post(url, headers=headers, data=data, files=files)
        except httpx.HTTPError as exc:
            raise STTUpstreamError(f"Failed to connect to Groq Whisper API: {exc}") from exc

        if response.status_code >= 400:
            detail = response.text[:300] if response.text else response.reason_phrase
            raise STTUpstreamError(f"Groq Whisper API returned HTTP {response.status_code}: {detail}")

        payload = response.json()
        transcript = (payload.get("text") or "").strip()
        detected_language = _normalize_language_code(
            payload.get("language"),
            "unknown" if language == "auto" else language,
        )
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)
        return {
            "transcript": transcript,
            "detected_language": detected_language,
            "processing_time_ms": elapsed_ms,
        }

    async def transcribe(self, audio_bytes: bytes, filename: Optional[str], language: str = "auto") -> dict:
        normalized_lang = (language or "auto").strip().lower()
        if normalized_lang not in ALLOWED_LANGUAGES:
            raise ValueError(
                f"Unsupported language '{language}'. Allowed values: auto, bn, en."
            )

        safe_filename = filename if filename and Path(filename).suffix else "recording.webm"
        if self.using_groq:
            return await self._transcribe_groq(audio_bytes, safe_filename, normalized_lang)

        suffix = Path(safe_filename).suffix or ".webm"
        return await asyncio.to_thread(self._transcribe_local_sync, audio_bytes, suffix, normalized_lang)


stt_service = STTService()
