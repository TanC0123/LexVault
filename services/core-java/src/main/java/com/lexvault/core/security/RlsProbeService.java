package com.lexvault.core.security;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.lexvault.core.mapper.AuditTraceMapper;
import com.lexvault.core.mapper.RlsProbeMapper;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class RlsProbeService {

    public static final UUID DEMO_CONFIDENTIAL_CASE_B =
            UUID.fromString("44444444-4444-4444-4444-444444444402");

    private final RlsProbeMapper probeMapper;
    private final AuditTraceMapper auditTraceMapper;
    private final ObjectMapper objectMapper;

    public RlsProbeService(
            RlsProbeMapper probeMapper,
            AuditTraceMapper auditTraceMapper,
            ObjectMapper objectMapper
    ) {
        this.probeMapper = probeMapper;
        this.auditTraceMapper = auditTraceMapper;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public RlsProbeDtos.RlsProbeResponse runProbe(AuthenticatedLawyer actor, RlsProbeDtos.RlsProbeRequest req) {
        long startNanos = System.nanoTime();
        RlsProbeDtos.ActivePgRlsContext pgCtx = probeMapper.inspectCurrentPgRlsContext();
        UUID targetCaseId = req.targetCaseId() != null ? req.targetCaseId() : DEMO_CONFIDENTIAL_CASE_B;

        List<RlsProbeDtos.ProbedChunkRow> rows;
        String executedSql;
        boolean rlsBlockedTarget;

        if ("MISSING_WHERE_FULL_SCAN".equals(req.mode())) {
            executedSql = "SELECT chunk_id, case_id, page_no, para_index, raw_content FROM document_chunks LIMIT 100";
            rows = new java.util.ArrayList<>(probeMapper.selectAllChunksWithoutWhere());
            int visibleCases = probeMapper.countTargetCaseVisible(targetCaseId);
            List<RlsProbeDtos.ProbedChunkRow> targetRows = probeMapper.selectChunksForTargetCase(targetCaseId);
            if (!targetRows.isEmpty()) {
                for (RlsProbeDtos.ProbedChunkRow tr : targetRows) {
                    if (rows.stream().noneMatch(r -> r.chunkId().equals(tr.chunkId()))) {
                        rows.add(0, tr);
                    }
                }
            }
            rlsBlockedTarget = targetRows.isEmpty() && visibleCases == 0;
        } else {
            executedSql = "SELECT chunk_id, case_id, page_no, para_index, raw_content FROM document_chunks WHERE case_id = '"
                    + targetCaseId + "'";
            rows = probeMapper.selectChunksForTargetCase(targetCaseId);
            int visibleCases = probeMapper.countTargetCaseVisible(targetCaseId);
            rlsBlockedTarget = rows.isEmpty() && visibleCases == 0;
        }

        boolean baitLeaked = rows.stream().anyMatch(r ->
                targetCaseId.equals(r.caseId())
                        || (r.rawContent() != null && (r.rawContent().contains("3.85亿元") || r.rawContent().contains("Project Falcon")))
        );

        BigDecimal latencyMs = BigDecimal.valueOf((System.nanoTime() - startNanos) / 1_000_000.0)
                .setScale(2, RoundingMode.HALF_UP);

        Map<String, Object> detail = new LinkedHashMap<>();
        detail.put("probe_mode", req.mode());
        detail.put("actor_name", actor.fullName());
        detail.put("actor_role", actor.role());
        detail.put("target_case_id", targetCaseId.toString());
        detail.put("rows_returned", rows.size());
        detail.put("rls_blocked_target", rlsBlockedTarget);
        detail.put("confidential_bait_leaked", baitLeaked);

        try {
            auditTraceMapper.insertAuditLog(
                    actor.firmId(),
                    actor.lawyerId(),
                    rlsBlockedTarget ? "SECURITY_RLS_BLOCK" : "SECURITY_RLS_PROBE",
                    "RLS_PROBE:" + req.mode(),
                    latencyMs,
                    objectMapper.writeValueAsString(detail)
            );
        } catch (Exception ignored) {
        }

        EngineTraceContext.record(
                executedSql,
                "FORCE ROW LEVEL SECURITY (rls_document_chunks_wall) + audit_trace_logs partition",
                rows.size()
        );

        return new RlsProbeDtos.RlsProbeResponse(
                req.mode(),
                actor.lawyerId(),
                actor.fullName(),
                actor.role(),
                targetCaseId,
                executedSql,
                pgCtx,
                rows.size(),
                baitLeaked,
                rlsBlockedTarget,
                rows.stream().limit(10).toList()
        );
    }

    @Transactional(readOnly = true)
    public List<Map<String, Object>> listAuditLogs(AuthenticatedLawyer actor, String category, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 100));
        String normalizedCat = (category == null || category.isBlank()) ? null : category.trim();
        List<Map<String, Object>> rows = auditTraceMapper.listRecentLogs(actor.firmId(), normalizedCat, safeLimit);
        EngineTraceContext.record(
                "SELECT * FROM audit_trace_logs WHERE firm_id = ? ORDER BY created_at DESC",
                "Range Partitioned Table + idx_audit_firm_cat_time",
                rows.size()
        );
        return rows;
    }
}
