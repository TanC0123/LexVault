import type { DemoAccountSummary } from '@/types/api';

/**
 * LexVault 金标准 S001 答辩基线数据的唯一权威事实来源（Single Source of Truth）。
 */
export const GOLDEN_LAWYER_IDS = {
  ZHANG_WEI: '22222222-2222-2222-2222-222222222201',
  LI_MIN: '22222222-2222-2222-2222-222222222202',
  WANG_COMPLIANCE: '22222222-2222-2222-2222-222222222203',
} as const;

export const GOLDEN_ENTITIES = {
  XINGHE_TECH: '33333333-3333-3333-3333-333333333301',
  XINGHE_ROBOT: '33333333-3333-3333-3333-333333333302',
  HONGYUAN: '33333333-3333-3333-3333-333333333303',
  BLUE_WHALE: '33333333-3333-3333-3333-333333333304',
  YUNDIAN: '33333333-3333-3333-3333-333333333305',
  CHENXI: '33333333-3333-3333-3333-333333333308',
  DINGSHENG: '33333333-3333-3333-3333-333333333309',
} as const;

export const GOLDEN_CASES = {
  COMMERCIAL_DISPUTE: '44444444-4444-4444-4444-444444444401',
  PROJECT_FALCON: '44444444-4444-4444-4444-444444444402',
} as const;

export const FALLBACK_GOLDEN_ACCOUNTS: DemoAccountSummary[] = [
  {
    lawyerId: GOLDEN_LAWYER_IDS.ZHANG_WEI,
    firmId: '11111111-1111-1111-1111-111111111111',
    fullName: '张伟',
    email: 'zhangwei@starlaw.cn',
    role: 'PARTNER',
    department: '商事争议与并购部',
    hourlyRate: 2800,
  },
  {
    lawyerId: GOLDEN_LAWYER_IDS.LI_MIN,
    firmId: '11111111-1111-1111-1111-111111111111',
    fullName: '李敏',
    email: 'limin@starlaw.cn',
    role: 'ASSOCIATE',
    department: '公司业务部',
    hourlyRate: 1500,
  },
  {
    lawyerId: GOLDEN_LAWYER_IDS.WANG_COMPLIANCE,
    firmId: '11111111-1111-1111-1111-111111111111',
    fullName: '王合规',
    email: 'wangcompliance@starlaw.cn',
    role: 'RISK_OFFICER',
    department: '风控合规部',
    hourlyRate: 2000,
  },
];

const GOLDEN_ORDER: string[] = [
  GOLDEN_LAWYER_IDS.ZHANG_WEI,
  GOLDEN_LAWYER_IDS.LI_MIN,
  GOLDEN_LAWYER_IDS.WANG_COMPLIANCE,
];

export function selectGoldenDemoAccounts(raw: DemoAccountSummary[]): DemoAccountSummary[] {
  if (!raw || raw.length === 0) return FALLBACK_GOLDEN_ACCOUNTS;
  const matched = GOLDEN_ORDER.map((id) => raw.find((acc) => acc.lawyerId === id)).filter(
    (acc): acc is DemoAccountSummary => Boolean(acc),
  );
  return matched.length > 0 ? matched : raw.slice(0, 3);
}

export function describeActorClearance(role: string): string {
  if (role === 'PARTNER') {
    return '全权主办 · 可查阅普通案与绝密并购案 (Project Falcon)';
  }
  if (role === 'ASSOCIATE') {
    return '常规协办 · 仅可见授权普通案，绝密案受 RLS 内核硬隔离';
  }
  return '合规审计 · 审阅全所非绝密案，绝密并购案仍受保密墙保护';
}

export type ModuleKey =
  | 'conflicts'
  | 'concurrency'
  | 'rag'
  | 'hitl'
  | 'finance'
  | 'security'
  | 'benchmarks';

export interface DefenseStepGuide {
  summary: string;
  steps: string[];
  nextModule?: { key: ModuleKey; label: string };
}

