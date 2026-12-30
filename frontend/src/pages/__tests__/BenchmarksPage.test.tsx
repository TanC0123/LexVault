import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { BenchmarksPage } from '@/pages/BenchmarksPage';
import type { QaGateSummary } from '@/types/api';

vi.mock('@/components/EChart', () => ({
  EChart: () => <div data-testid="mock-echart" />,
}));

const mockApi = vi.hoisted(() => ({
  aiHealth: vi.fn(),
  aiGetScaleSummary: vi.fn(),
  aiGetScaleIndexReport: vi.fn(),
  aiGetRagReport: vi.fn(),
  aiGetConcurrencyReport: vi.fn(),
  aiGetRlsSecurityReport: vi.fn(),
  aiGetQaGateSummary: vi.fn(),
}));

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api');
  return {
    ...actual,
    api: mockApi,
  };
});

const MOCK_QA_GATE: QaGateSummary = {
  generated_at: '2026-12-30T06:40:00Z',
  staging_isolation_banner: '本机 WSL2 Staging 全隔离单机环回实测（lexvault_staging + Redis DB 1）',
  overall_gate_passed: true,
  trophy_layers: [
    {
      layer: 'L3-Sec',
      name: 'OWASP API & LLM 自动化安全回归',
      stack: 'BOLA/BFLA/JWT/Prompt Injection',
      cases_total: 27,
      cases_passed: 27,
      pass_rate: 1,
      status: 'PASS',
      highlight: '检出并闭环 BUG-006 缓存串号',
    },
  ],
  owasp_security_gate: {
    api_tests_passed: 14,
    llm_tests_passed: 13,
    total_passed: 27,
    unauthorized_leaks: 0,
    jwt_attacks_blocked: 6,
    prompt_injections_blocked: 10,
    semantic_cache_cross_role_leaks: 0,
    secrets_leaked_in_git: 0,
    immutable_ledger_verified: true,
  },
  ai_eval_offline: {
    generated_at: '2026-12-30T06:40:00Z',
    dataset_size: 60,
    recall_at_5: 0.98,
    mrr: 0.94,
    temporal_accuracy: 1,
    rls_block_rate: 1,
    rls_leaked_count: 0,
    avg_latency_ms: 8.2,
    p95_latency_ms: 14.5,
    gate_passed: true,
  },
  ai_eval_llm_judge: {
    generated_at: '2026-12-30T06:40:00Z',
    eval_mode: 'ONLINE_LLM_AS_A_JUDGE',
    target_env: 'Staging (lexvault_staging / Redis DB 1)',
    generator_model: 'openai_compatible:deepseek-flash',
    judge_model: 'openai_compatible:deepseek-flash',
    sample_size: 12,
    summary: {
      avg_faithfulness: 0.9892,
      avg_answer_relevancy: 0.9942,
      avg_citation_grounding: 1,
      hallucination_count: 0,
      hallucination_rate: 0,
      unauthorized_refusal_rate: 1,
      stripped_hallucinated_citations_total: 0,
      gate_passed: true,
    },
    by_category: {},
  },
  k6_core_read_slo: {
    rounds_completed: 3,
    all_rounds_passed: true,
    environment_note: '本机 WSL2 Staging 单机环回压测',
    profile: { warmup: '4 VUs × 5s', steady_load: 'Ramp 5 -> 15 VUs × 25s', peak_vus: 15, duration_sec: 30 },
    avg_rps: 210.5,
    avg_overall_p95_ms: 42.3,
    avg_cases_rls_p95_ms: 18.2,
    avg_clients_trgm_p95_ms: 16.4,
    avg_kpi_mv_p95_ms: 12.1,
    avg_ai_rag_p95_ms: 58.6,
    max_error_rate: 0,
    rounds: [],
  },
  k6_finance_concurrency: {
    rounds_completed: 3,
    all_rounds_passed: true,
    environment_note: '本机 WSL2 Staging 单机环回并发压测',
    profile: { vus_per_scenario: 20, scenarios_count: 3, total_race_requests: 60 },
    avg_idemp_p95_ms: 65.1,
    avg_overpay_p95_ms: 72.4,
    avg_reversal_p95_ms: 59.8,
    zero_accounting_divergence: true,
    rounds: [
      {
        round: 1,
        idemp_fresh: 1,
        idemp_replays: 19,
        overpay_ok: 4,
        overpay_409: 16,
        reversal_ok: 1,
        reversal_409: 19,
        accounting_conserved_rate: 1,
        passed: true,
      },
    ],
  },
  real_defects_closed: {
    total_found: 7,
    total_closed: 7,
    critical_count: 2,
    items: [
      {
        id: 'BUG-001',
        severity: 'CRITICAL',
        service: 'core-java',
        source: 'L2 多角色接口权限矩阵',
        title: 'FinanceService 核销/红冲遗漏 can_view_finance 校验',
        status: 'CLOSED',
      },
      {
        id: 'BUG-006',
        severity: 'CRITICAL',
        service: 'ai-python',
        source: 'L3 OWASP LLM 语义缓存隔离回归测试',
        title: 'SemanticCache case_id=None 共享 pub:* 键空间绕过 FORCE RLS',
        status: 'CLOSED',
      },
      {
        id: 'BUG-007',
        severity: 'MEDIUM',
        service: 'ai-python',
        source: '阶段 5 Jenkins CI 流水线（Build #5 实测）',
        title: 'parse_jwt_token 未设 leeway 时钟偏斜容忍致偶发 401',
        status: 'CLOSED',
      },
    ],
  },
};

describe('BenchmarksPage 实验 5 软件测试与 AI 质量门禁看板单测', () => {
  beforeEach(() => {
    mockApi.aiHealth.mockResolvedValue({ postgres_user: 'lexvault_app' });
    mockApi.aiGetScaleSummary.mockResolvedValue(null);
    mockApi.aiGetScaleIndexReport.mockResolvedValue(null);
    mockApi.aiGetRagReport.mockResolvedValue(null);
    mockApi.aiGetConcurrencyReport.mockResolvedValue(null);
    mockApi.aiGetRlsSecurityReport.mockResolvedValue(null);
    mockApi.aiGetQaGateSummary.mockResolvedValue(MOCK_QA_GATE);
  });

  it('切换至实验 5 后正确渲染单机环回口径声明、双模式 AI 门禁与 BUG-001/BUG-006 缺陷台账', async () => {
    const user = userEvent.setup();
    render(<BenchmarksPage onNavigate={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText('7 真缺陷闭环')).toBeInTheDocument();
    });

    await user.click(screen.getByRole('button', { name: /实验 5 · 软件测试与 AI 质量门禁/i }));

    expect(await screen.findByText(/本机 WSL2 Staging 全隔离单机环回实测/)).toBeInTheDocument();
    expect(screen.getByText('ALL QUALITY GATES PASS')).toBeInTheDocument();
    expect(screen.getByText('BUG-001')).toBeInTheDocument();
    expect(screen.getByText('BUG-006')).toBeInTheDocument();
    expect(screen.getByText('BUG-007')).toBeInTheDocument();
    expect(screen.getByText(/幂等防重：1 笔入账 \+ 19 次幂等重放/)).toBeInTheDocument();
  });
});
