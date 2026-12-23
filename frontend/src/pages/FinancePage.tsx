import React, { useCallback, useEffect, useMemo, useState } from 'react';
import type * as echarts from 'echarts';
import {
  AlertCircle,
  BarChart3,
  CheckCircle2,
  Clock,
  Lock,
  Receipt,
  RefreshCw,
  RotateCcw,
  Sparkles,
  Wallet,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { useAuth } from '@/context/AuthContext';
import { DEFENSE_GUIDES, type ModuleKey } from '@/lib/defenseConfig';
import { EChart } from '@/components/EChart';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  DefenseGuideStrip,
  Input,
  Modal,
  PageHero,
  SubTabs,
  Textarea,
} from '@/components/ui/primitives';
import { cn, formatCurrency, formatDate, formatDateTime, shortId } from '@/lib/utils';
import type {
  InvoiceResponse,
  KpiDashboardResponse,
  PaymentLedgerRow,
  TimeEntryResponse,
} from '@/types/api';

const ROW_BADGE_COLORS = [
  'bg-[#635BFF] text-white',
  'bg-[#EC4899] text-white',
  'bg-[#F59E0B] text-white',
  'bg-[#0E7C66] text-white',
  'bg-[#3B82F6] text-white',
];

export function FinancePage({ onNavigate }: { onNavigate: (next: ModuleKey) => void }) {
  const { sessionEpoch } = useAuth();
  const [tab, setTab] = useState<'invoices' | 'ledger' | 'time' | 'kpi'>('invoices');
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<{ type: 'ok' | 'err'; text: string } | null>(null);

  const [timeEntries, setTimeEntries] = useState<TimeEntryResponse[]>([]);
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

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [tList, iList, lList, kData] = await Promise.all([
        api.listTimeEntries(),
        api.listInvoices(),
        api.listLedger(),
        api.getKpiSummary(),
      ]);
      setTimeEntries(tList);
      setInvoices(iList);
      setLedger(lList);
      setKpi(kData);
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '加载财务与经营 KPI 数据失败',
      });
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setNotice(null);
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
          : `收款核销成功：账单状态更新为 ${res.invoiceStatus}，累计实收 ${formatCurrency(res.newPaidAmount)}`,
      });
      setAllocInvoice(null);
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? `[${err.code}] ${err.message}` : '收款核销失败',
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
        text: `红冲凭证已生成：原收款流水永久保留，账单实收已回退至 ${formatCurrency(res.newPaidAmount)} (${res.invoiceStatus})`,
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

  const handleApproveTime = async (entryId: string) => {
    try {
      await api.approveTimeEntry(entryId);
      setNotice({ type: 'ok', text: '工时已审批通过。' });
      await loadAll();
    } catch (err) {
      setNotice({
        type: 'err',
        text: err instanceof ApiError ? err.message : '工时审批失败',
      });
    }
  };

  const revenueOption = useMemo<echarts.EChartsOption>(() => {
    const rows = kpi?.lawyerSummaries ?? [];
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 12, color: '#425466' } },
      grid: { left: 56, right: 20, top: 28, bottom: 58 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => `${r.lawyerName}\n(${r.department})`),
        axisLabel: { fontSize: 11.5, color: '#425466', interval: 0, lineHeight: 16 },
      },
      yAxis: {
        type: 'value',
        axisLabel: {
          fontSize: 11,
          color: '#697386',
          formatter: (v: number) => `¥${(v / 10000).toFixed(0)}w`,
        },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '合同总额',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: { color: '#0A2540', borderRadius: [5, 5, 0, 0] },
          data: rows.map((r) => Number(r.totalContractAmount)),
        },
        {
          name: '已开票额',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: { color: '#5469D4', borderRadius: [5, 5, 0, 0] },
          data: rows.map((r) => Number(r.totalInvoicedAmount)),
        },
        {
          name: '已回款额',
          type: 'bar',
          barMaxWidth: 26,
          itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] },
          data: rows.map((r) => Number(r.totalPaidAmount)),
        },
      ],
    };
  }, [kpi]);

  const efficiencyOption = useMemo<echarts.EChartsOption>(() => {
    const rows = kpi?.lawyerSummaries ?? [];
    return {
      tooltip: { trigger: 'axis' },
      legend: { bottom: 0, textStyle: { fontSize: 12, color: '#425466' } },
      grid: { left: 48, right: 48, top: 36, bottom: 44 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.lawyerName),
        axisLabel: { fontSize: 11.5, color: '#425466', interval: 0 },
      },
      yAxis: [
        {
          type: 'value',
          name: '工时(h)',
          axisLabel: { fontSize: 11, color: '#697386' },
          splitLine: { lineStyle: { color: '#EEF2F6' } },
        },
        {
          type: 'value',
          name: '回款率(%)',
          max: 100,
          axisLabel: { fontSize: 11, color: '#697386', formatter: '{value}%' },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: '可计费工时',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { color: '#5469D4', borderRadius: [5, 5, 0, 0] },
          data: rows.map((r) => Number(r.totalBillableHours)),
        },
        {
          name: '回款率',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#B47B2B' },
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
    <div className="space-y-6">
      <PageHero
        eyebrow="工时计费与财务合规"
        title="不可变红冲账务与合伙人经营看板"
        description="收款核销由 PostgreSQL 行级排他锁与唯一幂等键防止并发超核；错账严格生成负向红冲凭证保留完整审计链；合伙人看板直读无锁物化视图。"
        actions={
          <Button variant="outline" onClick={loadAll} disabled={loading}>
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />
            刷新账务
          </Button>
        }
      />

      <DefenseGuideStrip
        summary={DEFENSE_GUIDES.finance.summary}
        steps={DEFENSE_GUIDES.finance.steps}
        nextStepLabel={DEFENSE_GUIDES.finance.nextModule?.label}
        onNextStep={
          DEFENSE_GUIDES.finance.nextModule
            ? () => onNavigate(DEFENSE_GUIDES.finance.nextModule!.key)
            : undefined
        }
      />

      {/* Executive Summary Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <Card className="p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>全所实时应收开票额</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EEF2FF] text-[#4F46E5]">
              <Receipt className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 font-data text-2xl font-bold text-[#0A2540]">
            {formatCurrency(realtimeInvoiced)}
          </div>
          <div className="mt-1.5 text-xs text-[#697386]">
            有效账单 {kpi?.realtimeTotals.activeInvoiceCount ?? invoices.length} 笔
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>全所实时核销回款额</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#ECFDF5] text-[#0E7C66]">
              <Wallet className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 font-data text-2xl font-bold text-[#0E7C66]">
            {formatCurrency(realtimePaid)}
          </div>
          <div className="mt-1.5 text-xs text-[#697386]">实时回款率 {realtimeRate.toFixed(1)}%</div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>不可变流水凭证数</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#FDF6E7] text-[#9A6B21]">
              <Lock className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 font-data text-2xl font-bold text-[#0A2540]">{ledger.length} 笔</div>
          <div className="mt-1.5 text-xs text-[#697386]">
            含红冲冲正 {ledger.filter((l) => l.entryType === 'REVERSAL_RED_INK').length} 笔
          </div>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>已登记可计费工时</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#F1F5F9] text-[#425466]">
              <Clock className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-3 font-data text-2xl font-bold text-[#0A2540]">
            {timeEntries.reduce((acc, t) => acc + Number(t.billableHours), 0).toFixed(2)} h
          </div>
          <div className="mt-1.5 text-xs text-[#697386]">
            折合估价{' '}
            {formatCurrency(timeEntries.reduce((acc, t) => acc + Number(t.billableAmount), 0))}
          </div>
        </Card>
      </div>

      {notice && (
        <div
          className={cn(
            'flex items-center justify-between rounded-xl border px-5 py-3.5 text-sm',
            notice.type === 'ok'
              ? 'border-[#A7F3D0] bg-[#ECFDF5] text-[#0E7C66]'
              : 'border-[#FECACA] bg-[#FEF2F2] text-[#C81E1E]',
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
            className="underline text-xs font-medium cursor-pointer"
          >
            关闭
          </button>
        </div>
      )}

      {/* Main Finance Workspace Tabs */}
      <Card className="overflow-hidden">
        <CardHeader className="flex-wrap gap-3">
          <SubTabs
            value={tab}
            onChange={setTab}
            items={[
              { id: 'invoices', label: '应收账单与核销', icon: Receipt, badge: invoices.length },
              { id: 'ledger', label: '不可变流水与红冲', icon: RotateCcw, badge: ledger.length },
              { id: 'time', label: '律师工时台账', icon: Clock, badge: timeEntries.length },
              { id: 'kpi', label: '合伙人经营 KPI', icon: BarChart3 },
            ]}
          />
          {kpi && (
            <span className="font-data text-xs text-[#8792A2]">数据视图：{kpi.dataSource}</span>
          )}
        </CardHeader>

        {tab === 'invoices' && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                <tr>
                  <th className="px-6 py-3.5 font-medium">账单号 / 到期日</th>
                  <th className="px-6 py-3.5 font-medium">关联案件</th>
                  <th className="px-6 py-3.5 font-medium text-right">应收总额</th>
                  <th className="px-6 py-3.5 font-medium text-right">已核销实收</th>
                  <th className="px-6 py-3.5 font-medium text-right">待收余额</th>
                  <th className="px-6 py-3.5 font-medium">回款进度</th>
                  <th className="px-6 py-3.5 font-medium text-right">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F6]">
                {invoices.map((inv, idx) => {
                  const pct =
                    inv.totalAmount > 0
                      ? Math.min(100, (Number(inv.paidAmount) / Number(inv.totalAmount)) * 100)
                      : 0;
                  return (
                    <tr key={inv.invoiceId} className="hover:bg-[#F9FBFD]">
                      <td className="px-6 py-4 font-data font-semibold text-[#0A2540]">
                        <div className="flex items-center gap-3">
                          <span
                            className={cn(
                              'flex h-7 w-7 shrink-0 items-center justify-center rounded-full font-sans text-xs font-bold',
                              ROW_BADGE_COLORS[idx % ROW_BADGE_COLORS.length],
                            )}
                          >
                            {(inv.caseTitle || inv.invoiceNo).slice(0, 1)}
                          </span>
                          <div>
                            <div>{inv.invoiceNo}</div>
                            <div className="mt-0.5 text-[11px] font-normal text-[#8792A2]">
                              到期 {formatDate(inv.dueDate)}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <div className="font-medium text-[#0A2540]">{inv.caseTitle}</div>
                        <div className="mt-0.5 font-data text-[11px] text-[#8792A2]">
                          {inv.caseNo}
                        </div>
                      </td>
                      <td className="px-6 py-4 text-right font-data font-medium text-[#0A2540]">
                        {formatCurrency(inv.totalAmount)}
                      </td>
                      <td className="px-6 py-4 text-right font-data font-semibold text-[#0E7C66]">
                        {formatCurrency(inv.paidAmount)}
                      </td>
                      <td className="px-6 py-4 text-right font-data font-semibold text-[#9A6B21]">
                        {formatCurrency(inv.remainingAmount)}
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-2.5">
                          <Badge
                            variant={
                              inv.status === 'PAID'
                                ? 'jade'
                                : inv.status === 'PARTIAL_PAID'
                                  ? 'brass'
                                  : 'default'
                            }
                          >
                            {inv.status === 'PAID'
                              ? '已结清'
                              : inv.status === 'PARTIAL_PAID'
                                ? '部分回款'
                                : '待收款'}
                          </Badge>
                          <div className="h-1.5 w-20 overflow-hidden rounded-full bg-[#E3E8EE]">
                            <div
                              className="h-full bg-[#0E7C66] transition-all"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4 text-right">
                        <Button
                          size="sm"
                          variant={inv.remainingAmount > 0 ? 'brand' : 'outline'}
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
                    <td colSpan={7} className="px-6 py-12 text-center text-sm text-[#697386]">
                      当前可见案件暂无应收账单
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'ledger' && (
          <div>
            <div className="border-b border-[#EEF2F6] bg-[#FDF9F0] px-6 py-3.5 text-xs leading-relaxed text-[#9A6B21] flex items-center gap-2.5">
              <Lock className="h-4 w-4 shrink-0" />
              <span>
                <strong>审计不可篡改机制：</strong>
                数据库已通过权限回收与触发器双重禁止对收款流水执行修改或删除；若发生错账，必须通过规范的负向红冲凭证予以冲正留痕。
              </span>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                  <tr>
                    <th className="px-6 py-3.5 font-medium">入账时间</th>
                    <th className="px-6 py-3.5 font-medium">凭证类型</th>
                    <th className="px-6 py-3.5 font-medium">账单号 / 幂等键</th>
                    <th className="px-6 py-3.5 font-medium text-right">金额 (CNY)</th>
                    <th className="px-6 py-3.5 font-medium">备注与溯源</th>
                    <th className="px-6 py-3.5 font-medium text-right">操作</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6]">
                  {ledger.map((row) => {
                    const isRedInk = row.entryType === 'REVERSAL_RED_INK';
                    const alreadyReversed = reversedOriginIds.has(row.ledgerId);
                    return (
                      <tr
                        key={row.ledgerId}
                        className={cn(isRedInk ? 'bg-[#FEF2F2]/45' : 'hover:bg-[#F9FBFD]')}
                      >
                        <td className="px-6 py-4 font-data text-xs text-[#697386] whitespace-nowrap">
                          {formatDateTime(row.receivedAt)}
                        </td>
                        <td className="px-6 py-4">
                          <Badge variant={isRedInk ? 'crimson' : 'jade'}>
                            {isRedInk ? '红冲凭证' : '实收凭证'}
                          </Badge>
                        </td>
                        <td className="px-6 py-4 font-data text-xs">
                          <div className="font-semibold text-[#0A2540]">
                            {row.invoiceNo || '—'}
                          </div>
                          <div className="mt-0.5 text-[11px] text-[#8792A2]">
                            {row.idempotencyKey}
                          </div>
                        </td>
                        <td
                          className={cn(
                            'px-6 py-4 text-right font-data font-bold',
                            isRedInk ? 'text-[#C81E1E]' : 'text-[#0E7C66]',
                          )}
                        >
                          {isRedInk ? '' : '+'}
                          {formatCurrency(row.amount)}
                        </td>
                        <td className="px-6 py-4 text-xs text-[#425466]">
                          <div>{row.remark || '—'}</div>
                          <div className="mt-0.5 font-data text-[11px] text-[#8792A2]">
                            经办：{row.operatorName}
                            {row.refLedgerId && ` · 冲正原凭证 #${shortId(row.refLedgerId)}`}
                          </div>
                        </td>
                        <td className="px-6 py-4 text-right">
                          {!isRedInk && !alreadyReversed ? (
                            <Button
                              size="sm"
                              variant="destructive"
                              onClick={() => setReverseRow(row)}
                            >
                              <RotateCcw className="h-3.5 w-3.5" />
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
                      <td colSpan={6} className="px-6 py-12 text-center text-sm text-[#697386]">
                        尚无收款流水，请在「应收账单与核销」页签完成一次收款核销后体验不可变红冲。
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === 'time' && (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-[13px]">
              <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                <tr>
                  <th className="px-6 py-3.5 font-medium">工作日期</th>
                  <th className="px-6 py-3.5 font-medium">执业律师</th>
                  <th className="px-6 py-3.5 font-medium">工作摘要</th>
                  <th className="px-6 py-3.5 font-medium text-right">工时</th>
                  <th className="px-6 py-3.5 font-medium text-right">费率快照</th>
                  <th className="px-6 py-3.5 font-medium text-right">计费金额</th>
                  <th className="px-6 py-3.5 font-medium">状态与来源</th>
                  <th className="px-6 py-3.5 font-medium text-right">操作</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#EEF2F6]">
                {timeEntries.map((entry) => (
                  <tr key={entry.entryId} className="hover:bg-[#F9FBFD]">
                    <td className="px-6 py-4 font-data text-xs text-[#697386]">
                      {formatDate(entry.workDate)}
                    </td>
                    <td className="px-6 py-4 font-medium text-[#0A2540]">{entry.lawyerName}</td>
                    <td className="px-6 py-4 max-w-md text-[#425466]">{entry.description}</td>
                    <td className="px-6 py-4 text-right font-data font-semibold">
                      {Number(entry.billableHours).toFixed(2)} h
                    </td>
                    <td className="px-6 py-4 text-right font-data text-xs text-[#697386]">
                      {formatCurrency(entry.rateSnapshot)}/h
                    </td>
                    <td className="px-6 py-4 text-right font-data font-semibold text-[#0A2540]">
                      {formatCurrency(entry.billableAmount)}
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <Badge
                          variant={
                            entry.approvalStatus === 'BILLED'
                              ? 'jade'
                              : entry.approvalStatus === 'APPROVED'
                                ? 'navy'
                                : 'amber'
                          }
                        >
                          {entry.approvalStatus === 'BILLED'
                            ? '已开票'
                            : entry.approvalStatus === 'APPROVED'
                              ? '已审批'
                              : '待审批'}
                        </Badge>
                        {entry.sourceProposalId && (
                          <Badge variant="brass" title={`来源提案 ${entry.sourceProposalId}`}>
                            <Sparkles className="h-3 w-3" />
                            AI 审批溯源
                          </Badge>
                        )}
                      </div>
                    </td>
                    <td className="px-6 py-4 text-right">
                      {(entry.approvalStatus === 'SUBMITTED' ||
                        entry.approvalStatus === 'DRAFT') && (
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

        {tab === 'kpi' && (
          <CardContent className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] p-5">
                <div className="mb-3 flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-[#0A2540]">
                    各律师合同创收 / 已开票 / 已回款对比
                  </h4>
                  <Badge variant="outline">mv_firm_kpi_summary</Badge>
                </div>
                <EChart option={revenueOption} height={280} />
              </div>

              <div className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] p-5">
                <div className="mb-3 flex items-center justify-between">
                  <h4 className="text-sm font-semibold text-[#0A2540]">可计费工时与回款率趋势</h4>
                  <Badge variant="brass">无锁 CONCURRENTLY 刷新</Badge>
                </div>
                <EChart option={efficiencyOption} height={280} />
              </div>
            </div>

            <div className="overflow-x-auto rounded-xl border border-[#EEF2F6]">
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] text-xs text-[#697386] border-b border-[#EEF2F6]">
                  <tr>
                    <th className="px-5 py-3 font-medium">律师 / 部门</th>
                    <th className="px-5 py-3 font-medium text-right">在办案</th>
                    <th className="px-5 py-3 font-medium text-right">合同总额</th>
                    <th className="px-5 py-3 font-medium text-right">已开票额</th>
                    <th className="px-5 py-3 font-medium text-right">已回款额</th>
                    <th className="px-5 py-3 font-medium text-right">回款率</th>
                    <th className="px-5 py-3 font-medium text-right">可计费工时</th>
                    <th className="px-5 py-3 font-medium text-right">AI 调用 / 缓存命中</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6]">
                  {(kpi?.lawyerSummaries ?? []).map((row) => (
                    <tr key={row.lawyerId} className="hover:bg-[#F9FBFD]">
                      <td className="px-5 py-3.5">
                        <span className="font-semibold text-[#0A2540]">{row.lawyerName}</span>
                        <span className="ml-2 text-xs text-[#697386]">{row.department}</span>
                      </td>
                      <td className="px-5 py-3.5 text-right font-data">{row.totalCases}</td>
                      <td className="px-5 py-3.5 text-right font-data">
                        {formatCurrency(row.totalContractAmount)}
                      </td>
                      <td className="px-5 py-3.5 text-right font-data">
                        {formatCurrency(row.totalInvoicedAmount)}
                      </td>
                      <td className="px-5 py-3.5 text-right font-data font-semibold text-[#0E7C66]">
                        {formatCurrency(row.totalPaidAmount)}
                      </td>
                      <td className="px-5 py-3.5 text-right font-data">
                        {Number(row.collectionRatePct).toFixed(1)}%
                      </td>
                      <td className="px-5 py-3.5 text-right font-data">
                        {Number(row.totalBillableHours).toFixed(2)} h
                      </td>
                      <td className="px-5 py-3.5 text-right font-data text-xs text-[#697386]">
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
        subtitle="由数据库存储过程加行锁并校验唯一幂等键，防止并发超额核销与重复扣款"
      >
        {allocInvoice && (
          <form onSubmit={handleAllocatePayment} className="space-y-4">
            <div className="rounded-xl bg-[#F9FBFD] border border-[#E3E8EE] p-4 text-xs grid grid-cols-3 gap-3">
              <div>
                <div className="text-[#697386]">账单总额</div>
                <div className="mt-1 font-data text-sm font-semibold text-[#0A2540]">
                  {formatCurrency(allocInvoice.totalAmount)}
                </div>
              </div>
              <div>
                <div className="text-[#697386]">已核销</div>
                <div className="mt-1 font-data text-sm font-semibold text-[#0E7C66]">
                  {formatCurrency(allocInvoice.paidAmount)}
                </div>
              </div>
              <div>
                <div className="text-[#697386]">剩余待收</div>
                <div className="mt-1 font-data text-sm font-semibold text-[#9A6B21]">
                  {formatCurrency(allocInvoice.remainingAmount)}
                </div>
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <label className="text-xs font-medium text-[#425466]">本次核销金额 (CNY)</label>
                <div className="flex gap-3">
                  <button
                    type="button"
                    onClick={() => setAllocAmount(String(allocInvoice.remainingAmount || 10000))}
                    className="text-xs font-medium text-[#0E7C66] hover:underline cursor-pointer"
                  >
                    全额结清
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setAllocAmount(String(Number(allocInvoice.remainingAmount) + 50000))
                    }
                    className="text-xs font-medium text-[#C81E1E] hover:underline cursor-pointer"
                  >
                    测试超额拦截 (409)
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
              <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                银行回单幂等键 (idempotency_key)
              </label>
              <Input
                value={allocIdempKey}
                onChange={(e) => setAllocIdempKey(e.target.value)}
                required
              />
            </div>

            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#425466]">核销备注</label>
              <Input value={allocRemark} onChange={(e) => setAllocRemark(e.target.value)} />
            </div>

            <div className="flex justify-end gap-2.5 pt-2">
              <Button type="button" variant="outline" onClick={() => setAllocInvoice(null)}>
                取消
              </Button>
              <Button type="submit" variant="brand" disabled={submittingAlloc}>
                {submittingAlloc ? '正在执行核销...' : '确认核销入账'}
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Red-Ink Reversal Modal */}
      <Modal
        open={Boolean(reverseRow)}
        onClose={() => setReverseRow(null)}
        title="执行不可变财务红冲"
        subtitle="原收款凭证将永久保留；数据库原子生成等额负向红冲流水并回退账单实收余额"
      >
        {reverseRow && (
          <form onSubmit={handleReversePayment} className="space-y-4">
            <div className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-4 text-xs text-[#991B1B] space-y-1.5">
              <div>
                原凭证号：<span className="font-data">{reverseRow.ledgerId}</span>
              </div>
              <div>
                关联账单：<span className="font-data font-semibold">{reverseRow.invoiceNo}</span>
              </div>
              <div>
                拟冲正金额：
                <span className="font-data font-bold">-{formatCurrency(reverseRow.amount)}</span>
              </div>
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-[#425466]">
                红冲审计原因（必填）
              </label>
              <Textarea
                rows={3}
                value={reverseReason}
                onChange={(e) => setReverseReason(e.target.value)}
                required
              />
            </div>
            <div className="flex justify-end gap-2.5 pt-2">
              <Button type="button" variant="outline" onClick={() => setReverseRow(null)}>
                取消
              </Button>
              <Button type="submit" variant="destructive" disabled={submittingReverse}>
                <RotateCcw className="h-4 w-4" />
                {submittingReverse ? '正在生成红冲凭证...' : '确认执行红冲'}
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
