package com.lexvault.core.mapper;

import com.lexvault.core.finance.FinanceDtos;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

@Mapper
public interface FinanceMapper {

    // --- 工时记录（已启用 RLS 行级安全保护） ---

    @Select("""
            SELECT te.entry_id, te.firm_id, te.case_id, te.lawyer_id,
                   l.full_name AS lawyer_name,
                   te.work_date, te.billable_hours, te.rate_snapshot,
                   ROUND(te.billable_hours * te.rate_snapshot, 2) AS billable_amount,
                   te.description, te.approval_status, te.source_proposal_id, te.created_at
            FROM time_entries te
            JOIN lawyers l ON l.lawyer_id = te.lawyer_id
            WHERE (#{caseId}::uuid IS NULL OR te.case_id = #{caseId})
            ORDER BY te.work_date DESC, te.created_at DESC
            LIMIT 200
            """)
    List<FinanceDtos.TimeEntryResponse> listTimeEntries(@Param("caseId") UUID caseId);

    @Select("""
            WITH ins AS (
                INSERT INTO time_entries (
                    firm_id, case_id, lawyer_id, work_date, billable_hours,
                    rate_snapshot, description, approval_status, source_proposal_id
                ) VALUES (
                    #{firmId}, #{caseId}, #{lawyerId}, #{workDate}, #{billableHours},
                    #{rateSnapshot}, #{description}, #{approvalStatus}, #{sourceProposalId}
                )
                RETURNING *
            )
            SELECT ins.entry_id, ins.firm_id, ins.case_id, ins.lawyer_id,
                   l.full_name AS lawyer_name,
                   ins.work_date, ins.billable_hours, ins.rate_snapshot,
                   ROUND(ins.billable_hours * ins.rate_snapshot, 2) AS billable_amount,
                   ins.description, ins.approval_status, ins.source_proposal_id, ins.created_at
            FROM ins
            JOIN lawyers l ON l.lawyer_id = ins.lawyer_id
            """)
    FinanceDtos.TimeEntryResponse insertTimeEntry(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId,
            @Param("lawyerId") UUID lawyerId,
            @Param("workDate") LocalDate workDate,
            @Param("billableHours") BigDecimal billableHours,
            @Param("rateSnapshot") BigDecimal rateSnapshot,
            @Param("description") String description,
            @Param("approvalStatus") String approvalStatus,
            @Param("sourceProposalId") UUID sourceProposalId
    );

    @Select("""
            WITH upd AS (
                UPDATE time_entries
                SET approval_status = 'APPROVED'
                WHERE entry_id = #{entryId}
                  AND approval_status IN ('DRAFT', 'SUBMITTED')
                RETURNING *
            )
            SELECT upd.entry_id, upd.firm_id, upd.case_id, upd.lawyer_id,
                   l.full_name AS lawyer_name,
                   upd.work_date, upd.billable_hours, upd.rate_snapshot,
                   ROUND(upd.billable_hours * upd.rate_snapshot, 2) AS billable_amount,
                   upd.description, upd.approval_status, upd.source_proposal_id, upd.created_at
            FROM upd
            JOIN lawyers l ON l.lawyer_id = upd.lawyer_id
            """)
    FinanceDtos.TimeEntryResponse approveTimeEntry(@Param("entryId") UUID entryId);

    @Update("""
            UPDATE time_entries
            SET approval_status = 'BILLED'
            WHERE entry_id = #{entryId}
              AND case_id = #{caseId}
              AND approval_status = 'APPROVED'
            """)
    int markTimeEntryBilled(@Param("entryId") UUID entryId, @Param("caseId") UUID caseId);

    // --- 计费协议（通过 JOIN cases 表强制继承 RLS 保密墙隔离策略） ---

    @Select("""
            SELECT ba.agreement_id, ba.firm_id, ba.case_id, ba.billing_mode, ba.contract_amount,
                   ba.terms_json::text AS terms_json, ba.signed_at, ba.created_at
            FROM billing_agreements ba
            JOIN cases cs ON cs.case_id = ba.case_id
            WHERE ba.firm_id = #{firmId}
              AND (#{caseId}::uuid IS NULL OR ba.case_id = #{caseId})
            ORDER BY ba.created_at DESC
            LIMIT 200
            """)
    List<FinanceDtos.BillingAgreementResponse> listAgreements(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId
    );

    @Select("""
            INSERT INTO billing_agreements (firm_id, case_id, billing_mode, contract_amount, terms_json, signed_at)
            VALUES (
                #{firmId}, #{caseId}, #{billingMode}, #{contractAmount},
                CAST(#{termsJson} AS jsonb), COALESCE(#{signedAt}, CURRENT_DATE)
            )
            RETURNING agreement_id, firm_id, case_id, billing_mode, contract_amount,
                      terms_json::text AS terms_json, signed_at, created_at
            """)
    FinanceDtos.BillingAgreementResponse insertAgreement(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId,
            @Param("billingMode") String billingMode,
            @Param("contractAmount") BigDecimal contractAmount,
            @Param("termsJson") String termsJson,
            @Param("signedAt") LocalDate signedAt
    );

    // --- 律师费账单 / 发票 ---

    @Select("""
            SELECT fi.invoice_id, fi.firm_id, fi.case_id,
                   cs.case_no, cs.title AS case_title,
                   fi.agreement_id, fi.invoice_no,
                   fi.total_amount, fi.paid_amount,
                   (fi.total_amount - fi.paid_amount) AS remaining_amount,
                   fi.status, fi.due_date, fi.issued_at
            FROM fee_invoices fi
            JOIN cases cs ON cs.case_id = fi.case_id
            WHERE fi.firm_id = #{firmId}
              AND (#{caseId}::uuid IS NULL OR fi.case_id = #{caseId})
            ORDER BY fi.issued_at DESC
            LIMIT 200
            """)
    List<FinanceDtos.InvoiceResponse> listInvoices(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId
    );

