package com.lexvault.core.document;

import com.lexvault.core.config.LexVaultProperties;
import com.lexvault.core.mapper.OutboxMapper;
import com.lexvault.core.security.RlsContextHolder;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StreamRecords;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Transactional Outbox Relay: polls {@code outbox_events} with {@code FOR UPDATE SKIP LOCKED},
 * publishes to Redis Stream {@code lexvault:doc_events} for the Sprint 3 Python ingestion worker,
 * and marks events {@code SENT}.
 */
@Service
public class OutboxRelayService {

    private static final Logger log = LoggerFactory.getLogger(OutboxRelayService.class);

    private final OutboxMapper outboxMapper;
    private final StringRedisTemplate redisTemplate;
    private final LexVaultProperties properties;
    private final TransactionTemplate transactionTemplate;

    public OutboxRelayService(
            OutboxMapper outboxMapper,
            StringRedisTemplate redisTemplate,
            LexVaultProperties properties,
            PlatformTransactionManager transactionManager
    ) {
        this.outboxMapper = outboxMapper;
        this.redisTemplate = redisTemplate;
        this.properties = properties;
        this.transactionTemplate = new TransactionTemplate(transactionManager);
    }

    @Scheduled(fixedDelayString = "${lexvault.outbox.poll-interval-ms:3000}")
    public void scheduledPoll() {
        if (!properties.getOutbox().isEnabled()) {
            return;
        }
        try {
            relayPendingBatch();
        } catch (Exception ex) {
            log.warn("Scheduled Outbox relay tick encountered error: {}", ex.getMessage());
        }
    }

    public DocumentDtos.OutboxRelaySummary relayPendingBatch() {
        String streamKey = properties.getOutbox().getStreamKey();
        int batchSize = properties.getOutbox().getBatchSize();
        int maxRetries = properties.getOutbox().getMaxRetries();

        return RlsContextHolder.runWithoutRlsContext(() -> transactionTemplate.execute(status -> {
            List<DocumentDtos.OutboxEventRow> events = outboxMapper.lockPendingBatch(batchSize);
            int sent = 0;
            int failed = 0;
            for (DocumentDtos.OutboxEventRow event : events) {
                try {
                    Map<String, String> fields = new LinkedHashMap<>();
                    fields.put("event_id", event.eventId().toString());
                    fields.put("firm_id", event.firmId().toString());
                    fields.put("aggregate_type", event.aggregateType());
                    fields.put("aggregate_id", event.aggregateId().toString());
                    fields.put("event_type", event.eventType());
                    fields.put("payload", event.payloadJson());

                    RecordId recordId = redisTemplate.opsForStream()
                            .add(StreamRecords.string(fields).withStreamKey(streamKey));
                    outboxMapper.markSent(event.eventId());
                    sent++;
                    log.debug("Relayed outbox event {} to Redis Stream {} (recordId={})",
                            event.eventId(), streamKey, recordId);
                } catch (Exception ex) {
                    failed++;
                    outboxMapper.recordFailure(event.eventId(), maxRetries);
                    log.error("Failed relaying outbox event {} to Redis Stream {}: {}",
                            event.eventId(), streamKey, ex.getMessage());
                }
            }
            return new DocumentDtos.OutboxRelaySummary(events.size(), sent, failed, streamKey);
        }));
    }
}
