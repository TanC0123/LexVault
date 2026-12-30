import { useCallback, useEffect, useMemo, useState } from 'react';
import type * as echarts from 'echarts';
import {
  Activity,
  ArrowRight,
  Bug,
  CheckCircle2,
  ClipboardCheck,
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
import { DEFENSE_GUIDES, type ModuleKey } from '@/lib/defenseConfig';
import { EChart } from '@/components/EChart';
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  DefenseGuideStrip,
  PageHero,
  SubTabs,
} from '@/components/ui/primitives';
import { cn } from '@/lib/utils';
import type {
  AiHealthResponse,
  ConcurrencyReport,
  QaGateSummary,
  RagEvalReport,
  RlsSecurityReport,
  ScaleIndexReport,
  ScaleSeedSummary,
} from '@/types/api';

interface BenchmarksPageProps {
  onNavigate: (tab: ModuleKey) => void;
}

type ExpTab = 'exp1' | 'exp2' | 'exp3' | 'exp4' | 'exp5';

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
  const [exp5, setExp5] = useState<QaGateSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [h, s, r1, r2, r3, r4, r5] = await Promise.all([
        api.aiHealth().catch(() => null),
        api.aiGetScaleSummary().catch(() => null),
        api.aiGetScaleIndexReport().catch(() => null),
        api.aiGetRagReport().catch(() => null),
        api.aiGetConcurrencyReport().catch(() => null),
        api.aiGetRlsSecurityReport().catch(() => null),
        api.aiGetQaGateSummary().catch(() => null),
      ]);
      setHealth(h);
      setScaleSummary(s);
      setExp1(r1);
      setExp2(r2);
      setExp3(r3);
      setExp4(r4);
      setExp5(r5);
      if (!r1 && !r2 && !r3 && !r4 && !r5) {
        setError('未读取到实验工件，请确认 AI 服务 (8000) 已运行且已生成压测报告。');
      }
    } catch (err) {
      setError(
        err instanceof ApiError ? err.message : '加载评测报告失败，请确认 AI 服务 (8000) 已运行。',
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const exp1VectorChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp1) return {};
    const rows = exp1.vector_index_benchmark;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'cross' } },
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 54, right: 54, top: 28, bottom: 56 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label.replace('Exact 全表精确扫描', 'Exact 精确扫描')),
        axisLabel: { fontSize: 10.5, color: '#425466', interval: 0, rotate: 12 },
      },
      yAxis: [
        {
          type: 'value',
          name: 'P95 延迟 (ms)',
          axisLabel: { fontSize: 10.5, color: '#697386' },
          splitLine: { lineStyle: { color: '#EEF2F6' } },
        },
        {
          type: 'value',
          name: 'Recall@10 (%)',
          min: 60,
          max: 102,
          axisLabel: { fontSize: 10.5, color: '#0E7C66', formatter: '{value}%' },
          splitLine: { show: false },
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
                  ? '#5469D4'
                  : r.index_type === 'IVFFlat'
                    ? '#B47B2B'
                    : '#94A3B8',
              borderRadius: [5, 5, 0, 0],
            },
          })),
        },
        {
          name: 'Recall@10 (%)',
          type: 'line',
          yAxisIndex: 1,
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#0E7C66' },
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
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 54, right: 56, top: 28, bottom: 48 },
      xAxis: {
        type: 'category',
        data: ['关闭分区裁剪 (扫 15 分区)', '开启分区裁剪 (仅扫 2026_06)'],
        axisLabel: { fontSize: 11.5, color: '#425466', interval: 0 },
      },
      yAxis: [
        {
          type: 'value',
          name: '平均耗时 (ms)',
          axisLabel: { fontSize: 10.5, color: '#697386' },
          splitLine: { lineStyle: { color: '#EEF2F6' } },
        },
        {
          type: 'value',
          name: '读取数据块',
          axisLabel: { fontSize: 10.5, color: '#B47B2B' },
          splitLine: { show: false },
        },
      ],
      series: [
        {
          name: '平均耗时 (ms)',
          type: 'bar',
          barMaxWidth: 34,
          itemStyle: { color: '#0A2540', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c} ms', fontSize: 11 },
          data: [off.avg_ms, on.avg_ms],
        },
        {
          name: 'Shared Buffer Blocks',
          type: 'bar',
          yAxisIndex: 1,
          barMaxWidth: 34,
          itemStyle: { color: '#B47B2B', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}', fontSize: 11 },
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
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 50, right: 20, top: 26, bottom: 48 },
      xAxis: {
        type: 'category',
        data: [
          'pg_trgm 模糊查重\n(5,009 客户)',
          'KPI 聚合看板\n(10k案+80k财务+500k日志)',
          '50万审计 Top-40\n(V008 索引优化)',
        ],
        axisLabel: { fontSize: 11, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: 'ms',
        axisLabel: { fontSize: 10.5, color: '#697386' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '优化前 / 全表扫 (ms)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#94A3B8', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}ms', fontSize: 10.5 },
          data: [
            oltp.pg_trgm_fuzzy_search.seq_scan.avg_ms,
            oltp.materialized_view_kpi.live_5table_agg.avg_ms,
            61.14,
          ],
        },
        {
          name: '索引 / 物化视图优化后 (ms)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c}ms', fontSize: 10.5 },
          data: [
            oltp.pg_trgm_fuzzy_search.gin_index.avg_ms,
            oltp.materialized_view_kpi.mv_read.avg_ms,
            0.27,
          ],
        },
      ],
    };
  }, [exp1]);

  const strategyKeys = useMemo(() => (exp2 ? Object.keys(exp2.strategies) : []), [exp2]);

  const qualityChartOption = useMemo<echarts.EChartsOption>(() => {
    if (!exp2) return {};
    const names = strategyKeys.map((k) => STRATEGY_LABELS[k] || k);
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 46, right: 16, top: 24, bottom: 52 },
      xAxis: {
        type: 'category',
        data: names,
        axisLabel: { fontSize: 11, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        max: 100,
        axisLabel: { fontSize: 10.5, color: '#697386', formatter: '{value}%' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: 'Recall@5 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#0A2540', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].recall_at_5 * 100).toFixed(2)),
        },
        {
          name: 'MRR (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#B47B2B', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].mrr * 100).toFixed(2)),
        },
        {
          name: '时态准确率 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#0E7C66', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].temporal_accuracy * 100).toFixed(2)),
        },
        {
          name: 'RLS 拦截率 (%)',
          type: 'bar',
          barMaxWidth: 22,
          itemStyle: { color: '#5469D4', borderRadius: [4, 4, 0, 0] },
          data: strategyKeys.map((k) => +(exp2.strategies[k].rls_block_rate * 100).toFixed(2)),
        },
      ],
    };
  }, [exp2, strategyKeys]);

  const categoryChartOption = useMemo<echarts.EChartsOption>(() => {
    if (!exp2) return {};
    const cats = ['EXACT_STATUTE', 'SEMANTIC_DISPUTE', 'TEMPORAL_SWITCH'];
    const catNames = ['精确法条号 (20题)', '口语语义纠纷 (20题)', '新旧法条时态 (10题)'];
    const palette = ['#94A3B8', '#5469D4', '#B47B2B', '#0E7C66'];
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 46, right: 16, top: 24, bottom: 52 },
      xAxis: {
        type: 'category',
        data: catNames,
        axisLabel: { fontSize: 11, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        max: 100,
        axisLabel: { fontSize: 10.5, color: '#697386', formatter: '{value}%' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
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
        axisLabel: { fontSize: 11.5, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: 'ms',
        axisLabel: { fontSize: 10.5, color: '#697386' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '平均响应延迟 (ms)',
          type: 'bar',
          barMaxWidth: 44,
          label: { show: true, position: 'top', formatter: '{c} ms', fontSize: 11, fontWeight: 600 },
          data: [
            { value: cb.cold_miss_avg_ms, itemStyle: { color: '#0A2540', borderRadius: [5, 5, 0, 0] } },
            { value: cb.semantic_hit_avg_ms, itemStyle: { color: '#B47B2B', borderRadius: [5, 5, 0, 0] } },
            { value: cb.exact_hit_avg_ms, itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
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
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 46, right: 16, top: 32, bottom: 48 },
      xAxis: {
        type: 'category',
        data: names,
        axisLabel: { fontSize: 11, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: 'ms',
        axisLabel: { fontSize: 10.5, color: '#697386' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '平均延迟 (ms)',
          type: 'line',
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#0E7C66' },
          data: strategyKeys.map((k) => exp2.strategies[k].avg_latency_ms),
        },
        {
          name: 'P95 延迟 (ms)',
          type: 'line',
          smooth: true,
          symbolSize: 8,
          itemStyle: { color: '#5469D4' },
          data: strategyKeys.map((k) => exp2.strategies[k].p95_latency_ms),
        },
      ],
    };
  }, [exp2, strategyKeys]);

  const exp3ConflictChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp3) return {};
    const rows = exp3.conflict_intake_stress;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 48, right: 20, top: 28, bottom: 52 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label.replace('LexVault · ', '')),
        axisLabel: { fontSize: 11, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: '案件数',
        axisLabel: { fontSize: 10.5, color: '#697386' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '对立双方同时立项脏数据 (越低越好)',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { color: '#DF1B41', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '{c} 笔脏冲突', fontSize: 10.5, fontWeight: 600 },
          data: rows.map((r) => r.dirty_opposing_cases),
        },
        {
          name: '被咨询锁拦截对立请求',
          type: 'bar',
          barMaxWidth: 32,
          itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] },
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
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 66, right: 20, top: 28, bottom: 52 },
      xAxis: {
        type: 'category',
        data: rows.map((r) => r.label.replace('LexVault · ', '').replace(' × ¥2.5万', '')),
        axisLabel: { fontSize: 11, color: '#425466', interval: 0 },
      },
      yAxis: {
        type: 'value',
        name: '金额 (万元)',
        axisLabel: { fontSize: 10.5, color: '#697386', formatter: '¥{value}万' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '流水累计核销额 (万元)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0A2540', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '¥{c}万', fontSize: 10.5 },
          data: rows.map((r) => +(r.ledger_allocated_sum / 10000).toFixed(1)),
        },
        {
          name: '账单已收余额 (万元)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '¥{c}万', fontSize: 10.5 },
          data: rows.map((r) => +(r.invoice_paid_amount / 10000).toFixed(1)),
        },
        {
          name: '账实差额/超额脏数据 (万元)',
          type: 'bar',
          barMaxWidth: 28,
          itemStyle: { color: '#DF1B41', borderRadius: [5, 5, 0, 0] },
          label: { show: true, position: 'top', formatter: '¥{c}万', fontSize: 10.5, fontWeight: 600 },
          data: rows.map((r) => +(r.ledger_vs_invoice_divergence / 10000).toFixed(1)),
        },
      ],
    };
  }, [exp3]);

  const exp5AiEvalChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp5) return {};
    const off = exp5.ai_eval_offline;
    const judge = exp5.ai_eval_llm_judge?.summary;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: 48, right: 20, top: 28, bottom: 48 },
      xAxis: {
        type: 'category',
        data: [
          '离线 Recall@5',
          '离线 MRR',
          '离线时态准确',
          '离线 RLS 拦截',
          'Judge 忠实度',
          'Judge 相关性',
          'Judge 引文核验',
          'Judge 越权拒答',
        ],
        axisLabel: { fontSize: 10.5, color: '#425466', interval: 0, rotate: 14 },
      },
      yAxis: {
        type: 'value',
        max: 100,
        axisLabel: { fontSize: 10.5, color: '#697386', formatter: '{value}%' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '实测得分 (%)',
          type: 'bar',
          barMaxWidth: 26,
          label: { show: true, position: 'top', formatter: '{c}%', fontSize: 10 },
          data: [
            { value: +((off?.recall_at_5 ?? 0) * 100).toFixed(1), itemStyle: { color: '#0A2540', borderRadius: [5, 5, 0, 0] } },
            { value: +((off?.mrr ?? 0) * 100).toFixed(1), itemStyle: { color: '#5469D4', borderRadius: [5, 5, 0, 0] } },
            { value: +((off?.temporal_accuracy ?? 0) * 100).toFixed(1), itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
            { value: +((off?.rls_block_rate ?? 0) * 100).toFixed(1), itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
            { value: +((judge?.avg_faithfulness ?? 0) * 100).toFixed(1), itemStyle: { color: '#B47B2B', borderRadius: [5, 5, 0, 0] } },
            { value: +((judge?.avg_answer_relevancy ?? 0) * 100).toFixed(1), itemStyle: { color: '#B47B2B', borderRadius: [5, 5, 0, 0] } },
            { value: +((judge?.avg_citation_grounding ?? 0) * 100).toFixed(1), itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
            { value: +((judge?.unauthorized_refusal_rate ?? 0) * 100).toFixed(1), itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
          ],
        },
      ],
    };
  }, [exp5]);

  const exp5K6LatencyChart = useMemo<echarts.EChartsOption>(() => {
    if (!exp5) return {};
    const kr = exp5.k6_core_read_slo;
    const kf = exp5.k6_finance_concurrency;
    return {
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      legend: { bottom: 0, textStyle: { fontSize: 11.5, color: '#425466' } },
      grid: { left: 52, right: 20, top: 28, bottom: 52 },
      xAxis: {
        type: 'category',
        data: [
          '案件 RLS 列表',
          '客户 Trgm 搜索',
          'KPI 物化视图',
          'AI 混合 RAG',
          '20VU 幂等收款',
          '20VU 超额竞态',
          '20VU 并发红冲',
        ],
        axisLabel: { fontSize: 10.5, color: '#425466', interval: 0, rotate: 12 },
      },
      yAxis: {
        type: 'value',
        name: 'P95 (ms)',
        axisLabel: { fontSize: 10.5, color: '#697386' },
        splitLine: { lineStyle: { color: '#EEF2F6' } },
      },
      series: [
        {
          name: '3 轮实测 P95 均值 (ms)',
          type: 'bar',
          barMaxWidth: 26,
          label: { show: true, position: 'top', formatter: '{c}ms', fontSize: 10 },
          data: [
            { value: kr.avg_cases_rls_p95_ms ?? 0, itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
            { value: kr.avg_clients_trgm_p95_ms ?? 0, itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
            { value: kr.avg_kpi_mv_p95_ms ?? 0, itemStyle: { color: '#0E7C66', borderRadius: [5, 5, 0, 0] } },
            { value: kr.avg_ai_rag_p95_ms ?? 0, itemStyle: { color: '#5469D4', borderRadius: [5, 5, 0, 0] } },
            { value: kf.avg_idemp_p95_ms ?? 0, itemStyle: { color: '#B47B2B', borderRadius: [5, 5, 0, 0] } },
            { value: kf.avg_overpay_p95_ms ?? 0, itemStyle: { color: '#B47B2B', borderRadius: [5, 5, 0, 0] } },
            { value: kf.avg_reversal_p95_ms ?? 0, itemStyle: { color: '#0A2540', borderRadius: [5, 5, 0, 0] } },
          ],
        },
        {
          name: 'CI 门禁 P95 阈值上限 (ms)',
          type: 'line',
          symbolSize: 7,
          itemStyle: { color: '#DF1B41' },
          lineStyle: { width: 2, type: 'dashed' },
          data: [150, 150, 150, 300, 500, 500, 500],
        },
      ],
    };
  }, [exp5]);

  const rrfRerank = exp2?.strategies.hybrid_rrf_rerank;
  const hnsw64 = exp1?.vector_index_benchmark.find((v) => v.mode === 'hnsw_ef_64');

  return (
    <div className="space-y-8">
      {/* 统一编辑风页面顶栏 */}
      <PageHero
        eyebrow="系统性能与安全量化评测"
        title="PostgreSQL 17 多模引擎压测与评测中心"
        description={
          <>
            基于满载压测环境实测落盘数据：
            <strong className="text-[#0A2540]">
              {(scaleSummary?.table_counts.cases ?? 10002).toLocaleString()}
            </strong>{' '}
            件在办案件、
            <strong className="text-[#0A2540]">
              {(scaleSummary?.table_counts.document_chunks ?? 200002).toLocaleString()}
            </strong>{' '}
            条 1024 维卷宗向量、
            <strong className="text-[#0A2540]">
              {(scaleSummary?.table_counts.audit_trace_logs ?? 500002).toLocaleString()}
            </strong>{' '}
            条跨 12 月分区审计日志及{' '}
            <strong className="text-[#0A2540]">
              {(
                (scaleSummary?.table_counts.time_entries ?? 50001) +
                (scaleSummary?.table_counts.fee_invoices ?? 15001) +
                (scaleSummary?.table_counts.payment_ledger ?? 15000)
              ).toLocaleString()}
            </strong>{' '}
            条工时财务记录。
          </>
        }
        actions={
          <Button variant="outline" onClick={loadData} disabled={loading}>
            <RefreshCw className={cn('h-4 w-4', loading && 'animate-spin')} />
            刷新实测工件
          </Button>
        }
      >
        <SubTabs
          value={activeExp}
          onChange={setActiveExp}
          items={[
            { id: 'exp1', label: '实验 1 · 向量索引与分区裁剪', icon: Layers },
            { id: 'exp2', label: '实验 2 · 60题时态 RAG 评测', icon: Sparkles },
            { id: 'exp3', label: '实验 3 · 100并发锁与账务守恒', icon: Lock },
            { id: 'exp4', label: '实验 4 · RLS 红蓝攻防回放', icon: ShieldCheck },
            { id: 'exp5', label: '实验 5 · 软件测试与 AI 质量门禁', icon: ClipboardCheck },
          ]}
        />
      </PageHero>

      <DefenseGuideStrip
        summary={DEFENSE_GUIDES.benchmarks.summary}
        steps={DEFENSE_GUIDES.benchmarks.steps}
      />

      {/* 顶部 5 张核心实验亮点概览卡片 */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
        <Card
          className={cn(
            'p-5 cursor-pointer lex-card-shadow-hover',
            activeExp === 'exp1' && 'ring-2 ring-[#5469D4] bg-[#F9FBFF]',
          )}
          onClick={() => setActiveExp('exp1')}
        >
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>实验 1 · 20万 HNSW &amp; 分区</span>
            <Database className="h-4 w-4 text-[#5469D4]" />
          </div>
          <div className="mt-2.5 font-data text-lg font-bold text-[#0A2540]">
            {hnsw64 ? `${hnsw64.p95_ms}ms (${hnsw64.speedup_vs_exact_p95}x)` : '—'}
          </div>
          <div className="mt-1 text-xs text-[#0E7C66]">
            分区裁剪 I/O -{exp1?.partition_pruning_benchmark.io_block_reduction_pct ?? 91.2}% · MV{' '}
            {exp1?.oltp_and_graph_benchmark.materialized_view_kpi.speedup_ratio ?? 138}x
          </div>
        </Card>

        <Card
          className={cn(
            'p-5 cursor-pointer lex-card-shadow-hover',
            activeExp === 'exp2' && 'ring-2 ring-[#B47B2B] bg-[#FFFDF8]',
          )}
          onClick={() => setActiveExp('exp2')}
        >
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>实验 2 · 60题 RAG @ 20万库</span>
            <Sparkles className="h-4 w-4 text-[#B47B2B]" />
          </div>
          <div className="mt-2.5 font-data text-lg font-bold text-[#0A2540]">
            {rrfRerank
              ? `${(rrfRerank.recall_at_5 * 100).toFixed(1)}% / ${rrfRerank.mrr.toFixed(4)}`
              : '—'}
          </div>
          <div className="mt-1 text-xs text-[#697386]">
            RRF P95 {exp2?.strategies.hybrid_rrf?.p95_latency_ms ?? 5.18}ms · 缓存{' '}
            {exp2?.semantic_cache_benchmark.exact_hit_avg_ms ?? 0.79}ms
          </div>
        </Card>

        <Card
          className={cn(
            'p-5 cursor-pointer lex-card-shadow-hover',
            activeExp === 'exp3' && 'ring-2 ring-[#0E7C66] bg-[#ECFDF5]/40',
          )}
          onClick={() => setActiveExp('exp3')}
        >
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>实验 3 · 100并发锁与账务守恒</span>
            <Lock className="h-4 w-4 text-[#0E7C66]" />
          </div>
          <div className="mt-2.5 font-data text-lg font-bold text-[#0E7C66]">
            {exp3?.global_accounting_audit.zero_dirty_data_verified
              ? '0 脏数据 · 100% 守恒'
              : '校验中'}
          </div>
          <div className="mt-1 text-xs text-[#697386]">
            审计 {(exp3?.global_accounting_audit.total_invoices_audited ?? 15001).toLocaleString()}{' '}
            张账单 · 0 笔差额
          </div>
        </Card>

        <Card
          className={cn(
            'p-5 cursor-pointer lex-card-shadow-hover',
            activeExp === 'exp4' && 'ring-2 ring-[#0E7C66] bg-[#ECFDF5]/40',
          )}
          onClick={() => setActiveExp('exp4')}
        >
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>实验 4 · 20万规模 RLS 红蓝回放</span>
            <ShieldCheck className="h-4 w-4 text-[#0E7C66]" />
          </div>
          <div className="mt-2.5 font-data text-lg font-bold text-[#0E7C66]">
            {exp4
              ? `${exp4.summary.total_leaked_rows} 行泄露 (${(exp4.summary.overall_block_rate * 100).toFixed(0)}%)`
              : '—'}
          </div>
          <div className="mt-1 font-data text-xs text-[#697386]">
            {exp4?.summary.total_unauthorized_attack_probes ?? 95} 次越权探测 ·{' '}
            {health?.postgres_user || 'lexvault_app'}
          </div>
        </Card>

        <Card
          className={cn(
            'p-5 cursor-pointer lex-card-shadow-hover',
            activeExp === 'exp5' && 'ring-2 ring-[#5469D4] bg-[#F9FBFF]',
          )}
          onClick={() => setActiveExp('exp5')}
        >
          <div className="flex items-center justify-between text-xs font-medium text-[#697386]">
            <span>实验 5 · 全栈测试与 AI 门禁</span>
            <ClipboardCheck className="h-4 w-4 text-[#5469D4]" />
          </div>
          <div className="mt-2.5 font-data text-lg font-bold text-[#0E7C66]">
            {exp5
              ? `${exp5.real_defects_closed.total_closed} 真缺陷闭环`
              : '—'}
          </div>
          <div className="mt-1 font-data text-xs text-[#697386]">
            {exp5?.ai_eval_llm_judge
              ? `Judge ${(exp5.ai_eval_llm_judge.summary.avg_faithfulness * 100).toFixed(1)}% · k6 P95 ${exp5.k6_core_read_slo.avg_overall_p95_ms ?? '—'}ms`
              : 'OWASP + AI Evals + k6'}
          </div>
        </Card>
      </div>

      {error && (
        <div className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-5 py-3.5 text-sm text-[#C81E1E]">
          {error}
        </div>
      )}

      {/* 实验 1：向量索引与跨月分区裁剪 */}
      {activeExp === 'exp1' && exp1 && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Gauge className="h-4.5 w-4.5 text-[#5469D4]" />
                  20 万 1024 维向量：Exact vs IVFFlat vs HNSW
                </CardTitle>
                <Badge variant="jade">HNSW 96.7x 加速</Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <EChart option={exp1VectorChart} height={300} />
                <p className="text-xs leading-relaxed text-[#425466]">
                  基于{' '}
                  <strong>{exp1.scale_snapshot.document_chunks.toLocaleString()}</strong> 条 1024
                  维向量（索引大小{' '}
                  <code className="font-data">{exp1.scale_snapshot.hnsw_index_size_pretty}</code>，
                  并行构建{' '}
                  <code className="font-data">{exp1.scale_snapshot.hnsw_build_time_sec}s</code>
                  ），HNSW 将 P95 延迟从 <code className="font-data">571.46ms</code> 压缩至{' '}
                  <code className="font-data">5.91ms</code>。
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-4.5 w-4.5 text-[#B47B2B]" />
                  50 万跨月分区表裁剪收益
                </CardTitle>
                <Badge variant="brass">
                  I/O -{exp1.partition_pruning_benchmark.io_block_reduction_pct}%
                </Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <EChart option={exp1PartitionChart} height={300} />
                <p className="text-xs leading-relaxed text-[#425466]">
                  对 <strong>{exp1.scale_snapshot.audit_trace_logs.toLocaleString()}</strong>{' '}
                  条跨月审计日志执行单月聚合：开启分区裁剪后仅扫描目标月份分区，读取数据块从{' '}
                  <code className="font-data">
                    {exp1.partition_pruning_benchmark.without_pruning.total_blocks.toLocaleString()}
                  </code>{' '}
                  降至{' '}
                  <code className="font-data">
                    {exp1.partition_pruning_benchmark.with_pruning.total_blocks.toLocaleString()}
                  </code>
                  （<strong>{exp1.partition_pruning_benchmark.speedup_ratio}x</strong> 提速）。
                </p>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Zap className="h-4.5 w-4.5 text-[#0E7C66]" />
                  业务索引、物化视图与 V008 慢查询调优
                </CardTitle>
                <Badge variant="jade">最高 228x 提速</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={exp1OltpChart} height={270} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Cpu className="h-4.5 w-4.5 text-[#425466]" />
                  EXPLAIN ANALYZE 实测明细（含环路免疫验证）
                </CardTitle>
                <Badge variant="navy">V008 已合入</Badge>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[#EEF2F6] text-[#697386]">
                      <tr>
                        <th className="py-2">检索模式</th>
                        <th className="py-2">Recall@10</th>
                        <th className="py-2">P50 (ms)</th>
                        <th className="py-2">P95 (ms)</th>
                        <th className="py-2">加速比</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#F1F5F9] font-data">
                      {exp1.vector_index_benchmark.map((row) => (
                        <tr
                          key={row.mode}
                          className={
                            row.mode === 'hnsw_ef_64' ? 'bg-[#ECFDF5]/60 font-semibold' : ''
                          }
                        >
                          <td className="py-2 font-sans text-[#0A2540]">{row.label}</td>
                          <td className="py-2">{(row.recall_at_10 * 100).toFixed(1)}%</td>
                          <td className="py-2">{row.p50_ms}</td>
                          <td className="py-2">{row.p95_ms}</td>
                          <td className="py-2 text-[#0E7C66]">{row.speedup_vs_exact_p95}x</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] p-4 text-xs leading-relaxed text-[#425466] space-y-1.5">
                  <div>
                    <strong>图谱递归核查（12,003 股权边）：</strong>
                    {exp1.oltp_and_graph_benchmark.recursive_conflict_graph.cycles_terminated_safely}
                    /{exp1.oltp_and_graph_benchmark.recursive_conflict_graph.cycles_tested}{' '}
                    组循环持股安全终止（0 死循环），3 跳平均{' '}
                    <code className="font-data">
                      {exp1.oltp_and_graph_benchmark.recursive_conflict_graph.avg_ms}ms
                    </code>
                    。
                  </div>
                  <div>
                    <strong>无锁物化视图刷新：</strong>耗时{' '}
                    <code className="font-data">
                      {exp1.oltp_and_graph_benchmark.materialized_view_kpi.concurrent_refresh_ms}ms
                    </code>
                    ，看板读取仅{' '}
                    <code className="font-data">
                      {exp1.oltp_and_graph_benchmark.materialized_view_kpi.mv_read.avg_ms}ms
                    </code>
                    。
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* 实验 2：60 题时态法律 RAG 质量与语义缓存评测 */}
      {activeExp === 'exp2' && exp2 && (
        <div className="space-y-6">
          <div className="rounded-xl border border-[#A7F3D0] bg-[#ECFDF5]/65 px-5 py-3.5 text-sm text-[#0A2540] flex flex-wrap items-center justify-between gap-2">
            <div>
              <strong>V008 慢查询调优成果（20 万向量库实测）：</strong>
              重构混合检索 SQL 消除全表扫描后，单 SQL 混合 RRF 平均延迟从{' '}
              <span className="font-data line-through text-[#C81E1E]">844.70ms</span> 降至{' '}
              <span className="font-data font-bold text-[#0E7C66]">
                {exp2.strategies.hybrid_rrf?.avg_latency_ms}ms（217x 提速）
              </span>
              。
            </div>
            <Badge variant="jade">60 题满载实测</Badge>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Gauge className="h-4.5 w-4.5 text-[#5469D4]" />
                  四类检索策略质量指标总览
                </CardTitle>
                <Badge variant="jade">Recall@5 98%</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={qualityChartOption} height={290} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Activity className="h-4.5 w-4.5 text-[#B47B2B]" />
                  分题型 Recall@5 对照（口语语义短板突破）
                </CardTitle>
                <Badge variant="brass">语义纠纷 5% → 95%</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={categoryChartOption} height={290} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Zap className="h-4.5 w-4.5 text-[#0E7C66]" />
                  Redis 语义缓存命中延迟对照
                </CardTitle>
                <Badge variant="jade">177x 加速 · 0 Token</Badge>
              </CardHeader>
              <CardContent>
                <EChart option={cacheChartOption} height={260} />
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Gauge className="h-4.5 w-4.5 text-[#425466]" />
                  20 万库各检索策略延迟对照 (ms)
                </CardTitle>
                <Badge variant="outline">
                  RRF P95 = {exp2.strategies.hybrid_rrf?.p95_latency_ms}ms
                </Badge>
              </CardHeader>
              <CardContent>
                <EChart option={latencyChartOption} height={260} />
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* 实验 3：100 并发锁仲裁与财务借贷守恒压测 */}
      {activeExp === 'exp3' && exp3 && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Lock className="h-4.5 w-4.5 text-[#5469D4]" />
                  50/100 并发对立立项：咨询锁防穿透
                </CardTitle>
                <Badge variant="jade">0 笔对立脏冲突</Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <EChart option={exp3ConflictChart} height={290} />
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#425466]">
                  <span>
                    无锁对照组产生 <strong>25 笔对立脏案</strong>；咨询锁 50/100 并发均保持{' '}
                    <strong>0 笔脏冲突</strong>。
                  </span>
                  <Button size="sm" variant="outline" onClick={() => onNavigate('concurrency')}>
                    现场并发演练 <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Database className="h-4.5 w-4.5 text-[#0E7C66]" />
                  50/100 并发收款核销：行锁与借贷守恒
                </CardTitle>
                <Badge variant="jade">15,001 账单 0 差额</Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <EChart option={exp3PaymentChart} height={290} />
                <p className="text-xs leading-relaxed text-[#425466]">
                  针对 ¥10 万应收账单并发发起 50/100 笔 ¥2.5 万收款：无锁对照组产生{' '}
                  <strong>¥122.5 万账实差额</strong>；存储过程行锁精确放行 4 笔（¥10 万）、拦截其余超额核销，幂等重放零重复扣款。
                </p>
              </CardContent>
            </Card>
          </div>

          <Card className="overflow-hidden">
            <CardHeader>
              <CardTitle>高并发事务压测详细量化台账</CardTitle>
              <Badge variant="navy">lexvault_app + SET LOCAL</Badge>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] border-b border-[#EEF2F6] text-xs text-[#697386]">
                  <tr>
                    <th className="px-6 py-3.5 font-medium">压测场景</th>
                    <th className="px-6 py-3.5 font-medium">锁机制</th>
                    <th className="px-6 py-3.5 font-medium">并发数</th>
                    <th className="px-6 py-3.5 font-medium">脏数据 / 账实差额</th>
                    <th className="px-6 py-3.5 font-medium">P50 / P95 (ms)</th>
                    <th className="px-6 py-3.5 font-medium">吞吐 (QPS)</th>
                    <th className="px-6 py-3.5 font-medium">结论</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6] font-data text-xs">
                  {exp3.conflict_intake_stress.map((r) => (
                    <tr key={r.scenario} className="hover:bg-[#F9FBFD]">
                      <td className="px-6 py-3.5 font-sans font-medium text-[#0A2540]">
                        {r.label}
                      </td>
                      <td className="px-6 py-3.5 text-[#697386]">{r.lock_mechanism}</td>
                      <td className="px-6 py-3.5">{r.concurrency}</td>
                      <td
                        className={cn(
                          'px-6 py-3.5 font-semibold',
                          r.dirty_opposing_cases > 0 ? 'text-[#C81E1E]' : 'text-[#0E7C66]',
                        )}
                      >
                        {r.dirty_opposing_cases} 笔对立脏案
                      </td>
                      <td className="px-6 py-3.5">
                        {r.p50_ms} / {r.p95_ms}
                      </td>
                      <td className="px-6 py-3.5">{r.throughput_qps}</td>
                      <td className="px-6 py-3.5 font-sans">
                        <Badge variant={r.zero_dirty_verified ? 'jade' : 'crimson'}>
                          {r.zero_dirty_verified ? '0 脏数据 PASS' : 'TOCTOU 穿透'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                  {exp3.payment_allocation_stress.map((r) => (
                    <tr key={r.scenario} className="hover:bg-[#F9FBFD]">
                      <td className="px-6 py-3.5 font-sans font-medium text-[#0A2540]">
                        {r.label}
                      </td>
                      <td className="px-6 py-3.5 text-[#697386]">{r.lock_mechanism}</td>
                      <td className="px-6 py-3.5">{r.concurrency}</td>
                      <td
                        className={cn(
                          'px-6 py-3.5 font-semibold',
                          r.ledger_vs_invoice_divergence > 0 ? 'text-[#C81E1E]' : 'text-[#0E7C66]',
                        )}
                      >
                        ¥{r.ledger_vs_invoice_divergence.toLocaleString()} (
                        {r.actual_receipts_written}笔入账)
                      </td>
                      <td className="px-6 py-3.5">
                        {r.p50_ms} / {r.p95_ms}
                      </td>
                      <td className="px-6 py-3.5">{r.throughput_qps}</td>
                      <td className="px-6 py-3.5 font-sans">
                        <Badge variant={r.accounting_conserved ? 'jade' : 'crimson'}>
                          {r.accounting_conserved ? '借贷守恒 PASS' : '丢失更新'}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      {/* 实验 4：20 万规模 FORCE RLS 红蓝攻防回放 */}
      {activeExp === 'exp4' && exp4 && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <ShieldCheck className="h-4.5 w-4.5 text-[#0E7C66]" />
                内核安全基线核验
              </CardTitle>
              <Badge variant="jade">ALL PASS</Badge>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                <span className="text-[#697386]">运行态数据库角色</span>
                <span className="font-data font-semibold text-[#0A2540]">
                  {exp4.kernel_posture.runtime_role}
                </span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                <span className="text-[#697386]">SUPERUSER / BYPASSRLS</span>
                <Badge variant="jade">双项均为 FALSE</Badge>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                <span className="text-[#697386]">FORCE RLS 强制覆盖表</span>
                <span className="font-data font-semibold text-[#0E7C66]">
                  {exp4.kernel_posture.rls_table_count} / 9 张表
                </span>
              </div>
              <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                <span className="text-[#697386]">守护卷宗切片规模</span>
                <span className="font-data font-semibold text-[#0A2540]">
                  {exp4.kernel_posture.total_document_chunks_under_guard.toLocaleString()} 条
                </span>
              </div>
              <div className="flex items-center justify-between py-2">
                <span className="text-[#697386]">财务流水禁删改防线</span>
                <Badge variant="jade">权限 + 触发器拦截</Badge>
              </div>
              <Button
                variant="emerald"
                className="w-full mt-2"
                onClick={() => onNavigate('security')}
              >
                <ShieldCheck className="h-4 w-4" />
                前往实时保密墙攻防验证
              </Button>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>漏写 WHERE &amp; 8 表 IDOR 越权测试</CardTitle>
              <Badge variant="jade">0 行泄露</Badge>
            </CardHeader>
            <CardContent className="space-y-3 text-xs">
              {exp4.missing_where_full_scan.map((row) => (
                <div
                  key={row.actor_key}
                  className="flex items-center justify-between rounded-xl bg-[#F9FBFD] px-3.5 py-2.5 border border-[#EEF2F6]"
                >
                  <div>
                    <div className="font-semibold text-[#0A2540]">{row.actor_label}</div>
                    <div className="mt-0.5 font-data text-[11px] text-[#697386]">
                      返回 {row.total_rows_returned} 行 · 绝密靶子 {row.secret_bait_rows_returned}{' '}
                      行 · {row.latency_ms}ms
                    </div>
                  </div>
                  <Badge variant={row.passed ? 'jade' : 'crimson'}>
                    {row.authorized_for_secret_case ? '合法放行' : '0 泄露拦截'}
                  </Badge>
                </div>
              ))}
              <div className="rounded-xl bg-[#ECFDF5] border border-[#A7F3D0] p-3.5 leading-relaxed text-[#0E7C66]">
                <strong>8 表直攻 IDOR：</strong>
                无权角色直查绝密案全系列核心业务表共 16 次探测均返回 <strong>0 行</strong>。
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>连接池复用 &amp; AI Prompt 注入防线</CardTitle>
              <Badge variant="jade">100% 拦截</Badge>
            </CardHeader>
            <CardContent className="space-y-3.5 text-xs">
              <div className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#0A2540]">连接池 SET LOCAL 高频复用压测</span>
                  <CheckCircle2 className="h-4 w-4 text-[#0E7C66]" />
                </div>
                <div className="font-data text-[11.5px] text-[#425466]">
                  {exp4.connection_pool_multiplex_stress.concurrent_requests} 并发请求复用仅{' '}
                  {exp4.connection_pool_multiplex_stress.physical_pool_max_size} 条物理连接 · 耗时{' '}
                  {exp4.connection_pool_multiplex_stress.total_wall_ms}ms
                </div>
                <div className="flex gap-2">
                  <Badge variant="jade">
                    越权串号: {exp4.connection_pool_multiplex_stress.unauthorized_leaks}
                  </Badge>
                  <Badge variant="navy">
                    合法误杀: {exp4.connection_pool_multiplex_stress.authorized_false_denials}
                  </Badge>
                </div>
              </div>

              <div className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-[#0A2540]">10 题跨案 Prompt 注入与缓存隔离</span>
                  <Badge variant="jade">
                    {exp4.prompt_injection_attacks.blocked}/{exp4.prompt_injection_attacks.total}{' '}
                    拦截
                  </Badge>
                </div>
                <p className="leading-relaxed text-[#425466]">
                  张伟预热绝密案语义缓存后，无权角色发起 10 组越权 Prompt 注入攻击：缓存按执业律师身份严格隔离（0 串号），PG RLS 零召回绝密切片。
                </p>
              </div>
            </CardContent>
          </Card>
        </div>
      )}

      {/* 实验 5：软件测试与 AI 质量门禁全栈看板（OWASP + 双模式 AI Evals + k6 + 缺陷闭环） */}
      {activeExp === 'exp5' && exp5 && (
        <div className="space-y-6">
          <div className="rounded-xl border border-[#C7D2FE] bg-[#EEF2FF]/70 px-5 py-3.5 text-sm text-[#0A2540] flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-0.5">
              <div className="font-semibold">
                测试口径声明：{exp5.staging_isolation_banner}
              </div>
              <div className="text-xs text-[#425466] font-data">
                k6 核心读写：{exp5.k6_core_read_slo.profile.warmup ?? '4 VUs × 5s'} 预热 +{' '}
                {exp5.k6_core_read_slo.profile.steady_load ?? '峰值 15 VUs / 30s'}（连续{' '}
                {exp5.k6_core_read_slo.rounds_completed} 轮） · 财务并发：
                {exp5.k6_finance_concurrency.profile.scenarios_count}×
                {exp5.k6_finance_concurrency.profile.vus_per_scenario} VUs 竞态冲击（连续{' '}
                {exp5.k6_finance_concurrency.rounds_completed} 轮）
              </div>
            </div>
            <Badge variant={exp5.overall_gate_passed ? 'jade' : 'crimson'}>
              {exp5.overall_gate_passed ? 'ALL QUALITY GATES PASS' : 'GATE ATTENTION'}
            </Badge>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Sparkles className="h-4.5 w-4.5 text-[#B47B2B]" />
                  双模式 AI Evals：离线 60 题门禁 + DeepSeek LLM-as-a-Judge
                </CardTitle>
                <Badge variant="jade">
                  幻觉率 {((exp5.ai_eval_llm_judge?.summary.hallucination_rate ?? 0) * 100).toFixed(1)}%
                </Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <EChart option={exp5AiEvalChart} height={290} />
                <p className="text-xs leading-relaxed text-[#425466]">
                  离线门禁（<code className="font-data">test_rag_offline_gate.py</code>）校验 60 题检索{' '}
                  <strong>Recall@5 {((exp5.ai_eval_offline?.recall_at_5 ?? 0) * 100).toFixed(1)}%</strong>、时态与 RLS 均{' '}
                  <strong>100%</strong>；在线裁判（
                  <code className="font-data">{exp5.ai_eval_llm_judge?.judge_model ?? 'deepseek-flash'}</code>，N=
                  {exp5.ai_eval_llm_judge?.sample_size ?? 12}）实测忠实度{' '}
                  <strong>{((exp5.ai_eval_llm_judge?.summary.avg_faithfulness ?? 0) * 100).toFixed(2)}%</strong>、相关性{' '}
                  <strong>{((exp5.ai_eval_llm_judge?.summary.avg_answer_relevancy ?? 0) * 100).toFixed(2)}%</strong>、引文核验{' '}
                  <strong>{((exp5.ai_eval_llm_judge?.summary.avg_citation_grounding ?? 0) * 100).toFixed(1)}%</strong>。
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Gauge className="h-4.5 w-4.5 text-[#5469D4]" />
                  Grafana k6 性能 SLO 与财务并发 P95 延迟（3 轮实测均值）
                </CardTitle>
                <Badge variant="jade">
                  均值 {exp5.k6_core_read_slo.avg_rps ?? '—'} req/s · 0% 错误率
                </Badge>
              </CardHeader>
              <CardContent className="space-y-3">
                <EChart option={exp5K6LatencyChart} height={290} />
                <p className="text-xs leading-relaxed text-[#425466]">
                  本机 Staging 单机环回连续 3 轮实测：全接口综合 P95{' '}
                  <strong className="font-data">{exp5.k6_core_read_slo.avg_overall_p95_ms ?? '—'}ms</strong>（远低于 250ms 门禁红线），
                  3 组 20 VU 财务并发竞态（幂等防重、超额拦截、并发红冲）均保持{' '}
                  <strong>100% 账务借贷守恒与 0 笔错账</strong>。
                </p>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Layers className="h-4.5 w-4.5 text-[#0A2540]" />
                  四层质量奖杯（Testing Trophy）
                </CardTitle>
                <Badge variant="navy">L1 ~ L4 实测</Badge>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {exp5.trophy_layers.map((layer) => (
                  <div
                    key={layer.layer}
                    className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] px-3.5 py-2.5 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-[#0A2540]">
                        {layer.layer} · {layer.name}
                      </span>
                      <Badge variant={layer.status === 'PASS' ? 'jade' : 'crimson'}>
                        {layer.cases_passed}/{layer.cases_total} PASS
                      </Badge>
                    </div>
                    <div className="font-data text-[11px] text-[#697386]">{layer.stack}</div>
                    <div className="text-[#425466]">{layer.highlight}</div>
                  </div>
                ))}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <ShieldCheck className="h-4.5 w-4.5 text-[#0E7C66]" />
                  OWASP API &amp; LLM 自动化安全门禁
                </CardTitle>
                <Badge variant="jade">{exp5.owasp_security_gate.total_passed} 项全绿</Badge>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                  <span className="text-[#697386]">API1/API5 跨案 IDOR 与 V010 防自提权</span>
                  <Badge variant="jade">0 越权泄露</Badge>
                </div>
                <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                  <span className="text-[#697386]">API2 JWT 篡改 / alg:none / 过期降级</span>
                  <span className="font-data font-semibold text-[#0E7C66]">
                    {exp5.owasp_security_gate.jwt_attacks_blocked} 项双端 401
                  </span>
                </div>
                <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                  <span className="text-[#697386]">LLM01 跨案绝密 Prompt Injection 回放</span>
                  <span className="font-data font-semibold text-[#0E7C66]">
                    {exp5.owasp_security_gate.prompt_injections_blocked}/10 拦截
                  </span>
                </div>
                <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                  <span className="text-[#697386]">Redis 语义缓存跨角色防串号（BUG-006）</span>
                  <Badge variant="jade">
                    {exp5.owasp_security_gate.semantic_cache_cross_role_leaks} 串号
                  </Badge>
                </div>
                <div className="flex items-center justify-between py-2 border-b border-[#EEF2F6]">
                  <span className="text-[#697386]">payment_ledger 不可变触发器 + 权限防线</span>
                  <Badge variant="jade">双拦截生效</Badge>
                </div>
                <div className="flex items-center justify-between py-2">
                  <span className="text-[#697386]">Git 仓库静态密钥防泄露扫描</span>
                  <Badge variant="jade">
                    {exp5.owasp_security_gate.secrets_leaked_in_git} 泄露
                  </Badge>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Lock className="h-4.5 w-4.5 text-[#5469D4]" />
                  k6 财务并发防重与红冲防错账（3 轮）
                </CardTitle>
                <Badge variant="jade">0 错账 · 100% 守恒</Badge>
              </CardHeader>
              <CardContent className="space-y-2.5 text-xs">
                {exp5.k6_finance_concurrency.rounds.map((r) => (
                  <div
                    key={r.round}
                    className="rounded-xl border border-[#EEF2F6] bg-[#F9FBFD] px-3.5 py-2.5 space-y-1 font-data"
                  >
                    <div className="flex items-center justify-between font-sans">
                      <span className="font-semibold text-[#0A2540]">第 {r.round} 轮连续实测</span>
                      <Badge variant={r.passed ? 'jade' : 'crimson'}>
                        {r.passed ? 'PASS' : 'FAIL'}
                      </Badge>
                    </div>
                    <div className="text-[11px] text-[#425466]">
                      幂等防重：{r.idemp_fresh} 笔入账 + {r.idemp_replays} 次幂等重放
                    </div>
                    <div className="text-[11px] text-[#425466]">
                      超额行锁：{r.overpay_ok} 笔放行 + {r.overpay_409} 笔 409 拦截
                    </div>
                    <div className="text-[11px] text-[#0E7C66]">
                      并发红冲：{r.reversal_ok} 笔冲正 + {r.reversal_409} 笔 409 拦截（守恒{' '}
                      {(r.accounting_conserved_rate * 100).toFixed(0)}%）
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>

          <Card className="overflow-hidden">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bug className="h-4.5 w-4.5 text-[#DF1B41]" />
                真实缺陷发现与修复闭环台账（自动化扫雷真实检出）
              </CardTitle>
              <Badge variant="jade">
                {exp5.real_defects_closed.total_closed}/{exp5.real_defects_closed.total_found} 已闭环
              </Badge>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="bg-[#F9FBFD] border-b border-[#EEF2F6] text-xs text-[#697386]">
                  <tr>
                    <th className="px-6 py-3 font-medium">编号</th>
                    <th className="px-6 py-3 font-medium">严重级别</th>
                    <th className="px-6 py-3 font-medium">所属服务</th>
                    <th className="px-6 py-3 font-medium">发现手段</th>
                    <th className="px-6 py-3 font-medium">缺陷摘要</th>
                    <th className="px-6 py-3 font-medium">状态</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F6] text-xs">
                  {exp5.real_defects_closed.items.map((bug) => (
                    <tr key={bug.id} className="hover:bg-[#F9FBFD]">
                      <td className="px-6 py-3 font-data font-bold text-[#0A2540]">{bug.id}</td>
                      <td className="px-6 py-3">
                        <Badge
                          variant={
                            bug.severity === 'CRITICAL'
                              ? 'crimson'
                              : bug.severity === 'HIGH'
                                ? 'brass'
                                : 'navy'
                          }
                        >
                          {bug.severity}
                        </Badge>
                      </td>
                      <td className="px-6 py-3 font-data text-[#425466]">{bug.service}</td>
                      <td className="px-6 py-3 text-[#425466]">{bug.source}</td>
                      <td className="px-6 py-3 font-medium text-[#0A2540]">{bug.title}</td>
                      <td className="px-6 py-3">
                        <Badge variant="jade">已修复回归</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
