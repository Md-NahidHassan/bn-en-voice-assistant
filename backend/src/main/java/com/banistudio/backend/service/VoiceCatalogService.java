package com.banistudio.backend.service;

import com.banistudio.backend.dto.VoiceInfo;
import org.springframework.stereotype.Service;

import java.util.List;
import java.util.Set;

@Service
public class VoiceCatalogService {

    private static final List<VoiceInfo> VOICES = List.of(
            new VoiceInfo("bn-BD-NabanitaNeural", "Nabanita", "bn-BD", "Bangla", "Female"),
            new VoiceInfo("bn-BD-PradeepNeural", "Pradeep", "bn-BD", "Bangla", "Male"),
            new VoiceInfo("en-US-AriaNeural", "Aria", "en-US", "English", "Female"),
            new VoiceInfo("en-US-GuyNeural", "Guy", "en-US", "English", "Male")
    );

    private static final Set<String> VOICE_IDS = Set.of(
            "bn-BD-NabanitaNeural",
            "bn-BD-PradeepNeural",
            "en-US-AriaNeural",
            "en-US-GuyNeural"
    );

    public List<VoiceInfo> getAllVoices() {
        return VOICES;
    }

    public boolean isSupported(String voiceId) {
        return voiceId != null && VOICE_IDS.contains(voiceId.trim());
    }
}
