package com.lexvault.core.conflict;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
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

@RestController
@RequestMapping("/api/v1/conflicts")
@Tag(name = "Conflict Check & Intake", description = "3-hop WITH RECURSIVE equity conflict check & pg_advisory_xact_lock intake")
public class ConflictController {

    private final ConflictService conflictService;

    public ConflictController(ConflictService conflictService) {
        this.conflictService = conflictService;
    }

    @PostMapping("/intake")
    @Operation(summary = "Run recursive conflict check and atomically open case if CLEAR")
    public ApiResponse<ConflictDtos.CaseIntakeResponse> intakeCase(
            @Valid @RequestBody ConflictDtos.CaseIntakeRequest request
    ) {
        return ApiResponse.ok(conflictService.intakeCase(SecurityUtils.currentLawyer(), request));
    }

    @GetMapping("/checks")
    @Operation(summary = "List recent conflict check audit records for the current firm")
    public ApiResponse<List<ConflictDtos.ConflictCheckRecord>> listChecks(
            @RequestParam(defaultValue = "30") int limit
    ) {
        return ApiResponse.ok(conflictService.listRecentChecks(SecurityUtils.currentLawyer(), limit));
    }

    @PostMapping("/concurrent-demo")
    @Operation(summary = "Live concurrency demo: 2 threads race opposite-side intake under pg_advisory_xact_lock")
    public ApiResponse<ConflictDtos.ConcurrentDemoResponse> runConcurrentDemo(
            @Valid @RequestBody ConflictDtos.ConcurrentDemoRequest request
    ) {
        return ApiResponse.ok(conflictService.runConcurrentDemo(SecurityUtils.currentLawyer(), request));
    }
}
