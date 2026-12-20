package com.banistudio.backend.dto;

import java.time.Instant;
import java.util.List;

public record HealthResponse(
        String status,
        String backendStatus,
        AiServiceHealth aiService,
        Instant timestamp
) {
    public record AiServiceHealth(
            String status,
            String whisperModel,
            Boolean whisperLoaded,
            List<String> supportedVoices,
            String error
    ) {
    }
}
