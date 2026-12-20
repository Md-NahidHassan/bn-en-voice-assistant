import asyncio
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, File, Form, HTTPException, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse

from app.config import ALLOWED_LANGUAGES, VOICES, settings
from app.schemas import HealthResponse, STTResponse, TTSRequest
from app.services.stt_service import stt_service
from app.services.tts_service import TTSGenerationError, generate_tts_stream

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.preload_whisper_model:
        try:
            await asyncio.to_thread(stt_service.load_model)
        except Exception:
            logger.exception("Whisper model preload failed; will retry lazily on first STT request.")
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    lifespan=lifespan,
)

origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins or ["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service="ai-service",
        whisper_model=settings.whisper_model_size,
        whisper_loaded=stt_service.is_loaded,
        supported_voices=list(VOICES.keys()),
    )


@app.post("/api/stt", response_model=STTResponse, tags=["Speech-to-Text"])
async def speech_to_text(
    file: UploadFile = File(...),
    language: str = Form("auto"),
) -> STTResponse:
    normalized_lang = (language or "auto").strip().lower()
    if normalized_lang not in ALLOWED_LANGUAGES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported language '{language}'. Allowed values: auto, bn, en.",
        )

    max_bytes = settings.max_audio_size_mb * 1024 * 1024
    audio_bytes = await file.read()
    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded audio file is empty.",
        )
    if len(audio_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Audio file exceeds maximum size of {settings.max_audio_size_mb} MB.",
        )

    try:
        result = await stt_service.transcribe(
            audio_bytes=audio_bytes,
            filename=file.filename,
            language=normalized_lang,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Speech-to-text transcription failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Transcription failed: {exc}",
        ) from exc

    return STTResponse(**result)


@app.post("/api/tts", tags=["Text-to-Speech"])
async def text_to_speech(payload: TTSRequest) -> StreamingResponse:
    try:
        audio_stream = await generate_tts_stream(text=payload.text, voice_id=payload.voice_id)
    except TTSGenerationError as exc:
        logger.warning("TTS synthesis failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc
    except Exception as exc:
        logger.exception("Unexpected error during TTS synthesis")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Text-to-speech synthesis failed: {exc}",
        ) from exc

    return StreamingResponse(
        audio_stream,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'inline; filename="bani-studio-speech.mp3"',
            "Cache-Control": "no-store",
        },
    )
