import os
from dataclasses import dataclass

ALLOWED_LANGUAGES = {"auto", "bn", "en"}

VOICES = {
    "bn-BD-NabanitaNeural": {
        "id": "bn-BD-NabanitaNeural",
        "name": "Nabanita",
        "language": "bn-BD",
        "language_label": "Bangla",
        "gender": "Female",
    },
    "bn-BD-PradeepNeural": {
        "id": "bn-BD-PradeepNeural",
        "name": "Pradeep",
        "language": "bn-BD",
        "language_label": "Bangla",
        "gender": "Male",
    },
    "en-US-AriaNeural": {
        "id": "en-US-AriaNeural",
        "name": "Aria",
        "language": "en-US",
        "language_label": "English",
        "gender": "Female",
    },
    "en-US-GuyNeural": {
        "id": "en-US-GuyNeural",
        "name": "Guy",
        "language": "en-US",
        "language_label": "English",
        "gender": "Male",
    },
}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


@dataclass
class Settings:
    app_name: str = os.getenv("APP_NAME", "Bani Studio AI Service")
    app_version: str = os.getenv("APP_VERSION", "1.0.0")
    whisper_model_size: str = os.getenv("WHISPER_MODEL_SIZE", "small")
    whisper_device: str = os.getenv("WHISPER_DEVICE", "cpu")
    whisper_compute_type: str = os.getenv("WHISPER_COMPUTE_TYPE", "int8")
    preload_whisper_model: bool = _env_bool("PRELOAD_WHISPER_MODEL", True)
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_whisper_model: str = os.getenv("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")
    groq_api_base_url: str = os.getenv("GROQ_API_BASE_URL", "https://api.groq.com/openai/v1").rstrip("/")
    max_audio_size_mb: int = _env_int("MAX_AUDIO_SIZE_MB", 25)
    max_tts_text_length: int = _env_int("MAX_TTS_TEXT_LENGTH", 5000)
    cors_origins: str = os.getenv("CORS_ORIGINS", "*")


settings = Settings()
