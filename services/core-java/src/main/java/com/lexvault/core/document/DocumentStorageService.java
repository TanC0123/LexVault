package com.lexvault.core.document;

import java.util.UUID;

/**
 * 案件文档二进制文件存储抽象接口，用于将业务逻辑与底层物理存储后端解耦。
 * Sprint 2 默认采用 {@link LocalDocumentStorageService}（协议前缀 {@code local://...}）；
 * 后续无需修改控制器、数据库 Schema 或 Outbox 事件契约，即可平滑切换为 S3/MinIO 对象存储。
 */
public interface DocumentStorageService {

    StoredDocument store(UUID caseId, UUID versionId, String originalFileName, byte[] content);

    default void deleteQuietly(String storageUri) {
    }

    record StoredDocument(String storageUri, String sha256Hex, String sanitizedFileName) {
    }
}