    @Select("""
            WITH ins AS (
                INSERT INTO fee_invoices (
                    firm_id, case_id, agreement_id, invoice_no, total_amount, paid_amount, status, due_date
                ) VALUES (
                    #{firmId}, #{caseId}, #{agreementId}, #{invoiceNo}, #{totalAmount}, 0.00, 'ISSUED', #{dueDate}
                )
                RETURNING *
            )
            SELECT ins.invoice_id, ins.firm_id, ins.case_id,
                   cs.case_no, cs.title AS case_title,
                   ins.agreement_id, ins.invoice_no,
                   ins.total_amount, ins.paid_amount,
                   (ins.total_amount - ins.paid_amount) AS remaining_amount,
                   ins.status, ins.due_date, ins.issued_at
            FROM ins
            JOIN cases cs ON cs.case_id = ins.case_id
            """)
    FinanceDtos.InvoiceResponse insertInvoice(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId,
            @Param("agreementId") UUID agreementId,
            @Param("invoiceNo") String invoiceNo,
            @Param("totalAmount") BigDecimal totalAmount,
            @Param("dueDate") LocalDate dueDate
    );

    // --- 存储过程：回款核销分配与红字冲正 ---

    @Select("""
            SELECT fi.case_id
            FROM fee_invoices fi
            JOIN cases cs ON cs.case_id = fi.case_id
            WHERE fi.firm_id = #{firmId}
              AND fi.invoice_id = #{invoiceId}
            """)
    UUID findVisibleInvoiceCaseId(@Param("firmId") UUID firmId, @Param("invoiceId") UUID invoiceId);

    @Select("""
            SELECT pl.case_id
            FROM payment_ledger pl
            JOIN cases cs ON cs.case_id = pl.case_id
            WHERE pl.firm_id = #{firmId}
              AND pl.ledger_id = #{ledgerId}
            """)
    UUID findVisibleLedgerCaseId(@Param("firmId") UUID firmId, @Param("ledgerId") UUID ledgerId);

    @Select("""
            SELECT ledger_id, invoice_status, new_paid_amount, was_idempotent
            FROM sp_allocate_payment(
                #{firmId}, #{invoiceId}, #{amount}, #{idempotencyKey}, #{operatorId}, #{remark}
            )
            """)
    FinanceDtos.AllocatePaymentResponse callAllocatePayment(
            @Param("firmId") UUID firmId,
            @Param("invoiceId") UUID invoiceId,
            @Param("amount") BigDecimal amount,
            @Param("idempotencyKey") String idempotencyKey,
            @Param("operatorId") UUID operatorId,
            @Param("remark") String remark
    );

    @Select("""
            SELECT reversal_ledger_id, invoice_id, invoice_status, new_paid_amount
            FROM sp_reverse_payment(
                #{firmId}, #{origLedgerId}, #{idempotencyKey}, #{operatorId}, #{reason}
            )
            """)
    FinanceDtos.ReversePaymentResponse callReversePayment(
            @Param("firmId") UUID firmId,
            @Param("origLedgerId") UUID origLedgerId,
            @Param("idempotencyKey") String idempotencyKey,
            @Param("operatorId") UUID operatorId,
            @Param("reason") String reason
    );

    @Select("""
            SELECT pl.ledger_id, pl.firm_id, pl.case_id, pl.idempotency_key,
                   pl.entry_type, pl.amount, pl.ref_ledger_id,
                   ia.invoice_id, fi.invoice_no,
                   pl.remark, pl.operator_id, l.full_name AS operator_name, pl.received_at
            FROM payment_ledger pl
            JOIN cases cs ON cs.case_id = pl.case_id
            LEFT JOIN invoice_allocations ia ON ia.ledger_id = pl.ledger_id
            LEFT JOIN fee_invoices fi ON fi.invoice_id = ia.invoice_id
            JOIN lawyers l ON l.lawyer_id = pl.operator_id
            WHERE pl.firm_id = #{firmId}
              AND (#{caseId}::uuid IS NULL OR pl.case_id = #{caseId})
            ORDER BY pl.received_at DESC
            LIMIT 200
            """)
    List<FinanceDtos.PaymentLedgerRow> listPaymentLedger(
            @Param("firmId") UUID firmId,
            @Param("caseId") UUID caseId
    );

    // --- 无锁物化视图 KPI 统计与律所实时财务汇总 ---

    @Select("""
            SELECT firm_id, lawyer_id, lawyer_name, department,
                   total_cases, total_contract_amount, total_invoiced_amount,
                   total_paid_amount, collection_rate_pct,
                   total_billable_hours, total_billable_value,
                   total_ai_calls, ai_cache_hits, ai_total_tokens
            FROM mv_firm_kpi_summary
            WHERE firm_id = #{firmId}
            ORDER BY total_paid_amount DESC, total_invoiced_amount DESC
            """)
    List<FinanceDtos.KpiLawyerSummary> queryKpiMaterializedView(@Param("firmId") UUID firmId);

    @Select("""
            SELECT COALESCE(SUM(total_amount) FILTER (WHERE status <> 'VOID'), 0)::numeric(14,2) AS realtime_invoiced_amount,
                   COALESCE(SUM(paid_amount)  FILTER (WHERE status <> 'VOID'), 0)::numeric(14,2) AS realtime_paid_amount,
                   COUNT(*) FILTER (WHERE status <> 'VOID') AS active_invoice_count
            FROM fee_invoices
            WHERE firm_id = #{firmId}
            """)
    FinanceDtos.RealtimeFirmTotals queryRealtimeFirmTotals(@Param("firmId") UUID firmId);
}
