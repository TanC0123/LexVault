import { useState } from 'react';
import {
  Activity,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  Layers,
  Maximize2,
  Minimize2,
  ShieldCheck,
  Trash2,
  Zap,
} from 'lucide-react';
import { clearEngineTraces, useEngineTraces } from '@/lib/xray';
import { cn, roleLabel, shortId } from '@/lib/utils';
import type { EngineTraceEntry } from '@/types/api';

interface EngineXRayProps {
  open: boolean;
  onToggle: () => void;
}

interface TraceNarration {
  title: string;
  category: string;
  narrative: string;
  guardrailNote: string;
}

function buildTraceNarration(entry: EngineTraceEntry): TraceNarration {
  const path = entry.path.toLowerCase();
  const sql = (entry.trace.sql_or_proc || '').toLowerCase();
  const roleName = roleLabel(entry.trace.rls_context?.role);
  const cacheText = String(entry.trace.cache || '');
  const isCacheHit =
    cacheText.includes('HIT') ||
    cacheText.includes('EXACT') ||
    cacheText.includes('SEMANTIC');
  const rows = entry.trace.rows_returned;

  if (path.includes('demo-reset') || sql.includes('sp_reset_demo_sandbox')) {
    return {
      title: '外科手术式复原 S001 金标准演练数据',
      category: '演练环境复原',
      narrative:
        '通过受控存储过程在单事务内清理本次演练产生的新增案件、审批提案、核销流水与冲突记录，精准恢复初始金标准状态与保密墙白名单，同时 100% 保留 84 万满载压测底库。',
      guardrailNote: '业务账号 lexvault_app 依然严禁直接改删财务流水，复原操作完成后触发器立即保持激活。',
    };
  }

  if (path.includes('concurrent-demo') || sql.includes('advisory')) {
    return {
      title: '双线程并发立项与咨询锁仲裁',
      category: '并发安全验证',
      narrative:
        '后端同时发起对立双方的立项申请，PostgreSQL 通过规范化实体对咨询锁（pg_advisory_xact_lock）在事务内严格串行化仲裁，确保高并发下绝对不会同时放行相互冲突的案件。',
      guardrailNote: '事务提交后自动释放咨询锁，无需应用层分布式锁即可彻底杜绝 TOCTOU 竞态穿透。',
    };
  }

  if (path.includes('intake') || sql.includes('sp_check_and_create_case')) {
    return {
      title: '案件立项与 3 跳利益冲突递归核查',
      category: '利益冲突引擎',
      narrative: `当前以「${roleName}」身份提交立项申请，数据库存储过程在单事务内执行 3 跳股权递归穿透（内置环路检测防死循环）；若命中绝密在办案则自动脱敏拦截，无冲突则原子创建案件并授予主办权限。`,
      guardrailNote: '使用 WITH RECURSIVE 股权穿透 + 保密墙脱敏策略，兼顾风控严谨与客户隐私。',
    };
  }

  if (path.includes('rls-probe')) {
    return {
      title: '保密墙（FORCE RLS）红蓝攻防探测',
      category: '安全防线验证',
      narrative: `系统以「${roleName}」的事务级身份（SET LOCAL）直接向 PostgreSQL 发起越权或漏写 WHERE 的探测查询。数据库内核在返回数据进入应用内存前自动强制过滤，本次实际返回 ${rows ?? 0} 行。`,
      guardrailNote: '业务账号 lexvault_app 无特权且禁止绕过 RLS，即便代码疏漏也不会泄露绝密并购案。',
    };
  }

  if (path.includes('/rag/') || entry.transport === 'SSE' || sql.includes('hybrid_legal_search')) {
    return {
      title: isCacheHit
        ? '时态法律检索（命中 Redis 语义缓存）'
        : '时态法律混合检索与可溯源 AI 作答',
      category: '时态法律 RAG',
      narrative: isCacheHit
        ? `本次提问命中按「律师身份 + 案件 + 基准日」隔离的 Redis 语义缓存，耗时仅 ${entry.trace.latency_ms ?? 0} ms 且零大模型 Token 消耗，同时严格防止跨身份缓存串号。`
        : `在「${roleName}」的 RLS 授权边界内，单条 SQL 联合执行 pgvector HNSW 语义检索、GIN 全文检索与 daterange 有效法条时态过滤，并对 AI 生成的每个引用角标执行防幻觉核验。`,
      guardrailNote: '检索与缓存均绑定当前执业律师隔离空间，确保绝密卷宗绝不被越权召回。',
    };
  }

  if (path.includes('case-review') || path.includes('/ai/agents/') || path.includes('/agent/')) {
    return {
      title: '办案审查 Agent 与检查点持久化',
      category: 'AI 协作代理',
      narrative:
        'AI 审查代理按 4 个步骤依次分析卷宗、核查风险并抽取法定时效，每一步均持久化至 PostgreSQL 检查点表（支持断线恢复）；AI 仅写入待审提案表，严禁直接修改核心业务表。',
      guardrailNote: '严格遵循双服务写边界与 HITL 人工把关机制，确保 AI 建议须经律师批准后方可生效。',
    };
  }

  if (path.includes('/cases/') && path.includes('/members')) {
    return {
      title:
        entry.method === 'GET'
          ? '查询案件承办律师与保密墙白名单'
          : entry.method === 'DELETE'
            ? '撤销案件承办律师保密墙授权'
            : '授予案件承办律师保密墙白名单权限',
      category: '保密墙权限管理',
      narrative: `当前以「${roleName}」身份操作 case_members 授权表。PostgreSQL V010 行级安全策略仅放行主办律师或同案合伙人修改成员名单，彻底杜绝无权律师自我提权。`,
      guardrailNote: '授权或撤销立即在 PostgreSQL FORCE RLS 内核生效，影响 8 张案件与 AI 表。',
    };
  }

  if (path.includes('/proposals/') && (path.includes('approve') || path.includes('reject'))) {
    return {
      title: path.includes('approve') ? 'HITL 批准 AI 提案并原子入库' : 'HITL 人工驳回 AI 提案',
      category: '人工审批闭环',
      narrative: path.includes('approve')
        ? `经「${roleName}」核验引用条款后批准该提案，Java 核心服务在一个 ACID 事务内将提案正式写入诉讼日程或工时表，并记录 source_proposal_id 实现全链路溯源。`
        : `「${roleName}」经人工复核已驳回该条 AI 建议，提案状态留痕归档，核心业务表保持不受影响。`,
      guardrailNote: '状态机校验防止重复审批，业务写入统一收口于 Java 核心事务服务。',
    };
  }

  if (path.includes('/payments/allocate') || sql.includes('sp_allocate_payment')) {
    return {
      title: '应收账单收款核销（行锁防超核）',
      category: '财务合规内核',
      narrative:
        '调用 PostgreSQL 存储过程对目标账单加行级排他锁（SELECT ... FOR UPDATE），结合唯一银行回单幂等键校验余额，防止并发超额核销或网络重试造成的重复扣款。',
      guardrailNote: '流水仅允许追加写入，账单实收余额与不可变流水表严格保持借贷守恒。',
    };
  }

  if (path.includes('/reverse') || sql.includes('sp_reverse_payment')) {
    return {
      title: '不可变流水错账负向红冲',
      category: '财务合规内核',
      narrative:
        '原收款凭证永久保留不可修改或删除；数据库存储过程原子生成一笔等额负向红冲凭证（REVERSAL_RED_INK）并同步回退账单已收余额，完整留存财务审计链路。',
      guardrailNote: 'payment_ledger 由数据库权限与触发器双重禁止 UPDATE / DELETE。',
    };
  }

  if (path.includes('/documents') && entry.method === 'POST') {
    return {
      title: '文书上传升版与 Outbox 事务入库',
      category: '跨服务向量化',
      narrative:
        'Java 核心服务在同一数据库事务内计算文件 SHA-256 指纹、失效旧版切片并写入 Outbox 事件表，随后经由 Redis Stream 交由 Python Worker 异步解析与向量化。',
      guardrailNote: 'Transactional Outbox 模式确保文件元信息落库与异步建索引最终一致、永不丢消息。',
    };
  }

  if (path.includes('/outbox') || path.includes('/ingest')) {
    return {
      title: '跨服务 Outbox 同步与文书切片向量化',
      category: '跨服务向量化',
      narrative:
        '将待处理的文书事件投递至 Redis Stream 并由 Python AI Worker 消费解析，切分为带页码段号锚点的结构化段落，同步生成 1024 维语义向量。',
      guardrailNote: '切片锚点（页码与段号）支撑审理台点击 AI 引用即可高亮定位原文。',
    };
  }

  if (path.includes('/audit-logs') || sql.includes('audit_trace_logs')) {
    return {
      title: '按月分区安全审计流水查询',
      category: '合规审计',
      narrative: `查询 PostgreSQL 按月 Range 分区审计表，返回最新 ${rows ?? 0} 条记录。V008 索引优化后在 50 万级跨月日志规模下仍保持亚毫秒级响应。`,
      guardrailNote: '结合分区键裁剪与复合倒序索引，兼顾海量合规留痕与极速检索。',
    };
  }

  if (path.includes('/benchmarks')) {
    return {
      title: '加载海量压测与量化实验工件',
      category: '系统性能评测',
      narrative:
        '读取基于 1 万案件、20 万向量切片与 50 万分区日志实测落盘的 4 组量化评测报告，包含 HNSW 索引曲线、60 题 RAG 质量评测、100 并发锁压测与 RLS 红蓝回放。',
      guardrailNote: '全部图表数据均来源于真实数据库压测落盘 JSON 工件，可随时复现校验。',
    };
  }

  if (path.includes('/clients') && path.includes('q=')) {
    return {
      title: '客户名称 pg_trgm 模糊查重',
      category: '客户风控',
      narrative: `使用 PostgreSQL pg_trgm 三元组 GIN 索引对客户法定名称进行相似度模糊查重，命中 ${rows ?? 0} 个潜在相似主体，辅助识别简称或错别字绕过风险。`,
      guardrailNote: 'GIN 三元组索引替代全表模糊扫描，在数千主体规模下毫秒级返回相似度排序。',
    };
  }

  if (path.includes('/kpi')) {
    return {
      title: '合伙人经营 KPI 看板读取',
      category: '经营分析',
      narrative:
        '直接读取 PostgreSQL 无锁刷新物化视图（mv_firm_kpi_summary），避免实时关联多张大表聚合造成的查询抖动，同时支持 CONCURRENTLY 在线无阻塞刷新。',
      guardrailNote: '物化视图查询将复杂多表统计耗时由数十毫秒压缩至亚毫秒级。',
    };
  }

  if (path.includes('/cases')) {
    return {
      title: '查询当前律师授权可见案件列表',
      category: '案件协作',
      narrative: `当前会话以「${roleName}」身份注入数据库事务上下文（SET LOCAL），PostgreSQL 自动按保密墙白名单过滤并返回 ${rows ?? 0} 个有权访问的案件。`,
      guardrailNote: '无权访问的绝密案件在数据库层即被自动隐身，不会泄露案号或标题。',
    };
  }

  return {
    title:
      entry.trace.service === 'ai-python'
        ? 'AI 审理引擎实时交互请求'
        : '律所核心业务数据库操作',
    category: entry.trace.service === 'ai-python' ? 'AI 引擎' : '核心业务',
    narrative: `已以「${roleName}」的事务级行安全上下文完成本次 ${entry.method} 请求，耗时 ${entry.trace.latency_ms ?? 0} ms，返回 ${rows ?? 0} 条数据记录。`,
    guardrailNote: '全链路自动透传 Base64 引擎遥测头，实时呈现底层 SQL 与安全策略状态。',
  };
}

