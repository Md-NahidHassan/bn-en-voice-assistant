package com.banistudio.backend.dto;

public record SttResponse(
        String transcript,
        String detectedLanguage,
        long processingTimeMs
) {
}
