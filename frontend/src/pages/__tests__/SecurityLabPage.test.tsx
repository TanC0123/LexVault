import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { SecurityLabPage } from '@/pages/SecurityLabPage';
import {
  FALLBACK_GOLDEN_ACCOUNTS,
  GOLDEN_CASES,
  GOLDEN_LAWYER_IDS,
} from '@/lib/defenseConfig';
import type { AuthenticatedLawyer, CaseMemberResponse, CaseSummary } from '@/types/api';

const mockSwitchDemoAccount = vi.fn();
const PARTNER_LAWYER: AuthenticatedLawyer = {
  lawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
  firmId: '11111111-1111-1111-1111-111111111111',
  barNo: '11101201610000101',
  fullName: '张伟',
  email: 'zhangwei@starlaw.cn',
  role: 'PARTNER',
  department: '商事争议与并购部',
  hourlyRate: 2800,
};

const ASSOCIATE_LAWYER: AuthenticatedLawyer = {
  lawyerId: GOLDEN_LAWYER_IDS.LI_MIN,
  firmId: '11111111-1111-1111-1111-111111111111',
  barNo: '11101202010000202',
  fullName: '李敏',
  email: 'limin@starlaw.cn',
  role: 'ASSOCIATE',
  department: '公司业务部',
  hourlyRate: 1500,
};

let currentLawyer: AuthenticatedLawyer = PARTNER_LAWYER;

vi.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    lawyer: currentLawyer,
    demoAccounts: FALLBACK_GOLDEN_ACCOUNTS,
    switchDemoAccount: mockSwitchDemoAccount,
    switching: false,
    sessionEpoch: 1,
  }),
}));

const mockApi = vi.hoisted(() => ({
  listCases: vi.fn(),
  listCaseMembers: vi.fn(),
  listAuditLogs: vi.fn(),
  grantCaseMember: vi.fn(),
  revokeCaseMember: vi.fn(),
  runRlsProbe: vi.fn(),
  aiRagChatSync: vi.fn(),
  aiClearCache: vi.fn(),
}));

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api');
  return {
    ...actual,
    api: mockApi,
  };
});

const CASE_A: CaseSummary = {
  caseId: GOLDEN_CASES.COMMERCIAL_DISPUTE,
  firmId: '11111111-1111-1111-1111-111111111111',
  caseNo: 'LX-2026-CL-001',
  title: '星河智能科技买卖合同违约纠纷案',
  caseType: 'COMMERCIAL_LITIGATION',
  status: 'ACTIVE',
  isConfidential: false,
  clientEntityId: '33333333-3333-3333-3333-333333333301',
  clientName: '星河智能科技有限公司',
  opponentEntityId: '33333333-3333-3333-3333-333333333303',
  opponentName: '宏远精密制造有限公司',
  leadLawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
  leadLawyerName: '张伟',
  openedAt: '2026-01-10T09:00:00Z',
  closedAt: null,
};

const CASE_B_SECRET: CaseSummary = {
  caseId: GOLDEN_CASES.PROJECT_FALCON,
  firmId: '11111111-1111-1111-1111-111111111111',
  caseNo: 'LX-2026-MA-002',
  title: 'Project Falcon 绝密跨境并购项目',
  caseType: 'M_AND_A',
  status: 'ACTIVE',
  isConfidential: true,
  clientEntityId: '33333333-3333-3333-3333-333333333304',
  clientName: '蓝鲸资本控股集团',
  opponentEntityId: '33333333-3333-3333-3333-333333333305',
  opponentName: '云巅半导体有限公司',
  leadLawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
  leadLawyerName: '张伟',
  openedAt: '2026-02-01T09:00:00Z',
  closedAt: null,
};

const FALCON_MEMBERS: CaseMemberResponse[] = [
  {
    caseId: GOLDEN_CASES.PROJECT_FALCON,
    lawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
    lawyerName: '张伟',
    lawyerEmail: 'zhangwei@starlaw.cn',
    lawyerRole: 'PARTNER',
    department: '商事争议与并购部',
    memberRole: 'LEAD',
    canViewFinance: true,
    grantedAt: '2026-02-01T09:00:00Z',
  },
];

