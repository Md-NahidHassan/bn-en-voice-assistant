---
title: Bani Studio AI Service
emoji: 🎙️
colorFrom: green
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# Bani Studio AI Service

FastAPI inference service providing:
- **Speech-to-Text (`POST /api/stt`)** via `faster-whisper` (`small`, CPU `int8`) supporting Auto Detect, Bangla (`bn`), and English (`en`).
- **Text-to-Speech (`POST /api/tts`)** via `edge-tts` with `bn-BD-NabanitaNeural`, `bn-BD-PradeepNeural`, `en-US-AriaNeural`, and `en-US-GuyNeural`.
- **Health (`GET /health`)**.
