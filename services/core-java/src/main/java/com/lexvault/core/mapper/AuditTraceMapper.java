package com.lexvault.core.mapper;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Mapper
public interface AuditTraceMapper {

    @Insert("""
            INSERT INTO audit_trace_logs (
                firm_id, lawyer_id, event_category, sql_or_action,
                latency_ms, token_in, token_out, cache_hit, detail_json
            ) VALUES (
                #{firmId}, #{lawyerId}, #{eventCategory}, #{sqlOrAction},
                #{latencyMs}, 0, 0, false, CAST(#{detailJson} AS jsonb)
            )
            """)
    int insertAuditLog(
            @Param("firmId") UUID firmId,
            @Param("lawyerId") UUID lawyerId,
            @Param("eventCategory") String eventCategory,
            @Param("sqlOrAction") String sqlOrAction,
            @Param("latencyMs") BigDecimal latencyMs,
            @Param("detailJson") String detailJson
    );

    @Select("""
            SELECT log_id, created_at, firm_id, lawyer_id, event_category,
                   sql_or_action, latency_ms, cache_hit, detail_json::text AS detail_json
            FROM audit_trace_logs
            WHERE firm_id = #{firmId}
              AND (#{eventCategory}::varchar IS NULL OR event_category = #{eventCategory})
            ORDER BY created_at DESC
            LIMIT #{limit}
            """)
    List<Map<String, Object>> listRecentLogs(
            @Param("firmId") UUID firmId,
            @Param("eventCategory") String eventCategory,
            @Param("limit") int limit
    );
}