export const DEFENSE_GUIDES: Record<ModuleKey, DefenseStepGuide> = {
  conflicts: {
    summary: '演示 PostgreSQL 3 跳递归股权穿透（环路免疫）与绝密案保密墙脱敏拦截',
    steps: [
      '默认已选「场景 1：2 跳母子公司拦截」，点击「执行核查」→ 观察图谱红线高亮宏远精密 → 星河机器人 → 星河智能科技穿透路径',
      '切换「场景 2：绝密案脱敏拦截」再次核查 → 命中绝密并购案但自动脱敏真名，展示“保密墙与利冲并存”巧思',
      '打开底部「引擎解说」，向老师展示 WITH RECURSIVE 与 SECURITY DEFINER 脱敏逻辑',
    ],
    nextModule: { key: 'concurrency', label: '继续演练：并发抢单咨询锁仲裁' },
  },
  concurrency: {
    summary: '演示双线程同一毫秒代理对立双方抢单立项，由数据库咨询锁严格仲裁「1 放行 + 1 拦截」',
    steps: [
      '确认已选无历史冲突主体「晨曦新能源 vs 鼎盛物流」（若之前演练过，先点顶栏「复原数据」）',
      '点击「触发双线程并发对立立项测试」→ 后端用 CyclicBarrier 同毫秒起跑两个事务',
      '观察右侧结果严格呈现「放行 1 笔 + 拦截 1 笔」，彻底杜绝 TOCTOU 竞态穿透',
    ],
    nextModule: { key: 'rag', label: '继续演练：时态法规检索与原文高亮' },
  },
  rag: {
    summary: '演示按案发基准日切换新旧《公司法》、Redis 语义缓存加速与点击引用 3 秒金色光束定位原文',
    steps: [
      '点击「旧公司法 (2023)」并点选「新旧公司法认缴期限对比」，再切「新公司法 (2025)」重问 → 对比 daterange 时态过滤',
      '再次提问同一问题 → 底部展示 Redis 语义缓存亚毫秒命中且 0 Token 消耗',
      '点击「违约金条款 + 民法典核查」→ 点击回答中的 [卷宗 P.3 §2] 触发左侧原文平滑滚动与 3 秒金色高亮',
    ],
    nextModule: { key: 'hitl', label: '继续演练：AI 4 步检查点审查与 HITL 审批' },
  },
  hitl: {
    summary: '演示 AI 审查代理 4 步数据库检查点持久化与人工审批（HITL）原子落库闭环',
    steps: [
      '点击「启动智能审查」→ 观察 4 步检查点逐一落盘至 PostgreSQL ai_agent_checkpoints（支持断线恢复）',
      '查看生成的结构化提案卡片，强调 AI 严禁直接修改业务表，只写提案等待律师核验',
      '点击「批准原子入库」→ 观察右侧「正式诉讼日程」即时新增带 AI 审批溯源标识的节点',
    ],
    nextModule: { key: 'finance', label: '继续演练：不可变红冲账务与无锁 KPI' },
  },
  finance: {
    summary: '演示 FOR UPDATE 行锁防超核、不可变流水负向红冲与无锁刷新物化视图 KPI',
    steps: [
      '对账单 INV-2026-0001 点「收款核销」→ 先点「测试超额拦截 (409)」触发数据库行锁阻断，再正常核销 ¥50,000',
      '切至「不可变流水与红冲」→ 点击「错账红冲」生成负向红冲凭证，原实收流水永久保留不可删改',
      '切至「合伙人经营 KPI」→ 展示无锁刷新物化视图毫秒级渲染全所创收与回款率',
    ],
    nextModule: { key: 'security', label: '进入答辩高潮：FORCE RLS 保密墙攻防' },
  },
  security: {
    summary: '答辩高潮：现场切换无权执业律师，证明即便代码漏写 WHERE 或遭遇 AI 注入仍返回 0 行',
    steps: [
      '保持「张伟（主管合伙人）」点击演练 2 直攻绝密案 → 对照基线正常读出 Project Falcon 3.85 亿报价',
      '一键切换至「李敏（执业律师）」→ 依次触发漏写 WHERE、绝密 ID 直攻与跨案 AI Prompt 注入',
      '展示三次越权探测全部静默返回 0 行，并打开「引擎解说」展示 SET LOCAL 事务隔离证据',
    ],
    nextModule: { key: 'benchmarks', label: '收官展示：84 万满载压测与量化评测' },
  },
  benchmarks: {
    summary: '用 84 万满载实测落盘工件与全栈质量门禁（Exp 5）为整场答辩做硬核量化收官',
    steps: [
      '实验 1：20 万 1024 维向量 HNSW 96.7x 提速；50 万跨月分区裁剪减少 91.2% I/O',
      '实验 2：V008 慢查询调优 217x 提速；60 题法律评测 98% Recall@5',
      '实验 3 & 4：100 并发 0 脏数据、15,001 账单 0 差额、95 次越权探测 0 行泄露',
      '实验 5：展示 Vitest + Schemathesis + OWASP API/LLM + DeepSeek Judge + k6 3 轮门禁与 6 项真实缺陷闭环',
    ],
  },
};
