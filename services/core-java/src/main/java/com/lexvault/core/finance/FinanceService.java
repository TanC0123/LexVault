package com.lexvault.core.finance;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.lexvault.core.common.BizException;
import com.lexvault.core.mapper.AuditTraceMapper;
import com.lexvault.core.mapper.CaseMapper;
import com.lexvault.core.mapper.FinanceMapper;
import com.lexvault.core.mapper.LawyerMapper;
import com.lexvault.core.model.LawyerEntity;
import com.lexvault.core.security.AuthenticatedLawyer;
import com.lexvault.core.xray.EngineTraceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class FinanceService {

    private final FinanceMapper financeMapper;
    private final CaseMapper caseMapper;
    private final LawyerMapper lawyerMapper;
    private final AuditTraceMapper auditTraceMapper;
    private final ObjectMapper objectMapper;

    public FinanceService(
            FinanceMapper financeMapper,
            CaseMapper caseMapper,
            LawyerMapper lawyerMapper,
            AuditTraceMapper auditTraceMapper,
            ObjectMapper objectMapper
    ) {
        this.financeMapper = financeMapper;
        this.caseMapper = caseMapper;
        this.lawyerMapper = lawyerMapper;
        this.auditTraceMapper = auditTraceMapper;
        this.objectMapper = objectMapper;
    }

    @Transactional(readOnly = true)
    public List<FinanceDtos.TimeEntryResponse> listTimeEntries(UUID caseId) {
        List<FinanceDtos.TimeEntryResponse> rows = financeMapper.listTimeEntries(caseId);
        EngineTraceContext.record("SELECT * FROM time_entries (RLS)", "idx_time_entries_case_status + FORCE RLS", rows.size());
        return rows;
    }

    @Transactional
    public FinanceDtos.TimeEntryResponse createTimeEntry(
            AuthenticatedLawyer actor,
            FinanceDtos.CreateTimeEntryRequest req
    ) {
        ensureCaseVisible(req.caseId());
        LawyerEntity freshLawyer = lawyerMapper.findById(actor.lawyerId());
        BigDecimal rateSnapshot = freshLawyer != null ? freshLawyer.getHourlyRate() : actor.hourlyRate();

        FinanceDtos.TimeEntryResponse created = financeMapper.insertTimeEntry(
                actor.firmId(),
                req.caseId(),
                actor.lawyerId(),
                req.workDate(),
                req.billableHours(),
                rateSnapshot,
                req.description().trim(),
                "SUBMITTED",
                null
        );
        EngineTraceContext.record(
                "INSERT INTO time_entries (rate_snapshot = lawyers.hourly_rate) RETURNING *",
                "FORCE RLS rls_time_entries_wall + Snapshot Denormalization",
                1
        );
        return created;
    }

    @Transactional
    public FinanceDtos.TimeEntryResponse approveTimeEntry(AuthenticatedLawyer actor, UUID entryId) {
        if (!"PARTNER".equals(actor.role()) && !"ADMIN".equals(actor.role()) && !"SENIOR".equals(actor.role())) {
            throw BizException.forbidden("APPROVAL_FORBIDDEN", "Only PARTNER, SENIOR, or ADMIN can approve time entries");
        }
        FinanceDtos.TimeEntryResponse updated = financeMapper.approveTimeEntry(entryId);
        if (updated == null) {
            throw BizException.notFound("TIME_ENTRY_NOT_APPROVABLE",
                    "Time entry not found, hidden by RLS, or already approved/billed");
        }
        EngineTraceContext.record("UPDATE time_entries SET approval_status = 'APPROVED' RETURNING *", "PK + FORCE RLS", 1);
        return updated;
    }

    @Transactional(readOnly = true)
    public List<FinanceDtos.BillingAgreementResponse> listAgreements(AuthenticatedLawyer actor, UUID caseId) {
        if (caseId != null) {
            ensureCaseVisible(caseId);
        }
        List<FinanceDtos.BillingAgreementResponse> rows = financeMapper.listAgreements(actor.firmId(), caseId);
        EngineTraceContext.record("SELECT * FROM billing_agreements", "idx_billing_agreements_case", rows.size());
        return rows;
    }

    @Transactional
    public FinanceDtos.BillingAgreementResponse createAgreement(
            AuthenticatedLawyer actor,
            FinanceDtos.CreateAgreementRequest req
    ) {
        ensureCaseVisible(req.caseId());
        ensureFinanceWritePermission(actor, req.caseId());
        String termsJson;
        try {
            termsJson = objectMapper.writeValueAsString(req.terms() != null ? req.terms() : Map.of());
        } catch (Exception ex) {
            throw BizException.badRequest("INVALID_TERMS_JSON", "Failed to serialize terms JSON");
        }
        FinanceDtos.BillingAgreementResponse created = financeMapper.insertAgreement(
                actor.firmId(), req.caseId(), req.billingMode(), req.contractAmount(), termsJson, req.signedAt()
        );
        EngineTraceContext.record("INSERT INTO billing_agreements (...) RETURNING *", "PK (agreement_id)", 1);
        return created;
    }

    @Transactional(readOnly = true)
    public List<FinanceDtos.InvoiceResponse> listInvoices(AuthenticatedLawyer actor, UUID caseId) {
        List<FinanceDtos.InvoiceResponse> rows = financeMapper.listInvoices(actor.firmId(), caseId);
        EngineTraceContext.record("SELECT * FROM fee_invoices JOIN cases (RLS)", "idx_fee_invoices_firm_status + cases RLS", rows.size());
        return rows;
    }

    @Transactional
    public FinanceDtos.InvoiceResponse createInvoice(
            AuthenticatedLawyer actor,
            FinanceDtos.CreateInvoiceRequest req
    ) {
        ensureCaseVisible(req.caseId());
        ensureFinanceWritePermission(actor, req.caseId());
        FinanceDtos.InvoiceResponse created = financeMapper.insertInvoice(
                actor.firmId(),
                req.caseId(),
                req.agreementId(),
                req.invoiceNo().trim(),
                req.totalAmount(),
                req.dueDate()
        );
        if (req.timeEntryIds() != null) {
            for (UUID entryId : req.timeEntryIds()) {
                financeMapper.markTimeEntryBilled(entryId, req.caseId());
            }
        }
        EngineTraceContext.record("INSERT INTO fee_invoices (...) RETURNING *", "UNIQUE(invoice_no) + CHECK(paid<=total)", 1);
        return created;
    }

    @Transactional(readOnly = true)
    public List<FinanceDtos.PaymentLedgerRow> listLedger(AuthenticatedLawyer actor, UUID caseId) {
        List<FinanceDtos.PaymentLedgerRow> rows = financeMapper.listPaymentLedger(actor.firmId(), caseId);
        EngineTraceContext.record("SELECT * FROM payment_ledger JOIN cases (RLS)", "idx_payment_ledger_firm_time + cases RLS", rows.size());
        return rows;
    }

    @Transactional
    public FinanceDtos.AllocatePaymentResponse allocatePayment(
            AuthenticatedLawyer actor,
            FinanceDtos.AllocatePaymentRequest req
    ) {
        UUID caseId = financeMapper.findVisibleInvoiceCaseId(actor.firmId(), req.invoiceId());
        if (caseId == null) {
            throw BizException.notFound("INVOICE_NOT_FOUND_OR_RLS_HIDDEN",
                    "Invoice not found or blocked by PostgreSQL RLS Chinese Wall");
        }
        ensureFinanceWritePermission(actor, caseId);

        long startNanos = System.nanoTime();
        FinanceDtos.AllocatePaymentResponse resp = financeMapper.callAllocatePayment(
                actor.firmId(),
                req.invoiceId(),
                req.amount(),
                req.idempotencyKey().trim(),
                actor.lawyerId(),
                req.remark()
        );
        writeFinanceAudit(actor, "sp_allocate_payment", elapsedMs(startNanos), Map.of(
                "action", "ALLOCATE",
                "invoice_id", req.invoiceId().toString(),
                "ledger_id", resp.ledgerId().toString(),
                "amount", req.amount().toPlainString(),
                "was_idempotent", resp.wasIdempotent(),
                "invoice_status", resp.invoiceStatus()
        ));
        EngineTraceContext.record(
                "SELECT * FROM sp_allocate_payment(...)",
                "Idempotency Key + SELECT ... FOR UPDATE + Append-Only Ledger",
                1
        );
        return resp;
    }

    @Transactional
    public FinanceDtos.ReversePaymentResponse reversePayment(
            AuthenticatedLawyer actor,
            UUID origLedgerId,
            FinanceDtos.ReversePaymentRequest req
    ) {
        UUID caseId = financeMapper.findVisibleLedgerCaseId(actor.firmId(), origLedgerId);
        if (caseId == null) {
            throw BizException.notFound("LEDGER_NOT_FOUND_OR_RLS_HIDDEN",
                    "Payment ledger entry not found or blocked by PostgreSQL RLS Chinese Wall");
        }
        ensureFinanceWritePermission(actor, caseId);

        long startNanos = System.nanoTime();
        FinanceDtos.ReversePaymentResponse resp = financeMapper.callReversePayment(
                actor.firmId(),
                origLedgerId,
                req.idempotencyKey().trim(),
                actor.lawyerId(),
                req.reason().trim()
        );
        writeFinanceAudit(actor, "sp_reverse_payment", elapsedMs(startNanos), Map.of(
                "action", "RED_INK_REVERSAL",
                "orig_ledger_id", origLedgerId.toString(),
                "reversal_ledger_id", resp.reversalLedgerId().toString(),
                "invoice_id", resp.invoiceId().toString(),
                "invoice_status", resp.invoiceStatus(),
                "new_paid_amount", resp.newPaidAmount().toPlainString()
        ));
        EngineTraceContext.record(
                "SELECT * FROM sp_reverse_payment(...)",
                "FOR UPDATE + REVERSAL_RED_INK + uq_payment_ledger_single_reversal",
                1
        );
        return resp;
    }

    @Transactional(readOnly = true)
    public FinanceDtos.KpiDashboardResponse getKpiSummary(AuthenticatedLawyer actor) {
        List<FinanceDtos.KpiLawyerSummary> rows = financeMapper.queryKpiMaterializedView(actor.firmId());
        FinanceDtos.RealtimeFirmTotals totals = financeMapper.queryRealtimeFirmTotals(actor.firmId());
        EngineTraceContext.record(
                "SELECT * FROM mv_firm_kpi_summary WHERE firm_id = ?",
                "Lock-Free Materialized View (uq_mv_firm_kpi_summary) [Read-Only lexvault_app]",
                rows.size()
        );
        return new FinanceDtos.KpiDashboardResponse(
                "mv_firm_kpi_summary (PostgreSQL CONCURRENTLY Materialized View)",
                "python3 database/scripts/refresh_kpi_mv.py",
                totals,
                rows
        );
    }

    private void ensureCaseVisible(UUID caseId) {
        if (caseMapper.findVisibleCaseById(caseId) == null) {
            throw BizException.notFound("CASE_NOT_FOUND_OR_RLS_HIDDEN",
                    "Case not found or blocked by PostgreSQL RLS Chinese Wall");
        }
    }

    private void ensureFinanceWritePermission(AuthenticatedLawyer actor, UUID caseId) {
        boolean isPartnerOrAdmin = "PARTNER".equals(actor.role()) || "ADMIN".equals(actor.role());
        if (!isPartnerOrAdmin && !caseMapper.hasFinancePermission(caseId, actor.lawyerId())) {
            throw BizException.forbidden("FINANCE_PERMISSION_DENIED",
                    "Current lawyer does not have can_view_finance authorization on this case");
        }
    }

    private void writeFinanceAudit(
            AuthenticatedLawyer actor, String action, BigDecimal latencyMs, Map<String, Object> detail
    ) {
        try {
            auditTraceMapper.insertAuditLog(
                    actor.firmId(), actor.lawyerId(), "FINANCE_POST",
                    action, latencyMs, objectMapper.writeValueAsString(detail)
            );
        } catch (Exception ignored) {
        }
    }

    private BigDecimal elapsedMs(long startNanos) {
        return BigDecimal.valueOf((System.nanoTime() - startNanos) / 1_000_000.0)
                .setScale(2, RoundingMode.HALF_UP);
    }
}
