package com.lexvault.core.security;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

import java.util.List;
import java.util.UUID;

public final class RlsProbeDtos {

    private RlsProbeDtos() {
    }

    public record RlsProbeRequest(
            @NotBlank
            @Pattern(regexp = "MISSING_WHERE_FULL_SCAN|DIRECT_CASE_ID_ATTACK", message = "invalid probe mode")
            String mode,
            UUID targetCaseId
    ) {
    }

    public record ProbedChunkRow(
            UUID chunkId,
            UUID caseId,
            Integer pageNo,
            Integer paraIndex,
            String rawContent
    ) {
    }

    public record ActivePgRlsContext(
            String firmId,
            String lawyerId,
            String role
    ) {
    }

    public record RlsProbeResponse(
            String mode,
            UUID actorLawyerId,
            String actorName,
            String actorRole,
            UUID targetCaseId,
            String executedSql,
            ActivePgRlsContext pgSessionContext,
            int rowsReturned,
            boolean confidentialBaitLeaked,
            boolean rlsBlockedTarget,
            List<ProbedChunkRow> sampleRows
    ) {
    }
}
