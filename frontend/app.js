(() => {
  const API_BASE_URL = (
    typeof BANI_CONFIG !== "undefined" && BANI_CONFIG.API_BASE_URL
      ? BANI_CONFIG.API_BASE_URL
      : "http://localhost:8080"
  ).replace(/\/+$/, "");

  const MAX_AUDIO_BYTES = 25 * 1024 * 1024;

  // State
  let selectedLanguage = "auto";
  let stagedFile = null;
  let mediaRecorder = null;
  let recordedChunks = [];
  let recordTimerInterval = null;
  let recordSeconds = 0;
  let isTranscribing = false;
  let isSynthesizing = false;
  let currentAudioUrl = null;
  const audioEl = new Audio();

  // Elements: Navigation & Health
  const tabStt = document.getElementById("tab-stt");
  const tabTts = document.getElementById("tab-tts");
  const panelStt = document.getElementById("panel-stt");
  const panelTts = document.getElementById("panel-tts");
  const healthPill = document.getElementById("health-indicator");
  const healthLabel = document.getElementById("health-label");

  // Elements: STT
  const langButtons = Array.from(document.querySelectorAll(".pill-btn[data-lang]"));
  const dropZone = document.getElementById("drop-zone");
  const audioFileInput = document.getElementById("audio-file-input");
  const recordBtn = document.getElementById("record-btn");
  const recordBtnLabel = document.getElementById("record-btn-label");
  const recordTimer = document.getElementById("record-timer");
  const recordStatus = document.getElementById("record-status");
  const stagedBar = document.getElementById("staged-audio-bar");
  const stagedFilename = document.getElementById("staged-filename");
  const stagedFilesize = document.getElementById("staged-filesize");
  const transcribeBtn = document.getElementById("transcribe-btn");
  const transcribeBtnLabel = document.getElementById("transcribe-btn-label");
  const sttError = document.getElementById("stt-error");
  const sttLoadingOverlay = document.getElementById("stt-loading-overlay");
  const transcriptOutput = document.getElementById("transcript-output");
  const sttCounts = document.getElementById("stt-counts");
  const sttBadges = document.getElementById("stt-badges");
  const detectedLangBadge = document.getElementById("detected-lang-badge");
  const latencyBadge = document.getElementById("latency-badge");
  const copyBtn = document.getElementById("copy-btn");

  // Elements: TTS
  const ttsInput = document.getElementById("tts-input");
  const ttsCharCount = document.getElementById("tts-char-count");
  const ttsClearBtn = document.getElementById("tts-clear-btn");
  const voiceSelect = document.getElementById("voice-select");
  const generateTtsBtn = document.getElementById("generate-tts-btn");
  const generateTtsLabel = document.getElementById("generate-tts-label");
  const ttsError = document.getElementById("tts-error");
  const ttsPlayerCard = document.getElementById("tts-player-card");
  const playerVoiceMeta = document.getElementById("player-voice-meta");
  const playPauseBtn = document.getElementById("play-pause-btn");
  const iconPlay = document.getElementById("icon-play");
  const iconPause = document.getElementById("icon-pause");
  const audioSeek = document.getElementById("audio-seek");
  const audioTime = document.getElementById("audio-time");
  const downloadMp3Btn = document.getElementById("download-mp3-btn");

  // Helpers
  function formatBytes(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function formatSeconds(totalSeconds) {
    if (!Number.isFinite(totalSeconds) || totalSeconds < 0) return "0:00";
    const mins = Math.floor(totalSeconds / 60);
    const secs = Math.floor(totalSeconds % 60);
    return `${mins}:${String(secs).padStart(2, "0")}`;
  }

  function formatTimer(totalSeconds) {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function showError(element, message) {
    element.textContent = message;
    element.hidden = false;
  }

  function clearError(element) {
    element.textContent = "";
    element.hidden = true;
  }

  async function extractErrorMessage(response, fallbackMessage) {
    try {
      const contentType = response.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        const data = await response.json();
        return data.message || data.detail || fallbackMessage;
      }
      const text = await response.text();
      return text || fallbackMessage;
    } catch {
      return fallbackMessage;
    }
  }

  function formatLanguageLabel(code) {
    const normalized = (code || "").toLowerCase();
    if (normalized === "bn") return "Bangla (bn)";
    if (normalized === "en") return "English (en)";
    return normalized ? normalized.toUpperCase() : "Unknown";
  }

  function setButtonLoading(button, labelEl, idleText, loadingText, isLoading) {
    const spinner = button.querySelector(".btn-spinner");
    button.disabled = isLoading;
    if (spinner) spinner.hidden = !isLoading;
    labelEl.textContent = isLoading ? loadingText : idleText;
  }

  // Tabs
  function switchTab(mode) {
    const isStt = mode === "stt";
    tabStt.classList.toggle("is-active", isStt);
    tabStt.setAttribute("aria-selected", String(isStt));
    panelStt.hidden = !isStt;

    tabTts.classList.toggle("is-active", !isStt);
    tabTts.setAttribute("aria-selected", String(!isStt));
    panelTts.hidden = isStt;
  }

  tabStt.addEventListener("click", () => switchTab("stt"));
  tabTts.addEventListener("click", () => switchTab("tts"));

  // Health Check & Voices Bootstrap
  async function checkHealth() {
    healthPill.className = "health-pill";
    healthLabel.textContent = "Checking";
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/health`);
      if (!response.ok) throw new Error("Health probe failed");
      const data = await response.json();
      if (data.status === "UP") {
        healthPill.classList.add("is-up");
        healthLabel.textContent = "Connected";
      } else {
        healthPill.classList.add("is-degraded");
        healthLabel.textContent = "AI Offline";
      }
    } catch {
      healthPill.classList.add("is-down");
      healthLabel.textContent = "Backend Offline";
    }
  }

  async function loadVoices() {
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/voices`);
      if (!response.ok) return;
      const voices = await response.json();
      if (!Array.isArray(voices) || voices.length === 0) return;

      const previousValue = voiceSelect.value;
      voiceSelect.innerHTML = "";
      voices.forEach((voice) => {
        const option = document.createElement("option");
        option.value = voice.id;
        option.textContent = `${voice.languageLabel} · ${voice.name} (${voice.gender})`;
        voiceSelect.appendChild(option);
      });
      if (voices.some((v) => v.id === previousValue)) {
        voiceSelect.value = previousValue;
      }
    } catch {
      // Keep built-in fallback voice options if backend is currently unreachable.
    }
  }

  healthPill.addEventListener("click", checkHealth);

  // STT Logic
  langButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      selectedLanguage = btn.dataset.lang;
      langButtons.forEach((other) => {
        const active = other === btn;
        other.classList.toggle("is-active", active);
        other.setAttribute("aria-pressed", String(active));
      });
    });
  });

  function stageAudioFile(file, autoTranscribe = true) {
    clearError(sttError);
    if (!file || file.size === 0) {
      showError(sttError, "The selected audio file is empty.");
      return;
    }
    if (file.size > MAX_AUDIO_BYTES) {
      showError(sttError, "Audio file exceeds the 25 MB limit.");
      return;
    }

    stagedFile = file;
    stagedFilename.textContent = file.name || "audio-recording.webm";
    stagedFilesize.textContent = formatBytes(file.size);
    stagedBar.hidden = false;

    if (autoTranscribe) {
      runTranscription();
    }
  }

  dropZone.addEventListener("click", () => audioFileInput.click());
  dropZone.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      audioFileInput.click();
    }
  });

  audioFileInput.addEventListener("change", () => {
    if (audioFileInput.files && audioFileInput.files[0]) {
      stageAudioFile(audioFileInput.files[0], true);
      audioFileInput.value = "";
    }
  });

  dropZone.addEventListener("dragover", (event) => {
    event.preventDefault();
    dropZone.classList.add("is-dragover");
  });

  dropZone.addEventListener("dragleave", () => {
    dropZone.classList.remove("is-dragover");
  });

  dropZone.addEventListener("drop", (event) => {
    event.preventDefault();
    dropZone.classList.remove("is-dragover");
    const file = event.dataTransfer?.files?.[0];
    if (file) {
      stageAudioFile(file, true);
    }
  });

  // Microphone Recording
  function pickSupportedMimeType() {
    if (typeof MediaRecorder === "undefined") return "";
    const candidates = [
      "audio/webm;codecs=opus",
      "audio/webm",
      "audio/ogg;codecs=opus",
      "audio/mp4",
    ];
    return candidates.find((type) => MediaRecorder.isTypeSupported(type)) || "";
  }

  async function startRecording() {
    clearError(sttError);
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showError(sttError, "Microphone recording is not supported in this browser.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mimeType = pickSupportedMimeType();
      mediaRecorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
      recordedChunks = [];

      mediaRecorder.ondataavailable = (event) => {
        if (event.data && event.data.size > 0) {
          recordedChunks.push(event.data);
        }
      };

      mediaRecorder.onstop = () => {
        stream.getTracks().forEach((track) => track.stop());
        clearInterval(recordTimerInterval);
        recordBtn.classList.remove("is-recording");
        recordBtnLabel.textContent = "Record Microphone";
        recordStatus.textContent = "Recorded";

        if (recordedChunks.length > 0) {
          const actualMime = mediaRecorder.mimeType || "audio/webm";
          const ext = actualMime.includes("ogg")
            ? "ogg"
            : actualMime.includes("mp4")
            ? "m4a"
            : "webm";
          const blob = new Blob(recordedChunks, { type: actualMime });
          const recordedFile = new File([blob], `mic-recording.${ext}`, { type: actualMime });
          stageAudioFile(recordedFile, true);
        }
      };

      mediaRecorder.start();
      recordSeconds = 0;
      recordTimer.textContent = "00:00";
      recordStatus.textContent = "Recording";
      recordBtn.classList.add("is-recording");
      recordBtnLabel.textContent = "Stop Recording";

      recordTimerInterval = setInterval(() => {
        recordSeconds += 1;
        recordTimer.textContent = formatTimer(recordSeconds);
      }, 1000);
    } catch (err) {
      showError(
        sttError,
        err?.name === "NotAllowedError"
          ? "Microphone permission was denied. Please allow microphone access or upload an audio file."
          : "Unable to access microphone."
      );
    }
  }

  function stopRecording() {
    if (mediaRecorder && mediaRecorder.state === "recording") {
      mediaRecorder.stop();
    }
  }

  recordBtn.addEventListener("click", () => {
    if (mediaRecorder && mediaRecorder.state === "recording") {
      stopRecording();
    } else {
      startRecording();
    }
  });

  function updateTranscriptMetrics(text) {
    const trimmed = text.trim();
    const words = trimmed ? trimmed.split(/\s+/).length : 0;
    const chars = text.length;
    sttCounts.textContent = `${words} ${words === 1 ? "word" : "words"} · ${chars} ${chars === 1 ? "char" : "chars"}`;
    copyBtn.disabled = chars === 0;
  }

  async function runTranscription() {
    if (!stagedFile || isTranscribing) return;
    clearError(sttError);
    isTranscribing = true;
    sttLoadingOverlay.hidden = false;
    setButtonLoading(transcribeBtn, transcribeBtnLabel, "Transcribe", "Transcribing...", true);

    try {
      const formData = new FormData();
      formData.append("file", stagedFile);
      formData.append("language", selectedLanguage);

      const response = await fetch(`${API_BASE_URL}/api/v1/stt`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        const errMsg = await extractErrorMessage(response, "Transcription request failed.");
        throw new Error(errMsg);
      }

      const data = await response.json();
      const transcript = data.transcript || "";
      transcriptOutput.value = transcript;
      updateTranscriptMetrics(transcript);

      detectedLangBadge.textContent = `Detected: ${formatLanguageLabel(data.detectedLanguage)}`;
      latencyBadge.textContent = `${data.processingTimeMs ?? 0} ms`;
      sttBadges.hidden = false;
    } catch (err) {
      showError(sttError, err.message || "Unable to transcribe audio.");
    } finally {
      isTranscribing = false;
      sttLoadingOverlay.hidden = true;
      setButtonLoading(transcribeBtn, transcribeBtnLabel, "Transcribe", "Transcribing...", false);
    }
  }

  transcribeBtn.addEventListener("click", runTranscription);

  copyBtn.addEventListener("click", async () => {
    const text = transcriptOutput.value;
    if (!text) return;
    try {
      await navigator.clipboard.writeText(text);
      const original = copyBtn.textContent;
      copyBtn.textContent = "Copied";
      setTimeout(() => {
        copyBtn.textContent = original;
      }, 1500);
    } catch {
      transcriptOutput.select();
      document.execCommand("copy");
    }
  });

  // TTS Logic
  function updateTtsCounter() {
    const len = ttsInput.value.length;
    ttsCharCount.textContent = `${len.toLocaleString()} / 5,000`;
    ttsClearBtn.hidden = len === 0;
  }

  ttsInput.addEventListener("input", () => {
    updateTtsCounter();
    if (!ttsError.hidden) clearError(ttsError);
  });

  ttsClearBtn.addEventListener("click", () => {
    ttsInput.value = "";
    updateTtsCounter();
    clearError(ttsError);
    ttsInput.focus();
  });

  function updatePlayIcons(isPlaying) {
    iconPlay.hidden = isPlaying;
    iconPause.hidden = !isPlaying;
    playPauseBtn.setAttribute("aria-label", isPlaying ? "Pause audio" : "Play audio");
  }

  function resetAudioPlayer() {
    audioEl.pause();
    audioEl.currentTime = 0;
    audioSeek.value = "0";
    audioTime.textContent = "0:00 / 0:00";
    updatePlayIcons(false);
  }

  async function generateSpeech() {
    clearError(ttsError);
    const text = ttsInput.value.trim();
    const voiceId = voiceSelect.value;

    if (!text) {
      showError(ttsError, "Enter some Bangla or English text before generating audio.");
      ttsInput.focus();
      return;
    }

    if (isSynthesizing) return;
    isSynthesizing = true;
    setButtonLoading(generateTtsBtn, generateTtsLabel, "Generate Audio", "Generating...", true);

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/tts`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, voiceId }),
      });

      if (!response.ok) {
        const errMsg = await extractErrorMessage(response, "Audio generation failed.");
        throw new Error(errMsg);
      }

      const audioBlob = await response.blob();
      if (!audioBlob || audioBlob.size === 0) {
        throw new Error("Received empty audio stream from backend.");
      }

      if (currentAudioUrl) {
        URL.revokeObjectURL(currentAudioUrl);
      }
      currentAudioUrl = URL.createObjectURL(audioBlob);

      resetAudioPlayer();
      audioEl.src = currentAudioUrl;
      downloadMp3Btn.href = currentAudioUrl;
      downloadMp3Btn.download = `bani-studio-${voiceId}.mp3`;

      const selectedOptionText = voiceSelect.options[voiceSelect.selectedIndex]?.textContent || voiceId;
      playerVoiceMeta.textContent = selectedOptionText;
      ttsPlayerCard.hidden = false;

      audioEl.play().catch(() => {
        // Auto-play may be blocked by browser policy; user can press Play.
      });
    } catch (err) {
      showError(ttsError, err.message || "Unable to synthesize speech.");
    } finally {
      isSynthesizing = false;
      setButtonLoading(generateTtsBtn, generateTtsLabel, "Generate Audio", "Generating...", false);
    }
  }

  generateTtsBtn.addEventListener("click", generateSpeech);

  // Audio Player Events
  playPauseBtn.addEventListener("click", () => {
    if (!audioEl.src) return;
    if (audioEl.paused) {
      audioEl.play();
    } else {
      audioEl.pause();
    }
  });

  audioEl.addEventListener("play", () => updatePlayIcons(true));
  audioEl.addEventListener("pause", () => updatePlayIcons(false));
  audioEl.addEventListener("ended", () => {
    updatePlayIcons(false);
    audioSeek.value = "0";
    audioTime.textContent = `0:00 / ${formatSeconds(audioEl.duration)}`;
  });

  audioEl.addEventListener("loadedmetadata", () => {
    audioTime.textContent = `${formatSeconds(audioEl.currentTime)} / ${formatSeconds(audioEl.duration)}`;
  });

  audioEl.addEventListener("timeupdate", () => {
    if (!audioEl.duration || !Number.isFinite(audioEl.duration)) return;
    const percent = (audioEl.currentTime / audioEl.duration) * 100;
    audioSeek.value = String(percent);
    audioTime.textContent = `${formatSeconds(audioEl.currentTime)} / ${formatSeconds(audioEl.duration)}`;
  });

  audioSeek.addEventListener("input", () => {
    if (!audioEl.duration || !Number.isFinite(audioEl.duration)) return;
    const targetTime = (Number(audioSeek.value) / 100) * audioEl.duration;
    audioEl.currentTime = targetTime;
  });

  // Initial Bootstrap
  updateTtsCounter();
  updateTranscriptMetrics("");
  checkHealth();
  loadVoices();
})();
