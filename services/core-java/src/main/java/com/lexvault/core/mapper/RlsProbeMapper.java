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
     * 故意省略所有 WHERE 过滤条件，用于证明即使应用层 SQL 存在漏写过滤条件的缺陷，
     * PostgreSQL 的 FORCE ROW LEVEL SECURITY（强制行级安全）依然能彻底阻断越权数据泄漏。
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
