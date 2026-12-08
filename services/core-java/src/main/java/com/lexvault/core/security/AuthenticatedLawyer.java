package com.lexvault.core.security;

import java.math.BigDecimal;
import java.util.UUID;

public record AuthenticatedLawyer(
        UUID lawyerId,
        UUID firmId,
        String barNo,
        String fullName,
        String email,
        String role,
        String department,
        BigDecimal hourlyRate
) {
}
