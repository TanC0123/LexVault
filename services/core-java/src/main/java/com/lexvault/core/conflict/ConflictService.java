package com.lexvault.core.conflict;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.lexvault.core.common.BizException;
import com.lexvault.core.mapper.AuditTraceMapper;
import com.lexvault.core.mapper.ConflictMapper;
import com.lexvault.core.mapper.LawyerMapper;
import com.lexvault.core.model.LawyerEntity;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.security.RlsContextHolder;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Service
public class ConflictService {

    private final ConflictMapper conflictMapper;
    private final AuditTraceMapper auditTraceMapper;
    private final LawyerMapper lawyerMapper;
    private final ObjectMapper objectMapper;
    private final TransactionTemplate transactionTemplate;

    public ConflictService(
            ConflictMapper conflictMapper,
            AuditTraceMapper auditTraceMapper,
            LawyerMapper lawyerMapper,
            ObjectMapper objectMapper,
            PlatformTransactionManager transactionManager
    ) {
        this.conflictMapper = conflictMapper;
        this.auditTraceMapper = auditTraceMapper;
        this.lawyerMapper = lawyerMapper;
        this.objectMapper = objectMapper;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
    }

    @Transactional
    public ConflictDtos.CaseIntakeResponse intakeCase(AuthenticatedLawyer lawyer, ConflictDtos.CaseIntakeRequest req) {
        if (req.clientEntityId().equals(req.opponentEntityId())) {
            throw BizException.badRequest("SAME_PARTY", "clientEntityId and opponentEntityId cannot be identical");
        }
        long startNanos = System.nanoTime();
        ConflictDtos.IntakeRawRow row = conflictMapper.callConflictSafeIntake(
                lawyer.firmId(),
                lawyer.lawyerId(),
                req.caseNo().trim(),
                req.title().trim(),
                req.caseType(),
                req.clientEntityId(),
                req.opponentEntityId(),
                req.isConfidential()
        );
        BigDecimal latencyMs = elapsedMs(startNanos);
        JsonNode paths = parseJson(row.conflictPathsJson());

        writeConflictAudit(lawyer.firmId(), lawyer.lawyerId(), req.caseNo(), row, latencyMs);
        EngineTraceContext.record(
                "SELECT * FROM sp_check_and_create_case_conflict_safe(...)",
                "pg_advisory_xact_lock + WITH RECURSIVE (3-hop) + Confidential Redaction",
                1
        );
        return new ConflictDtos.CaseIntakeResponse(row.checkId(), row.resultStatus(), row.createdCaseId(), paths);
    }

