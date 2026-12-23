package com.lexvault.core.document;

import java.util.UUID;

/**
 * Storage abstraction decoupling case document binaries from physical storage backend.
 * Sprint 2 uses {@link LocalDocumentStorageService} ({@code local://...}); can be swapped
 * cleanly to S3/MinIO without changing controllers, database schema, or Outbox contracts.
 */
public interface DocumentStorageService {

    StoredDocument store(UUID caseId, UUID versionId, String originalFileName, byte[] content);

    default void deleteQuietly(String storageUri) {
    }

    record StoredDocument(String storageUri, String sha256Hex, String sanitizedFileName) {
    }
}
