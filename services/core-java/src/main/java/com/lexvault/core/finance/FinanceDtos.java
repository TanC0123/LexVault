package com.lexvault.core.finance;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;

public final class FinanceDtos {

    private FinanceDtos() {
    }

    public record CreateTimeEntryRequest(
            @NotNull(message = "caseId is required") UUID caseId,
            @NotNull(message = "workDate is required") LocalDate workDate,
            @NotNull @DecimalMin("0.10") @DecimalMax("24.00") BigDecimal billableHours,
            @NotBlank(message = "description is required") String description
    ) {
    }

    public record TimeEntryResponse(
            UUID entryId,
            UUID firmId,
            UUID caseId,
            UUID lawyerId,
            String lawyerName,
            LocalDate workDate,
            BigDecimal billableHours,
            BigDecimal rateSnapshot,
            BigDecimal billableAmount,
            String description,
            String approvalStatus,
            UUID sourceProposalId,
            OffsetDateTime createdAt
    ) {
    }

    public record CreateAgreementRequest(
            @NotNull(message = "caseId is required") UUID caseId,
            @NotBlank @Pattern(regexp = "HOURLY|FIXED_STAGE|CONTINGENCY", message = "invalid billingMode")
            String billingMode,
            @NotNull @DecimalMin("0.00") BigDecimal contractAmount,
            Map<String, Object> terms,
            LocalDate signedAt
    ) {
    }

    public record BillingAgreementResponse(
            UUID agreementId,
            UUID firmId,
            UUID caseId,
            String billingMode,
            BigDecimal contractAmount,
            String termsJson,
            LocalDate signedAt,
            OffsetDateTime createdAt
    ) {
    }

    public record CreateInvoiceRequest(
            @NotNull(message = "caseId is required") UUID caseId,
            UUID agreementId,
            @NotBlank(message = "invoiceNo is required") String invoiceNo,
            @NotNull @DecimalMin("0.01") BigDecimal totalAmount,
            @NotNull(message = "dueDate is required") LocalDate dueDate,
            List<UUID> timeEntryIds
    ) {
    }

    public record InvoiceResponse(
            UUID invoiceId,
            UUID firmId,
            UUID caseId,
            String caseNo,
            String caseTitle,
            UUID agreementId,
            String invoiceNo,
            BigDecimal totalAmount,
            BigDecimal paidAmount,
            BigDecimal remainingAmount,
            String status,
            LocalDate dueDate,
            OffsetDateTime issuedAt
    ) {
    }

    public record AllocatePaymentRequest(
            @NotNull(message = "invoiceId is required") UUID invoiceId,
            @NotNull @DecimalMin("0.01") BigDecimal amount,
            @NotBlank(message = "idempotencyKey is required") String idempotencyKey,
            String remark
    ) {
    }

    public record AllocatePaymentResponse(
            UUID ledgerId,
            String invoiceStatus,
            BigDecimal newPaidAmount,
            Boolean wasIdempotent
    ) {
    }

    public record ReversePaymentRequest(
            @NotBlank(message = "idempotencyKey is required") String idempotencyKey,
            @NotBlank(message = "reason is required") String reason
    ) {
    }

    public record ReversePaymentResponse(
            UUID reversalLedgerId,
            UUID invoiceId,
            String invoiceStatus,
            BigDecimal newPaidAmount
    ) {
    }

    public record PaymentLedgerRow(
            UUID ledgerId,
            UUID firmId,
            UUID caseId,
            String idempotencyKey,
            String entryType,
            BigDecimal amount,
            UUID refLedgerId,
            UUID invoiceId,
            String invoiceNo,
            String remark,
            UUID operatorId,
            String operatorName,
            OffsetDateTime receivedAt
    ) {
    }

    public record KpiLawyerSummary(
            UUID firmId,
            UUID lawyerId,
            String lawyerName,
            String department,
            Long totalCases,
            BigDecimal totalContractAmount,
            BigDecimal totalInvoicedAmount,
            BigDecimal totalPaidAmount,
            BigDecimal collectionRatePct,
            BigDecimal totalBillableHours,
            BigDecimal totalBillableValue,
            Long totalAiCalls,
            Long aiCacheHits,
            Long aiTotalTokens
    ) {
    }

    public record RealtimeFirmTotals(
            BigDecimal realtimeInvoicedAmount,
            BigDecimal realtimePaidAmount,
            Long activeInvoiceCount
    ) {
    }

    public record KpiDashboardResponse(
            String dataSource,
            String refreshCommandHint,
            RealtimeFirmTotals realtimeTotals,
            List<KpiLawyerSummary> lawyerSummaries
    ) {
    }
}
