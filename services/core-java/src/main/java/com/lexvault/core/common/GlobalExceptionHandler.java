package com.lexvault.core.common;

import jakarta.validation.ConstraintViolationException;
import org.postgresql.util.PSQLException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.validation.FieldError;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.multipart.MultipartException;
import org.springframework.web.multipart.support.MissingServletRequestPartException;
import org.springframework.web.servlet.resource.NoResourceFoundException;

import java.util.stream.Collectors;

@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    @ExceptionHandler(BizException.class)
    public ResponseEntity<ApiResponse<Void>> handleBiz(BizException ex) {
        return ResponseEntity.status(ex.getStatus())
                .body(ApiResponse.fail(ex.getCode(), ex.getMessage()));
    }

    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<ApiResponse<Void>> handleValidation(MethodArgumentNotValidException ex) {
        String detail = ex.getBindingResult().getFieldErrors().stream()
                .map(FieldError::getDefaultMessage)
                .collect(Collectors.joining("; "));
        return ResponseEntity.badRequest().body(ApiResponse.fail("VALIDATION_ERROR", detail));
    }

    @ExceptionHandler(ConstraintViolationException.class)
    public ResponseEntity<ApiResponse<Void>> handleConstraintViolation(ConstraintViolationException ex) {
        return ResponseEntity.badRequest()
                .body(ApiResponse.fail("VALIDATION_ERROR", ex.getMessage()));
    }

    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<ApiResponse<Void>> handleTypeMismatch(MethodArgumentTypeMismatchException ex) {
        String expected = ex.getRequiredType() != null ? ex.getRequiredType().getSimpleName() : "valid type";
        return ResponseEntity.badRequest().body(ApiResponse.fail(
                "INVALID_PARAMETER",
                "Invalid value for parameter '" + ex.getName() + "': expected " + expected
        ));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<ApiResponse<Void>> handleNotReadable(HttpMessageNotReadableException ex) {
        return ResponseEntity.badRequest().body(ApiResponse.fail(
                "MALFORMED_REQUEST_BODY",
                "Malformed JSON or invalid field format in request body"
        ));
    }

    @ExceptionHandler({
            ServletRequestBindingException.class,
            MissingServletRequestPartException.class,
            MultipartException.class
    })
    public ResponseEntity<ApiResponse<Void>> handleMissingOrInvalidPart(Exception ex) {
        return ResponseEntity.badRequest().body(ApiResponse.fail(
                "INVALID_REQUEST_PARAMETER",
                ex.getMessage() != null ? ex.getMessage() : "Missing or invalid request parameter"
        ));
    }

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<ApiResponse<Void>> handleMethodNotSupported(HttpRequestMethodNotSupportedException ex) {
        return ResponseEntity.status(HttpStatus.METHOD_NOT_ALLOWED)
                .body(ApiResponse.fail("METHOD_NOT_ALLOWED", ex.getMessage()));
    }

    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<ApiResponse<Void>> handleMediaTypeNotSupported(HttpMediaTypeNotSupportedException ex) {
        return ResponseEntity.status(HttpStatus.UNSUPPORTED_MEDIA_TYPE)
                .body(ApiResponse.fail("UNSUPPORTED_MEDIA_TYPE", ex.getMessage()));
    }

    @ExceptionHandler(NoResourceFoundException.class)
    public ResponseEntity<ApiResponse<Void>> handleNoResource(NoResourceFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(ApiResponse.fail("NOT_FOUND", ex.getMessage()));
    }

    @ExceptionHandler(AccessDeniedException.class)
    public ResponseEntity<ApiResponse<Void>> handleAccessDenied(AccessDeniedException ex) {
        return ResponseEntity.status(HttpStatus.FORBIDDEN)
                .body(ApiResponse.fail("FORBIDDEN", ex.getMessage()));
    }

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ApiResponse<Void>> handleDataAccess(DataAccessException ex) {
        PSQLException psql = findPsqlException(ex);
        if (psql != null) {
            String sqlState = psql.getSQLState();
            String msg = psql.getServerErrorMessage() != null
                    ? psql.getServerErrorMessage().getMessage()
                    : psql.getMessage();

            if ("P0001".equals(sqlState)) {
                String code = extractPrefixCode(msg, "DB_RULE_VIOLATION");
                return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.fail(code, msg));
            }
            if ("P0002".equals(sqlState)) {
                String code = extractPrefixCode(msg, "NOT_FOUND");
                return ResponseEntity.status(HttpStatus.NOT_FOUND).body(ApiResponse.fail(code, msg));
            }
            if ("23505".equals(sqlState)) {
                return ResponseEntity.status(HttpStatus.CONFLICT)
                        .body(ApiResponse.fail("DUPLICATE_CONFLICT", msg));
            }
            if ("23503".equals(sqlState) || "23514".equals(sqlState) || "22023".equals(sqlState) || "23502".equals(sqlState)) {
                return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                        .body(ApiResponse.fail("CONSTRAINT_VIOLATION", msg));
            }
            if ("22001".equals(sqlState)) {
                return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                        .body(ApiResponse.fail("VALUE_TOO_LONG", "Input string exceeds maximum allowed column length"));
            }
            if ("22003".equals(sqlState) || "22P02".equals(sqlState)) {
                return ResponseEntity.status(HttpStatus.BAD_REQUEST)
                        .body(ApiResponse.fail("INVALID_DATA_FORMAT", "Numeric value out of range or invalid text format"));
            }
            if ("42501".equals(sqlState)) {
                return ResponseEntity.status(HttpStatus.FORBIDDEN)
                        .body(ApiResponse.fail("PG_RLS_OR_PRIVILEGE_DENIED", msg));
            }
            if ("23P01".equals(sqlState)) {
                return ResponseEntity.status(HttpStatus.CONFLICT)
                        .body(ApiResponse.fail("TEMPORAL_EXCLUSION_VIOLATION", msg));
            }
        }
        log.error("Unhandled DataAccessException", ex);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(ApiResponse.fail("DATABASE_ERROR", "Database operation failed"));
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ApiResponse<Void>> handleGeneric(Exception ex) {
        log.error("Unhandled exception", ex);
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .body(ApiResponse.fail("INTERNAL_ERROR", "Internal server error"));
    }

    private PSQLException findPsqlException(Throwable ex) {
        Throwable cur = ex;
        while (cur != null) {
            if (cur instanceof PSQLException psql) {
                return psql;
            }
            cur = cur.getCause();
        }
        return null;
    }

    private String extractPrefixCode(String message, String fallback) {
        if (message == null) {
            return fallback;
        }
        int colon = message.indexOf(':');
        if (colon > 0 && colon < 40) {
            String candidate = message.substring(0, colon).trim();
            if (candidate.matches("[A-Z0-9_]+")) {
                return candidate;
            }
        }
        return fallback;
    }
}
