package com.lexvault.core.proposal;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.lexvault.core.cases.CaseDtos;
import com.lexvault.core.common.BizException;
import com.lexvault.core.finance.FinanceDtos;
import com.lexvault.core.mapper.AuditTraceMapper;
import com.lexvault.core.mapper.CaseMapper;
import com.lexvault.core.mapper.FinanceMapper;
import com.lexvault.core.mapper.LawyerMapper;
import com.lexvault.core.mapper.ProposalMapper;
import com.lexvault.core.model.LawyerEntity;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * Human-in-the-Loop (HITL) Proposal Approval Engine:
 * Java is the sole ACID writer to {@code case_milestones} and {@code time_entries}.
 * Python AI agents only write {@code PENDING} rows to {@code ai_action_proposals};
 * lawyers review and approve here to commit structured proposals atomically with full provenance.
 */
@Service
public class ProposalApprovalService {

    private static final Set<String> VALID_PRIORITIES = Set.of("STATUTORY_REDLINE", "HIGH", "NORMAL");

    private final ProposalMapper proposalMapper;
    private final CaseMapper caseMapper;
    private final FinanceMapper financeMapper;
    private final LawyerMapper lawyerMapper;
    private final AuditTraceMapper auditTraceMapper;
    private final ObjectMapper objectMapper;

    public ProposalApprovalService(
            ProposalMapper proposalMapper,
            CaseMapper caseMapper,
            FinanceMapper financeMapper,
            LawyerMapper lawyerMapper,
            AuditTraceMapper auditTraceMapper,
            ObjectMapper objectMapper
    ) {
        this.proposalMapper = proposalMapper;
        this.caseMapper = caseMapper;
        this.financeMapper = financeMapper;
        this.lawyerMapper = lawyerMapper;
        this.auditTraceMapper = auditTraceMapper;
        this.objectMapper = objectMapper;
    }

    @Transactional(readOnly = true)
    public List<ProposalDtos.ProposalView> listProposals(UUID caseId, String status) {
        String normalizedStatus = (status == null || status.isBlank()) ? null : status.trim().toUpperCase();
        List<ProposalDtos.ProposalRawRow> raw = proposalMapper.listProposals(caseId, normalizedStatus);
        EngineTraceContext.record(
                "SELECT * FROM ai_action_proposals (RLS Chinese Wall)",
                "idx_proposals_case_status + FORCE RLS rls_ai_proposals_wall",
                raw.size()
        );
        return raw.stream().map(this::toView).toList();
    }

