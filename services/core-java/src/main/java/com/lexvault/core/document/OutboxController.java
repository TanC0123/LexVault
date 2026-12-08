package com.lexvault.core.document;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
import com.lexvault.core.xray.EngineTraceContext;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/v1/outbox")
@Tag(name = "Outbox Relay", description = "Inspect and trigger Transactional Outbox -> Redis Stream delivery")
public class OutboxController {

    private final DocumentService documentService;
    private final OutboxRelayService outboxRelayService;

    public OutboxController(DocumentService documentService, OutboxRelayService outboxRelayService) {
        this.documentService = documentService;
        this.outboxRelayService = outboxRelayService;
    }

    @GetMapping("/events")
    @Operation(summary = "List recent Outbox events for the current firm")
    public ApiResponse<List<DocumentDtos.OutboxEventRow>> listEvents(
            @RequestParam(defaultValue = "30") int limit
    ) {
        return ApiResponse.ok(documentService.listFirmOutboxEvents(SecurityUtils.currentLawyer(), limit));
    }

    @PostMapping("/relay-now")
    @Operation(summary = "Immediately relay pending NEW Outbox events to Redis Stream lexvault:doc_events")
    public ApiResponse<DocumentDtos.OutboxRelaySummary> relayNow() {
        DocumentDtos.OutboxRelaySummary summary = outboxRelayService.relayPendingBatch();
        EngineTraceContext.record(
                "SELECT ... FROM outbox_events FOR UPDATE SKIP LOCKED -> Redis XADD",
                "idx_outbox_pending + Redis Stream (" + summary.streamKey() + ")",
                summary.sentCount()
        );
        return ApiResponse.ok(summary);
    }
}
