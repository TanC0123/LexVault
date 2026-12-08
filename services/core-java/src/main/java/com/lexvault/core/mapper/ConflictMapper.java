package com.lexvault.core.mapper;

import com.lexvault.core.conflict.ConflictDtos;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.UUID;

@Mapper
public interface ConflictMapper {

    @Select("""
            SELECT check_id,
                   result_status,
                   created_case_id,
                   conflict_paths::text AS conflict_paths_json
            FROM sp_check_and_create_case_conflict_safe(
                #{firmId},
                #{applicantLawyerId},
                #{caseNo},
                #{title},
                #{caseType},
                #{clientEntityId},
                #{opponentEntityId},
                #{isConfidential}
            )
            """)
    ConflictDtos.IntakeRawRow callConflictSafeIntake(
            @Param("firmId") UUID firmId,
            @Param("applicantLawyerId") UUID applicantLawyerId,
            @Param("caseNo") String caseNo,
            @Param("title") String title,
            @Param("caseType") String caseType,
            @Param("clientEntityId") UUID clientEntityId,
            @Param("opponentEntityId") UUID opponentEntityId,
            @Param("isConfidential") boolean isConfidential
    );

    @Select("""
            SELECT cc.check_id,
                   cc.firm_id,
                   cc.case_id,
                   cc.applicant_lawyer_id,
                   l.full_name  AS applicant_lawyer_name,
                   cc.client_entity_id,
                   c1.legal_name AS client_entity_name,
                   cc.opponent_entity_id,
                   c2.legal_name AS opponent_entity_name,
                   cc.result_status,
                   cc.hit_paths_json::text AS hit_paths_json,
                   cc.checked_at
            FROM conflict_checks cc
            JOIN lawyers l  ON l.lawyer_id  = cc.applicant_lawyer_id
            JOIN clients c1 ON c1.entity_id = cc.client_entity_id
            JOIN clients c2 ON c2.entity_id = cc.opponent_entity_id
            WHERE cc.firm_id = #{firmId}
            ORDER BY cc.checked_at DESC
            LIMIT #{limit}
            """)
    List<ConflictDtos.ConflictCheckRawRow> listRecentChecks(
            @Param("firmId") UUID firmId,
            @Param("limit") int limit
    );
}
