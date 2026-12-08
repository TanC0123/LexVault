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
            SELECT event_id, firm_id, aggregate_type, aggregate_id, event_type,
                   payload::text AS payload_json, status, retry_count, created_at, processed_at
            FROM outbox_events
            WHERE firm_id = #{firmId}
            ORDER BY created_at DESC
            LIMIT #{limit}
            """)
    List<DocumentDtos.OutboxEventRow> listFirmEvents(@Param("firmId") UUID firmId, @Param("limit") int limit);
}
