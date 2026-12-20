package com.banistudio.backend;

import com.banistudio.backend.controller.SpeechController;
import com.banistudio.backend.dto.HealthResponse;
import com.banistudio.backend.dto.SttResponse;
import com.banistudio.backend.exception.GlobalExceptionHandler;
import com.banistudio.backend.exception.InvalidRequestException;
import com.banistudio.backend.service.AiGatewayService;
import com.banistudio.backend.service.VoiceCatalogService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

import java.time.Instant;
import java.util.List;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers = SpeechController.class)
@Import({VoiceCatalogService.class, GlobalExceptionHandler.class})
class SpeechControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @MockitoBean
    private AiGatewayService aiGatewayService;

    @Test
    void listVoicesReturnsFourSupportedVoices() throws Exception {
        mockMvc.perform(get("/api/v1/voices"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.length()").value(4))
                .andExpect(jsonPath("$[0].id").value("bn-BD-NabanitaNeural"))
                .andExpect(jsonPath("$[1].id").value("bn-BD-PradeepNeural"))
                .andExpect(jsonPath("$[2].id").value("en-US-AriaNeural"))
                .andExpect(jsonPath("$[3].id").value("en-US-GuyNeural"));
    }

    @Test
    void healthReturnsCombinedStatus() throws Exception {
        HealthResponse health = new HealthResponse(
                "UP",
                "UP",
                new HealthResponse.AiServiceHealth("ok", "small", true, List.of("bn-BD-NabanitaNeural"), null),
                Instant.now()
        );
        when(aiGatewayService.checkHealth()).thenReturn(health);

        mockMvc.perform(get("/api/v1/health"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status").value("UP"))
                .andExpect(jsonPath("$.backendStatus").value("UP"))
                .andExpect(jsonPath("$.aiService.status").value("ok"));
    }

    @Test
    void sttReturnsTranscriptPayload() throws Exception {
        MockMultipartFile file = new MockMultipartFile(
                "file",
                "sample.wav",
                "audio/wav",
                "RIFF0000WAVE".getBytes()
        );

        when(aiGatewayService.transcribe(any(), eq("bn")))
                .thenReturn(new SttResponse("আমি বাংলায় কথা বলছি", "bn", 180));

        mockMvc.perform(multipart("/api/v1/stt").file(file).param("language", "bn"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.transcript").value("আমি বাংলায় কথা বলছি"))
                .andExpect(jsonPath("$.detectedLanguage").value("bn"))
                .andExpect(jsonPath("$.processingTimeMs").value(180));
    }

    @Test
    void sttRejectsInvalidLanguage() throws Exception {
        MockMultipartFile file = new MockMultipartFile(
                "file",
                "sample.wav",
                "audio/wav",
                "RIFF0000WAVE".getBytes()
        );

        when(aiGatewayService.transcribe(any(), eq("es")))
                .thenThrow(new InvalidRequestException("Unsupported language 'es'. Allowed: auto, bn, en."));

        mockMvc.perform(multipart("/api/v1/stt").file(file).param("language", "es"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.message").value("Unsupported language 'es'. Allowed: auto, bn, en."));
    }

    @Test
    void ttsValidatesRequestAndReturnsAudio() throws Exception {
        byte[] fakeMp3 = new byte[]{0x49, 0x44, 0x33, 0x03};
        when(aiGatewayService.synthesizeSpeech(any())).thenReturn(fakeMp3);

        mockMvc.perform(post("/api/v1/tts")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"Hello Bangla\",\"voiceId\":\"en-US-AriaNeural\"}"))
                .andExpect(status().isOk())
                .andExpect(content().contentType("audio/mpeg"))
                .andExpect(content().bytes(fakeMp3));
    }

    @Test
    void ttsRejectsBlankText() throws Exception {
        mockMvc.perform(post("/api/v1/tts")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"text\":\"   \",\"voiceId\":\"en-US-AriaNeural\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.status").value(400));
    }
}
