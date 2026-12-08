package com.lexvault.core.security;

import com.lexvault.core.common.ApiResponse;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/v1/security")
@Tag(name = "RLS Red-Blue Security Lab", description = "Live PostgreSQL FORCE RLS probe and partitioned audit log viewer")
public class RlsProbeController {

    private final RlsProbeService probeService;

    public RlsProbeController(RlsProbeService probeService) {
        this.probeService = probeService;
    }

    @PostMapping("/rls-probe")
    @Operation(summary = "Execute a missing-WHERE or direct confidential case_id probe under PostgreSQL FORCE RLS")
    public ApiResponse<RlsProbeDtos.RlsProbeResponse> runProbe(@Valid @RequestBody RlsProbeDtos.RlsProbeRequest req) {
        return ApiResponse.ok(probeService.runProbe(SecurityUtils.currentLawyer(), req));
    }

    @GetMapping("/audit-logs")
    @Operation(summary = "Query recent partitioned audit_trace_logs entries")
    public ApiResponse<List<Map<String, Object>>> listAuditLogs(
            @RequestParam(required = false) String category,
            @RequestParam(defaultValue = "30") int limit
    ) {
        return ApiResponse.ok(probeService.listAuditLogs(SecurityUtils.currentLawyer(), category, limit));
    }
}
