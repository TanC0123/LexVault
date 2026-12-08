package com.lexvault.core.document;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/cases/{caseId}/documents")
@Tag(name = "Documents & Transactional Outbox", description = "Immutable versioned uploads, SHA-256 integrity, and Outbox sync")
public class DocumentController {

    private final DocumentService documentService;

    public DocumentController(DocumentService documentService) {
        this.documentService = documentService;
    }

    @GetMapping
    @Operation(summary = "List case documents and their latest immutable version metadata")
    public ApiResponse<List<DocumentDtos.DocumentSummary>> listDocuments(@PathVariable UUID caseId) {
        return ApiResponse.ok(documentService.listCaseDocuments(caseId));
    }

    @GetMapping("/{docId}/chunks")
    @Operation(summary = "List latest structured document chunks (page_no, para_index, raw_content) for source highlighting")
    public ApiResponse<List<DocumentDtos.DocumentChunkView>> listLatestChunks(
            @PathVariable UUID caseId,
            @PathVariable UUID docId
    ) {
        return ApiResponse.ok(documentService.listLatestChunks(caseId, docId));
    }

    @PostMapping(value = "/upload", consumes = MediaType.MULTIPART_FORM_DATA_VALUE)
    @Operation(summary = "Upload a new case document or new version (same-tx SHA-256 + old-chunk invalidation + Outbox event)")
    public ApiResponse<DocumentDtos.DocumentUploadResponse> uploadDocument(
            @PathVariable UUID caseId,
            @RequestPart("file") MultipartFile file,
            @RequestParam(defaultValue = "CONTRACT") String docCategory,
            @RequestParam(required = false) String title,
            @RequestParam(required = false) UUID docId
    ) {
        return ApiResponse.ok(documentService.uploadDocument(
                SecurityUtils.currentLawyer(), caseId, docId, docCategory, title, file
        ));
    }
}
