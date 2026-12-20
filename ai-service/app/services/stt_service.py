import asyncio
import logging
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from faster_whisper import WhisperModel

from app.config import ALLOWED_LANGUAGES, settings

logger = logging.getLogger(__name__)


class STTService:
    """Thread-safe wrapper around faster-whisper for Bangla, English, and auto-detect STT."""

    def __init__(self) -> None:
        self._model: Optional[WhisperModel] = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load_model(self) -> WhisperModel:
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is None:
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

    def _transcribe_sync(self, audio_bytes: bytes, suffix: str, language: str) -> dict:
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
            detected_language = info.language if info and info.language else (lang_arg or "unknown")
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

    async def transcribe(self, audio_bytes: bytes, filename: Optional[str], language: str = "auto") -> dict:
        normalized_lang = (language or "auto").strip().lower()
        if normalized_lang not in ALLOWED_LANGUAGES:
            raise ValueError(
                f"Unsupported language '{language}'. Allowed values: auto, bn, en."
            )

        suffix = Path(filename).suffix if filename and Path(filename).suffix else ".webm"
        return await asyncio.to_thread(self._transcribe_sync, audio_bytes, suffix, normalized_lang)


stt_service = STTService()
