package com.banistudio.backend.service;

import com.banistudio.backend.dto.HealthResponse;
import com.banistudio.backend.dto.SttResponse;
import com.banistudio.backend.dto.TtsRequest;
import com.banistudio.backend.exception.AiServiceException;
import com.banistudio.backend.exception.InvalidRequestException;
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.InvalidMediaTypeException;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.util.LinkedMultiValueMap;
import org.springframework.util.MultiValueMap;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Set;

@Service
public class AiGatewayService {

    private static final Logger log = LoggerFactory.getLogger(AiGatewayService.class);
    private static final Set<String> SUPPORTED_LANGUAGES = Set.of("auto", "bn", "en");

    private final RestClient restClient;
    private final VoiceCatalogService voiceCatalogService;
    private final ObjectMapper objectMapper;
    private final long maxFileSizeBytes;

    public AiGatewayService(
            RestClient aiServiceRestClient,
            VoiceCatalogService voiceCatalogService,
            ObjectMapper objectMapper,
            @Value("${app.stt.max-file-size-bytes:26214400}") long maxFileSizeBytes
    ) {
        this.restClient = aiServiceRestClient;
        this.voiceCatalogService = voiceCatalogService;
        this.objectMapper = objectMapper;
        this.maxFileSizeBytes = maxFileSizeBytes;
    }

    public SttResponse transcribe(MultipartFile file, String language) {
        if (file == null || file.isEmpty()) {
            throw new InvalidRequestException("Audio file is required and cannot be empty.");
        }
        if (file.getSize() > maxFileSizeBytes) {
            throw new InvalidRequestException("Audio file exceeds maximum allowed size of 25 MB.");
        }

        String normalizedLang = (language == null || language.isBlank())
                ? "auto"
                : language.trim().toLowerCase();

        if (!SUPPORTED_LANGUAGES.contains(normalizedLang)) {
            throw new InvalidRequestException("Unsupported language '" + language + "'. Allowed: auto, bn, en.");
        }

        byte[] audioBytes;
        try {
            audioBytes = file.getBytes();
        } catch (IOException ex) {
            throw new InvalidRequestException("Unable to read uploaded audio file.");
        }

        String filename = (file.getOriginalFilename() == null || file.getOriginalFilename().isBlank())
                ? "recording.webm"
                : file.getOriginalFilename();

        ByteArrayResource fileResource = new ByteArrayResource(audioBytes) {
            @Override
            public String getFilename() {
                return filename;
            }
        };

        HttpHeaders fileHeaders = new HttpHeaders();
        MediaType contentType = MediaType.APPLICATION_OCTET_STREAM;
        if (file.getContentType() != null && !file.getContentType().isBlank()) {
            try {
                contentType = MediaType.parseMediaType(file.getContentType());
            } catch (InvalidMediaTypeException ignored) {
                contentType = MediaType.APPLICATION_OCTET_STREAM;
            }
        }
        fileHeaders.setContentType(contentType);

        MultiValueMap<String, Object> body = new LinkedMultiValueMap<>();
        body.add("file", new HttpEntity<>(fileResource, fileHeaders));
        body.add("language", normalizedLang);

        try {
            AiSttResponse aiResponse = restClient.post()
                    .uri("/api/stt")
                    .contentType(MediaType.MULTIPART_FORM_DATA)
                    .body(body)
                    .retrieve()
                    .body(AiSttResponse.class);

            if (aiResponse == null) {
                throw new AiServiceException("AI service returned an empty STT response.", HttpStatus.BAD_GATEWAY);
            }

            return new SttResponse(
                    aiResponse.transcript(),
                    aiResponse.detectedLanguage(),
                    aiResponse.processingTimeMs()
            );
        } catch (RestClientResponseException ex) {
            log.warn("AI service STT returned status {}: {}", ex.getStatusCode(), ex.getResponseBodyAsString());
            throw new AiServiceException(
                    extractUpstreamError("AI service STT error", ex),
                    HttpStatus.BAD_GATEWAY,
                    ex
            );
        } catch (ResourceAccessException ex) {
            log.error("Failed to reach AI service for STT", ex);
            throw new AiServiceException(
                    "AI service is currently unavailable. Please try again shortly.",
                    HttpStatus.SERVICE_UNAVAILABLE,
                    ex
            );
        }
    }

