import { useState } from 'react';
import {
  ChevronDown,
  ChevronUp,
  Cpu,
  Database,
  Layers,
  ShieldCheck,
  Terminal,
  Trash2,
  Zap,
} from 'lucide-react';
import { clearEngineTraces, useEngineTraces } from '@/lib/xray';
import { cn, shortId } from '@/lib/utils';
import type { EngineTraceEntry } from '@/types/api';

interface EngineXRayProps {
  open: boolean;
  onToggle: () => void;
}

export function EngineXRay({ open, onToggle }: EngineXRayProps) {
  const traces = useEngineTraces();
  const [filter, setFilter] = useState<'ALL' | 'core-java' | 'ai-python'>('ALL');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const filtered = traces.filter((t) => {
    if (filter === 'ALL') return true;
    return t.trace.service === filter;
  });

  const activeEntry: EngineTraceEntry | undefined =
    filtered.find((t) => t.id === selectedId) || filtered[0];

  const latest = traces[0];

  return (
    <section
      aria-label="Engine X-Ray 数据库与 AI 引擎透视抽屉"
      className={cn(
        'border-t border-[#1E2E48] bg-[#0B1320] text-[#CBD5E1] transition-all duration-200 flex flex-col shrink-0',
        open ? 'h-[270px]' : 'h-9',
      )}
    >
      {/* Persistent status bar (always visible so judges see live SQL/RLS telemetry even when collapsed) */}
      <div className="flex h-9 shrink-0 items-center justify-between gap-3 px-4 border-b border-[#1A2942] bg-[#09101B]">
        <button
          type="button"
          onClick={onToggle}
          className="flex items-center gap-2 text-xs font-medium text-white hover:text-[#E7CFA0] cursor-pointer"
        >
          <span className="inline-flex h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.85)]" />
          <Terminal className="h-3.5 w-3.5 text-[#D4A64A]" />
          <span className="font-data tracking-wide text-[11px] font-semibold">ENGINE X-RAY</span>
          <span className="rounded bg-[#16243A] px-1.5 py-0.5 font-data text-[10px] text-[#94A3B8]">
            {traces.length} traces
          </span>
          {open ? (
            <ChevronDown className="h-3.5 w-3.5 text-[#94A3B8]" />
          ) : (
            <ChevronUp className="h-3.5 w-3.5 text-[#94A3B8]" />
          )}
        </button>

        {/* Live Ticker of Latest Trace */}
        {latest ? (
          <div className="hidden md:flex flex-1 items-center gap-2.5 overflow-hidden text-[11px] font-data">
            <span
              className={cn(
                'shrink-0 rounded px-1.5 py-0.5 text-[10px] font-semibold',
                latest.trace.service === 'ai-python'
                  ? 'bg-amber-500/15 text-amber-300 border border-amber-400/30'
                  : 'bg-sky-500/15 text-sky-300 border border-sky-400/30',
              )}
            >
              {latest.trace.service}
            </span>
            <span className="shrink-0 text-emerald-300">
              RLS:{latest.trace.rls_context?.role || 'ANON'}
            </span>
            <span className="truncate text-[#E2E8F0]">{latest.trace.sql_or_proc}</span>
            <span className="shrink-0 text-[#94A3B8]">
              {latest.trace.latency_ms ?? 0}ms
            </span>
          </div>
        ) : (
          <div className="hidden md:block flex-1 text-[11px] font-data text-[#64748B]">
            等待业务请求或 SSE 对话…… 每次交互将自动捕获 Base64 X-Engine-Trace 引擎遥测
          </div>
        )}

        <div className="flex items-center gap-1.5">
          {open && (
            <>
              {(['ALL', 'core-java', 'ai-python'] as const).map((tab) => (
                <button
                  key={tab}
                  type="button"
                  onClick={() => setFilter(tab)}
                  className={cn(
                    'rounded px-2 py-0.5 font-data text-[10px] transition-colors cursor-pointer',
                    filter === tab
                      ? 'bg-[#B58428] text-white font-semibold'
                      : 'bg-[#142033] text-[#94A3B8] hover:text-white',
                  )}
                >
                  {tab === 'ALL' ? '全部' : tab}
                </button>
              ))}
              <button
                type="button"
                onClick={() => {
                  clearEngineTraces();
                  setSelectedId(null);
                }}
                title="清空 Trace 缓冲"
                className="ml-1 rounded p-1 text-[#64748B] hover:bg-[#16243A] hover:text-rose-300 cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
              </button>
            </>
          )}
        </div>
      </div>

      {/* Expanded Dual-Pane Engineering Console */}
      {open && (
        <div className="grid flex-1 min-h-0 grid-cols-1 lg:grid-cols-12">
          {/* Left: Streaming Trace Feed */}
          <div className="lg:col-span-5 border-r border-[#1A2942] overflow-y-auto xray-scroll divide-y divide-[#152236]">
            {filtered.length === 0 ? (
              <div className="flex h-full items-center justify-center p-6 text-xs text-[#64748B] font-data">
                暂无引擎 Trace 记录，请执行任意查询、立项、RAG 对话或 RLS 探测。
              </div>
            ) : (
              filtered.map((entry) => {
                const isSelected = activeEntry?.id === entry.id;
                const isAi = entry.trace.service === 'ai-python';
                const isCacheHit =
                  typeof entry.trace.cache === 'string' &&
                  (entry.trace.cache.includes('HIT') || entry.trace.cache.includes('EXACT') || entry.trace.cache.includes('SEMANTIC'));
                return (
                  <button
                    key={entry.id}
                    type="button"
                    onClick={() => setSelectedId(entry.id)}
                    className={cn(
                      'w-full text-left px-3.5 py-2 transition-colors cursor-pointer',
                      isSelected ? 'bg-[#162742]' : 'hover:bg-[#101C30]',
                    )}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-1.5 min-w-0">
                        <span
                          className={cn(
                            'rounded px-1.5 py-0.5 font-data text-[10px] font-semibold shrink-0',
                            isAi
                              ? 'bg-amber-500/20 text-amber-300'
                              : 'bg-sky-500/20 text-sky-300',
                          )}
                        >
                          {entry.transport === 'SSE' ? 'SSE·AI' : isAi ? 'AI' : 'JAVA'}
                        </span>
                        <span className="font-data text-[11px] text-[#E2E8F0] truncate">
                          {entry.method} {entry.path.replace(/^\/api\/v1/, '')}
                        </span>
                      </div>
                      <div className="flex items-center gap-1.5 shrink-0 font-data text-[10px]">
                        {isCacheHit && (
                          <span className="rounded bg-emerald-500/20 px-1 text-emerald-300">
                            CACHE
                          </span>
                        )}
                        <span
                          className={cn(
                            entry.status >= 400 ? 'text-rose-400' : 'text-emerald-400',
                          )}
                        >
                          {entry.status}
                        </span>
                        <span className="text-[#94A3B8]">{entry.trace.latency_ms ?? 0}ms</span>
                      </div>
                    </div>
                    <div className="mt-1 truncate font-data text-[10px] text-[#7E94B0]">
                      {entry.trace.sql_or_proc}
                    </div>
                  </button>
                );
              })
            )}
          </div>

          {/* Right: Structured Inspector */}
          <div className="lg:col-span-7 overflow-y-auto xray-scroll p-3.5 bg-[#0D1626]">
            {activeEntry ? (
              <div className="space-y-2.5 text-xs">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
                  <div className="rounded border border-[#1E304D] bg-[#111D31] p-2">
                    <div className="flex items-center gap-1 text-[10px] text-[#7E94B0]">
                      <ShieldCheck className="h-3 w-3 text-emerald-400" />
                      PostgreSQL RLS
                    </div>
                    <div className="mt-1 font-data text-[11px] text-emerald-300 truncate">
                      {activeEntry.trace.rls_context?.role || 'Fail-Closed'} ·{' '}
                      {shortId(activeEntry.trace.rls_context?.lawyer_id)}
                    </div>
                    <div className="font-data text-[10px] text-[#64748B] truncate">
                      {activeEntry.trace.rls_context?.scope || 'SET LOCAL'}
                    </div>
                  </div>

                  <div className="rounded border border-[#1E304D] bg-[#111D31] p-2">
                    <div className="flex items-center gap-1 text-[10px] text-[#7E94B0]">
                      <Zap className="h-3 w-3 text-amber-400" />
                      缓存 / 延迟
                    </div>
                    <div className="mt-1 font-data text-[11px] text-amber-200 truncate">
                      {activeEntry.trace.cache || 'PG Direct'}
                    </div>
                    <div className="font-data text-[10px] text-[#64748B]">
                      Total: {activeEntry.trace.latency_ms ?? 0} ms
                    </div>
                  </div>

                  <div className="rounded border border-[#1E304D] bg-[#111D31] p-2">
                    <div className="flex items-center gap-1 text-[10px] text-[#7E94B0]">
                      <Database className="h-3 w-3 text-sky-400" />
                      返回行数 / Token
                    </div>
                    <div className="mt-1 font-data text-[11px] text-sky-200">
                      {activeEntry.trace.rows_returned ?? '—'} rows
                    </div>
                    <div className="font-data text-[10px] text-[#64748B]">
                      {activeEntry.trace.token_in !== undefined
                        ? `In ${activeEntry.trace.token_in} / Out ${activeEntry.trace.token_out ?? 0}`
                        : activeEntry.timestamp}
                    </div>
                  </div>

                  <div className="rounded border border-[#1E304D] bg-[#111D31] p-2">
                    <div className="flex items-center gap-1 text-[10px] text-[#7E94B0]">
                      <Cpu className="h-3 w-3 text-indigo-300" />
                      执行服务
                    </div>
                    <div className="mt-1 font-data text-[11px] text-white">
                      {activeEntry.trace.service}
                    </div>
                    <div className="font-data text-[10px] text-[#64748B]">
                      {activeEntry.transport} · HTTP {activeEntry.status}
                    </div>
                  </div>
                </div>

                <div className="rounded border border-[#1E304D] bg-[#080F1B] p-2.5">
                  <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-[#94A3B8]">
                    <Layers className="h-3 w-3 text-[#D4A64A]" />
                    SQL / PL/pgSQL 存储过程与执行路径
                  </div>
                  <pre className="mt-1.5 whitespace-pre-wrap break-all font-data text-[11px] leading-relaxed text-[#E2E8F0]">
                    {activeEntry.trace.sql_or_proc}
                  </pre>
                  <div className="mt-1.5 border-t border-[#16243A] pt-1.5 font-data text-[11px] text-sky-300">
                    Index / Guardrail: {activeEntry.trace.index_path}
                  </div>
                </div>
              </div>
            ) : (
              <div className="flex h-full items-center justify-center font-data text-xs text-[#64748B]">
                选择左侧任意一条 Trace 查看 RLS 上下文、SQL 与索引执行计划
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
