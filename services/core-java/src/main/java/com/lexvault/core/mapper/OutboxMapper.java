package com.lexvault.core.mapper;

import com.lexvault.core.document.DocumentDtos;
import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.util.List;
import java.util.UUID;

@Mapper
public interface OutboxMapper {

    @Insert("""
            INSERT INTO outbox_events (
                event_id, firm_id, aggregate_type, aggregate_id, event_type, payload, status, retry_count
            ) VALUES (
                #{eventId}, #{firmId}, #{aggregateType}, #{aggregateId}, #{eventType},
                CAST(#{payloadJson} AS jsonb), 'NEW', 0
            )
            """)
    int insertEvent(
            @Param("eventId") UUID eventId,
            @Param("firmId") UUID firmId,
            @Param("aggregateType") String aggregateType,
            @Param("aggregateId") UUID aggregateId,
            @Param("eventType") String eventType,
            @Param("payloadJson") String payloadJson
    );

    @Select("""
            SELECT event_id, firm_id, aggregate_type, aggregate_id, event_type,
                   payload::text AS payload_json, status, retry_count, created_at, processed_at
            FROM outbox_events
            WHERE status = 'NEW'
            ORDER BY created_at ASC
            LIMIT #{batchSize}
            FOR UPDATE SKIP LOCKED
            """)
    List<DocumentDtos.OutboxEventRow> lockPendingBatch(@Param("batchSize") int batchSize);

    @Update("""
            UPDATE outbox_events
            SET status = 'SENT', processed_at = now()
            WHERE event_id = #{eventId}
            """)
    int markSent(@Param("eventId") UUID eventId);

    @Update("""
            UPDATE outbox_events
            SET retry_count = retry_count + 1,
                status = CASE WHEN retry_count + 1 >= #{maxRetries} THEN 'DEAD' ELSE 'NEW' END
            WHERE event_id = #{eventId}
            """)
    int recordFailure(@Param("eventId") UUID eventId, @Param("maxRetries") int maxRetries);

    @Select("""
            SELECT oe.event_id, oe.firm_id, oe.aggregate_type, oe.aggregate_id, oe.event_type,
                   oe.payload::text AS payload_json, oe.status, oe.retry_count, oe.created_at, oe.processed_at
            FROM outbox_events oe
            LEFT JOIN cases cs
              ON cs.case_id = CASE
                    WHEN (oe.payload->>'case_id') ~ '^[0-9a-fA-F-]{36}$'
                    THEN (oe.payload->>'case_id')::uuid
                    ELSE NULL
                 END
            WHERE oe.firm_id = #{firmId}
              AND ((oe.payload->>'case_id') IS NULL OR cs.case_id IS NOT NULL)
            ORDER BY oe.created_at DESC
            LIMIT #{limit}
            """)
    List<DocumentDtos.OutboxEventRow> listFirmEvents(@Param("firmId") UUID firmId, @Param("limit") int limit);
}
