package com.lexvault.core.cases;

import com.lexvault.core.common.BizException;
import com.lexvault.core.mapper.CaseMapper;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.UUID;

@Service
public class CaseService {

    private final CaseMapper caseMapper;

    public CaseService(CaseMapper caseMapper) {
        this.caseMapper = caseMapper;
    }

    @Transactional(readOnly = true)
    public List<CaseDtos.CaseSummary> listVisibleCases() {
        List<CaseDtos.CaseSummary> rows = caseMapper.listVisibleCases();
        EngineTraceContext.record(
                "SELECT * FROM cases (RLS Chinese Wall enforced)",
                "FORCE RLS rls_cases_select + idx_case_members_lawyer_case",
                rows.size()
        );
        return rows;
    }

    @Transactional(readOnly = true)
    public CaseDtos.CaseSummary getCase(UUID caseId) {
        CaseDtos.CaseSummary found = caseMapper.findVisibleCaseById(caseId);
        EngineTraceContext.record(
                "SELECT * FROM cases WHERE case_id = ? (RLS)",
                "PK (case_id) + FORCE RLS rls_cases_select",
                found != null ? 1 : 0
        );
        if (found == null) {
            throw BizException.notFound("CASE_NOT_FOUND_OR_RLS_HIDDEN",
                    "Case not found or blocked by PostgreSQL RLS Chinese Wall");
        }
        return found;
    }

    @Transactional
    public CaseDtos.CaseSummary updateCaseStatus(UUID caseId, String status) {
        int updated = caseMapper.updateCaseStatus(caseId, status);
        if (updated == 0) {
            throw BizException.notFound("CASE_NOT_FOUND_OR_RLS_HIDDEN",
                    "Case not found or unauthorized under RLS");
        }
        EngineTraceContext.record("UPDATE cases SET status = ? WHERE case_id = ?", "PK + RLS rls_cases_update", updated);
        return caseMapper.findVisibleCaseById(caseId);
    }

    @Transactional(readOnly = true)
    public List<CaseDtos.CaseMemberResponse> listMembers(UUID caseId) {
        ensureCaseVisible(caseId);
        List<CaseDtos.CaseMemberResponse> rows = caseMapper.listCaseMembers(caseId);
        EngineTraceContext.record("SELECT * FROM case_members WHERE case_id = ?", "PK(case_id, lawyer_id) + RLS", rows.size());
        return rows;
    }

    @Transactional
    public List<CaseDtos.CaseMemberResponse> grantMember(
            AuthenticatedLawyer actor,
            UUID caseId,
            CaseDtos.GrantCaseMemberRequest req
    ) {
        CaseDtos.CaseSummary cs = ensureCaseVisible(caseId);
        boolean isLead = cs.leadLawyerId().equals(actor.lawyerId());
        boolean isPartnerOrAdmin = "PARTNER".equals(actor.role()) || "ADMIN".equals(actor.role());
        if (!isLead && !isPartnerOrAdmin) {
            throw BizException.forbidden("GRANT_FORBIDDEN", "Only Lead Lawyer, Partner, or Admin may modify case_members");
        }
        caseMapper.upsertCaseMember(caseId, req.lawyerId(), actor.firmId(), req.memberRole(), req.canViewFinance());
        List<CaseDtos.CaseMemberResponse> members = caseMapper.listCaseMembers(caseId);
        EngineTraceContext.record("INSERT INTO case_members (...) ON CONFLICT DO UPDATE", "PK(case_id, lawyer_id) + RLS", members.size());
        return members;
    }

    @Transactional
    public void revokeMember(AuthenticatedLawyer actor, UUID caseId, UUID targetLawyerId) {
        CaseDtos.CaseSummary cs = ensureCaseVisible(caseId);
        boolean isLead = cs.leadLawyerId().equals(actor.lawyerId());
        boolean isPartnerOrAdmin = "PARTNER".equals(actor.role()) || "ADMIN".equals(actor.role());
        if (!isLead && !isPartnerOrAdmin) {
            throw BizException.forbidden("REVOKE_FORBIDDEN", "Only Lead Lawyer, Partner, or Admin may revoke case access");
        }
        if (cs.leadLawyerId().equals(targetLawyerId)) {
            throw BizException.badRequest("CANNOT_REMOVE_LEAD", "Cannot remove the case lead lawyer from case_members");
        }
        int deleted = caseMapper.removeCaseMember(caseId, targetLawyerId);
        if (deleted == 0) {
            throw BizException.notFound("MEMBER_NOT_FOUND", "Target lawyer is not a member of this case");
        }
        EngineTraceContext.record("DELETE FROM case_members WHERE case_id = ? AND lawyer_id = ?", "PK(case_id, lawyer_id) + RLS", deleted);
    }

    @Transactional(readOnly = true)
    public List<CaseDtos.MilestoneResponse> listMilestones(UUID caseId) {
        ensureCaseVisible(caseId);
        List<CaseDtos.MilestoneResponse> rows = caseMapper.listMilestones(caseId);
        EngineTraceContext.record("SELECT * FROM case_milestones WHERE case_id = ?", "idx_milestones_case_due + FORCE RLS", rows.size());
        return rows;
    }

    @Transactional
    public CaseDtos.MilestoneResponse createMilestone(
            AuthenticatedLawyer actor,
            UUID caseId,
            CaseDtos.CreateMilestoneRequest req
    ) {
        ensureCaseVisible(caseId);
        String priority = (req.priority() == null || req.priority().isBlank()) ? "NORMAL" : req.priority();
        CaseDtos.MilestoneResponse created = caseMapper.insertMilestone(
                actor.firmId(), caseId, req.stageName().trim(), req.title().trim(), req.dueDate(), priority, null
        );
        EngineTraceContext.record("INSERT INTO case_milestones (...) RETURNING *", "FORCE RLS rls_case_milestones_wall", 1);
        return created;
    }

    @Transactional
    public CaseDtos.MilestoneResponse updateMilestoneStatus(UUID caseId, UUID milestoneId, String status) {
        ensureCaseVisible(caseId);
        CaseDtos.MilestoneResponse updated = caseMapper.updateMilestoneStatus(caseId, milestoneId, status);
        if (updated == null) {
            throw BizException.notFound("MILESTONE_NOT_FOUND", "Milestone not found or blocked by RLS");
        }
        EngineTraceContext.record("UPDATE case_milestones SET status = ? RETURNING *", "PK + FORCE RLS", 1);
        return updated;
    }

    private CaseDtos.CaseSummary ensureCaseVisible(UUID caseId) {
        CaseDtos.CaseSummary found = caseMapper.findVisibleCaseById(caseId);
        if (found == null) {
            throw BizException.notFound("CASE_NOT_FOUND_OR_RLS_HIDDEN",
                    "Case not found or blocked by PostgreSQL RLS Chinese Wall");
        }
        return found;
    }
}
