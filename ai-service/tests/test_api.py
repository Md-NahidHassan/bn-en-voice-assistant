import sys
from types import ModuleType
from unittest.mock import AsyncMock, MagicMock, patch

# Allow running unit tests in environments where heavy inference packages
# (faster-whisper, edge-tts) are not installed locally.
for mod_name, attr_name in (("faster_whisper", "WhisperModel"), ("edge_tts", "Communicate")):
    if mod_name not in sys.modules:
        try:
            __import__(mod_name)
        except ImportError:
            stub = ModuleType(mod_name)
            setattr(stub, attr_name, MagicMock())
            sys.modules[mod_name] = stub

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services.stt_service import _normalize_language_code


settings.preload_whisper_model = False


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "ai-service"
    assert data["stt_provider"] in {"faster-whisper", "groq"}
    assert len(data["supported_voices"]) == 4


def test_normalize_language_code():
    assert _normalize_language_code("Bengali", "unknown") == "bn"
    assert _normalize_language_code("English", "unknown") == "en"
    assert _normalize_language_code("bn", "unknown") == "bn"
    assert _normalize_language_code(None, "auto") == "auto"


def test_groq_default_model_and_fallback_selection():
    from app.services.stt_service import stt_service

    original_key = settings.groq_api_key
    try:
        settings.groq_api_key = ""
        assert stt_service.using_groq is False

        settings.groq_api_key = "gsk_test_key"
        assert stt_service.using_groq is True
        assert settings.groq_whisper_model == "whisper-large-v3-turbo"
    finally:
        settings.groq_api_key = original_key


def test_stt_endpoint_validates_language():
    with TestClient(app) as client:
        response = client.post(
            "/api/stt",
            files={"file": ("sample.wav", b"RIFF0000WAVE", "audio/wav")},
            data={"language": "fr"},
        )
    assert response.status_code == 400
    assert "Unsupported language" in response.json()["detail"]


def test_stt_endpoint_rejects_empty_file():
    with TestClient(app) as client:
        response = client.post(
            "/api/stt",
            files={"file": ("empty.wav", b"", "audio/wav")},
            data={"language": "auto"},
        )
    assert response.status_code == 400
    assert "empty" in response.json()["detail"].lower()


def test_stt_endpoint_success():
    fake_result = {
        "transcript": "আমার সোনার বাংলা",
        "detected_language": "bn",
        "processing_time_ms": 142,
    }
    with patch("app.main.stt_service.transcribe", new=AsyncMock(return_value=fake_result)):
        with TestClient(app) as client:
            response = client.post(
                "/api/stt",
                files={"file": ("sample.wav", b"RIFF0000WAVE", "audio/wav")},
                data={"language": "bn"},
            )
    assert response.status_code == 200
    assert response.json() == fake_result


def test_tts_endpoint_rejects_invalid_voice():
    with TestClient(app) as client:
        response = client.post(
            "/api/tts",
            json={"text": "Hello", "voice_id": "invalid-voice"},
        )
    assert response.status_code == 422


def test_tts_endpoint_streams_mp3():
    async def fake_stream():
        yield b"ID3-chunk-1"
        yield b"-chunk-2"

    with patch("app.main.generate_tts_stream", new=AsyncMock(return_value=fake_stream())):
        with TestClient(app) as client:
            response = client.post(
                "/api/tts",
                json={"text": "হ্যালো বিশ্ব", "voice_id": "bn-BD-NabanitaNeural"},
            )
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/mpeg")
    assert response.content == b"ID3-chunk-1-chunk-2"
