package com.banistudio.backend.exception;

import org.springframework.http.HttpStatusCode;

public class AiServiceException extends RuntimeException {
    private final HttpStatusCode statusCode;

    public AiServiceException(String message, HttpStatusCode statusCode) {
        super(message);
        this.statusCode = statusCode;
    }

    public AiServiceException(String message, HttpStatusCode statusCode, Throwable cause) {
        super(message, cause);
        this.statusCode = statusCode;
    }

    public HttpStatusCode getStatusCode() {
        return statusCode;
    }
}