    public byte[] synthesizeSpeech(TtsRequest request) {
        String voiceId = request.voiceId().trim();
        if (!voiceCatalogService.isSupported(voiceId)) {
            throw new InvalidRequestException(
                    "Unsupported voiceId '" + request.voiceId() + "'. Call /api/v1/voices for supported voices."
            );
        }

        Map<String, String> payload = Map.of(
                "text", request.text().trim(),
                "voice_id", voiceId
        );

        try {
            byte[] audioBytes = restClient.post()
                    .uri("/api/tts")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.valueOf("audio/mpeg"))
                    .body(payload)
                    .retrieve()
                    .body(byte[].class);

            if (audioBytes == null || audioBytes.length == 0) {
                throw new AiServiceException("AI service returned empty audio output.", HttpStatus.BAD_GATEWAY);
            }
            return audioBytes;
        } catch (RestClientResponseException ex) {
            log.warn("AI service TTS returned status {}: {}", ex.getStatusCode(), ex.getResponseBodyAsString());
            throw new AiServiceException(
                    extractUpstreamError("AI service TTS error", ex),
                    HttpStatus.BAD_GATEWAY,
                    ex
            );
        } catch (ResourceAccessException ex) {
            log.error("Failed to reach AI service for TTS", ex);
            throw new AiServiceException(
                    "AI service is currently unavailable. Please try again shortly.",
                    HttpStatus.SERVICE_UNAVAILABLE,
                    ex
            );
        }
    }

    public HealthResponse checkHealth() {
        try {
            AiHealthPayload aiHealth = restClient.get()
                    .uri("/health")
                    .retrieve()
                    .body(AiHealthPayload.class);

            boolean aiOk = aiHealth != null && "ok".equalsIgnoreCase(aiHealth.status());
            HealthResponse.AiServiceHealth serviceHealth = aiHealth != null
                    ? new HealthResponse.AiServiceHealth(
                            aiHealth.status(),
                            aiHealth.whisperModel(),
                            aiHealth.whisperLoaded(),
                            aiHealth.supportedVoices(),
                            null
                    )
                    : new HealthResponse.AiServiceHealth("down", null, false, List.of(), "Empty health payload");

            return new HealthResponse(
                    aiOk ? "UP" : "DEGRADED",
                    "UP",
                    serviceHealth,
                    Instant.now()
            );
        } catch (Exception ex) {
            log.warn("AI service health probe failed: {}", ex.getMessage());
            return new HealthResponse(
                    "DEGRADED",
                    "UP",
                    new HealthResponse.AiServiceHealth(
                            "unreachable",
                            null,
                            false,
                            List.of(),
                            ex.getMessage()
                    ),
                    Instant.now()
            );
        }
    }

    private String extractUpstreamError(String prefix, RestClientResponseException ex) {
        String body = ex.getResponseBodyAsString();
        if (body != null && !body.isBlank()) {
            try {
                JsonNode root = objectMapper.readTree(body);
                if (root.hasNonNull("detail")) {
                    return prefix + ": " + root.get("detail").asText();
                }
                if (root.hasNonNull("message")) {
                    return prefix + ": " + root.get("message").asText();
                }
            } catch (Exception ignored) {
                // Fall back to status text if upstream body is not JSON.
            }
        }
        return prefix + ": " + ex.getStatusText();
    }

    private record AiSttResponse(
            String transcript,
            @JsonProperty("detected_language") String detectedLanguage,
            @JsonProperty("processing_time_ms") long processingTimeMs
    ) {
    }

    private record AiHealthPayload(
            String status,
            @JsonProperty("whisper_model") String whisperModel,
            @JsonProperty("whisper_loaded") Boolean whisperLoaded,
            @JsonProperty("supported_voices") List<String> supportedVoices
    ) {
    }
}
