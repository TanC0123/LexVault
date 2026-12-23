package com.lexvault.core.mapper;

import com.lexvault.core.cases.CaseDtos;
import org.apache.ibatis.annotations.Delete;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

@Mapper
public interface CaseMapper {

    @Select("""
            SELECT cs.case_id, cs.firm_id, cs.case_no, cs.title, cs.case_type,
                   cs.client_entity_id, c1.legal_name AS client_name,
                   cs.opponent_entity_id, c2.legal_name AS opponent_name,
                   cs.lead_lawyer_id, l.full_name AS lead_lawyer_name,
                   cs.is_confidential, cs.status, cs.opened_at, cs.closed_at
            FROM cases cs
            JOIN clients c1 ON c1.entity_id = cs.client_entity_id
            LEFT JOIN clients c2 ON c2.entity_id = cs.opponent_entity_id
            JOIN lawyers l ON l.lawyer_id = cs.lead_lawyer_id
            ORDER BY cs.opened_at DESC
            LIMIT 100
            """)
    List<CaseDtos.CaseSummary> listVisibleCases();

    @Select("""
            SELECT cs.case_id, cs.firm_id, cs.case_no, cs.title, cs.case_type,
                   cs.client_entity_id, c1.legal_name AS client_name,
                   cs.opponent_entity_id, c2.legal_name AS opponent_name,
                   cs.lead_lawyer_id, l.full_name AS lead_lawyer_name,
                   cs.is_confidential, cs.status, cs.opened_at, cs.closed_at
            FROM cases cs
            JOIN clients c1 ON c1.entity_id = cs.client_entity_id
            LEFT JOIN clients c2 ON c2.entity_id = cs.opponent_entity_id
            JOIN lawyers l ON l.lawyer_id = cs.lead_lawyer_id
            WHERE cs.case_id = #{caseId}
            """)
    CaseDtos.CaseSummary findVisibleCaseById(@Param("caseId") UUID caseId);

    @Update("""
            UPDATE cases
            SET status = #{status},
                closed_at = CASE WHEN #{status} = 'CLOSED' THEN now() ELSE closed_at END
            WHERE case_id = #{caseId}
            """)
    int updateCaseStatus(@Param("caseId") UUID caseId, @Param("status") String status);

    @Select("""
            SELECT cm.case_id, cm.lawyer_id,
                   l.full_name AS lawyer_name, l.email AS lawyer_email,
                   l.role AS lawyer_role, l.department,
                   cm.member_role, cm.can_view_finance, cm.granted_at
            FROM case_members cm
            JOIN lawyers l ON l.lawyer_id = cm.lawyer_id
            WHERE cm.case_id = #{caseId}
            ORDER BY cm.granted_at ASC
            """)
    List<CaseDtos.CaseMemberResponse> listCaseMembers(@Param("caseId") UUID caseId);

    @Insert("""
            INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance)
            VALUES (#{caseId}, #{lawyerId}, #{firmId}, #{memberRole}, #{canViewFinance})
            ON CONFLICT (case_id, lawyer_id)
            DO UPDATE SET member_role = EXCLUDED.member_role,
                          can_view_finance = EXCLUDED.can_view_finance
            """)
    int upsertCaseMember(
            @Param("caseId") UUID caseId,
            @Param("lawyerId") UUID lawyerId,
            @Param("firmId") UUID firmId,
            @Param("memberRole") String memberRole,
            @Param("canViewFinance") boolean canViewFinance
    );

    @Delete("""
            DELETE FROM case_members
            WHERE case_id = #{caseId} AND lawyer_id = #{lawyerId}
            """)
    int removeCaseMember(@Param("caseId") UUID caseId, @Param("lawyerId") UUID lawyerId);

    @Select("""
            SELECT EXISTS (
                SELECT 1
                FROM case_members
                WHERE case_id = #{caseId}
                  AND lawyer_id = #{lawyerId}
                  AND can_view_finance = true
            )
            """)
    boolean hasFinancePermission(@Param("caseId") UUID caseId, @Param("lawyerId") UUID lawyerId);

    @Select("""
            SELECT milestone_id, firm_id, case_id, stage_name, title,
                   due_date, priority, status, source_proposal_id, completed_at, created_at
            FROM case_milestones
            WHERE case_id = #{caseId}
            ORDER BY due_date ASC, created_at ASC
            """)
    List<CaseDtos.MilestoneResponse> listMilestones(@Param("caseId") UUID caseId);

    @Select("""
            INSERT INTO case_milestones (
                firm_id, case_id, stage_name, title, due_date, priority, status, source_proposal_id
            ) VALUES (
                #{firmId}, #{caseId}, #{stageName}, #{title}, #{dueDate}, #{priority}, 'PENDING', #{sourceProposalId}
            )
            RETURNING milestone_id, firm_id, case_id, stage_name, title,
                      due_date, priority, status, source_proposal_id, completed_at, created_at
            """)
    CaseDtos.MilestoneResponse insertMilestone(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId,
            @Param("stageName") String stageName,
            @Param("title") String title,
            @Param("dueDate") LocalDate dueDate,
            @Param("priority") String priority,
            @Param("sourceProposalId") UUID sourceProposalId
    );

    @Select("""
            UPDATE case_milestones
            SET status = #{status},
                completed_at = CASE WHEN #{status} = 'COMPLETED' THEN now() ELSE NULL END
            WHERE case_id = #{caseId} AND milestone_id = #{milestoneId}
            RETURNING milestone_id, firm_id, case_id, stage_name, title,
                      due_date, priority, status, source_proposal_id, completed_at, created_at
            """)
    CaseDtos.MilestoneResponse updateMilestoneStatus(
            @Param("caseId") UUID caseId,
            @Param("milestoneId") UUID milestoneId,
            @Param("status") String status
    );
}