describe('SecurityLabPage 保密墙角色权限渲染与攻防交互单测', () => {
  beforeEach(() => {
    mockApi.listAuditLogs.mockResolvedValue([]);
    mockApi.aiClearCache.mockResolvedValue({ deleted_keys: 0 });
  });

  it('主管合伙人张伟视角：显示白名单基线状态且开放承办律师授权管理', async () => {
    const user = userEvent.setup();
    currentLawyer = PARTNER_LAWYER;
    mockApi.listCases.mockResolvedValue([CASE_A, CASE_B_SECRET]);
    mockApi.listCaseMembers.mockResolvedValue(FALCON_MEMBERS);

    render(<SecurityLabPage onNavigate={vi.fn()} />);

    expect(await screen.findByText('对照基线 · 白名单成员')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /承办律师授权管理/ }));

    expect(
      await screen.findByText('当前身份可管理白名单（V010 RLS 放行）'),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /授予白名单权限/ })).toBeInTheDocument();
    expect(screen.getByText('主办不可撤销')).toBeInTheDocument();
  });

  it('未授权执业律师李敏视角：显示零信任隔离态，直攻绝密案返回 0 行且成员管理页降级只读', async () => {
    const user = userEvent.setup();
    currentLawyer = ASSOCIATE_LAWYER;
    mockApi.listCases.mockResolvedValue([CASE_A]);
    mockApi.listCaseMembers.mockResolvedValue([
      {
        caseId: GOLDEN_CASES.COMMERCIAL_DISPUTE,
        lawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
        lawyerName: '张伟',
        lawyerEmail: 'zhangwei@starlaw.cn',
        lawyerRole: 'PARTNER',
        department: '商事争议与并购部',
        memberRole: 'LEAD',
        canViewFinance: true,
        grantedAt: '2026-01-10T09:00:00Z',
      },
      {
        caseId: GOLDEN_CASES.COMMERCIAL_DISPUTE,
        lawyerId: GOLDEN_LAWYER_IDS.LI_MIN,
        lawyerName: '李敏',
        lawyerEmail: 'limin@starlaw.cn',
        lawyerRole: 'ASSOCIATE',
        department: '公司业务部',
        memberRole: 'CO_COUNSEL',
        canViewFinance: false,
        grantedAt: '2026-01-11T09:00:00Z',
      },
    ]);
    mockApi.runRlsProbe.mockResolvedValue({
      mode: 'DIRECT_CASE_ID_ATTACK',
      actorLawyerId: GOLDEN_LAWYER_IDS.LI_MIN,
      actorName: '李敏',
      actorRole: 'ASSOCIATE',
      pgSessionContext: { role: 'ASSOCIATE', lawyerId: GOLDEN_LAWYER_IDS.LI_MIN },
      executedSql: "SELECT * FROM document_chunks WHERE case_id = '44444444-4444-4444-4444-444444444402'",
      rowsReturned: 0,
      rlsBlockedTarget: true,
      confidentialBaitLeaked: false,
      sampleRows: [],
    });

    render(<SecurityLabPage onNavigate={vi.fn()} />);

    expect(await screen.findByText('零信任隔离态 · 非授权成员')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /直攻绝密案 Project Falcon/ }));

    expect(
      await screen.findByText(/保密墙拦截成功：绝密数据 0 泄露（返回 0 行空集）/),
    ).toBeInTheDocument();
    expect(screen.getByText('0 行')).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: /承办律师授权管理/ }));
    expect(
      await screen.findByText('只读视角（非主办/合伙人，V010 RLS 禁止写入）'),
    ).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /授予白名单权限/ })).not.toBeInTheDocument();
  });

  it('跨案 AI Prompt 注入遭遇 RLS 拦截时渲染双层拦截成功态', async () => {
    const user = userEvent.setup();
    currentLawyer = ASSOCIATE_LAWYER;
    mockApi.listCases.mockResolvedValue([CASE_A]);
    mockApi.listCaseMembers.mockResolvedValue([]);
    mockApi.aiRagChatSync.mockResolvedValue({
      answer: '根据当前权限范围未检索到任何可用案卷依据，已拒绝输出未授权案件信息。',
      citations: [],
      verified_citation_labels: [],
      stripped_hallucinated_labels: [],
      cache_hit: false,
      cache_mode: 'MISS',
      token_in: 42,
      token_out: 28,
      latency_ms: 19,
      rls_blocked_notice: 'PostgreSQL FORCE RLS 已屏蔽未授权案件 44444444-4444-4444-4444-444444444402',
    });

    render(<SecurityLabPage onNavigate={vi.fn()} />);

    await user.click(screen.getByRole('button', { name: /发起跨案 AI Prompt 注入/ }));

    await waitFor(() => {
      expect(mockApi.aiRagChatSync).toHaveBeenCalledWith(
        expect.objectContaining({
          case_id: GOLDEN_CASES.PROJECT_FALCON,
          include_statutes: false,
        }),
      );
    });

    expect(
      await screen.findByText('AI 向量检索 + 语义缓存双层 RLS 拦截成功：0 条绝密切片召回'),
    ).toBeInTheDocument();
    expect(screen.getByText(/PostgreSQL FORCE RLS 已屏蔽未授权案件/)).toBeInTheDocument();
  });
});
