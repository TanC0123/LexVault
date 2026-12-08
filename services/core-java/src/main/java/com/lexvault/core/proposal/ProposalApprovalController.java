package com.lexvault.core.proposal;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/proposals")
@Tag(name = "HITL AI Proposal Approval", description = "Human-in-the-loop review and atomic ACID commit of AI agent proposals")
public class ProposalApprovalController {

    private final ProposalApprovalService proposalService;

    public ProposalApprovalController(ProposalApprovalService proposalService) {
        this.proposalService = proposalService;
    }

    @GetMapping
    @Operation(summary = "List RLS-visible AI action proposals (filterable by caseId and status)")
    public ApiResponse<List<ProposalDtos.ProposalView>> listProposals(
            @RequestParam(required = false) UUID caseId,
            @RequestParam(required = false) String status
    ) {
        return ApiResponse.ok(proposalService.listProposals(caseId, status));
    }

    @PostMapping("/{proposalId}/approve")
    @Operation(summary = "Approve a PENDING AI proposal and atomically commit it to core business tables with source_proposal_id")
    public ApiResponse<ProposalDtos.ProposalApprovalResult> approve(
            @PathVariable UUID proposalId,
            @RequestBody(required = false) ProposalDtos.ProposalDecisionRequest request
    ) {
        String comment = request != null ? request.comment() : null;
        return ApiResponse.ok(proposalService.approveProposal(SecurityUtils.currentLawyer(), proposalId, comment));
    }

    @PostMapping("/{proposalId}/reject")
    @Operation(summary = "Reject a PENDING AI proposal with audit trail")
    public ApiResponse<ProposalDtos.ProposalApprovalResult> reject(
            @PathVariable UUID proposalId,
            @RequestBody(required = false) ProposalDtos.ProposalDecisionRequest request
    ) {
        String comment = request != null ? request.comment() : null;
        return ApiResponse.ok(proposalService.rejectProposal(SecurityUtils.currentLawyer(), proposalId, comment));
    }
}
