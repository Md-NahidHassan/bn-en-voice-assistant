# Bani Studio — Bangla & English Speech-to-Text & Text-to-Speech

A production-style, microservice-based **Bangla (`bn`)** and **English (`en`)** Speech-to-Text (STT) and Text-to-Speech (TTS) web application built with **Python FastAPI**, **Java Spring Boot 3**, and a **vanilla HTML/CSS/JS** studio frontend.

---

## Architecture Overview

```
+-----------------------------------+
|             frontend/             |
|     HTML / CSS / Vanilla JS       |
|   Bani Studio UI (Config: js)     |
|   Deploy: Vercel / GitHub Pages   |
+-----------------+-----------------+
                  |
                  | HTTPS / REST (Multipart Audio + JSON)
                  v
+-----------------------------------+
|             backend/              |
|     Spring Boot 3.4 (Java 21)     |
|  API Gateway, Validation, CORS,   |
|  File Limits, Global Error Handler|
|   Deploy: Render / Railway :8080  |
+-----------------+-----------------+
                  |
                  | RestClient (HTTP/1.1 -> AI_SERVICE_URL)
                  v
+-----------------------------------+
|            ai-service/            |
|          Python FastAPI           |
|  STT: faster-whisper small (int8) |
|  TTS: edge-tts (4 neural voices)  |
|  Deploy: Hugging Face Spaces :7860|
+-----------------------------------+
```

---

## What Was Built (Module-by-Module Details)

### 1. `ai-service/` — Python FastAPI Inference Service (Port `7860`)
- **`app/config.py`**: Environment-driven runtime configuration (`WHISPER_MODEL_SIZE=small`, `WHISPER_DEVICE=cpu`, `WHISPER_COMPUTE_TYPE=int8`, `PRELOAD_WHISPER_MODEL=true`, `MAX_AUDIO_SIZE_MB=25`, `MAX_TTS_TEXT_LENGTH=5000`) plus the 4 neural voices and language allowlist (`auto`, `bn`, `en`).
- **`app/services/stt_service.py`**: Thread-safe lazy/startup loader for `faster-whisper` (`small`, CPU `int8`), VAD filtering (`vad_filter=True`), offloaded blocking transcription via `asyncio.to_thread`, temporary audio cleanup, and millisecond latency measurement.
- **`app/services/tts_service.py`**: Streams MP3 audio bytes from `edge-tts` (`audio/mpeg`), eagerly checking the first audio chunk before returning `StreamingResponse` so upstream synthesis failures return proper HTTP error responses instead of broken streams.
- **`app/schemas.py` & `app/main.py`**:
  - `POST /api/stt` — Accepts `file` + `language` (`auto`, `bn`, `en`), validates empty/oversized files (`400`/`413`), returns `{ transcript, detected_language, processing_time_ms }`.
  - `POST /api/tts` — Accepts `{ text, voice_id }` (or `voiceId`), validates voice against the 4 supported neural voices, streams `audio/mpeg`.
  - `GET /health` — Reports `status`, `whisper_model`, `whisper_loaded`, and `supported_voices`.
- **Container & Tests**: `Dockerfile` configured for **Hugging Face Spaces** (non-root user UID `1000`, `ffmpeg`, `libsndfile1`, writable `HF_HOME` cache, port `7860`), `requirements.txt`, and `tests/test_api.py`.

### 2. `backend/` — Spring Boot 3.4 API Gateway (Port `8080`)
- **Layered Structure (`com.banistudio.backend`)**:
  - `config/`: `AiServiceProperties`, `CorsConfig` (configurable `CORS_ALLOWED_ORIGINS`), and `RestClientConfig` (Java `HttpClient` forced to `HTTP_1_1` for clean Uvicorn/HF Spaces compatibility with configurable connect/read timeouts).
  - `controller/SpeechController`:
    - `POST /api/v1/stt` — Multipart audio + `language` parameter (`auto`, `bn`, `en`).
    - `POST /api/v1/tts` — Validated JSON `{ text, voiceId }` returning MP3 `byte[]` with `audio/mpeg`.
    - `GET /api/v1/voices` — Returns metadata for all 4 voices.
    - `GET /api/v1/health` — Aggregates Spring Boot + FastAPI `/health` status (`UP` / `DEGRADED`).
  - `service/`: `AiGatewayService` (proxies multipart & JSON requests to `AI_SERVICE_URL`) and `VoiceCatalogService`.
  - `dto/`: `SttResponse`, `TtsRequest` (`@NotBlank`, `@Size(max = 5000)`), `VoiceInfo`, `HealthResponse`, `ApiErrorResponse`.
  - `exception/GlobalExceptionHandler`: `@RestControllerAdvice` handling validation errors, missing multipart fields, 25 MB upload limit (`413`), malformed JSON, and upstream AI service errors cleanly.
- **Container & Tests**: Multi-stage `Dockerfile` (Maven + Temurin 21 JRE), `application.yml` (`PORT` env support for Render/Railway), and `SpeechControllerTest.java` (6 MockMvc tests passing).

### 3. `frontend/` — Minimal Studio UI (HTML / CSS / Vanilla JS)
- **`config.js`**: Single `BANI_CONFIG.API_BASE_URL` configuration constant.
- **`index.html` & `styles.css`**: Warm off-white (`#FAF9F6`), crisp white cards (`#FFFFFF`), `1px` borders (`#E5E5E0`), `#1A1A1A` / `#666662` typography (`Inter` + `Hind Siliguri`), and a single `#1E4D3B` forest green accent.
- **`app.js`**:
  - **Speech to Text tab**: Drag-and-drop/file upload, browser `MediaRecorder` mic capture with timer, `Auto` / `বাংলা` / `English` language pills, transcript output with `Copy`, word/character counters, detected-language + latency badge, and inline errors.
  - **Text to Speech tab**: Mixed Bangla/English textarea (up to 5,000 chars), voice selector, `Generate Audio` loading state, custom minimal audio player (Play/Pause, seek bar, duration), and `Download MP3`.

