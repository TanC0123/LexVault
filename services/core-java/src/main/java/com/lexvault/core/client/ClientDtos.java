package com.lexvault.core.client;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.UUID;

public final class ClientDtos {

    private ClientDtos() {
    }

    public record CreateClientRequest(
            @NotBlank @Pattern(regexp = "COMPANY|INDIVIDUAL", message = "entityType must be COMPANY or INDIVIDUAL")
            String entityType,
            @NotBlank(message = "legalName is required")
            String legalName,
            String creditCode,
            String industry,
            Boolean isActiveClient
    ) {
    }

    public record ClientResponse(
            UUID entityId,
            UUID firmId,
            String entityType,
            String legalName,
            String normalizedName,
            String creditCode,
            String industry,
            Boolean isActiveClient,
            Double similarityScore,
            OffsetDateTime createdAt
    ) {
    }

    public record CreateRelationRequest(
            @NotNull(message = "fromEntityId is required") UUID fromEntityId,
            @NotNull(message = "toEntityId is required") UUID toEntityId,
            @NotBlank
            @Pattern(
                    regexp = "PARENT_SUBSIDIARY|ACTUAL_CONTROLLER|AFFILIATE|GUARANTOR|SPOUSE",
                    message = "invalid relationType"
            )
            String relationType,
            @DecimalMin("0.00") @DecimalMax("100.00") BigDecimal equityRatio,
            LocalDate validFrom,
            LocalDate validTo
    ) {
    }

    public record EntityRelationResponse(
            UUID relationId,
            UUID firmId,
            UUID fromEntityId,
            String fromEntityName,
            UUID toEntityId,
            String toEntityName,
            String relationType,
            BigDecimal equityRatio,
            LocalDate validFrom,
            LocalDate validTo,
            OffsetDateTime createdAt
    ) {
    }
}
