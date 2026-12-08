package com.lexvault.core.conflict;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import java.time.OffsetDateTime;
import java.util.List;
import java.util.UUID;

public final class ConflictDtos {

    private ConflictDtos() {
    }

    public record CaseIntakeRequest(
            @NotBlank(message = "caseNo is required") String caseNo,
            @NotBlank(message = "title is required") String title,
            @NotBlank
            @Pattern(
                    regexp = "COMMERCIAL_LITIGATION|M_AND_A|LABOR|IP|CORPORATE_ADVISORY",
                    message = "invalid caseType"
            )
            String caseType,
            @NotNull(message = "clientEntityId is required") UUID clientEntityId,
            @NotNull(message = "opponentEntityId is required") UUID opponentEntityId,
            boolean isConfidential
    ) {
    }

    public record IntakeRawRow(
            UUID checkId,
            String resultStatus,
            UUID createdCaseId,
            String conflictPathsJson
    ) {
    }

    public record CaseIntakeResponse(
            UUID checkId,
            String resultStatus,
            UUID createdCaseId,
            JsonNode conflictPaths
    ) {
    }

    public record ConflictCheckRecord(
            UUID checkId,
            UUID firmId,
            UUID caseId,
            UUID applicantLawyerId,
            String applicantLawyerName,
            UUID clientEntityId,
            String clientEntityName,
            UUID opponentEntityId,
            String opponentEntityName,
            String resultStatus,
            JsonNode hitPaths,
            OffsetDateTime checkedAt
    ) {
    }

    public record ConflictCheckRawRow(
            UUID checkId,
            UUID firmId,
            UUID caseId,
            UUID applicantLawyerId,
            String applicantLawyerName,
            UUID clientEntityId,
            String clientEntityName,
            UUID opponentEntityId,
            String opponentEntityName,
            String resultStatus,
            String hitPathsJson,
            OffsetDateTime checkedAt
    ) {
    }

    public record ConcurrentDemoRequest(
            @NotNull(message = "entityAId is required") UUID entityAId,
            @NotNull(message = "entityBId is required") UUID entityBId,
            String titlePrefix,
            @Pattern(
                    regexp = "COMMERCIAL_LITIGATION|M_AND_A|LABOR|IP|CORPORATE_ADVISORY",
                    message = "invalid caseType"
            )
            String caseType,
            UUID secondLawyerId
    ) {
    }

    public record ConcurrentBranchOutcome(
            String branchName,
            UUID applicantLawyerId,
            UUID clientEntityId,
            UUID opponentEntityId,
            String caseNo,
            String resultStatus,
            UUID createdCaseId,
            JsonNode conflictPaths,
            long elapsedMs
    ) {
    }

    public record ConcurrentDemoResponse(
            long clearCount,
            long blockedCount,
            boolean advisoryLockVerified,
            List<ConcurrentBranchOutcome> outcomes
    ) {
    }
}