    @Transactional(readOnly = true)
    public List<ConflictDtos.ConflictCheckRecord> listRecentChecks(AuthenticatedLawyer lawyer, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 100));
        List<ConflictDtos.ConflictCheckRawRow> raw = conflictMapper.listRecentChecks(lawyer.firmId(), safeLimit);
        EngineTraceContext.record("SELECT * FROM conflict_checks ORDER BY checked_at DESC", "idx_conflict_checks_firm_time", raw.size());
        return raw.stream()
                .map(r -> new ConflictDtos.ConflictCheckRecord(
                        r.checkId(), r.firmId(), r.caseId(),
                        r.applicantLawyerId(), r.applicantLawyerName(),
                        r.clientEntityId(), r.clientEntityName(),
                        r.opponentEntityId(), r.opponentEntityName(),
                        r.resultStatus(), parseJson(r.hitPathsJson()), r.checkedAt()
                ))
                .toList();
    }

    /**
     * Live concurrency race demonstration: launches two barrier-synchronized threads simultaneously
     * attempting opposite-side intake (A vs B) and (B vs A) under PostgreSQL {@code pg_advisory_xact_lock}.
     */
    public ConflictDtos.ConcurrentDemoResponse runConcurrentDemo(
            AuthenticatedLawyer primaryLawyer,
            ConflictDtos.ConcurrentDemoRequest req
    ) {
        if (req.entityAId().equals(req.entityBId())) {
            throw BizException.badRequest("SAME_PARTY", "entityAId and entityBId cannot be identical");
        }

        UUID secondLawyerId = primaryLawyer.lawyerId();
        String secondRole = primaryLawyer.role();
        if (req.secondLawyerId() != null) {
            LawyerEntity second = RlsContextHolder.runWithoutRlsContext(() -> lawyerMapper.findById(req.secondLawyerId()));
            if (second == null || !second.getFirmId().equals(primaryLawyer.firmId())) {
                throw BizException.notFound("SECOND_LAWYER_NOT_FOUND", "Specified secondLawyerId not found in firm");
            }
            secondLawyerId = second.getLawyerId();
            secondRole = second.getRole();
        }

        String caseType = (req.caseType() == null || req.caseType().isBlank()) ? "COMMERCIAL_LITIGATION" : req.caseType();
        String titlePrefix = (req.titlePrefix() == null || req.titlePrefix().isBlank()) ? "并发对立立项演练" : req.titlePrefix().trim();
        String suffix = UUID.randomUUID().toString().substring(0, 6).toUpperCase();
        String caseNoA = "LX-RACE-" + suffix + "-A";
        String caseNoB = "LX-RACE-" + suffix + "-B";

        CyclicBarrier barrier = new CyclicBarrier(2);
        UUID firmId = primaryLawyer.firmId();
        UUID finalSecondLawyerId = secondLawyerId;
        String finalSecondRole = secondRole;

        Callable<ConflictDtos.ConcurrentBranchOutcome> taskA = () -> executeRaceBranch(
                "Branch-A (Client=A vs Opponent=B)", barrier,
                firmId, primaryLawyer.lawyerId(), primaryLawyer.role(),
                caseNoA, titlePrefix + " [原告侧 A诉B]", caseType,
                req.entityAId(), req.entityBId()
        );
        Callable<ConflictDtos.ConcurrentBranchOutcome> taskB = () -> executeRaceBranch(
                "Branch-B (Client=B vs Opponent=A)", barrier,
                firmId, finalSecondLawyerId, finalSecondRole,
                caseNoB, titlePrefix + " [对立侧 B诉A]", caseType,
                req.entityBId(), req.entityAId()
        );

        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Future<ConflictDtos.ConcurrentBranchOutcome> f1 = pool.submit(taskA);
            Future<ConflictDtos.ConcurrentBranchOutcome> f2 = pool.submit(taskB);
            ConflictDtos.ConcurrentBranchOutcome o1 = f1.get(15, TimeUnit.SECONDS);
            ConflictDtos.ConcurrentBranchOutcome o2 = f2.get(15, TimeUnit.SECONDS);
            List<ConflictDtos.ConcurrentBranchOutcome> outcomes = List.of(o1, o2);
            long clearCount = outcomes.stream().filter(o -> "CLEAR".equals(o.resultStatus())).count();
            long blockedCount = outcomes.stream().filter(o -> "CONFLICT_BLOCKED".equals(o.resultStatus())).count();

            EngineTraceContext.setRlsContext(primaryLawyer.firmId(), primaryLawyer.lawyerId(), primaryLawyer.role());
            EngineTraceContext.record(
                    "2x Concurrent sp_check_and_create_case_conflict_safe(...) via CyclicBarrier",
                    "pg_advisory_xact_lock(canonical_pair) -> 1 CLEAR + 1 CONFLICT_BLOCKED",
                    2
            );
            return new ConflictDtos.ConcurrentDemoResponse(
                    clearCount, blockedCount, (clearCount <= 1 && blockedCount >= 1), outcomes
            );
        } catch (Exception ex) {
            throw BizException.conflict("CONCURRENT_DEMO_FAILED", "Concurrent race execution failed: " + ex.getMessage());
        } finally {
            pool.shutdownNow();
        }
    }

    private ConflictDtos.ConcurrentBranchOutcome executeRaceBranch(
            String branchName,
            CyclicBarrier barrier,
            UUID firmId,
            UUID lawyerId,
            String role,
            String caseNo,
            String title,
            String caseType,
            UUID clientId,
            UUID opponentId
    ) throws Exception {
        RlsContextHolder.set(firmId, lawyerId, role);
        try {
            long start = System.nanoTime();
            ConflictDtos.IntakeRawRow row = transactionTemplate.execute(status -> {
                try {
                    barrier.await(8, TimeUnit.SECONDS);
                } catch (Exception e) {
                    throw new RuntimeException("Barrier wait interrupted", e);
                }
                ConflictDtos.IntakeRawRow r = conflictMapper.callConflictSafeIntake(
                        firmId, lawyerId, caseNo, title, caseType, clientId, opponentId, false
                );
                writeConflictAudit(firmId, lawyerId, caseNo, r, elapsedMs(start));
                return r;
            });
            long elapsed = Math.round((System.nanoTime() - start) / 1_000_000.0);
            return new ConflictDtos.ConcurrentBranchOutcome(
                    branchName, lawyerId, clientId, opponentId, caseNo,
                    row != null ? row.resultStatus() : "ERROR",
                    row != null ? row.createdCaseId() : null,
                    row != null ? parseJson(row.conflictPathsJson()) : parseJson("[]"),
                    elapsed
            );
        } finally {
            RlsContextHolder.clear();
        }
    }

    private void writeConflictAudit(
            UUID firmId, UUID lawyerId, String caseNo, ConflictDtos.IntakeRawRow row, BigDecimal latencyMs
    ) {
        try {
            String detail = objectMapper.writeValueAsString(Map.of(
                    "check_id", row.checkId().toString(),
                    "case_no", caseNo,
                    "result_status", row.resultStatus(),
                    "created_case_id", row.createdCaseId() != null ? row.createdCaseId().toString() : ""
            ));
            auditTraceMapper.insertAuditLog(
                    firmId, lawyerId, "CONFLICT_CHECK",
                    "sp_check_and_create_case_conflict_safe", latencyMs, detail
            );
        } catch (Exception ignored) {
        }
    }

    private JsonNode parseJson(String raw) {
        try {
            return objectMapper.readTree(raw == null || raw.isBlank() ? "[]" : raw);
        } catch (Exception ex) {
            return objectMapper.createArrayNode();
        }
    }

    private BigDecimal elapsedMs(long startNanos) {
        return BigDecimal.valueOf((System.nanoTime() - startNanos) / 1_000_000.0)
                .setScale(2, RoundingMode.HALF_UP);
    }
}
