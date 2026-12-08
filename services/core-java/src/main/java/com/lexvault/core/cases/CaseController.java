package com.lexvault.core.cases;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/cases")
@Tag(name = "Cases, Chinese Wall & Milestones", description = "RLS-protected cases, case_members authorization, and statutory milestones")
public class CaseController {

    private final CaseService caseService;

    public CaseController(CaseService caseService) {
        this.caseService = caseService;
    }

    @GetMapping
    @Operation(summary = "List cases visible to the authenticated lawyer under PostgreSQL RLS")
    public ApiResponse<List<CaseDtos.CaseSummary>> listCases() {
        return ApiResponse.ok(caseService.listVisibleCases());
    }

    @GetMapping("/{caseId}")
    @Operation(summary = "Fetch a single case if permitted by PostgreSQL RLS")
    public ApiResponse<CaseDtos.CaseSummary> getCase(@PathVariable UUID caseId) {
        return ApiResponse.ok(caseService.getCase(caseId));
    }

    @PatchMapping("/{caseId}/status")
    @Operation(summary = "Update case lifecycle status")
    public ApiResponse<CaseDtos.CaseSummary> updateStatus(
            @PathVariable UUID caseId,
            @Valid @RequestBody CaseDtos.UpdateCaseStatusRequest req
    ) {
        return ApiResponse.ok(caseService.updateCaseStatus(caseId, req.status()));
    }

    @GetMapping("/{caseId}/members")
    @Operation(summary = "List authorized case team members (RLS anchor table)")
    public ApiResponse<List<CaseDtos.CaseMemberResponse>> listMembers(@PathVariable UUID caseId) {
        return ApiResponse.ok(caseService.listMembers(caseId));
    }

    @PostMapping("/{caseId}/members")
    @Operation(summary = "Grant or update a lawyer's Chinese Wall authorization on a case")
    public ApiResponse<List<CaseDtos.CaseMemberResponse>> grantMember(
            @PathVariable UUID caseId,
            @Valid @RequestBody CaseDtos.GrantCaseMemberRequest req
    ) {
        return ApiResponse.ok(caseService.grantMember(SecurityUtils.currentLawyer(), caseId, req));
    }

    @DeleteMapping("/{caseId}/members/{lawyerId}")
    @Operation(summary = "Revoke a lawyer's access from a case")
    public ApiResponse<Void> revokeMember(@PathVariable UUID caseId, @PathVariable UUID lawyerId) {
        caseService.revokeMember(SecurityUtils.currentLawyer(), caseId, lawyerId);
        return ApiResponse.ok(null);
    }

    @GetMapping("/{caseId}/milestones")
    @Operation(summary = "List litigation milestones and statutory redlines for a case")
    public ApiResponse<List<CaseDtos.MilestoneResponse>> listMilestones(@PathVariable UUID caseId) {
        return ApiResponse.ok(caseService.listMilestones(caseId));
    }

    @PostMapping("/{caseId}/milestones")
    @Operation(summary = "Add a new milestone to a case")
    public ApiResponse<CaseDtos.MilestoneResponse> createMilestone(
            @PathVariable UUID caseId,
            @Valid @RequestBody CaseDtos.CreateMilestoneRequest req
    ) {
        return ApiResponse.ok(caseService.createMilestone(SecurityUtils.currentLawyer(), caseId, req));
    }

    @PatchMapping("/{caseId}/milestones/{milestoneId}")
    @Operation(summary = "Update milestone status (PENDING / COMPLETED / OVERDUE)")
    public ApiResponse<CaseDtos.MilestoneResponse> updateMilestoneStatus(
            @PathVariable UUID caseId,
            @PathVariable UUID milestoneId,
            @Valid @RequestBody CaseDtos.UpdateMilestoneStatusRequest req
    ) {
        return ApiResponse.ok(caseService.updateMilestoneStatus(caseId, milestoneId, req.status()));
    }
}