---

## Supported Neural Voices

| Voice ID | Language | Gender |
| --- | --- | --- |
| `bn-BD-NabanitaNeural` | Bangla (`bn-BD`) | Female |
| `bn-BD-PradeepNeural` | Bangla (`bn-BD`) | Male |
| `en-US-AriaNeural` | English (`en-US`) | Female |
| `en-US-GuyNeural` | English (`en-US`) | Male |

---

## Local Setup

### Option 1: Docker Compose (Recommended)
Run both `ai-service` (`7860`) and `backend` (`8080`) with one command:

```bash
docker compose up --build
```

Then serve `frontend/`:

```bash
cd frontend
python -m http.server 3000
```

Open `http://localhost:3000` in your browser.

### Option 2: Run Manually

1. **AI Service (`ai-service/`)** — Python 3.11+ & `ffmpeg`:
   ```bash
   cd ai-service
   python -m venv .venv
   # Windows PowerShell: .venv\Scripts\Activate.ps1
   # Linux/macOS: source .venv/bin/activate
   pip install -r requirements.txt
   uvicorn app.main:app --host 0.0.0.0 --port 7860
   ```

2. **Backend (`backend/`)** — Java 21 & Maven 3.9+:
   ```bash
   cd backend
   mvn test
   mvn spring-boot:run
   ```

3. **Frontend (`frontend/`)**:
   Keep `API_BASE_URL: "http://localhost:8080"` in `frontend/config.js` and serve `frontend/` on `http://localhost:3000`.

---

### Live Deployment URLs
- **Frontend (Vercel):** `https://bn-en-voice-assistant.vercel.app/`
- **Backend (Render):** `https://bani-studio-backend.onrender.com`
- **AI Service (Render):** `https://bani-studio-ai.onrender.com`

---

## Free Cloud Deployment Guide (Render + Groq + Vercel)

> **Why Groq + Render Free?** Hugging Face Spaces restricts compute SDKs on unpaid accounts, and Render's Free tier has a 512 MB RAM cap (too small for local `faster-whisper` `small`). Setting `GROQ_API_KEY` on `ai-service/` skips loading `faster-whisper` into RAM (~60 MB footprint) and routes STT to Groq's free `whisper-large-v3-turbo` API while keeping `edge-tts` neural TTS inside `ai-service/`. Locally via Docker Compose, `faster-whisper` (`small`, CPU `int8`) still runs offline with zero API keys.

### Step 1: Get a Free Groq API Key
1. Sign in at [console.groq.com](https://console.groq.com) (no credit card required).
2. Create an API key under **API Keys**.

### Step 2: Deploy `ai-service/` on Render (Free Tier)
1. Go to [dashboard.render.com](https://dashboard.render.com) -> **New +** -> **Web Service**.
2. Connect your GitHub repo `Md-NahidHassan/bn-en-voice-assistant`.
3. Configure:
   - **Name**: `bani-studio-ai`
   - **Root Directory**: `ai-service`
   - **Language / Runtime**: **Docker**
   - **Instance Type**: **Free**
4. Add **Environment Variables**:
   - `GROQ_API_KEY` = `gsk_...` (your Groq key)
   - `GROQ_WHISPER_MODEL` = `whisper-large-v3-turbo`
   - `PRELOAD_WHISPER_MODEL` = `false`
5. Deploy and verify `https://bani-studio-ai.onrender.com/health` returns `"stt_provider": "groq"`.

*(Optional alternative: if you have a paid Hugging Face PRO plan or 2 GB+ Docker host, omit `GROQ_API_KEY` to run `faster-whisper` `small` locally inside `ai-service/`.)*

### Step 3: Deploy `backend/` on Render (Free Tier)
1. Go to [dashboard.render.com](https://dashboard.render.com) -> **New +** -> **Web Service**.
2. Connect your GitHub repo `Md-NahidHassan/bn-en-voice-assistant`.
3. Configure:
   - **Name**: `bani-studio-backend`
   - **Root Directory**: `backend`
   - **Language / Runtime**: **Docker**
   - **Instance Type**: **Free**
4. Add **Environment Variables**:
   - `AI_SERVICE_URL` = `https://bani-studio-ai.onrender.com` (no trailing slash)
   - `CORS_ALLOWED_ORIGINS` = `https://your-app.vercel.app` (or `*` while testing)
   - `AI_SERVICE_CONNECT_TIMEOUT_MS` = `15000`
   - `AI_SERVICE_READ_TIMEOUT_MS` = `120000`
5. Click **Deploy Web Service**. Render injects `PORT` automatically and `application.yml` binds to `${PORT:8080}`.
6. Test `https://bani-studio-backend.onrender.com/api/v1/health`. *(Note: Render free tier spins down after 15 minutes of inactivity, so the first request after idle takes ~30–50 seconds to wake up.)*

### Step 4: Deploy `frontend/` on Vercel (or GitHub Pages)
1. Update `frontend/config.js` with your Render backend URL:
   ```js
   const BANI_CONFIG = {
     API_BASE_URL: "https://bani-studio-backend.onrender.com",
   };
   ```
2. On **Vercel**: Import `Md-NahidHassan/bn-en-voice-assistant`, set **Root Directory** to `frontend`, **Framework Preset** to `Other`, leave build command empty, and deploy.
3. Update `CORS_ALLOWED_ORIGINS` on Render to your exact Vercel URL (`https://your-project.vercel.app`) for strict production CORS.
