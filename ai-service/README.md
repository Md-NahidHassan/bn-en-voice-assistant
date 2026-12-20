---
title: Bani Studio AI Service
emoji: 🎙️
colorFrom: green
colorTo: gray
sdk: gradio
sdk_version: 5.20.0
app_file: space_app.py
pinned: false
---

# Bani Studio AI Service

FastAPI inference service (mounted with Gradio for Free Hugging Face Spaces hosting) providing:
- **Speech-to-Text (`POST /api/stt`)** via `faster-whisper` (`small`, CPU `int8`) supporting Auto Detect, Bangla (`bn`), and English (`en`).
- **Text-to-Speech (`POST /api/tts`)** via `edge-tts` with `bn-BD-NabanitaNeural`, `bn-BD-PradeepNeural`, `en-US-AriaNeural`, and `en-US-GuyNeural`.
- **Health (`GET /health`)**.
