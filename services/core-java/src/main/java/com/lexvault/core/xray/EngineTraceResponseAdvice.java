package com.lexvault.core.xray;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.core.MethodParameter;
import org.springframework.http.MediaType;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.http.server.ServerHttpRequest;
import org.springframework.http.server.ServerHttpResponse;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.ResponseBodyAdvice;

import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;

/**
 * Injects Base64-encoded UTF-8 JSON {@code X-Engine-Trace} header before the HTTP response
 * body is flushed so every REST response (success or error) feeds the Engine X-Ray drawer.
 */
@RestControllerAdvice(basePackages = "com.lexvault.core")
public class EngineTraceResponseAdvice implements ResponseBodyAdvice<Object> {

    public static final String HEADER_NAME = "X-Engine-Trace";

    private final ObjectMapper objectMapper;

    public EngineTraceResponseAdvice(ObjectMapper objectMapper) {
        this.objectMapper = objectMapper;
    }

    @Override
    public boolean supports(MethodParameter returnType, Class<? extends HttpMessageConverter<?>> converterType) {
        return true;
    }

    @Override
    public Object beforeBodyWrite(
            Object body,
            MethodParameter returnType,
            MediaType selectedContentType,
            Class<? extends HttpMessageConverter<?>> selectedConverterType,
            ServerHttpRequest request,
            ServerHttpResponse response
    ) {
        Map<String, Object> trace = EngineTraceContext.snapshot();
        if (trace != null) {
            try {
                byte[] jsonBytes = objectMapper.writeValueAsBytes(trace);
                String encoded = Base64.getEncoder().encodeToString(jsonBytes);
                response.getHeaders().set(HEADER_NAME, encoded);
            } catch (Exception ignored) {
                // Never break business responses if trace serialization fails
            }
        }
        return body;
    }
}
