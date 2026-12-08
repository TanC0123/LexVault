package com.lexvault.core.mapper;

import com.lexvault.core.proposal.ProposalDtos;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;
import java.util.UUID;

@Mapper
public interface ProposalMapper {

    @Select("""
            SELECT p.proposal_id, p.firm_id, p.case_id, p.session_id,
                   p.proposal_type, p.title,
                   p.structured_payload::text AS structured_payload_json,
                   p.citations_json::text AS citations_json,
                   p.status, p.reviewed_by, l.full_name AS reviewed_by_name,
                   p.reviewed_at, p.created_at
            FROM ai_action_proposals p
            LEFT JOIN lawyers l ON l.lawyer_id = p.reviewed_by
            WHERE (#{caseId}::uuid IS NULL OR p.case_id = #{caseId})
              AND (#{status}::varchar IS NULL OR p.status = #{status})
            ORDER BY p.created_at DESC
            LIMIT 100
            """)
    List<ProposalDtos.ProposalRawRow> listProposals(
            @Param("caseId") UUID caseId,
            @Param("status") String status
    );

    @Select("""
            SELECT p.proposal_id, p.firm_id, p.case_id, p.session_id,
                   p.proposal_type, p.title,
                   p.structured_payload::text AS structured_payload_json,
                   p.citations_json::text AS citations_json,
                   p.status, p.reviewed_by, NULL::varchar AS reviewed_by_name,
                   p.reviewed_at, p.created_at
            FROM ai_action_proposals p
            WHERE p.proposal_id = #{proposalId}
            FOR UPDATE
            """)
    ProposalDtos.ProposalRawRow lockProposalForUpdate(@Param("proposalId") UUID proposalId);

    @Update("""
            UPDATE ai_action_proposals
            SET status = #{status},
                reviewed_by = #{reviewedBy},
                reviewed_at = now()
            WHERE proposal_id = #{proposalId}
            """)
    int markReviewed(
            @Param("proposalId") UUID proposalId,
            @Param("status") String status,
            @Param("reviewedBy") UUID reviewedBy
    );
}
