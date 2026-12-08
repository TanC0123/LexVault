package com.lexvault.core.cases;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.UUID;

public final class CaseDtos {

    private CaseDtos() {
    }

    public record CaseSummary(
            UUID caseId,
            UUID firmId,
            String caseNo,
            String title,
            String caseType,
            UUID clientEntityId,
            String clientName,
            UUID opponentEntityId,
            String opponentName,
            UUID leadLawyerId,
            String leadLawyerName,
            Boolean isConfidential,
            String status,
            OffsetDateTime openedAt,
            OffsetDateTime closedAt
    ) {
    }

    public record UpdateCaseStatusRequest(
            @NotBlank
            @Pattern(regexp = "DRAFT|ACTIVE|SUSPENDED|CLOSED", message = "invalid case status")
            String status
    ) {
    }

    public record CaseMemberResponse(
            UUID caseId,
            UUID lawyerId,
            String lawyerName,
            String lawyerEmail,
            String lawyerRole,
            String department,
            String memberRole,
            Boolean canViewFinance,
            OffsetDateTime grantedAt
    ) {
    }

    public record GrantCaseMemberRequest(
            @NotNull(message = "lawyerId is required") UUID lawyerId,
            @NotBlank
            @Pattern(regexp = "LEAD|CO_COUNSEL|PARALEGAL|OBSERVER", message = "invalid memberRole")
            String memberRole,
            boolean canViewFinance
    ) {
    }

    public record CreateMilestoneRequest(
            @NotBlank(message = "stageName is required") String stageName,
            @NotBlank(message = "title is required") String title,
            @NotNull(message = "dueDate is required") LocalDate dueDate,
            @Pattern(regexp = "STATUTORY_REDLINE|HIGH|NORMAL", message = "invalid priority")
            String priority
    ) {
    }

    public record UpdateMilestoneStatusRequest(
            @NotBlank
            @Pattern(regexp = "PENDING|COMPLETED|OVERDUE", message = "invalid milestone status")
            String status
    ) {
    }

    public record MilestoneResponse(
            UUID milestoneId,
            UUID firmId,
            UUID caseId,
            String stageName,
            String title,
            LocalDate dueDate,
            String priority,
            String status,
            UUID sourceProposalId,
            OffsetDateTime completedAt,
            OffsetDateTime createdAt
    ) {
    }
}
