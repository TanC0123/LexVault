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
 * 在 HTTP 响应体刷出前注入经 Base64 编码的 UTF-8 JSON 格式 {@code X-Engine-Trace} 响应头，
 * 确保每条 REST 响应（无论成功或异常）都能为前端 Engine X-Ray 透视抽屉提供追踪数据。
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
                // 即使追踪元数据序列化失败，也绝不破坏正常业务响应
            }
        }
        return body;
    }
}
