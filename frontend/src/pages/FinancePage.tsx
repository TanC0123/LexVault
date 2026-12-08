import React, { useCallback, useEffect, useMemo, useState } from 'react';
import type * as echarts from 'echarts';
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  Clock,
  FileSpreadsheet,
  Lock,
  Plus,
  Receipt,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Wallet,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { EChart } from '@/components/EChart';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  Input,
  Modal,
  Select,
  Textarea,
} from '@/components/ui/primitives';
import { cn, formatCurrency, formatDate, formatDateTime, shortId } from '@/lib/utils';
import type {
  BillingAgreementResponse,
  CaseSummary,
  InvoiceResponse,
  KpiDashboardResponse,
  PaymentLedgerRow,
  TimeEntryResponse,
} from '@/types/api';

export function FinancePage() {
  const { sessionEpoch } = useAuth();
  const [tab, setTab] = useState<'kpi' | 'invoices' | 'ledger' | 'time'>('invoices');
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [cases, setCases] = useState<CaseSummary[]>([]);
  const [timeEntries, setTimeEntries] = useState<TimeEntryResponse[]>([]);
  const [agreements, setAgreements] = useState<BillingAgreementResponse[]>([]);
  const [invoices, setInvoices] = useState<InvoiceResponse[]>([]);
  const [ledger, setLedger] = useState<PaymentLedgerRow[]>([]);
  const [kpi, setKpi] = useState<KpiDashboardResponse | null>(null);

  // Payment allocation modal
  const [allocInvoice, setAllocInvoice] = useState<InvoiceResponse | null>(null);
  const [allocAmount, setAllocAmount] = useState('');
  const [allocIdempKey, setAllocIdempKey] = useState('');
  const [allocRemark, setAllocRemark] = useState('客户对公银行转账收款');
  const [submittingAlloc, setSubmittingAlloc] = useState(false);

  // Red-ink reversal modal
  const [reverseRow, setReverseRow] = useState<PaymentLedgerRow | null>(null);
  const [reverseReason, setReverseReason] = useState('客户汇款回单金额录入有误，依财务规范执行红冲');
  const [submittingReverse, setSubmittingReverse] = useState(false);

  // New time entry modal
  const [timeModalOpen, setTimeModalOpen] = useState(false);
  const [timeCaseId, setTimeCaseId] = useState('');
  const [timeDate, setTimeDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [timeHours, setTimeHours] = useState('2.5');
  const [timeDesc, setTimeDesc] = useState('准备庭审质证意见与违约金调减类案检索');

  // New invoice modal
  const [invModalOpen, setInvModalOpen] = useState(false);
  const [invCaseId, setInvCaseId] = useState('');
  const [invNo, setInvNo] = useState('');
  const [invAmount, setInvAmount] = useState('50000');
  const [invDueDate, setInvDueDate] = useState('2026-12-31');
  const [selectedTimeIds, setSelectedTimeIds] = useState<string[]>([]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [cList, tList, aList, iList, lList, kData] = await Promise.all([
        api.listCases(),
        api.listTimeEntries(),
        api.listAgreements(),
        api.listInvoices(),
        api.listLedger(),
        api.getKpiSummary(),
      ]);
      setCases(cList);
      setTimeEntries(tList);
      setAgreements(aList);
      setInvoices(iList);
      setLedger(lList);
      setKpi(kData);
      if (cList.length > 0) {
        setTimeCaseId((prev) => prev || cList[0].caseId);
        setInvCaseId((prev) => prev || cList[0].caseId);
      }
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载财务与 KPI 数据失败',
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll, sessionEpoch]);

  const reversedOriginIds = useMemo(() => {
    const set = new Set<string>();
    for (const row of ledger) {
      if (row.entryType === 'REVERSAL_RED_INK' && row.refLedgerId) {
        set.add(row.refLedgerId);
      }
    }
    return set;
  }, [ledger]);

  const openAllocModal = (inv: InvoiceResponse) => {
    setAllocInvoice(inv);
    setAllocAmount(String(inv.remainingAmount > 0 ? Math.min(inv.remainingAmount, 50000) : 10000));
    setAllocIdempKey(`PAY-${inv.invoiceNo}-${Date.now().toString().slice(-5)}`);
    setAllocRemark(`核销账单 ${inv.invoiceNo}`);
  };

  const handleAllocatePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!allocInvoice) return;
    setSubmittingAlloc(true);
    setNotice(null);
    try {
      const res = await api.allocatePayment({
        invoiceId: allocInvoice.invoiceId,
        amount: parseFloat(allocAmount),
        idempotencyKey: allocIdempKey.trim(),
        remark: allocRemark.trim(),
      });
      setNotice({
        type: 'ok',
        text: res.wasIdempotent
          ? `幂等重放命中（未重复扣款）：账单状态 ${res.invoiceStatus}，已收 ${formatCurrency(res.newPaidAmount)}`
          : `收款核销成功（sp_allocate_payment）：账单状态更新为 ${res.invoiceStatus}，累计实收 ${formatCurrency(res.newPaidAmount)}`,
      });
      setAllocInvoice(null);
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text:
          err instanceof ApiError
            ? `[${err.code}] ${err.message}`
            : '收款核销失败',
      });
    } finally {
      setSubmittingAlloc(false);
    }
  };

  const handleReversePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!reverseRow) return;
    setSubmittingReverse(true);
    setNotice(null);
    try {
      const res = await api.reversePayment(reverseRow.ledgerId, {
        idempotencyKey: `REV-${shortId(reverseRow.ledgerId)}-${Date.now().toString().slice(-4)}`,
        reason: reverseReason.trim(),
      });
      setNotice({
        type: 'ok',
        text: `红冲凭证已生成（sp_reverse_payment）：原流水保留不可篡改，账单已收余额已回退至 ${formatCurrency(res.newPaidAmount)} (${res.invoiceStatus})`,
      });
      setReverseRow(null);
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? `[${err.code}] ${err.message}` : '红冲失败',
      });
    } finally {
      setSubmittingReverse(false);
    }
  };

  const handleCreateTimeEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    try {
      const created = await api.createTimeEntry({
        caseId: timeCaseId,
        workDate: timeDate,
        billableHours: parseFloat(timeHours),
        description: timeDesc.trim(),
      });
      setNotice({
        type: 'ok',
        text: `工时已登记：自动快照当前执业费率 ${formatCurrency(created.rateSnapshot)}/h，小计 ${formatCurrency(created.billableAmount)}`,
      });
      setTimeModalOpen(false);
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '登记工时失败',
      });
    }
  };

  const handleApproveTime = async (entryId: string) => {
    try {
      await api.approveTimeEntry(entryId);
      setNotice({ type: 'ok', text: '工时已审批通过，可关联汇总开具应收账单。' });
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '工时审批失败',
      });
    }
  };

  const approvedUnbilledForCase = useMemo(
    () =>
      timeEntries.filter(
        (t) => t.caseId === invCaseId && t.approvalStatus === 'APPROVED',
      ),
    [timeEntries, invCaseId],
  );

  const toggleTimeSelection = (entry: TimeEntryResponse) => {
    setSelectedTimeIds((prev) => {
      const next = prev.includes(entry.entryId)
        ? prev.filter((id) => id !== entry.entryId)
        : [...prev, entry.entryId];
      const sum = approvedUnbilledForCase
        .filter((t) => next.includes(t.entryId))
        .reduce((acc, t) => acc + Number(t.billableAmount), 0);
      if (sum > 0) setInvAmount(String(sum.toFixed(2)));
      return next;
    });
  };

  const handleCreateInvoice = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice(null);
    try {
      const matchedAgreement = agreements.find((a) => a.caseId === invCaseId);
      await api.createInvoice({
        caseId: invCaseId,
        agreementId: matchedAgreement?.agreementId ?? null,
        invoiceNo: invNo.trim(),
        totalAmount: parseFloat(invAmount),
        dueDate: invDueDate,
        timeEntryIds: selectedTimeIds.length > 0 ? selectedTimeIds : undefined,
      });
      setNotice({
        type: 'ok',
        text: `应收账单 ${invNo} 已开具${selectedTimeIds.length > 0 ? `，并自动将 ${selectedTimeIds.length} 条工时置为 BILLED` : ''}。`,
      });
      setInvModalOpen(false);
      setSelectedTimeIds([]);
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '开具账单失败',
      });
    }
  };

  // ECharts options for Partner KPI Dashboard
  const revenueOption = useMemo<echarts.EChartsOption>(() => {
    const rows = kpi?.lawyerSummaries ?? [];
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 56, right: 20, top: 28, bottom: 58 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => `${r.lawyerName}\n(${r.department})`),
        axisLabel: { fontSize: 11, color: '#334863', interval: 0, lineHeight: 15 },
      },
      yAxis: {
        type: 'value',
        axisLabel: {
          fontSize: 10,
          color: '#64748B',
          formatter: (v: number) => `¥${(v / 10000).toFixed(0)}w`,
        },
      },
      series: [
        {
          name: '合同总额',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: { color: '#0F1D32', borderRadius: [4, 4, 0, 0] },
          data: rows.map((r) => Number(r.totalContractAmount)),
        },
        {
          name: '已开票额',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: { color: '#B58428', borderRadius: [4, 4, 0, 0] },
          data: rows.map((r) => Number(r.totalInvoicedAmount)),
        },
        {
          name: '已回款额',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: { color: '#0F766E', borderRadius: [4, 4, 0, 0] },
          data: rows.map((r) => Number(r.totalPaidAmount)),
        },
      ],
    };
  }, [kpi]);

  const efficiencyOption = useMemo<echarts.EChartsOption>(() => {
    const rows = kpi?.lawyerSummaries ?? [];
    return {
      tooltip: { trigger: 'axis' },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 48, right: 48, top: 38, bottom: 44 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.lawyerName),
        axisLabel: { fontSize: 11, color: '#334863', interval: 0 },
      },
      yAxis: [
        { type: 'value', name: '工时(h)', axisLabel: { fontSize: 10, color: '#64748B' } },
        {
          type: 'value',
          name: '回款率(%)',
          max: 100,
          axisLabel: { fontSize: 10, color: '#64748B', formatter: '{value}%' },
        },
      ],
      series: [
        {
          name: '可计费工时',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { color: '#334863', borderRadius: [4, 4, 0, 0] },
          data: rows.map((r) => Number(r.totalBillableHours)),
        },
        {
          name: '回款率',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#B58428' },
          lineStyle: { width: 2.5 },
          data: rows.map((r) => Number(r.collectionRatePct)),
        },
      ],
    };
  }, [kpi]);

  const realtimeInvoiced = Number(kpi?.realtimeTotals.realtimeInvoicedAmount ?? 0);
  const realtimePaid = Number(kpi?.realtimeTotals.realtimePaidAmount ?? 0);
  const realtimeRate = realtimeInvoiced > 0 ? (realtimePaid / realtimeInvoiced) * 100 : 0;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Badge variant="navy">模块 3 · PL/pgSQL 核销/红冲 + 无锁物化视图</Badge>
            <Badge variant="crimson">payment_ledger 触发器禁改删</Badge>
          </div>
          <h1 className="mt-1.5 font-legal text-2xl font-bold text-[#0F1D32]">
            工时计费、不可变红冲账务与合伙人 KPI 看板
          </h1>
          <p className="mt-0.5 text-xs text-[#52657E]">
            工时自动锁定历史费率快照；收款经 <code className="font-data">FOR UPDATE</code> 行锁 + 幂等键防超核；错账严格走负向红冲凭证保留完整审计链。
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Button variant="outline" onClick={() => setTimeModalOpen(true)}>
            <Clock className="h-3.5 w-3.5" />
            登记工时
          </Button>
          <Button
            variant="default"
            onClick={() => {
              setInvNo(`INV-2026-${Math.floor(1000 + Math.random() * 9000)}`);
              setSelectedTimeIds([]);
              setInvModalOpen(true);
            }}
          >
            <Plus className="h-3.5 w-3.5" />
            开具应收账单
          </Button>
          <Button variant="ghost" onClick={loadAll} disabled={loading}>
            <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} />
          </Button>
        </div>
      </div>

      {/* Executive Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <Card className="p-3.5">
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>全所实时应收开票额</span>
            <Receipt className="h-4 w-4 text-[#0F1D32]" />
          </div>
          <div className="mt-1.5 font-data text-xl font-bold text-[#0F1D32]">
            {formatCurrency(realtimeInvoiced)}
          </div>
          <div className="mt-0.5 text-[11px] text-[#64748B]">
            有效账单 {kpi?.realtimeTotals.activeInvoiceCount ?? invoices.length} 笔
          </div>
        </Card>

        <Card className="p-3.5">
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>全所实时核销回款额</span>
            <Wallet className="h-4 w-4 text-[#0F766E]" />
          </div>
          <div className="mt-1.5 font-data text-xl font-bold text-[#0F766E]">
            {formatCurrency(realtimePaid)}
          </div>
          <div className="mt-0.5 text-[11px] text-[#64748B]">
            实时回款率 {realtimeRate.toFixed(1)}%
          </div>
        </Card>

        <Card className="p-3.5">
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>不可变流水凭证数</span>
            <Lock className="h-4 w-4 text-[#B58428]" />
          </div>
          <div className="mt-1.5 font-data text-xl font-bold text-[#0F1D32]">
            {ledger.length} 笔
          </div>
          <div className="mt-0.5 text-[11px] text-[#64748B]">
            含红冲冲正 {ledger.filter((l) => l.entryType === 'REVERSAL_RED_INK').length} 笔
          </div>
        </Card>

        <Card className="p-3.5">
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>已登记可计费工时</span>
            <Clock className="h-4 w-4 text-[#334863]" />
          </div>
          <div className="mt-1.5 font-data text-xl font-bold text-[#0F1D32]">
            {timeEntries.reduce((acc, t) => acc + Number(t.billableHours), 0).toFixed(2)} h
          </div>
          <div className="mt-0.5 text-[11px] text-[#64748B]">
            估价 {formatCurrency(timeEntries.reduce((acc, t) => acc + Number(t.billableAmount), 0))}
          </div>
        </Card>
      </div>

      {notice && (
        <div
          className={cn(
            'flex items-center justify-between rounded-lg border px-4 py-2.5 text-xs',
            notice.type === 'ok'
              ? 'border-[#99F6E4] bg-[#F0FDFA] text-[#0F766E]'
              : 'border-[#FECACA] bg-[#FEF2F2] text-[#B91C1C]',
          )}
        >
          <span className="flex items-center gap-2">
            {notice.type === 'ok' ? (
              <CheckCircle2 className="h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="h-4 w-4 shrink-0" />
            )}
            {notice.text}
          </span>
          <button
            type="button"
            onClick={() => setNotice(null)}
            className="underline text-[11px] cursor-pointer"
          >
            关闭
          </button>
        </div>
      )}

      {/* Navigation Tabs */}
      <Card>
        <CardHeader className="flex-wrap">
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                ['invoices', Receipt, `应收账单与核销 (${invoices.length})`],
                ['ledger', RotateCcw, `不可变流水与红冲 (${ledger.length})`],
                ['time', Clock, `工时台账 (${timeEntries.length})`],
                ['kpi', BarChart3, '合伙人无锁物化视图 KPI'],
              ] as const
            ).map(([key, Icon, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition-colors cursor-pointer',
                  tab === key
                    ? 'bg-[#0F1D32] text-white'
                    : 'text-[#52657E] hover:bg-[#EEF2F7] hover:text-[#0F1D32]',
                )}
              >
                <Icon className="h-3.5 w-3.5" />
                {label}
              </button>
            ))}
          </div>
          {kpi && (
            <span className="font-data text-[10px] text-[#64748B]">
              MV Source: {kpi.dataSource}
            </span>
          )}
        </CardHeader>

        {/* Tab: Invoices & Payment Allocation */}
        {tab === 'invoices' && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">账单号</th>
                  <th className="px-4 py-2.5 font-medium">关联案件</th>
                  <th className="px-4 py-2.5 font-medium text-right">应收总额</th>
                  <th className="px-4 py-2.5 font-medium text-right">已核销实收</th>
                  <th className="px-4 py-2.5 font-medium text-right">待收余额</th>
                  <th className="px-4 py-2.5 font-medium">回款进度 / 状态</th>
                  <th className="px-4 py-2.5 font-medium text-right">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F7]">
                {invoices.map((inv) => {
                  const pct =
                    inv.totalAmount > 0
                      ? Math.min(100, (Number(inv.paidAmount) / Number(inv.totalAmount)) * 100)
                      : 0;
                  return (
                    <tr key={inv.invoiceId} className="hover:bg-[#F8FAFC]">
                      <td className="px-4 py-3 font-data font-semibold text-[#0F1D32]">
                        {inv.invoiceNo}
                        <div className="text-[10px] font-normal text-[#64748B]">
                          到期 {formatDate(inv.dueDate)}
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <div className="font-medium text-[#0F1D32]">{inv.caseTitle}</div>
                        <div className="font-data text-[10px] text-[#64748B]">{inv.caseNo}</div>
                      </td>
                      <td className="px-4 py-3 text-right font-data font-medium">
                        {formatCurrency(inv.totalAmount)}
                      </td>
                      <td className="px-4 py-3 text-right font-data font-semibold text-[#0F766E]">
                        {formatCurrency(inv.paidAmount)}
                      </td>
                      <td className="px-4 py-3 text-right font-data font-semibold text-[#B58428]">
                        {formatCurrency(inv.remainingAmount)}
                      </td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <Badge
                            variant={
                              inv.status === 'PAID'
                                ? 'jade'
                                : inv.status === 'PARTIAL_PAID'
                                  ? 'brass'
                                  : 'default'
                            }
                          >
                            {inv.status}
                          </Badge>
                          <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#E2E8F0]">
                            <div
                              className="h-full bg-[#0F766E] transition-all"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <Button
                          size="sm"
                          variant={inv.remainingAmount > 0 ? 'default' : 'outline'}
                          onClick={() => openAllocModal(inv)}
                        >
                          <Wallet className="h-3.5 w-3.5" />
                          收款核销
                        </Button>
                      </td>
                    </tr>
                  );
                })}
                {invoices.length === 0 && (
                  <tr>
                    <td colSpan={7} className="px-4 py-8 text-center text-[#64748B]">
                      当前可见案件暂无应收账单
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab: Immutable Ledger & Red-Ink Reversal */}
        {tab === 'ledger' && (
          <div>
            <div className="border-b border-[#E8EDF3] bg-[#FBF7EE] px-4 py-2.5 text-xs text-[#8A6116] flex items-center gap-2">
              <Lock className="h-3.5 w-3.5 shrink-0" />
              <span>
                <strong>审计不可篡改红线</strong>：`payment_ledger` 已在 PostgreSQL 回收 `lexvault_app` 的 `UPDATE/DELETE` 权限并挂载 `trg_payment_ledger_immutable` 触发器；任何错账只能通过 `sp_reverse_payment()` 生成负向红冲凭证。
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                  <tr>
                    <th className="px-4 py-2.5 font-medium">入账时间</th>
                    <th className="px-4 py-2.5 font-medium">凭证类型</th>
                    <th className="px-4 py-2.5 font-medium">账单号 / 幂等键</th>
                    <th className="px-4 py-2.5 font-medium text-right">金额 (CNY)</th>
                    <th className="px-4 py-2.5 font-medium">备注 / 冲正溯源</th>
                    <th className="px-4 py-2.5 font-medium text-right">操作</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {ledger.map((row) => {
                    const isRedInk = row.entryType === 'REVERSAL_RED_INK';
                    const alreadyReversed = reversedOriginIds.has(row.ledgerId);
                    return (
                      <tr
                        key={row.ledgerId}
                        className={cn(isRedInk ? 'bg-[#FEF2F2]/60' : 'hover:bg-[#F8FAFC]')}
                      >
                        <td className="px-4 py-2.5 font-data text-[11px] text-[#52657E]">
                          {formatDateTime(row.receivedAt)}
                        </td>
                        <td className="px-4 py-2.5">
                          <Badge variant={isRedInk ? 'crimson' : 'jade'}>
                            {isRedInk ? '红冲凭证 RED_INK' : '实收凭证 RECEIPT'}
                          </Badge>
                        </td>
                        <td className="px-4 py-2.5 font-data text-[11px]">
                          <div className="font-semibold text-[#0F1D32]">{row.invoiceNo || '—'}</div>
                          <div className="text-[10px] text-[#64748B]">{row.idempotencyKey}</div>
                        </td>
                        <td
                          className={cn(
                            'px-4 py-2.5 text-right font-data font-bold',
                            isRedInk ? 'text-[#B91C1C]' : 'text-[#0F766E]',
                          )}
                        >
                          {isRedInk ? '' : '+'}
                          {formatCurrency(row.amount)}
                        </td>
                        <td className="px-4 py-2.5 text-[11px] text-[#334863]">
                          <div>{row.remark || '—'}</div>
                          <div className="font-data text-[10px] text-[#64748B]">
                            经办：{row.operatorName}
                            {row.refLedgerId && ` · 冲正原凭证 #${shortId(row.refLedgerId)}`}
                          </div>
                        </td>
                        <td className="px-4 py-2.5 text-right">
                          {!isRedInk && !alreadyReversed ? (
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={() => setReverseRow(row)}
                            >
                              <RotateCcw className="h-3 w-3" />
                              错账红冲
                            </Button>
                          ) : alreadyReversed ? (
                            <Badge variant="outline">已红冲冲正</Badge>
                          ) : (
                            <Badge variant="crimson">不可再改</Badge>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                  {ledger.length === 0 && (
                    <tr>
                      <td colSpan={6} className="px-4 py-8 text-center text-[#64748B]">
                        尚无收款流水，请在「应收账单与核销」页签执行一次收款核销后体验不可变红冲。
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Tab: Time Entries */}
        {tab === 'time' && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                <tr>
                  <th className="px-4 py-2.5 font-medium">工作日期</th>
                  <th className="px-4 py-2.5 font-medium">执业律师</th>
                  <th className="px-4 py-2.5 font-medium">工作摘要</th>
                  <th className="px-4 py-2.5 font-medium text-right">工时</th>
                  <th className="px-4 py-2.5 font-medium text-right">费率快照</th>
                  <th className="px-4 py-2.5 font-medium text-right">计费金额</th>
                  <th className="px-4 py-2.5 font-medium">状态 / 溯源</th>
                  <th className="px-4 py-2.5 font-medium text-right">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F7]">
                {timeEntries.map((entry) => (
                  <tr key={entry.entryId} className="hover:bg-[#F8FAFC]">
                    <td className="px-4 py-2.5 font-data text-[11px] text-[#52657E]">
                      {formatDate(entry.workDate)}
                    </td>
                    <td className="px-4 py-2.5 font-medium">{entry.lawyerName}</td>
                    <td className="px-4 py-2.5 max-w-md text-[#334863]">{entry.description}</td>
                    <td className="px-4 py-2.5 text-right font-data font-semibold">
                      {Number(entry.billableHours).toFixed(2)} h
                    </td>
                    <td className="px-4 py-2.5 text-right font-data text-[#52657E]">
                      {formatCurrency(entry.rateSnapshot)}/h
                    </td>
                    <td className="px-4 py-2.5 text-right font-data font-semibold text-[#0F1D32]">
                      {formatCurrency(entry.billableAmount)}
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex flex-wrap items-center gap-1">
                        <Badge
                          variant={
                            entry.approvalStatus === 'BILLED'
                              ? 'jade'
                              : entry.approvalStatus === 'APPROVED'
                                ? 'navy'
                                : 'amber'
                          }
                        >
                          {entry.approvalStatus}
                        </Badge>
                        {entry.sourceProposalId && (
                          <Badge variant="brass" title={`HITL Proposal ${entry.sourceProposalId}`}>
                            <Sparkles className="h-2.5 w-2.5" />
                            AI HITL
                          </Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      {(entry.approvalStatus === 'SUBMITTED' || entry.approvalStatus === 'DRAFT') && (
                        <Button
                          size="sm"
                          variant="emerald"
                          onClick={() => handleApproveTime(entry.entryId)}
                        >
                          审批通过
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Tab: Materialized View KPI Dashboard */}
        {tab === 'kpi' && (
          <CardContent className="space-y-4">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-lg border border-[#E8EDF3] bg-[#F8FAFC] p-3.5">
                <div className="mb-2 flex items-center justify-between">
                  <h4 className="text-xs font-semibold text-[#0F1D32]">
                    各律师合同创收 / 已开票 / 已回款对比
                  </h4>
                  <Badge variant="outline">mv_firm_kpi_summary</Badge>
                </div>
                <EChart option={revenueOption} height={260} />
              </div>

              <div className="rounded-lg border border-[#E8EDF3] bg-[#F8FAFC] p-3.5">
                <div className="mb-2 flex items-center justify-between">
                  <h4 className="text-xs font-semibold text-[#0F1D32]">
                    可计费工时与回款率趋势
                  </h4>
                  <Badge variant="brass">无锁 CONCURRENTLY 刷新</Badge>
                </div>
                <EChart option={efficiencyOption} height={260} />
              </div>
            </div>

            <div className="overflow-x-auto rounded-lg border border-[#E8EDF3]">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F8FAFC] text-[11px] text-[#52657E] border-b border-[#E8EDF3]">
                  <tr>
                    <th className="px-4 py-2 font-medium">律师 / 部门</th>
                    <th className="px-4 py-2 font-medium text-right">在办案</th>
                    <th className="px-4 py-2 font-medium text-right">合同总额</th>
                    <th className="px-4 py-2 font-medium text-right">已开票额</th>
                    <th className="px-4 py-2 font-medium text-right">已回款额</th>
                    <th className="px-4 py-2 font-medium text-right">回款率</th>
                    <th className="px-4 py-2 font-medium text-right">可计费工时</th>
                    <th className="px-4 py-2 font-medium text-right">AI 调用 / 缓存命中</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {(kpi?.lawyerSummaries ?? []).map((row) => (
                    <tr key={row.lawyerId}>
                      <td className="px-4 py-2.5">
                        <span className="font-semibold text-[#0F1D32]">{row.lawyerName}</span>
                        <span className="ml-1.5 text-[11px] text-[#64748B]">{row.department}</span>
                      </td>
                      <td className="px-4 py-2.5 text-right font-data">{row.totalCases}</td>
                      <td className="px-4 py-2.5 text-right font-data">
                        {formatCurrency(row.totalContractAmount)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-data">
                        {formatCurrency(row.totalInvoicedAmount)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-data font-semibold text-[#0F766E]">
                        {formatCurrency(row.totalPaidAmount)}
                      </td>
                      <td className="px-4 py-2.5 text-right font-data">
                        {Number(row.collectionRatePct).toFixed(1)}%
                      </td>
                      <td className="px-4 py-2.5 text-right font-data">
                        {Number(row.totalBillableHours).toFixed(2)} h
                      </td>
                      <td className="px-4 py-2.5 text-right font-data text-[#52657E]">
                        {row.totalAiCalls} 次 / {row.aiCacheHits} 命中
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </CardContent>
        )}
      </Card>

      {/* Allocate Payment Modal */}
      <Modal
        open={Boolean(allocInvoice)}
        onClose={() => setAllocInvoice(null)}
        title={`收款核销 · ${allocInvoice?.invoiceNo ?? ''}`}
        subtitle="调用 PL/pgSQL sp_allocate_payment()：SELECT ... FOR UPDATE 行锁 + 唯一幂等键防并发超核"
      >
        {allocInvoice && (
          <form onSubmit={handleAllocatePayment} className="space-y-3">
            <div className="rounded-lg bg-[#F8FAFC] border border-[#DCE2EA] p-3 text-xs grid grid-cols-3 gap-2">
              <div>
                <div className="text-[#64748B]">账单总额</div>
                <div className="font-data font-semibold">{formatCurrency(allocInvoice.totalAmount)}</div>
              </div>
              <div>
                <div className="text-[#64748B]">已核销</div>
                <div className="font-data font-semibold text-[#0F766E]">
                  {formatCurrency(allocInvoice.paidAmount)}
                </div>
              </div>
              <div>
                <div className="text-[#64748B]">剩余待收</div>
                <div className="font-data font-semibold text-[#B58428]">
                  {formatCurrency(allocInvoice.remainingAmount)}
                </div>
              </div>
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between">
                <label className="text-xs font-medium text-[#334863]">本次核销金额 (CNY)</label>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => setAllocAmount(String(allocInvoice.remainingAmount || 10000))}
                    className="text-[11px] text-[#0F766E] underline cursor-pointer"
                  >
                    全额结清
                  </button>
                  <button
                    type="button"
                    onClick={() => setAllocAmount(String(Number(allocInvoice.remainingAmount) + 50000))}
                    className="text-[11px] text-[#B91C1C] underline cursor-pointer"
                  >
                    模拟超额核销(409)
                  </button>
                </div>
              </div>
              <Input
                type="number"
                step="0.01"
                min="0.01"
                value={allocAmount}
                onChange={(e) => setAllocAmount(e.target.value)}
                required
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">
                银行回单幂等键 (idempotency_key)
              </label>
              <Input
                value={allocIdempKey}
                onChange={(e) => setAllocIdempKey(e.target.value)}
                required
              />
            </div>

            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">核销备注</label>
              <Input value={allocRemark} onChange={(e) => setAllocRemark(e.target.value)} />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setAllocInvoice(null)}>
                取消
              </Button>
              <Button type="submit" disabled={submittingAlloc}>
                {submittingAlloc ? '执行存储过程核销...' : '确认核销入账'}
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Red-Ink Reversal Modal */}
      <Modal
        open={Boolean(reverseRow)}
        onClose={() => setReverseRow(null)}
        title="执行不可变财务红冲（REVERSAL_RED_INK）"
        subtitle="原收款凭证将永久保留；数据库原子生成等额负向红冲流水并回退账单余额"
      >
        {reverseRow && (
          <form onSubmit={handleReversePayment} className="space-y-3">
            <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#991B1B] space-y-1">
              <div>原凭证号：<span className="font-data">{reverseRow.ledgerId}</span></div>
              <div>关联账单：<span className="font-data font-semibold">{reverseRow.invoiceNo}</span></div>
              <div>
                拟冲正金额：<span className="font-data font-bold">-{formatCurrency(reverseRow.amount)}</span>
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">红冲审计原因（必填）</label>
              <Textarea
                rows={3}
                value={reverseReason}
                onChange={(e) => setReverseReason(e.target.value)}
                required
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" variant="outline" onClick={() => setReverseRow(null)}>
                取消
              </Button>
              <Button type="submit" variant="destructive" disabled={submittingReverse}>
                <RotateCcw className="h-3.5 w-3.5" />
                {submittingReverse ? '正在生成红冲凭证...' : '确认执行红冲'}
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* New Time Entry Modal */}
      <Modal
        open={timeModalOpen}
        onClose={() => setTimeModalOpen(false)}
        title="登记律师可计费工时"
        subtitle="入库自动从 lawyers.hourly_rate 快照费率至 rate_snapshot，防止未来调薪污染历史账单"
      >
        <form onSubmit={handleCreateTimeEntry} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">所属案件</label>
            <Select value={timeCaseId} onChange={(e) => setTimeCaseId(e.target.value)}>
              {cases.map((c) => (
                <option key={c.caseId} value={c.caseId}>
                  {c.caseNo} · {c.title}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">工作日期</label>
              <Input
                type="date"
                value={timeDate}
                onChange={(e) => setTimeDate(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">可计费小时</label>
              <Input
                type="number"
                step="0.25"
                min="0.1"
                max="24"
                value={timeHours}
                onChange={(e) => setTimeHours(e.target.value)}
                required
              />
            </div>
          </div>
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">工作内容摘要</label>
            <Textarea
              rows={3}
              value={timeDesc}
              onChange={(e) => setTimeDesc(e.target.value)}
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setTimeModalOpen(false)}>
              取消
            </Button>
            <Button type="submit">保存工时</Button>
          </div>
        </form>
      </Modal>

      {/* New Invoice Modal */}
      <Modal
        open={invModalOpen}
        onClose={() => setInvModalOpen(false)}
        title="开具应收账单 (fee_invoices)"
        subtitle="可选勾选已审批工时，同事务自动将关联工时标记为 BILLED"
      >
        <form onSubmit={handleCreateInvoice} className="space-y-3">
          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">所属案件</label>
            <Select
              value={invCaseId}
              onChange={(e) => {
                setInvCaseId(e.target.value);
                setSelectedTimeIds([]);
              }}
            >
              {cases.map((c) => (
                <option key={c.caseId} value={c.caseId}>
                  {c.caseNo} · {c.title}
                </option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">账单编号</label>
              <Input value={invNo} onChange={(e) => setInvNo(e.target.value)} required />
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-[#334863]">到期日</label>
              <Input
                type="date"
                value={invDueDate}
                onChange={(e) => setInvDueDate(e.target.value)}
                required
              />
            </div>
          </div>

          {approvedUnbilledForCase.length > 0 && (
            <div className="rounded-lg border border-[#DCE2EA] bg-[#F8FAFC] p-2.5 space-y-1.5">
              <div className="flex items-center gap-1.5 text-[11px] font-semibold text-[#334863]">
                <FileSpreadsheet className="h-3.5 w-3.5 text-[#B58428]" />
                勾选关联已审批工时（点击自动汇总金额）：
              </div>
              {approvedUnbilledForCase.map((t) => (
                <label
                  key={t.entryId}
                  className="flex items-center justify-between gap-2 text-[11px] cursor-pointer"
                >
                  <span className="flex items-center gap-1.5 truncate">
                    <input
                      type="checkbox"
                      checked={selectedTimeIds.includes(t.entryId)}
                      onChange={() => toggleTimeSelection(t)}
                      className="accent-[#0F1D32]"
                    />
                    <span className="truncate">{t.description}</span>
                  </span>
                  <span className="font-data shrink-0">{formatCurrency(t.billableAmount)}</span>
                </label>
              ))}
            </div>
          )}

          <div>
            <label className="mb-1 block text-xs font-medium text-[#334863]">开票总额 (CNY)</label>
            <Input
              type="number"
              step="0.01"
              min="0.01"
              value={invAmount}
              onChange={(e) => setInvAmount(e.target.value)}
              required
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setInvModalOpen(false)}>
              取消
            </Button>
            <Button type="submit">确认开票</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
