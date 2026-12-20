package com.banistudio.backend.controller;

import com.banistudio.backend.dto.HealthResponse;
import com.banistudio.backend.dto.SttResponse;
import com.banistudio.backend.dto.TtsRequest;
import com.banistudio.backend.dto.VoiceInfo;
import com.banistudio.backend.service.AiGatewayService;
import com.banistudio.backend.service.VoiceCatalogService;
import jakarta.validation.Valid;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;

@RestController
@RequestMapping("/api/v1")
public class SpeechController {

    private final AiGatewayService aiGatewayService;
    private final VoiceCatalogService voiceCatalogService;

    public SpeechController(AiGatewayService aiGatewayService, VoiceCatalogService voiceCatalogService) {
        this.aiGatewayService = aiGatewayService;
        this.voiceCatalogService = voiceCatalogService;
    }

    @PostMapping(value = "/stt", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    public ResponseEntity<SttResponse> speechToText(
            @RequestParam("file") MultipartFile file,
            @RequestParam(value = "language", defaultValue = "auto") String language
    ) {
        return ResponseEntity.ok(aiGatewayService.transcribe(file, language));
    }

    @PostMapping(value = "/tts", consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<byte[]> textToSpeech(@Valid @RequestBody TtsRequest request) {
        byte[] audioBytes = aiGatewayService.synthesizeSpeech(request);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.valueOf("audio/mpeg"));
        headers.setContentLength(audioBytes.length);
        headers.setCacheControl(CacheControl.noStore());
        headers.set(HttpHeaders.CONTENT_DISPOSITION, "inline; filename=\"bani-studio-speech.mp3\"");
        return new ResponseEntity<>(audioBytes, headers, HttpStatus.OK);
    }

    @GetMapping("/voices")
    public ResponseEntity<List<VoiceInfo>> listVoices() {
        return ResponseEntity.ok(voiceCatalogService.getAllVoices());
    }

    @GetMapping("/health")
    public ResponseEntity<HealthResponse> health() {
        return ResponseEntity.ok(aiGatewayService.checkHealth());
    }
}
