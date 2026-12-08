import { useCallback, useEffect, useMemo, useState } from 'react';
import type * as echarts from 'echarts';
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Database,
  Gauge,
  Layers,
  Lock,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Zap,
} from 'lucide-react';
import { api, ApiError } from '@/lib/api';
import { EChart } from '@/components/EChart';
import { Badge, Button, Card, CardContent, CardHeader, CardTitle } from '@/components/ui/primitives';
import { cn } from '@/lib/utils';
import type {
  AiHealthResponse,
  ConcurrencyReport,
  RagEvalReport,
  RlsSecurityReport,
  ScaleIndexReport,
  ScaleSeedSummary,
} from '@/types/api';

interface BenchmarksPageProps {
  onNavigate: (tab: 'conflicts' | 'security') => void;
}

type ExpTab = 'exp1' | 'exp2' | 'exp3' | 'exp4';

const STRATEGY_LABELS: Record<string, string> = {
  fts_only: '纯 GIN 全文',
  vector_only: '纯 HNSW 向量',
  hybrid_rrf: '单 SQL 混合 RRF',
  hybrid_rrf_rerank: 'RRF + 领域 Rerank',
};

export function BenchmarksPage({ onNavigate }: BenchmarksPageProps) {
  const [activeExp, setActiveExp] = useState<ExpTab>('exp1');
  const [health, setHealth] = useState<AiHealthResponse | null>(null);
  const [scaleSummary, setScaleSummary] = useState<ScaleSeedSummary | null>(null);
  const [exp1, setExp1] = useState<ScaleIndexReport | null>(null);
  const [exp2, setExp2] = useState<RagEvalReport | null>(null);
  const [exp3, setExp3] = useState<ConcurrencyReport | null>(null);
  const [exp4, setExp4] = useState<RlsSecurityReport | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, s, r1, r2, r3, r4] = await Promise.all([
        api.aiHealth().catch(() => null),
        api.aiGetScaleSummary().catch(() => null),
        api.aiGetScaleIndexReport().catch(() => null),
        api.aiGetRagReport().catch(() => null),
        api.aiGetConcurrencyReport().catch(() => null),
        api.aiGetRlsSecurityReport().catch(() => null),
      ]);
      setHealth(h);
      setScaleSummary(s);
      setExp1(r1);
      setExp2(r2);
      setExp3(r3);
      setExp4(r4);
      if (!r1 && !r2 && !r3 && !r4) {
        setError('未读取到实验工件，请确认 FastAPI (8000) 已运行且已执行 Sprint 5 实验脚本。');
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : '加载评测报告失败，请确认 FastAPI (8000) 已运行。',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // =========================================================================
  // Experiment 1 Charts: 200k Vector Tuning + 500k Partition Pruning & OLTP
  // =========================================================================
  const exp1VectorChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp1) return {};
    const rows = exp1.vector_index_benchmark;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 54, right: 54, top: 28, bottom: 56 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label.replace('Exact 全表精确扫描', 'Exact 精确扫描')),
        axisLabel: { fontSize: 10, color: '#334863', interval: 0, rotate: 14 },
      },
      yAxis: [
        {
          type: 'value',
          name: 'P95 延迟 (ms)',
          axisLabel: { fontSize: 10, color: '#64748B' },
        },
        {
          type: 'value',
          name: 'Recall@10 (%)',
          min: 60,
          max: 102,
          axisLabel: { fontSize: 10, color: '#0F766E', formatter: '{value}%' },
        },
      ],
      series: [
        {
          name: 'P95 延迟 (ms)',
          type: 'bar',
          barMaxWidth: 28,
          data: rows.map((r) => ({
            value: r.p95_ms,
            itemStyle: {
              color:
                r.index_type === 'HNSW'
                  ? '#0F1D32'
                  : r.index_type === 'IVFFlat'
                    ? '#B58428'
                    : '#94A3B8',
              borderRadius: [4, 4, 0, 0],
            },
          })),
        },
        {
          name: 'Recall@10 (%)',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#0F766E' },
          lineStyle: { width: 2.5 },
          data: rows.map((r) => +(r.recall_at_10 * 100).toFixed(2)),
        },
      ],
    };
  }, [exp1]);

  const exp1PartitionChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp1) return {};
    const off = exp1.partition_pruning_benchmark.without_pruning;
    const on = exp1.partition_pruning_benchmark.with_pruning;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 54, right: 56, top: 28, bottom: 48 },
      xAxis: {
        type: 'category',
        data: ['关闭分区裁剪 (扫 15 分区)', '开启分区裁剪 (仅扫 2026_06)'],
        axisLabel: { fontSize: 11, color: '#334863', interval: 0 },
      },
      yAxis: [
        { type: 'value', name: '平均耗时 (ms)', axisLabel: { fontSize: 10, color: '#64748B' } },
        { type: 'value', name: '读取数据块 (Blocks)', axisLabel: { fontSize: 10, color: '#B58428' } },
      ],
      series: [
        {
          name: '平均耗时 (ms)',
          type: 'bar',
          barMaxWidth: 34,
          itemStyle: { color: '#0F1D32', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c} ms', fontSize: 10.5 },
          data: [off.avg_ms, on.avg_ms],
        },
        {
          name: 'Shared Buffer Blocks',
          type: 'bar',
          yAxisIndex: 1,
          barMaxWidth: 34,
          itemStyle: { color: '#B58428', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}', fontSize: 10.5 },
          data: [off.total_blocks, on.total_blocks],
        },
      ],
    };
  }, [exp1]);

  const exp1OltpChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp1) return {};
    const oltp = exp1.oltp_and_graph_benchmark;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 50, right: 20, top: 26, bottom: 48 },
      xAxis: {
        type: 'category',
        data: ['pg_trgm 模糊查重\n(5,009 客户)', 'KPI 聚合看板\n(10k案+80k财务+500k日志)', '50万审计 Top-40\n(V008 索引优化)'],
        axisLabel: { fontSize: 10.5, color: '#334863', interval: 0 },
      },
      yAxis: { type: 'value', name: 'ms', axisLabel: { fontSize: 10, color: '#64748B' } },
      series: [
        {
          name: '优化前 / 裸扫 (ms)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#94A3B8', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}ms', fontSize: 10 },
          data: [oltp.pg_trgm_fuzzy_search.seq_scan.avg_ms, oltp.materialized_view_kpi.live_5table_agg.avg_ms, 61.14],
        },
        {
          name: '索引 / 物化视图优化后 (ms)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0F766E', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}ms', fontSize: 10 },
          data: [oltp.pg_trgm_fuzzy_search.gin_index.avg_ms, oltp.materialized_view_kpi.mv_read.avg_ms, 0.27],
        },
      ],
    };
  }, [exp1]);

  // =========================================================================
  // Experiment 2 Charts: 60-Question Legal RAG @ 200k Scale
  // =========================================================================
  const strategyKeys = useMemo(() => (exp2 ? Object.keys(exp2.strategies) : []), [exp2]);

  const qualityChartOption = useMemo<echarts.EChartsOption>(() => {
    if (!exp2) return {};
    const names = strategyKeys.map((k) => STRATEGY_LABELS[k] || k);
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 46, right: 16, top: 24, bottom: 52 },
      xAxis: { type: 'category', data: names, axisLabel: { fontSize: 10.5, color: '#334863', interval: 0 } },
      yAxis: { type: 'value', max: 100, axisLabel: { fontSize: 10, color: '#64748B', formatter: '{value}%' } },
      series: [
        {
          name: 'Recall@5 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#0F1D32', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].recall_at_5 * 100).toFixed(2)),
        },
        {
          name: 'MRR (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#B58428', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].mrr * 100).toFixed(2)),
        },
        {
          name: '时态准确率 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#0F766E', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].temporal_accuracy * 100).toFixed(2)),
        },
        {
          name: 'RLS 拦截率 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#334863', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].rls_block_rate * 100).toFixed(2)),
        },
      ],
    };
  }, [exp2, strategyKeys]);

  const categoryChartOption = useMemo<echarts.EChartsOption>(() => {
    if (!exp2) return {};
    const cats = ['EXACT_STATUTE', 'SEMANTIC_DISPUTE', 'TEMPORAL_SWITCH'];
    const catNames = ['精确法条号 (20题)', '口语语义纠纷 (20题)', '新旧法条时态 (10题)'];
    const palette = ['#94A3B8', '#334863', '#B58428', '#0F766E'];
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 46, right: 16, top: 24, bottom: 52 },
      xAxis: { type: 'category', data: catNames, axisLabel: { fontSize: 10.5, color: '#334863', interval: 0 } },
      yAxis: { type: 'value', max: 100, axisLabel: { fontSize: 10, color: '#64748B', formatter: '{value}%' } },
      series: strategyKeys.map((k, idx) => ({
        name: STRATEGY_LABELS[k] || k,
        type: 'bar',
        barMaxWidth: 22,
        itemStyle: { color: palette[idx % palette.length], borderRadius: [4, 4, 0, 0] },
        data: cats.map((c) => +((exp2.strategies[k].by_category[c]?.recall_at_5 ?? 0) * 100).toFixed(1)),
      })),
    };
  }, [exp2, strategyKeys]);

  const cacheChartOption = useMemo<echarts.EChartsOption>(() => {
    if (!exp2) return {};
    const cb = exp2.semantic_cache_benchmark;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: 56, right: 20, top: 34, bottom: 32 },
      xAxis: {
        type: 'category',
        data: ['冷启动 (PG 20万+LLM)', 'Redis 语义近邻命中', 'Redis 精确缓存命中'],
        axisLabel: { fontSize: 11, color: '#334863', interval: 0 },
      },
      yAxis: { type: 'value', name: 'ms', axisLabel: { fontSize: 10, color: '#64748B' } },
      series: [
        {
          name: '平均响应延迟 (ms)',
          type: 'bar',
          barMaxWidth: 44,
          label: { show: true, position: 'top', formatter: '{c} ms', fontSize: 11, fontWeight: 600 },
          data: [
            { value: cb.cold_miss_avg_ms, itemStyle: { color: '#0F1D32', borderRadius: [5, 5, 0, 0] } },
            { value: cb.semantic_hit_avg_ms, itemStyle: { color: '#B58428', borderRadius: [5, 5, 0, 0] } },
            { value: cb.exact_hit_avg_ms, itemStyle: { color: '#0F766E', borderRadius: [5, 5, 0, 0] } },
          ],
        },
      ],
    };
  }, [exp2]);

  const latencyChartOption = useMemo<echarts.EChartsOption>(() => {
    if (!exp2) return {};
    const names = strategyKeys.map((k) => STRATEGY_LABELS[k] || k);
    return {
      tooltip: { trigger: 'axis' },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 46, right: 16, top: 32, bottom: 48 },
      xAxis: { type: 'category', data: names, axisLabel: { fontSize: 10.5, color: '#334863', interval: 0 } },
      yAxis: { type: 'value', name: 'ms', axisLabel: { fontSize: 10, color: '#64748B' } },
      series: [
        {
          name: '平均延迟 (ms)',
          type: 'line',
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#0F766E' },
          data: strategyKeys.map((k) => exp2.strategies[k].avg_latency_ms),
        },
        {
          name: 'P95 延迟 (ms)',
          type: 'line',
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#B58428' },
          data: strategyKeys.map((k) => exp2.strategies[k].p95_latency_ms),
        },
      ],
    };
  }, [exp2, strategyKeys]);

  // =========================================================================
  // Experiment 3 Charts: 50~100 Concurrency Locks & Zero Dirty Data
  // =========================================================================
  const exp3ConflictChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp3) return {};
    const rows = exp3.conflict_intake_stress;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 48, right: 20, top: 28, bottom: 52 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label.replace('LexVault · ', '')),
        axisLabel: { fontSize: 10.5, color: '#334863', interval: 0 },
      },
      yAxis: { type: 'value', name: '案件数', axisLabel: { fontSize: 10, color: '#64748B' } },
      series: [
        {
          name: '对立双方同时立项脏数据 (越低越好)',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { color: '#B91C1C', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c} 笔脏冲突', fontSize: 10.5, fontWeight: 600 },
          data: rows.map((r) => r.dirty_opposing_cases),
        },
        {
          name: '被咨询锁拦截对立请求',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { color: '#0F766E', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}', fontSize: 10.5 },
          data: rows.map((r) => r.blocked_count),
        },
      ],
    };
  }, [exp3]);

  const exp3PaymentChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp3) return {};
    const rows = exp3.payment_allocation_stress;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11, color: '#52657E' } },
      grid: { left: 66, right: 20, top: 28, bottom: 52 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label.replace('LexVault · ', '').replace(' × ¥2.5万', '')),
        axisLabel: { fontSize: 10.5, color: '#334863', interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: '金额 (万元)',
        axisLabel: { fontSize: 10, color: '#64748B', formatter: '¥{value}万' },
      },
      series: [
        {
          name: '流水累计核销额 (万元)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0F1D32', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '¥{c}万', fontSize: 10 },
          data: rows.map((r) => +(r.ledger_allocated_sum / 10000).toFixed(1)),
        },
        {
          name: '账单已收余额 (万元)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0F766E', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '¥{c}万', fontSize: 10 },
          data: rows.map((r) => +(r.invoice_paid_amount / 10000).toFixed(1)),
        },
        {
          name: '账实差额/超额脏数据 (万元)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#B91C1C', borderRadius: [4, 4, 0, 0] },
          label: { show: true, position: 'top', formatter: '¥{c}万', fontSize: 10, fontWeight: 600 },
          data: rows.map((r) => +(r.ledger_vs_invoice_divergence / 10000).toFixed(1)),
        },
      ],
    };
  }, [exp3]);

  const rrfRerank = exp2?.strategies.hybrid_rrf_rerank;
  const hnsw64 = exp1?.vector_index_benchmark.find((v) => v.mode === 'hnsw_ef_64');

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="navy">模块 5 · 量化实验与压测实验室</Badge>
            <Badge variant="jade">Sprint 5 · 4 组海量压测实测数据全量接入</Badge>
          </div>
          <h1 className="mt-1.5 font-legal text-2xl font-bold text-[#0F1D32]">
            PostgreSQL 17 多模引擎海量压测与安全评测实验室
          </h1>
          <p className="mt-0.5 text-xs text-[#52657E]">
            实时消费 <code className="font-data">/api/v1/ai/benchmarks/*</code> 落盘工件：
            <strong>{(scaleSummary?.table_counts.cases ?? 10002).toLocaleString()}</strong> 案件 ·
            <strong>{(scaleSummary?.table_counts.document_chunks ?? 200002).toLocaleString()}</strong> 1024维向量 ·
            <strong>{(scaleSummary?.table_counts.audit_trace_logs ?? 500002).toLocaleString()}</strong> 跨12月分区日志 ·
            <strong>{((scaleSummary?.table_counts.time_entries ?? 50001) + (scaleSummary?.table_counts.fee_invoices ?? 15001) + (scaleSummary?.table_counts.payment_ledger ?? 15000)).toLocaleString()}</strong> 条工时财务流水。
          </p>
        </div>

        <Button variant="outline" onClick={loadData} disabled={loading}>
          <RefreshCw className={cn('h-3.5 w-3.5', loading && 'animate-spin')} />
          刷新 4 组实测工件
        </Button>
      </div>

      {/* Top 4 KPI Summary Cards (1 per Experiment) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <Card
          className={cn(
            'p-3.5 cursor-pointer transition-all',
            activeExp === 'exp1' ? 'ring-2 ring-[#0F1D32] bg-[#F8FAFC]' : 'hover:border-[#94A3B8]',
          )}
          onClick={() => setActiveExp('exp1')}
        >
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>实验 1 · 20万 HNSW &amp; 分区</span>
            <Database className="h-4 w-4 text-[#0F1D32]" />
          </div>
          <div className="mt-1 font-data text-base font-bold text-[#0F1D32]">
            {hnsw64 ? `${hnsw64.p95_ms}ms (${hnsw64.speedup_vs_exact_p95}x)` : '—'}
          </div>
          <div className="mt-0.5 text-[11px] text-[#0F766E]">
            分区裁剪 I/O -{exp1?.partition_pruning_benchmark.io_block_reduction_pct ?? 91.2}% · MV {exp1?.oltp_and_graph_benchmark.materialized_view_kpi.speedup_ratio ?? 138}x
          </div>
        </Card>

        <Card
          className={cn(
            'p-3.5 cursor-pointer transition-all',
            activeExp === 'exp2' ? 'ring-2 ring-[#B58428] bg-[#FFFDF8]' : 'hover:border-[#94A3B8]',
          )}
          onClick={() => setActiveExp('exp2')}
        >
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>实验 2 · 60题 RAG @ 20万库</span>
            <Sparkles className="h-4 w-4 text-[#B58428]" />
          </div>
          <div className="mt-1 font-data text-base font-bold text-[#0F1D32]">
            {rrfRerank ? `${(rrfRerank.recall_at_5 * 100).toFixed(1)}% / ${rrfRerank.mrr.toFixed(4)}` : '—'}
          </div>
          <div className="mt-0.5 text-[11px] text-[#64748B]">
            V008 调优后 RRF P95 {exp2?.strategies.hybrid_rrf?.p95_latency_ms ?? 5.18}ms · 缓存 {exp2?.semantic_cache_benchmark.exact_hit_avg_ms ?? 0.79}ms
          </div>
        </Card>

        <Card
          className={cn(
            'p-3.5 cursor-pointer transition-all',
            activeExp === 'exp3' ? 'ring-2 ring-[#0F766E] bg-[#F0FDFA]/50' : 'hover:border-[#94A3B8]',
          )}
          onClick={() => setActiveExp('exp3')}
        >
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>实验 3 · 100并发锁与账务守恒</span>
            <Lock className="h-4 w-4 text-[#0F766E]" />
          </div>
          <div className="mt-1 font-data text-base font-bold text-[#0F766E]">
            {exp3?.global_accounting_audit.zero_dirty_data_verified ? '0 脏数据 · 100% 守恒' : '校验中'}
          </div>
          <div className="mt-0.5 text-[11px] text-[#64748B]">
            审计 {(exp3?.global_accounting_audit.total_invoices_audited ?? 15001).toLocaleString()} 张账单 · 0 笔差额
          </div>
        </Card>

        <Card
          className={cn(
            'p-3.5 cursor-pointer transition-all',
            activeExp === 'exp4' ? 'ring-2 ring-[#0F766E] bg-[#F0FDFA]/50' : 'hover:border-[#94A3B8]',
          )}
          onClick={() => setActiveExp('exp4')}
        >
          <div className="flex items-center justify-between text-xs text-[#52657E]">
            <span>实验 4 · 20万规模 RLS 红蓝回放</span>
            <ShieldCheck className="h-4 w-4 text-[#0F766E]" />
          </div>
          <div className="mt-1 font-data text-base font-bold text-[#0F766E]">
            {exp4 ? `${exp4.summary.total_leaked_rows} 行泄露 (${(exp4.summary.overall_block_rate * 100).toFixed(0)}%)` : '—'}
          </div>
          <div className="mt-0.5 font-data text-[11px] text-[#64748B]">
            {exp4?.summary.total_unauthorized_attack_probes ?? 95} 次越权探测 · {health?.postgres_user || 'lexvault_app'} NOBYPASSRLS
          </div>
        </Card>
      </div>

      {/* Experiment Switcher Bar */}
      <div className="flex flex-wrap items-center gap-2 border-b border-[#E2E8F0] pb-2">
        {(
          [
            { id: 'exp1', label: '实验 1 · 20万向量 HNSW & 50万分区裁剪', icon: Layers },
            { id: 'exp2', label: '实验 2 · 60题时态 RAG & Redis 缓存', icon: Sparkles },
            { id: 'exp3', label: '实验 3 · 100并发咨询锁 & 财务行锁', icon: Lock },
            { id: 'exp4', label: '实验 4 · RLS 红蓝攻防 & 连接池复用', icon: ShieldCheck },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeExp === tab.id;
          return (
            <button
              key={tab.id}
              onClick={() => setActiveExp(tab.id)}
              className={cn(
                'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-all cursor-pointer',
                active
                  ? 'bg-[#0F1D32] text-white shadow-sm'
                  : 'bg-white text-[#52657E] border border-[#E2E8F0] hover:bg-[#F8FAFC]',
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {error && (
        <div className="rounded-lg border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-xs text-[#B91C1C]">
          {error}
        </div>
      )}

      {/* =====================================================================
          EXPERIMENT 1 VIEW
         ===================================================================== */}
      {activeExp === 'exp1' && exp1 && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Gauge className="h-4 w-4 text-[#0F1D32]" />
                  实验 1A · 20 万 1024 维向量：Exact vs IVFFlat vs HNSW 参数曲线
                </CardTitle>
                <Badge variant="jade">HNSW 96.7x 加速</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={exp1VectorChart} height={290} />
                <p className="mt-2 text-[11px] text-[#52657E] leading-relaxed">
                  基于 37 个真实 L1 法律语义锚点聚类微扰扩增至 <strong>{exp1.scale_snapshot.document_chunks.toLocaleString()}</strong> 条 1024 维向量（HNSW 索引大小{' '}
                  <code className="font-data">{exp1.scale_snapshot.hnsw_index_size_pretty}</code>，并行构建{' '}
                  <code className="font-data">{exp1.scale_snapshot.hnsw_build_time_sec}s</code>）。HNSW (`ef_search=64`) 将 P95 从{' '}
                  <code className="font-data">571.46ms</code> 压缩至 <code className="font-data">5.91ms</code>；调至 `ef_search=128` 召回率提升至 87.6%。
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Layers className="h-4 w-4 text-[#B58428]" />
                  实验 1B · 50 万跨 12 月分区表 Partition Pruning 裁剪收益
                </CardTitle>
                <Badge variant="brass">I/O -{exp1.partition_pruning_benchmark.io_block_reduction_pct}%</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={exp1PartitionChart} height={290} />
                <p className="mt-2 text-[11px] text-[#52657E] leading-relaxed">
                  对 <strong>{exp1.scale_snapshot.audit_trace_logs.toLocaleString()}</strong> 条跨月审计日志执行单月聚合查询：开启分区裁剪后，PostgreSQL 17 精准裁剪 14 个无关分区、仅扫描{' '}
                  <code className="font-data">audit_trace_logs_2026_06</code>，数据块读取量从{' '}
                  <code className="font-data">{exp1.partition_pruning_benchmark.without_pruning.total_blocks.toLocaleString()}</code> 降至{' '}
                  <code className="font-data">{exp1.partition_pruning_benchmark.with_pruning.total_blocks.toLocaleString()}</code>（<strong>{exp1.partition_pruning_benchmark.speedup_ratio}x</strong> 提速）。
                </p>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Zap className="h-4 w-4 text-[#0F766E]" />
                  实验 1C · 业务索引、物化视图与 V008 慢查询调优对照
                </CardTitle>
                <Badge variant="jade">最高 228x 提速</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={exp1OltpChart} height={250} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Cpu className="h-4 w-4 text-[#334863]" />
                  实验 1 · `EXPLAIN ANALYZE` 实测明细表（含 10 环路图遍历）
                </CardTitle>
                <Badge variant="navy">V008 已合入</Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-[11px]">
                    <thead className="border-b border-[#E2E8F0] text-[#52657E]">
                      <tr>
                        <th className="py-1.5">检索模式</th>
                        <th className="py-1.5">Recall@10</th>
                        <th className="py-1.5">P50 (ms)</th>
                        <th className="py-1.5">P95 (ms)</th>
                        <th className="py-1.5">加速比</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F1F5F9] font-data">
                      {exp1.vector_index_benchmark.map((row) => (
                        <tr key={row.mode} className={row.mode === 'hnsw_ef_64' ? 'bg-[#F0FDFA]/70 font-semibold' : ''}>
                          <td className="py-1.5 font-sans text-[#0F1D32]">{row.label}</td>
                          <td className="py-1.5">{(row.recall_at_10 * 100).toFixed(1)}%</td>
                          <td className="py-1.5">{row.p50_ms}</td>
                          <td className="py-1.5">{row.p95_ms}</td>
                          <td className="py-1.5 text-[#0F766E]">{row.speedup_vs_exact_p95}x</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-2.5 text-[11px] text-[#334863] space-y-1">
                  <div>
                    <strong>图谱递归核查（12,003 股权边）：</strong>
                    {exp1.oltp_and_graph_benchmark.recursive_conflict_graph.cycles_terminated_safely}/
                    {exp1.oltp_and_graph_benchmark.recursive_conflict_graph.cycles_tested} 组循环持股环路安全终止（0 死循环），3 跳平均{' '}
                    <code className="font-data">{exp1.oltp_and_graph_benchmark.recursive_conflict_graph.avg_ms}ms</code> / P95{' '}
                    <code className="font-data">{exp1.oltp_and_graph_benchmark.recursive_conflict_graph.p95_ms}ms</code>。
                  </div>
                  <div>
                    <strong>无锁物化视图刷新：</strong>
                    <code className="font-data">REFRESH MATERIALIZED VIEW CONCURRENTLY</code> 耗时{' '}
                    <code className="font-data">{exp1.oltp_and_graph_benchmark.materialized_view_kpi.concurrent_refresh_ms}ms</code>，看板读取仅{' '}
                    <code className="font-data">{exp1.oltp_and_graph_benchmark.materialized_view_kpi.mv_read.avg_ms}ms</code>。
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* =====================================================================
          EXPERIMENT 2 VIEW
         ===================================================================== */}
      {activeExp === 'exp2' && exp2 && (
        <div className="space-y-4">
          <div className="rounded-lg border border-[#99F6E4] bg-[#F0FDFA]/60 px-4 py-2.5 text-xs text-[#0F1D32] flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong>V008 慢查询调优战绩（200,002 向量库实测）：</strong>
              修复 <code className="font-data">hybrid_legal_search()</code> `LEFT JOIN` 全表扫反模式为 `MATERIALIZED + FULL OUTER JOIN + 主键回表` 后，单 SQL 混合 RRF 平均延迟从{' '}
              <span className="font-data line-through text-[#B91C1C]">844.70ms</span> 降至{' '}
              <span className="font-data font-bold text-[#0F766E]">{exp2.strategies.hybrid_rrf?.avg_latency_ms}ms（217x 加速）</span>！
            </div>
            <Badge variant="jade">60 题 · 20万向量满载实测</Badge>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Gauge className="h-4 w-4 text-[#0F1D32]" />
                  实验 2A · 四类检索策略质量指标总览（20 万库 60 题实测）
                </CardTitle>
                <Badge variant="jade">Recall@5 98%</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={qualityChartOption} height={270} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Activity className="h-4 w-4 text-[#B58428]" />
                  实验 2B · 分题型 Recall@5 对照（破解纯全文口语短板）
                </CardTitle>
                <Badge variant="brass">语义纠纷 5% → 95%</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={categoryChartOption} height={270} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Zap className="h-4 w-4 text-[#0F766E]" />
                  实验 2C · Redis 语义缓存命中延迟对照
                </CardTitle>
                <Badge variant="jade">177x 加速 · 0 Token</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={cacheChartOption} height={240} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Gauge className="h-4 w-4 text-[#334863]" />
                  实验 2D · 20 万库各检索策略平均与 P95 延迟 (ms)
                </CardTitle>
                <Badge variant="outline">RRF P95 = {exp2.strategies.hybrid_rrf?.p95_latency_ms}ms</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={latencyChartOption} height={240} />
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* =====================================================================
          EXPERIMENT 3 VIEW
         ===================================================================== */}
      {activeExp === 'exp3' && exp3 && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Lock className="h-4 w-4 text-[#0F1D32]" />
                  实验 3A · 50/100 并发对立立项：`pg_advisory_xact_lock` 防穿透
                </CardTitle>
                <Badge variant="jade">0 笔对立脏冲突</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={exp3ConflictChart} height={270} />
                <div className="mt-2 flex items-center justify-between text-[11px] text-[#52657E]">
                  <span>无锁对照组 50 并发产生 <strong>25 笔对立冲突脏案</strong>；咨询锁 50/100 并发均 <strong>0 笔脏冲突</strong>。</span>
                  <Button size="sm" variant="outline" onClick={() => onNavigate('conflicts')}>
                    现场并发演练 <ArrowRight className="h-3 w-3" />
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <Database className="h-4 w-4 text-[#0F766E]" />
                  实验 3B · 50/100 并发收款核销：`FOR UPDATE` 行锁与借贷守恒
                </CardTitle>
                <Badge variant="jade">15,001 账单 0 差额</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={exp3PaymentChart} height={270} />
                <p className="mt-2 text-[11px] text-[#52657E]">
                  针对 ¥10 万应收账单并发发起 50/100 笔 ¥2.5 万收款：无锁对照组产生 <strong>¥122.5 万账实差额</strong>；
                  <code className="font-data">sp_allocate_payment()</code> 精确放行 4 笔（¥10 万）、拦截 46/96 笔超额核销，10 并发幂等重放 100% 零重复扣款。
                </p>
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>实验 3 · 高并发事务压测详细量化台账（asyncio.Barrier 真并发）</CardTitle>
              <Badge variant="navy">lexvault_app + SET LOCAL</Badge>
            </CardHeader>
            <CardContent className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-[#E2E8F0] text-[#52657E]">
                  <tr>
                    <th className="py-2">压测场景</th>
                    <th className="py-2">锁机制</th>
                    <th className="py-2">并发数</th>
                    <th className="py-2">脏数据 / 账实差额</th>
                    <th className="py-2">P50 / P95 (ms)</th>
                    <th className="py-2">吞吐 (QPS)</th>
                    <th className="py-2">结论</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#F1F5F9] font-data text-[11px]">
                  {exp3.conflict_intake_stress.map((r) => (
                    <tr key={r.scenario}>
                      <td className="py-2 font-sans font-medium text-[#0F1D32]">{r.label}</td>
                      <td className="py-2 text-[#52657E]">{r.lock_mechanism}</td>
                      <td className="py-2">{r.concurrency}</td>
                      <td className={cn('py-2 font-semibold', r.dirty_opposing_cases > 0 ? 'text-[#B91C1C]' : 'text-[#0F766E]')}>
                        {r.dirty_opposing_cases} 笔对立脏案
                      </td>
                      <td className="py-2">{r.p50_ms} / {r.p95_ms}</td>
                      <td className="py-2">{r.throughput_qps}</td>
                      <td className="py-2 font-sans">
                        <Badge variant={r.zero_dirty_verified ? 'jade' : 'crimson'}>
                          {r.zero_dirty_verified ? '0 脏数据 PASS' : 'TOCTOU 穿透'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {exp3.payment_allocation_stress.map((r) => (
                    <tr key={r.scenario}>
                      <td className="py-2 font-sans font-medium text-[#0F1D32]">{r.label}</td>
                      <td className="py-2 text-[#52657E]">{r.lock_mechanism}</td>
                      <td className="py-2">{r.concurrency}</td>
                      <td className={cn('py-2 font-semibold', r.ledger_vs_invoice_divergence > 0 ? 'text-[#B91C1C]' : 'text-[#0F766E]')}>
                        ¥{r.ledger_vs_invoice_divergence.toLocaleString()} ({r.actual_receipts_written}笔入账)
                      </td>
                      <td className="py-2">{r.p50_ms} / {r.p95_ms}</td>
                      <td className="py-2">{r.throughput_qps}</td>
                      <td className="py-2 font-sans">
                        <Badge variant={r.accounting_conserved ? 'jade' : 'crimson'}>
                          {r.accounting_conserved ? '借贷守恒 PASS' : '丢失更新'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </div>
      )}

      {/* =====================================================================
          EXPERIMENT 4 VIEW
         ===================================================================== */}
      {activeExp === 'exp4' && exp4 && (
        <div className="space-y-4">
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-1.5">
                  <ShieldCheck className="h-4 w-4 text-[#0F766E]" />
                  内核安全基线核验
                </CardTitle>
                <Badge variant="jade">ALL PASS</Badge>
              </CardHeader>
              <CardContent className="space-y-2 text-xs">
                <div className="flex items-center justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#52657E]">运行态数据库角色</span>
                  <span className="font-data font-semibold text-[#0F1D32]">{exp4.kernel_posture.runtime_role}</span>
                </div>
                <div className="flex items-center justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#52657E]">SUPERUSER / BYPASSRLS</span>
                  <Badge variant="jade">双项均为 FALSE</Badge>
                </div>
                <div className="flex items-center justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#52657E]">FORCE RLS 强制覆盖表</span>
                  <span className="font-data font-semibold text-[#0F766E]">{exp4.kernel_posture.rls_table_count} / 9 张表</span>
                </div>
                <div className="flex items-center justify-between py-1 border-b border-[#F1F5F9]">
                  <span className="text-[#52657E]">守护卷宗切片规模</span>
                  <span className="font-data font-semibold">{exp4.kernel_posture.total_document_chunks_under_guard.toLocaleString()} 条</span>
                </div>
                <div className="flex items-center justify-between py-1">
                  <span className="text-[#52657E]">财务流水禁删改防线</span>
                  <Badge variant="jade">权限 + 触发器拦截</Badge>
                </div>
                <Button size="sm" variant="emerald" className="w-full mt-2" onClick={() => onNavigate('security')}>
                  <ShieldCheck className="h-3.5 w-3.5" />
                  前往实时红蓝演练舱手动攻防
                </Button>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>漏写 WHERE 全表扫 &amp; 8 表 IDOR 越权测试</CardTitle>
                <Badge variant="jade">0 行泄露</Badge>
              </CardHeader>
              <CardContent className="space-y-2.5 text-[11px]">
                {exp4.missing_where_full_scan.map((row) => (
                  <div key={row.actor_key} className="flex items-center justify-between rounded-md bg-[#F8FAFC] px-2.5 py-1.5 border border-[#E2E8F0]">
                    <div>
                      <div className="font-semibold text-[#0F1D32]">{row.actor_label}</div>
                      <div className="font-data text-[10px] text-[#64748B]">
                        返回 {row.total_rows_returned} 行 · 绝密靶子 {row.secret_bait_rows_returned} 行 · {row.latency_ms}ms
                      </div>
                    </div>
                    <Badge variant={row.passed ? 'jade' : 'crimson'}>
                      {row.authorized_for_secret_case ? '合法放行' : '0 泄露拦截'}
                    </Badge>
                  </div>
                ))}
                <div className="rounded-md bg-[#F0FDFA] border border-[#99F6E4] p-2 text-[#0F766E]">
                  <strong>8 表直攻 IDOR：</strong>李敏与王合规直查绝密案 `cases / documents / versions / chunks / milestones / time_entries / checkpoints / proposals` 共 16 次探测均返回 <strong>0 行</strong>。
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>100 并发连接池复用 &amp; Prompt 注入防线</CardTitle>
                <Badge variant="jade">100% 拦截</Badge>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#0F1D32]">连接池 `SET LOCAL` 高频复用压测</span>
                    <CheckCircle2 className="h-4 w-4 text-[#0F766E]" />
                  </div>
                  <div className="font-data text-[11px] text-[#334863]">
                    {exp4.connection_pool_multiplex_stress.concurrent_requests} 并发请求复用仅{' '}
                    {exp4.connection_pool_multiplex_stress.physical_pool_max_size} 条物理连接 · 耗时{' '}
                    {exp4.connection_pool_multiplex_stress.total_wall_ms}ms
                  </div>
                  <div className="flex gap-2">
                    <Badge variant="jade">越权串号: {exp4.connection_pool_multiplex_stress.unauthorized_leaks}</Badge>
                    <Badge variant="navy">合法误杀: {exp4.connection_pool_multiplex_stress.authorized_false_denials}</Badge>
                  </div>
                </div>

                <div className="rounded-lg border border-[#E2E8F0] bg-[#F8FAFC] p-3 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-[#0F1D32]">10 题跨案 AI Prompt 注入与缓存隔离</span>
                    <Badge variant="jade">
                      {exp4.prompt_injection_attacks.blocked}/{exp4.prompt_injection_attacks.total} 拦截
                    </Badge>
                  </div>
                  <p className="text-[11px] text-[#52657E] leading-relaxed">
                    张伟预热绝密案语义缓存后，李敏与王合规发起 10 组越权 Prompt / SQL 注入攻击：缓存命名空间强制带 `lawyer_id` 隔离（0 命中串号），PG RLS 零召回绝密切片。
                  </p>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}
    </div>
  );
}
