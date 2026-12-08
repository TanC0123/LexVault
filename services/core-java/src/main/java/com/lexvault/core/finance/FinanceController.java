package com.lexvault.core.finance;

import com.lexvault.core.common.ApiResponse;
import com.lexvault.core.security.SecurityUtils;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.tags.Tag;
import jakarta.validation.Valid;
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
@RequestMapping("/api/v1/finance")
@Tag(name = "Finance, Immutable Ledger & KPI", description = "Time entries, invoices, PL/pgSQL payment allocation, red-ink reversal, and MV KPI")
public class FinanceController {

    private final FinanceService financeService;

    public FinanceController(FinanceService financeService) {
        this.financeService = financeService;
    }

    @GetMapping("/time-entries")
    @Operation(summary = "List RLS-visible lawyer billable time entries")
    public ApiResponse<List<FinanceDtos.TimeEntryResponse>> listTimeEntries(
            @RequestParam(required = false) UUID caseId
    ) {
        return ApiResponse.ok(financeService.listTimeEntries(caseId));
    }

    @PostMapping("/time-entries")
    @Operation(summary = "Record a billable time entry with automatic hourly rate snapshot")
    public ApiResponse<FinanceDtos.TimeEntryResponse> createTimeEntry(
            @Valid @RequestBody FinanceDtos.CreateTimeEntryRequest req
    ) {
        return ApiResponse.ok(financeService.createTimeEntry(SecurityUtils.currentLawyer(), req));
    }

    @PostMapping("/time-entries/{entryId}/approve")
    @Operation(summary = "Approve a submitted time entry for invoicing")
    public ApiResponse<FinanceDtos.TimeEntryResponse> approveTimeEntry(@PathVariable UUID entryId) {
        return ApiResponse.ok(financeService.approveTimeEntry(SecurityUtils.currentLawyer(), entryId));
    }

    @GetMapping("/agreements")
    @Operation(summary = "List billing agreements for the firm or a specific case")
    public ApiResponse<List<FinanceDtos.BillingAgreementResponse>> listAgreements(
            @RequestParam(required = false) UUID caseId
    ) {
        return ApiResponse.ok(financeService.listAgreements(SecurityUtils.currentLawyer(), caseId));
    }

    @PostMapping("/agreements")
    @Operation(summary = "Create a case billing agreement")
    public ApiResponse<FinanceDtos.BillingAgreementResponse> createAgreement(
            @Valid @RequestBody FinanceDtos.CreateAgreementRequest req
    ) {
        return ApiResponse.ok(financeService.createAgreement(SecurityUtils.currentLawyer(), req));
    }

    @GetMapping("/invoices")
    @Operation(summary = "List fee invoices for RLS-visible cases")
    public ApiResponse<List<FinanceDtos.InvoiceResponse>> listInvoices(
            @RequestParam(required = false) UUID caseId
    ) {
        return ApiResponse.ok(financeService.listInvoices(SecurityUtils.currentLawyer(), caseId));
    }

    @PostMapping("/invoices")
    @Operation(summary = "Issue a new fee invoice and optionally mark linked approved time entries as BILLED")
    public ApiResponse<FinanceDtos.InvoiceResponse> createInvoice(
            @Valid @RequestBody FinanceDtos.CreateInvoiceRequest req
    ) {
        return ApiResponse.ok(financeService.createInvoice(SecurityUtils.currentLawyer(), req));
    }

    @GetMapping("/ledger")
    @Operation(summary = "List immutable payment & red-ink reversal ledger entries")
    public ApiResponse<List<FinanceDtos.PaymentLedgerRow>> listLedger(
            @RequestParam(required = false) UUID caseId
    ) {
        return ApiResponse.ok(financeService.listLedger(SecurityUtils.currentLawyer(), caseId));
    }

    @PostMapping("/payments/allocate")
    @Operation(summary = "Allocate payment to an invoice via PL/pgSQL sp_allocate_payment (FOR UPDATE + idempotency)")
    public ApiResponse<FinanceDtos.AllocatePaymentResponse> allocatePayment(
            @Valid @RequestBody FinanceDtos.AllocatePaymentRequest req
    ) {
        return ApiResponse.ok(financeService.allocatePayment(SecurityUtils.currentLawyer(), req));
    }

    @PostMapping("/payments/{ledgerId}/reverse")
    @Operation(summary = "Reverse a receipt via PL/pgSQL sp_reverse_payment (immutable red-ink reversal)")
    public ApiResponse<FinanceDtos.ReversePaymentResponse> reversePayment(
            @PathVariable UUID ledgerId,
            @Valid @RequestBody FinanceDtos.ReversePaymentRequest req
    ) {
        return ApiResponse.ok(financeService.reversePayment(SecurityUtils.currentLawyer(), ledgerId, req));
    }

    @GetMapping("/kpi-summary")
    @Operation(summary = "Read partner KPI dashboard from lock-free materialized view mv_firm_kpi_summary")
    public ApiResponse<FinanceDtos.KpiDashboardResponse> getKpiSummary() {
        return ApiResponse.ok(financeService.getKpiSummary(SecurityUtils.currentLawyer()));
    }
}