    @Transactional
    public ProposalDtos.ProposalApprovalResult approveProposal(
            AuthenticatedLawyer reviewer,
            UUID proposalId,
            String comment
    ) {
        long startNanos = System.nanoTime();
        ProposalDtos.ProposalRawRow proposal = proposalMapper.lockProposalForUpdate(proposalId);
        if (proposal == null) {
            throw BizException.notFound("PROPOSAL_NOT_FOUND_OR_RLS_HIDDEN",
                    "AI proposal not found or blocked by PostgreSQL RLS Chinese Wall");
        }
        if (!"PENDING".equals(proposal.status())) {
            throw BizException.conflict("PROPOSAL_ALREADY_REVIEWED",
                    "Proposal already reviewed with status: " + proposal.status());
        }

        JsonNode payload = parseJson(proposal.structuredPayloadJson(), "{}");
        UUID createdMilestoneId = null;
        UUID createdTimeEntryId = null;
        String actionSummary;

        switch (proposal.proposalType()) {
            case "ADD_MILESTONE" -> {
                String stageName = textOrDefault(payload, "stage_name", "AI审查提取");
                String title = textOrDefault(payload, "title", proposal.title());
                LocalDate dueDate = requireDate(payload, "due_date");
                String priority = textOrDefault(payload, "priority", "HIGH").toUpperCase();
                if (!VALID_PRIORITIES.contains(priority)) {
                    priority = "HIGH";
                }
                CaseDtos.MilestoneResponse ms = caseMapper.insertMilestone(
                        reviewer.firmId(), proposal.caseId(), stageName, title, dueDate, priority, proposalId
                );
                createdMilestoneId = ms.milestoneId();
                actionSummary = "Committed milestone [" + ms.title() + "] (due " + ms.dueDate() + ", source_proposal_id=" + proposalId + ")";
            }
            case "DRAFT_TIME_ENTRY" -> {
                LocalDate workDate = optionalDate(payload, "work_date", LocalDate.now());
                BigDecimal hours = requirePositiveDecimal(payload, "billable_hours");
                String desc = textOrDefault(payload, "description", proposal.title());
                LawyerEntity fresh = lawyerMapper.findById(reviewer.lawyerId());
                BigDecimal rateSnapshot = fresh != null ? fresh.getHourlyRate() : reviewer.hourlyRate();
                FinanceDtos.TimeEntryResponse te = financeMapper.insertTimeEntry(
                        reviewer.firmId(), proposal.caseId(), reviewer.lawyerId(),
                        workDate, hours, rateSnapshot, desc, "APPROVED", proposalId
                );
                createdTimeEntryId = te.entryId();
                actionSummary = "Committed time_entry (" + hours + "h @ " + rateSnapshot + ", source_proposal_id=" + proposalId + ")";
            }
            case "CONTRACT_RISK_FLAG" -> {
                boolean shouldCreateMilestone = payload.path("create_milestone").asBoolean(false)
                        || (payload.hasNonNull("due_date") && !payload.path("due_date").asText("").isBlank());
                if (shouldCreateMilestone) {
                    LocalDate dueDate = optionalDate(payload, "due_date", LocalDate.now().plusDays(7));
                    String stageName = textOrDefault(payload, "stage_name", "合同风险整改");
                    String title = textOrDefault(payload, "title", "[风险整改] " + proposal.title());
                    CaseDtos.MilestoneResponse ms = caseMapper.insertMilestone(
                            reviewer.firmId(), proposal.caseId(), stageName, title, dueDate, "HIGH", proposalId
                    );
                    createdMilestoneId = ms.milestoneId();
                    actionSummary = "Approved risk flag and created HIGH remediation milestone (" + ms.milestoneId() + ")";
                } else {
                    actionSummary = "Approved and archived contract risk flag with HITL audit trail";
                }
            }
            default -> throw BizException.badRequest("UNSUPPORTED_PROPOSAL_TYPE",
                    "Unsupported proposal_type: " + proposal.proposalType());
        }

        proposalMapper.markReviewed(proposalId, "APPROVED", reviewer.lawyerId());

        Map<String, Object> auditDetail = new LinkedHashMap<>();
        auditDetail.put("proposal_id", proposalId.toString());
        auditDetail.put("proposal_type", proposal.proposalType());
        auditDetail.put("case_id", proposal.caseId().toString());
        auditDetail.put("decision", "APPROVED");
        if (createdMilestoneId != null) {
            auditDetail.put("created_milestone_id", createdMilestoneId.toString());
        }
        if (createdTimeEntryId != null) {
            auditDetail.put("created_time_entry_id", createdTimeEntryId.toString());
        }
        if (comment != null && !comment.isBlank()) {
            auditDetail.put("comment", comment.trim());
        }

        writeHitlAudit(reviewer, "HITL_APPROVE:" + proposal.proposalType(), elapsedMs(startNanos), auditDetail);
        EngineTraceContext.record(
                "TX: SELECT ai_action_proposals FOR UPDATE -> INSERT target table (source_proposal_id) -> UPDATE APPROVED",
                "FORCE RLS + ACID HITL Commit + audit_trace_logs partition",
                1
        );

        return new ProposalDtos.ProposalApprovalResult(
                proposalId, proposal.proposalType(), "APPROVED",
                createdMilestoneId, createdTimeEntryId, actionSummary, OffsetDateTime.now()
        );
    }

