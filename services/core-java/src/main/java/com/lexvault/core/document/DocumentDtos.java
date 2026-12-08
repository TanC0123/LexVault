package com.lexvault.core.document;

import com.fasterxml.jackson.databind.JsonNode;

import java.time.OffsetDateTime;
import java.util.UUID;

public final class DocumentDtos {

    private DocumentDtos() {
    }

    public record DocumentSummary(
            UUID docId,
            UUID firmId,
            UUID caseId,
            String docCategory,
            String title,
            Integer currentVersionNo,
            UUID latestVersionId,
            String latestFileName,
            String latestStorageUri,
            String latestSha256Hash,
            String latestIndexStatus,
            UUID createdBy,
            OffsetDateTime createdAt
    ) {
    }

    public record DocumentUploadResponse(
            UUID docId,
            UUID versionId,
            UUID caseId,
            String docCategory,
            String title,
            int versionNo,
            String fileName,
            String storageUri,
            String sha256Hash,
            String indexStatus,
            UUID outboxEventId,
            int invalidatedOldChunks
    ) {
    }

    public record DocumentChunkRaw(
            UUID chunkId,
            UUID docId,
            UUID versionId,
            Integer pageNo,
            Integer paraIndex,
            String rawContent,
            String metadataJson
    ) {
    }

    public record DocumentChunkView(
            UUID chunkId,
            UUID docId,
            UUID versionId,
            Integer pageNo,
            Integer paraIndex,
            String rawContent,
            JsonNode metadata
    ) {
    }

    public record OutboxEventRow(
            UUID eventId,
            UUID firmId,
            String aggregateType,
            UUID aggregateId,
            String eventType,
            String payloadJson,
            String status,
            Integer retryCount,
            OffsetDateTime createdAt,
            OffsetDateTime processedAt
    ) {
    }

    public record OutboxRelaySummary(
            int polledCount,
            int sentCount,
            int failedCount,
            String streamKey
    ) {
    }
}
