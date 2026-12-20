package com.banistudio.backend.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record TtsRequest(
        @NotBlank(message = "Text is required and cannot be blank.")
        @Size(max = 5000, message = "Text must not exceed 5000 characters.")
        String text,

        @NotBlank(message = "voiceId is required.")
        String voiceId
) {
}
