package com.lexvault.core.document;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.lexvault.core.common.BizException;
import com.lexvault.core.mapper.CaseMapper;
import com.lexvault.core.mapper.DocumentMapper;
import com.lexvault.core.mapper.OutboxMapper;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionSynchronization;
import org.springframework.transaction.support.TransactionSynchronizationManager;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Service
public class DocumentService {

    private static final Set<String> VALID_CATEGORIES = Set.of("PLEADING", "CONTRACT", "EVIDENCE", "RULING", "MEMO");

    private final CaseMapper caseMapper;
    private final DocumentMapper documentMapper;
    private final OutboxMapper outboxMapper;
    private final DocumentStorageService storageService;
    private final OutboxRelayService outboxRelayService;
    private final ObjectMapper objectMapper;

    public DocumentService(
            CaseMapper caseMapper,
            DocumentMapper documentMapper,
            OutboxMapper outboxMapper,
            DocumentStorageService storageService,
            OutboxRelayService outboxRelayService,
            ObjectMapper objectMapper
    ) {
        this.caseMapper = caseMapper;
        this.documentMapper = documentMapper;
        this.outboxMapper = outboxMapper;
        this.storageService = storageService;
        this.outboxRelayService = outboxRelayService;
        this.objectMapper = objectMapper;
    }

    @Transactional(readOnly = true)
    public List<DocumentDtos.DocumentSummary> listCaseDocuments(UUID caseId) {
        ensureCaseAccess(caseId);
        List<DocumentDtos.DocumentSummary> rows = documentMapper.listCaseDocuments(caseId);
        EngineTraceContext.record("SELECT * FROM documents JOIN document_versions WHERE case_id = ?", "idx_documents_case_cat + FORCE RLS", rows.size());
        return rows;
    }

    @Transactional(readOnly = true)
    public List<DocumentDtos.DocumentChunkView> listLatestChunks(UUID caseId, UUID docId) {
        ensureCaseAccess(caseId);
        List<DocumentDtos.DocumentChunkRaw> rows = documentMapper.listLatestDocumentChunks(caseId, docId);
        EngineTraceContext.record(
                "SELECT * FROM document_chunks WHERE case_id = ? AND doc_id = ? AND is_latest_version = true",
                "idx_chunks_case_latest + FORCE RLS rls_document_chunks_wall",
                rows.size()
        );
        return rows.stream()
                .map(r -> new DocumentDtos.DocumentChunkView(
                        r.chunkId(), r.docId(), r.versionId(),
                        r.pageNo(), r.paraIndex(), r.rawContent(), parseJson(r.metadataJson())))
                .toList();
    }

