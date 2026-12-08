package com.lexvault.core.mapper;

import com.lexvault.core.security.RlsProbeDtos;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;
import java.util.UUID;

@Mapper
public interface RlsProbeMapper {

    /**
     * Deliberately omits any WHERE clause to prove PostgreSQL FORCE ROW LEVEL SECURITY
     * prevents data leakage even under buggy application SQL.
     */
    @Select("""
            SELECT chunk_id, case_id, page_no, para_index, raw_content
            FROM document_chunks
            ORDER BY created_at DESC
            LIMIT 100
            """)
    List<RlsProbeDtos.ProbedChunkRow> selectAllChunksWithoutWhere();

    @Select("""
            SELECT chunk_id, case_id, page_no, para_index, raw_content
            FROM document_chunks
            WHERE case_id = #{targetCaseId}
            ORDER BY page_no ASC, para_index ASC
            """)
    List<RlsProbeDtos.ProbedChunkRow> selectChunksForTargetCase(@Param("targetCaseId") UUID targetCaseId);

    @Select("""
            SELECT COUNT(*)
            FROM cases
            WHERE case_id = #{targetCaseId}
            """)
    int countTargetCaseVisible(@Param("targetCaseId") UUID targetCaseId);

    @Select("""
            SELECT current_setting('app.current_firm_id', true)   AS firm_id,
                   current_setting('app.current_lawyer_id', true) AS lawyer_id,
                   current_setting('app.current_role', true)      AS role
            """)
    RlsProbeDtos.ActivePgRlsContext inspectCurrentPgRlsContext();
}
