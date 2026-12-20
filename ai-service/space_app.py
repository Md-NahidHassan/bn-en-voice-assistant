import os

import gradio as gr
import uvicorn

from app.config import VOICES, settings
from app.main import app as fastapi_app


with gr.Blocks(title="Bani Studio AI Service") as demo:
    gr.Markdown(
        """
        # Bani Studio AI Service
        FastAPI inference backend for Bangla & English Speech-to-Text (`faster-whisper`) and Text-to-Speech (`edge-tts`).

        ### Active REST Endpoints
        - `GET /health` — Service & Whisper model readiness
        - `POST /api/stt` — Multipart audio (`file`, `language`: `auto` | `bn` | `en`)
        - `POST /api/tts` — JSON (`text`, `voice_id`) returning `audio/mpeg`

        ### Supported Voices
        """
        + "\n".join(
            f"- `{voice['id']}` — {voice['language_label']} ({voice['gender']})"
            for voice in VOICES.values()
        )
    )
    gr.Textbox(
        label="Whisper Configuration",
        value=f"model={settings.whisper_model_size}, device={settings.whisper_device}, compute_type={settings.whisper_compute_type}",
        interactive=False,
    )


app = gr.mount_gradio_app(fastapi_app, demo, path="/")


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "7860"))
    uvicorn.run(app, host="0.0.0.0", port=port)
