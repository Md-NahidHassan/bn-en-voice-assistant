import asyncio
import os
import tempfile

import gradio as gr
import uvicorn

from app.config import VOICES, settings
from app.main import app as fastapi_app
from app.services.stt_service import stt_service
from app.services.tts_service import generate_tts_stream

try:
    import spaces

    gpu_decorator = spaces.GPU
except ImportError:

    def gpu_decorator(func=None, **_kwargs):
        return func if func is not None else (lambda f: f)


@gpu_decorator(duration=60)
def gradio_transcribe(audio_path: str | None, language: str) -> tuple[str, str]:
    if not audio_path:
        return "", "Please upload or record an audio clip."
    with open(audio_path, "rb") as audio_file:
        audio_bytes = audio_file.read()
    result = asyncio.run(
        stt_service.transcribe(
            audio_bytes=audio_bytes,
            filename=os.path.basename(audio_path),
            language=language,
        )
    )
    meta = f"Detected: {result['detected_language']} | Latency: {result['processing_time_ms']} ms"
    return result["transcript"], meta


async def _collect_tts_file(text: str, voice_id: str) -> str:
    stream = await generate_tts_stream(text=text, voice_id=voice_id)
    with tempfile.NamedTemporaryFile(delete=False, suffix=".mp3") as tmp_mp3:
        async for chunk in stream:
            tmp_mp3.write(chunk)
        return tmp_mp3.name


def gradio_synthesize(text: str, voice_id: str) -> str | None:
    cleaned = (text or "").strip()
    if not cleaned:
        return None
    return asyncio.run(_collect_tts_file(cleaned, voice_id))


with gr.Blocks(title="Bani Studio AI Service") as demo:
    gr.Markdown(
        f"""
        # Bani Studio AI Service
        Bangla & English Speech-to-Text (`faster-whisper` `{settings.whisper_model_size}`) and Text-to-Speech (`edge-tts`).

        **REST Endpoints for Spring Boot Gateway:** `GET /health` · `POST /api/stt` · `POST /api/tts`
        """
    )

    with gr.Tab("Speech to Text"):
        stt_audio = gr.Audio(sources=["upload", "microphone"], type="filepath", label="Audio Input")
        stt_lang = gr.Radio(["auto", "bn", "en"], value="auto", label="Language")
        stt_btn = gr.Button("Transcribe")
        stt_text = gr.Textbox(label="Transcript", lines=5)
        stt_meta = gr.Textbox(label="Metadata")
        stt_btn.click(
            fn=gradio_transcribe,
            inputs=[stt_audio, stt_lang],
            outputs=[stt_text, stt_meta],
        )

    with gr.Tab("Text to Speech"):
        tts_text = gr.Textbox(label="Bangla / English Text", lines=4)
        tts_voice = gr.Dropdown(
            choices=list(VOICES.keys()),
            value="bn-BD-NabanitaNeural",
            label="Voice",
        )
        tts_btn = gr.Button("Generate MP3")
        tts_audio = gr.Audio(label="Generated Speech", type="filepath")
        tts_btn.click(
            fn=gradio_synthesize,
            inputs=[tts_text, tts_voice],
            outputs=[tts_audio],
        )


app = gr.mount_gradio_app(fastapi_app, demo, path="/")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    uvicorn.run(app, host="0.0.0.0", port=port)