    @Transactional
    public ProposalDtos.ProposalApprovalResult rejectProposal(
            AuthenticatedLawyer reviewer,
            UUID proposalId,
            String comment
    ) {
        long startNanos = System.nanoTime();
        ProposalDtos.ProposalRawRow proposal = proposalMapper.lockProposalForUpdate(proposalId);
        if (proposal == null) {
            throw BizException.notFound("PROPOSAL_NOT_FOUND_OR_RLS_HIDDEN",
                    "AI proposal not found or blocked by PostgreSQL RLS Chinese Wall");
        }
        if (!"PENDING".equals(proposal.status())) {
            throw BizException.conflict("PROPOSAL_ALREADY_REVIEWED",
                    "Proposal already reviewed with status: " + proposal.status());
        }

        proposalMapper.markReviewed(proposalId, "REJECTED", reviewer.lawyerId());

        Map<String, Object> auditDetail = new LinkedHashMap<>();
        auditDetail.put("proposal_id", proposalId.toString());
        auditDetail.put("proposal_type", proposal.proposalType());
        auditDetail.put("case_id", proposal.caseId().toString());
        auditDetail.put("decision", "REJECTED");
        if (comment != null && !comment.isBlank()) {
            auditDetail.put("comment", comment.trim());
        }
        writeHitlAudit(reviewer, "HITL_REJECT:" + proposal.proposalType(), elapsedMs(startNanos), auditDetail);

        EngineTraceContext.record(
                "TX: UPDATE ai_action_proposals SET status = 'REJECTED' + INSERT audit_trace_logs",
                "FORCE RLS rls_ai_proposals_wall",
                1
        );
        return new ProposalDtos.ProposalApprovalResult(
                proposalId, proposal.proposalType(), "REJECTED",
                null, null, "Proposal rejected by lawyer; no core business table modified", OffsetDateTime.now()
        );
    }

    private ProposalDtos.ProposalView toView(ProposalDtos.ProposalRawRow r) {
        return new ProposalDtos.ProposalView(
                r.proposalId(), r.firmId(), r.caseId(), r.sessionId(),
                r.proposalType(), r.title(),
                parseJson(r.structuredPayloadJson(), "{}"),
                parseJson(r.citationsJson(), "[]"),
                r.status(), r.reviewedBy(), r.reviewedByName(), r.reviewedAt(), r.createdAt()
        );
    }

    private String textOrDefault(JsonNode node, String field, String defaultVal) {
        String val = node.path(field).asText(null);
        return (val == null || val.isBlank()) ? defaultVal : val.trim();
    }

    private LocalDate requireDate(JsonNode node, String field) {
        String val = node.path(field).asText(null);
        if (val == null || val.isBlank()) {
            throw BizException.badRequest("INVALID_PROPOSAL_PAYLOAD", "Missing required date field: " + field);
        }
        try {
            return LocalDate.parse(val.trim());
        } catch (Exception ex) {
            throw BizException.badRequest("INVALID_PROPOSAL_PAYLOAD", "Invalid ISO date for " + field + ": " + val);
        }
    }

    private LocalDate optionalDate(JsonNode node, String field, LocalDate fallback) {
        String val = node.path(field).asText(null);
        if (val == null || val.isBlank()) {
            return fallback;
        }
        try {
            return LocalDate.parse(val.trim());
        } catch (Exception ex) {
            throw BizException.badRequest("INVALID_PROPOSAL_PAYLOAD", "Invalid ISO date for " + field + ": " + val);
        }
    }

    private BigDecimal requirePositiveDecimal(JsonNode node, String field) {
        JsonNode target = node.get(field);
        if (target == null || target.isNull()) {
            throw BizException.badRequest("INVALID_PROPOSAL_PAYLOAD", "Missing required numeric field: " + field);
        }
        try {
            BigDecimal value = new BigDecimal(target.asText());
            if (value.compareTo(BigDecimal.ZERO) <= 0 || value.compareTo(new BigDecimal("24")) > 0) {
                throw BizException.badRequest("INVALID_PROPOSAL_PAYLOAD", field + " must be in (0, 24]");
            }
            return value;
        } catch (BizException ex) {
            throw ex;
        } catch (Exception ex) {
            throw BizException.badRequest("INVALID_PROPOSAL_PAYLOAD", "Invalid numeric value for " + field);
        }
    }

    private JsonNode parseJson(String raw, String fallback) {
        try {
            return objectMapper.readTree(raw == null || raw.isBlank() ? fallback : raw);
        } catch (Exception ex) {
            try {
                return objectMapper.readTree(fallback);
            } catch (Exception ignored) {
                return objectMapper.createObjectNode();
            }
        }
    }

    private void writeHitlAudit(
            AuthenticatedLawyer actor, String action, BigDecimal latencyMs, Map<String, Object> detail
    ) {
        try {
            auditTraceMapper.insertAuditLog(
                    actor.firmId(), actor.lawyerId(), "HITL_APPROVAL",
                    action, latencyMs, objectMapper.writeValueAsString(detail)
            );
        } catch (Exception ignored) {
        }
    }

    private BigDecimal elapsedMs(long startNanos) {
        return BigDecimal.valueOf((System.nanoTime() - startNanos) / 1_000_000.0)
                .setScale(2, RoundingMode.HALF_UP);
    }
}