    /**
     * Atomically stores a new document or supersedes an existing document version:
     * 1. Enforces RLS case access before touching storage.
     * 2. Marks previous version chunks {@code is_latest_version = false} on upgrade.
     * 3. Inserts immutable {@code document_versions} (SHA-256) and {@code outbox_events} in the SAME transaction.
     * 4. Triggers immediate after-commit Outbox relay to Redis Stream {@code lexvault:doc_events}.
     */
    @Transactional
    public DocumentDtos.DocumentUploadResponse uploadDocument(
            AuthenticatedLawyer actor,
            UUID caseId,
            UUID existingDocId,
            String docCategory,
            String title,
            MultipartFile file
    ) {
        ensureCaseAccess(caseId);

        String normalizedCategory = (docCategory == null || docCategory.isBlank()) ? "CONTRACT" : docCategory.trim().toUpperCase();
        if (!VALID_CATEGORIES.contains(normalizedCategory)) {
            throw BizException.badRequest("INVALID_DOC_CATEGORY", "docCategory must be one of " + VALID_CATEGORIES);
        }
        if (file == null || file.isEmpty()) {
            throw BizException.badRequest("EMPTY_FILE", "File upload is required and must not be empty");
        }

        byte[] content;
        try {
            content = file.getBytes();
        } catch (IOException ex) {
            throw BizException.badRequest("FILE_READ_ERROR", "Unable to read uploaded file bytes");
        }

        UUID docId;
        int versionNo;
        int invalidatedChunks = 0;
        String effectiveTitle = (title != null && !title.isBlank()) ? title.trim() : file.getOriginalFilename();

        if (existingDocId == null) {
            docId = UUID.randomUUID();
            versionNo = 1;
            documentMapper.insertDocument(docId, actor.firmId(), caseId, normalizedCategory, effectiveTitle, actor.lawyerId());
        } else {
            Integer currentVer = documentMapper.lockCurrentVersionNo(existingDocId, caseId);
            if (currentVer == null) {
                throw BizException.notFound("DOCUMENT_NOT_FOUND", "Target document not found in this case");
            }
            docId = existingDocId;
            versionNo = currentVer + 1;
            documentMapper.updateCurrentVersionNo(docId, caseId, versionNo, title != null ? title.trim() : "");
            invalidatedChunks = documentMapper.markOldChunksSuperseded(docId, caseId);
        }

        UUID versionId = UUID.randomUUID();
        DocumentStorageService.StoredDocument stored = storageService.store(
                caseId, versionId, file.getOriginalFilename(), content
        );

        documentMapper.insertDocumentVersion(
                versionId,
                actor.firmId(),
                caseId,
                docId,
                versionNo,
                stored.sanitizedFileName(),
                stored.storageUri(),
                stored.sha256Hex(),
                actor.lawyerId()
        );

        UUID eventId = UUID.randomUUID();
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("firm_id", actor.firmId().toString());
        payload.put("case_id", caseId.toString());
        payload.put("doc_id", docId.toString());
        payload.put("version_id", versionId.toString());
        payload.put("version_no", versionNo);
        payload.put("file_name", stored.sanitizedFileName());
        payload.put("doc_category", normalizedCategory);
        payload.put("sha256_hash", stored.sha256Hex());
        payload.put("uploaded_by", actor.lawyerId().toString());
        payload.put("storage_uri", stored.storageUri());
        payload.put("is_version_upgrade", versionNo > 1);

        String payloadJson;
        try {
            payloadJson = objectMapper.writeValueAsString(payload);
        } catch (Exception ex) {
            throw new IllegalStateException("Failed to serialize Outbox payload", ex);
        }

        outboxMapper.insertEvent(
                eventId,
                actor.firmId(),
                "DOCUMENT_VERSION",
                versionId,
                "DOC_VERSION_UPLOADED",
                payloadJson
        );

        // Push to Redis Stream right after PG transaction commits; clean up orphan file on rollback
        if (TransactionSynchronizationManager.isSynchronizationActive()) {
            final String storedUri = stored.storageUri();
            TransactionSynchronizationManager.registerSynchronization(new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    try {
                        outboxRelayService.relayPendingBatch();
                    } catch (Exception ignored) {
                        // Event remains NEW in PostgreSQL and will be retried by scheduled poller
                    }
                }

                @Override
                public void afterCompletion(int status) {
                    if (status != STATUS_COMMITTED) {
                        storageService.deleteQuietly(storedUri);
                    }
                }
            });
        }

        EngineTraceContext.record(
                "TX: INSERT document_versions (SHA-256) + UPDATE old chunks + INSERT outbox_events -> Redis Stream",
                "Transactional Outbox + FORCE RLS rls_document_versions_wall",
                1
        );

        return new DocumentDtos.DocumentUploadResponse(
                docId, versionId, caseId, normalizedCategory, effectiveTitle,
                versionNo, stored.sanitizedFileName(), stored.storageUri(),
                stored.sha256Hex(), "PENDING", eventId, invalidatedChunks
        );
    }

    @Transactional(readOnly = true)
    public List<DocumentDtos.OutboxEventRow> listFirmOutboxEvents(AuthenticatedLawyer actor, int limit) {
        int safeLimit = Math.max(1, Math.min(limit, 100));
        List<DocumentDtos.OutboxEventRow> rows = outboxMapper.listFirmEvents(actor.firmId(), safeLimit);
        EngineTraceContext.record("SELECT * FROM outbox_events WHERE firm_id = ?", "idx_outbox_pending", rows.size());
        return rows;
    }

    private void ensureCaseAccess(UUID caseId) {
        if (caseMapper.findVisibleCaseById(caseId) == null) {
            throw BizException.notFound("CASE_NOT_FOUND_OR_RLS_HIDDEN",
                    "Case not found or blocked by PostgreSQL RLS Chinese Wall");
        }
    }

    private JsonNode parseJson(String raw) {
        try {
            return objectMapper.readTree(raw == null || raw.isBlank() ? "{}" : raw);
        } catch (Exception ex) {
            return objectMapper.createObjectNode();
        }
    }
}
