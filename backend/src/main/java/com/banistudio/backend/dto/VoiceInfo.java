package com.banistudio.backend.dto;

public record VoiceInfo(
        String id,
        String name,
        String language,
        String languageLabel,
        String gender
) {
}
