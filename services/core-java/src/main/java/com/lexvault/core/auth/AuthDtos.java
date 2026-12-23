package com.lexvault.core.auth;

import com.lexvault.core.security.AuthenticatedLawyer;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

import java.math.BigDecimal;
import java.util.UUID;

public final class AuthDtos {

    private AuthDtos() {
    }

    public record LoginRequest(
            @NotBlank(message = "email is required") @Email(message = "invalid email format") String email,
            @NotBlank(message = "password is required") String password
    ) {
    }

    public record DemoSwitchRequest(
            UUID lawyerId,
            String email
    ) {
    }

    public record TokenResponse(
            String accessToken,
            String tokenType,
            long expiresInSeconds,
            AuthenticatedLawyer lawyer
    ) {
    }

    public record DemoAccountSummary(
            UUID lawyerId,
            UUID firmId,
            String fullName,
            String email,
            String role,
            String department,
            BigDecimal hourlyRate
    ) {
    }

    public record DemoResetResponse(
            boolean resetExecuted,
            String detailJson
    ) {
    }
}