export function EngineXRay({ open, onToggle }: EngineXRayProps) {
  const traces = useEngineTraces();
  const [filter, setFilter] = useState<'ALL' | 'core-java' | 'ai-python'>('ALL');
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [tallMode, setTallMode] = useState<boolean>(false);

  const filtered = traces.filter((t) => {
    if (filter === 'ALL') return true;
    return t.trace.service === filter;
  });

  const activeEntry: EngineTraceEntry | undefined =
    filtered.find((t) => t.id === selectedId) || filtered[0];

  const latest = traces[0];
  const latestNarration = latest ? buildTraceNarration(latest) : null;
  const activeNarration = activeEntry ? buildTraceNarration(activeEntry) : null;

  return (
    <section
      aria-label="底层引擎实时解说与内核透视面板"
      className={cn(
        'fixed bottom-0 left-0 right-0 z-40 border-t border-[#D8E1EB] bg-white/95 text-[#0A2540] backdrop-blur-lg transition-all duration-200 flex flex-col shadow-[0_-12px_36px_-10px_rgba(10,37,64,0.12)]',
        open ? (tallMode ? 'h-[520px]' : 'h-[390px]') : 'h-12',
      )}
    >
      {/* Subtle brand top hairline when expanded */}
      {open && (
        <div className="pointer-events-none h-[2px] w-full shrink-0 bg-gradient-to-r from-[#5469D4] via-[#38BDF8] to-[#C6923A]" />
      )}

      {/* Persistent Editorial Status Bar (always clear & readable for live defense) */}
      <div className="mx-auto flex h-12 w-full max-w-[1380px] shrink-0 items-center justify-between gap-4 px-5 sm:px-8">
        <button
          type="button"
          onClick={onToggle}
          className="flex items-center gap-2.5 text-left cursor-pointer group shrink-0"
        >
          <span className="inline-flex h-2.5 w-2.5 rounded-full bg-[#0E9F6E] ring-4 ring-[#0E9F6E]/15" />
          <Activity className="h-4 w-4 text-[#5469D4]" />
          <span className="text-[13px] font-semibold text-[#0A2540] group-hover:text-[#4F46E5] transition-colors">
            底层引擎实时解说
          </span>
          <span className="hidden sm:inline-flex items-center rounded-full bg-[#F1F5F9] px-2 py-0.5 text-[11px] font-medium text-[#425466]">
            {traces.length} 条记录
          </span>
        </button>

        {/* Human-Readable Live Ticker of Latest Operation */}
        {latest && latestNarration ? (
          <button
            type="button"
            onClick={() => {
              setSelectedId(latest.id);
              if (!open) onToggle();
            }}
            className="hidden md:flex flex-1 items-center gap-2.5 overflow-hidden text-left text-xs text-[#425466] hover:text-[#0A2540] cursor-pointer"
          >
            <span className="shrink-0 rounded-full bg-[#EEF2FF] px-2.5 py-0.5 text-[11px] font-semibold text-[#3B4FB8]">
              {latestNarration.category}
            </span>
            <span className="truncate font-medium text-[#0A2540]">
              刚刚执行：{latestNarration.title}
            </span>
            <span className="shrink-0 text-[#8792A2]">·</span>
            <span className="shrink-0 text-[#0E7C66] font-medium">
              安全视角：{roleLabel(latest.trace.rls_context?.role)}
            </span>
            <span className="shrink-0 rounded-md bg-[#F6F9FC] border border-[#E3E8EE] px-1.5 py-0.5 font-data text-[11px] text-[#425466]">
              {latest.trace.latency_ms ?? 0} ms
            </span>
          </button>
        ) : (
          <div className="hidden md:block flex-1 text-xs text-[#697386]">
            在上方执行任意业务操作后，这里将同步用白话解说底层 PostgreSQL 安全隔离、索引路径与 AI 引擎状态。
          </div>
        )}

        {/* Right Controls */}
        <div className="flex items-center gap-1.5 shrink-0">
          {open && (
            <>
              <div className="hidden sm:flex items-center rounded-lg border border-[#E3E8EE] bg-[#F6F9FC] p-0.5">
                {(
                  [
                    ['ALL', '全部'],
                    ['core-java', 'Java 核心'],
                    ['ai-python', 'Python AI'],
                  ] as const
                ).map(([tab, label]) => (
                  <button
                    key={tab}
                    type="button"
                    onClick={() => setFilter(tab)}
                    className={cn(
                      'rounded-md px-2.5 py-1 text-[11px] font-medium transition-colors cursor-pointer',
                      filter === tab
                        ? 'bg-white text-[#0A2540] shadow-[0_1px_2px_rgba(10,37,64,0.08)]'
                        : 'text-[#697386] hover:text-[#0A2540]',
                    )}
                  >
                    {label}
                  </button>
                ))}
              </div>

              <button
                type="button"
                onClick={() => setTallMode((v) => !v)}
                title={tallMode ? '切换标准高度' : '放大面板以便答辩投影'}
                className="rounded-lg p-1.5 text-[#697386] hover:bg-[#F1F5F9] hover:text-[#0A2540] cursor-pointer"
              >
                {tallMode ? (
                  <Minimize2 className="h-3.5 w-3.5" />
                ) : (
                  <Maximize2 className="h-3.5 w-3.5" />
                )}
              </button>

              <button
                type="button"
                onClick={() => {
                  clearEngineTraces();
                  setSelectedId(null);
                }}
                title="清空记录"
                className="rounded-lg p-1.5 text-[#697386] hover:bg-[#FEF2F2] hover:text-[#C81E1E] cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </>
          )}

          <button
            type="button"
            onClick={onToggle}
            className="inline-flex items-center gap-1 rounded-lg border border-[#E3E8EE] bg-[#F9FBFD] px-2.5 py-1 text-xs font-medium text-[#425466] hover:border-[#C7D2E0] hover:text-[#0A2540] cursor-pointer"
          >
            <span>{open ? '收起' : '展开解说'}</span>
            {open ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronUp className="h-3.5 w-3.5" />}
          </button>
        </div>
      </div>

      {/* Expanded Editorial Dual-Pane Explanation & SQL Inspector */}
      {open && (
        <div className="flex-1 min-h-0 border-t border-[#EEF2F6] bg-[#F9FBFD]">
          <div className="mx-auto grid h-full max-w-[1380px] grid-cols-1 lg:grid-cols-12">
            {/* Left: Clean Chronological Operation Feed */}
            <div className="lg:col-span-4 border-b lg:border-b-0 lg:border-r border-[#E3E8EE] bg-white overflow-y-auto lex-scroll divide-y divide-[#F1F5F9]">
              {filtered.length === 0 ? (
                <div className="flex h-full flex-col items-center justify-center p-8 text-center text-xs leading-relaxed text-[#697386]">
                  <BookOpen className="mb-2 h-6 w-6 text-[#CBD5E1]" />
                  暂无引擎运行记录，请执行任意查询、立项核查、AI 检索或安全探测。
                </div>
              ) : (
                filtered.map((entry) => {
                  const isSelected = activeEntry?.id === entry.id;
                  const isAi = entry.trace.service === 'ai-python';
                  const narration = buildTraceNarration(entry);
                  const isCacheHit =
                    typeof entry.trace.cache === 'string' &&
                    (entry.trace.cache.includes('HIT') ||
                      entry.trace.cache.includes('EXACT') ||
                      entry.trace.cache.includes('SEMANTIC'));
                  return (
                    <button
                      key={entry.id}
                      type="button"
                      onClick={() => setSelectedId(entry.id)}
                      className={cn(
                        'w-full text-left px-5 py-3.5 transition-colors cursor-pointer border-l-[3px]',
                        isSelected
                          ? 'bg-[#F5F7FF] border-l-[#5469D4]'
                          : 'border-l-transparent hover:bg-[#F9FBFD]',
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="text-[13px] font-semibold text-[#0A2540] leading-snug">
                          {narration.title}
                        </span>
                        <span className="shrink-0 font-data text-[11px] font-medium text-[#425466]">
                          {entry.trace.latency_ms ?? 0}ms
                        </span>
                      </div>

                      <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px]">
                        <span
                          className={cn(
                            'rounded-full px-2 py-0.2 font-medium',
                            isAi
                              ? 'bg-[#FDF6E7] text-[#9A6B21]'
                              : 'bg-[#EEF2FF] text-[#3B4FB8]',
                          )}
                        >
                          {entry.transport === 'SSE'
                            ? 'AI 流式审理'
                            : isAi
                              ? 'Python AI'
                              : 'Java 核心'}
                        </span>
                        {isCacheHit && (
                          <span className="rounded-full bg-[#ECFDF5] px-2 py-0.2 font-medium text-[#0E7C66]">
                            缓存命中
                          </span>
                        )}
                        <span
                          className={cn(
                            'font-data',
                            entry.status >= 400 ? 'text-[#C81E1E]' : 'text-[#0E7C66]',
                          )}
                        >
                          HTTP {entry.status}
                        </span>
                        <span className="text-[#8792A2] font-data ml-auto">{entry.timestamp}</span>
                      </div>

                      <div className="mt-1 truncate font-data text-[11px] text-[#697386]">
                        {entry.method} {entry.path.replace(/^\/api\/v1/, '')}
                      </div>
                    </button>
                  );
                })
              )}
            </div>

            {/* Right: Richly Annotated Defense-Ready Detail View */}
            <div className="lg:col-span-8 overflow-y-auto lex-scroll p-5 sm:p-6 space-y-4">
              {activeEntry && activeNarration ? (
                <>
                  {/* 1. Plain-Chinese Presenter Narration Callout */}
                  <div className="rounded-xl border border-[#D8E0FF] bg-gradient-to-r from-[#F5F7FF] via-white to-[#FDF9F0] p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded-full bg-[#5469D4] px-2.5 py-0.5 text-[11px] font-semibold text-white">
                          {activeNarration.category}
                        </span>
                        <h4 className="font-legal text-base font-bold text-[#0A2540]">
                          {activeNarration.title}
                        </h4>
                      </div>
                      <span className="font-data text-[11px] text-[#697386]">
                        {activeEntry.method} {activeEntry.path}
                      </span>
                    </div>
                    <p className="mt-2 text-[13.5px] leading-relaxed text-[#334155]">
                      {activeNarration.narrative}
                    </p>
                  </div>

                  {/* 2. Three Clear Structured Telemetry Cards */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <div className="rounded-xl border border-[#E3E8EE] bg-white p-3.5">
                      <div className="flex items-center gap-1.5 text-xs font-medium text-[#697386]">
                        <ShieldCheck className="h-4 w-4 text-[#0E7C66]" />
                        安全隔离身份 (RLS)
                      </div>
                      <div className="mt-1.5 text-sm font-semibold text-[#0A2540]">
                        {roleLabel(activeEntry.trace.rls_context?.role)}
                        <span className="ml-1.5 font-data text-xs font-normal text-[#697386]">
                          ({shortId(activeEntry.trace.rls_context?.lawyer_id)})
                        </span>
                      </div>
                      <div className="mt-1 text-[11.5px] text-[#0E7C66]">
                        事务级 {activeEntry.trace.rls_context?.scope || 'SET LOCAL'} 自动隔离
                      </div>
                    </div>

                    <div className="rounded-xl border border-[#E3E8EE] bg-white p-3.5">
                      <div className="flex items-center gap-1.5 text-xs font-medium text-[#697386]">
                        <Zap className="h-4 w-4 text-[#B47B2B]" />
                        执行耗时与缓存状态
                      </div>
                      <div className="mt-1.5 font-data text-sm font-bold text-[#0A2540]">
                        {activeEntry.trace.latency_ms ?? 0} ms
                      </div>
                      <div className="mt-1 text-[11.5px] text-[#425466] truncate">
                        {activeEntry.trace.cache || 'PostgreSQL 实时事务执行'}
                      </div>
                    </div>

                    <div className="rounded-xl border border-[#E3E8EE] bg-white p-3.5">
                      <div className="flex items-center gap-1.5 text-xs font-medium text-[#697386]">
                        <Cpu className="h-4 w-4 text-[#5469D4]" />
                        处理引擎与返回规模
                      </div>
                      <div className="mt-1.5 text-sm font-semibold text-[#0A2540]">
                        {activeEntry.trace.service === 'ai-python'
                          ? 'Python AI 审理引擎'
                          : 'Java 核心业务引擎'}
                      </div>
                      <div className="mt-1 font-data text-[11.5px] text-[#425466]">
                        返回 {activeEntry.trace.rows_returned ?? '—'} 行
                        {activeEntry.trace.token_in !== undefined
                          ? ` · Token ${activeEntry.trace.token_in}/${activeEntry.trace.token_out ?? 0}`
                          : ` · HTTP ${activeEntry.status}`}
                      </div>
                    </div>
                  </div>

                  {/* 3. Clean Light-Slate SQL & Index Explanation Card */}
                  <div className="rounded-xl border border-[#E3E8EE] bg-white overflow-hidden">
                    <div className="flex items-center justify-between border-b border-[#EEF2F6] bg-[#F6F9FC] px-4 py-2.5">
                      <span className="flex items-center gap-2 text-xs font-semibold text-[#0A2540]">
                        <Database className="h-3.5 w-3.5 text-[#5469D4]" />
                        底层执行的 SQL / 存储过程
                      </span>
                      <span className="text-[11px] text-[#697386]">可对照答辩报告核验</span>
                    </div>
                    <div className="p-4 space-y-3">
                      <pre className="rounded-lg border border-[#E3E8EE] bg-[#F6F9FC] p-3.5 whitespace-pre-wrap break-all font-data text-[12.5px] leading-relaxed text-[#0A2540]">
                        {activeEntry.trace.sql_or_proc}
                      </pre>
                      <div className="flex flex-col sm:flex-row sm:items-start gap-2 rounded-lg bg-[#F9FBFD] border border-[#EEF2F6] px-3.5 py-2.5 text-xs">
                        <span className="inline-flex shrink-0 items-center gap-1.5 font-semibold text-[#4356BC]">
                          <Layers className="h-3.5 w-3.5" />
                          索引与安全说明：
                        </span>
                        <div className="space-y-1 text-[#425466] leading-relaxed">
                          <div>{activeNarration.guardrailNote}</div>
                          {activeEntry.trace.index_path && (
                            <div className="font-data text-[11px] text-[#697386]">
                              执行路径：{activeEntry.trace.index_path}
                            </div>
                          )}
                        </div>
                      </div>
                    </div>
                  </div>
                </>
              ) : (
                <div className="flex h-full flex-col items-center justify-center text-center text-sm text-[#697386] py-12">
                  <Activity className="mb-3 h-7 w-7 text-[#CBD5E1]" />
                  选择左侧任意一条业务操作，即可查看白话解说、RLS 安全身份与底层 SQL 执行细节。
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
