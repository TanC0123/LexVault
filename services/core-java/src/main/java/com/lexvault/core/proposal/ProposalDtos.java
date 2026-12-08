package com.lexvault.core.proposal;

import com.fasterxml.jackson.databind.JsonNode;

import java.time.OffsetDateTime;
import java.util.UUID;

public final class ProposalDtos {

    private ProposalDtos() {
    }

    public record ProposalRawRow(
            UUID proposalId,
            UUID firmId,
            UUID caseId,
            UUID sessionId,
            String proposalType,
            String title,
            String structuredPayloadJson,
            String citationsJson,
            String status,
            UUID reviewedBy,
            String reviewedByName,
            OffsetDateTime reviewedAt,
            OffsetDateTime createdAt
    ) {
    }

    public record ProposalView(
            UUID proposalId,
            UUID firmId,
            UUID caseId,
            UUID sessionId,
            String proposalType,
            String title,
            JsonNode structuredPayload,
            JsonNode citations,
            String status,
            UUID reviewedBy,
            String reviewedByName,
            OffsetDateTime reviewedAt,
            OffsetDateTime createdAt
    ) {
    }

    public record ProposalDecisionRequest(
            String comment
    ) {
    }

    public record ProposalApprovalResult(
            UUID proposalId,
            String proposalType,
            String status,
            UUID createdMilestoneId,
            UUID createdTimeEntryId,
            String actionSummary,
            OffsetDateTime reviewedAt
    ) {
    }
}
