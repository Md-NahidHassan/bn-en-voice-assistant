from typing import Literal
from pydantic import AliasChoices, BaseModel, Field, field_validator

from app.config import VOICES, settings


class STTResponse(BaseModel):
    transcript: str
    detected_language: str
    processing_time_ms: int


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=settings.max_tts_text_length)
    voice_id: str = Field(
        ...,
        validation_alias=AliasChoices("voice_id", "voiceId"),
        description="One of the supported Edge TTS neural voice IDs",
    )

    @field_validator("text")
    @classmethod
    def validate_non_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Text must not be empty or whitespace only.")
        return stripped

    @field_validator("voice_id")
    @classmethod
    def validate_voice_id(cls, value: str) -> str:
        if value not in VOICES:
            allowed = ", ".join(VOICES.keys())
            raise ValueError(f"Unsupported voice_id '{value}'. Allowed voices: {allowed}")
        return value


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    service: str
    stt_provider: str
    whisper_model: str
    whisper_loaded: bool
    supported_voices: list[str]
