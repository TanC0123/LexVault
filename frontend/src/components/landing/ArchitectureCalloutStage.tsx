import { useState } from 'react';
import { ChevronRight, ShieldCheck } from 'lucide-react';
import { cn } from '@/lib/utils';

interface ArchitectureCalloutStageProps {
  onStartDemo: () => void;
}

const CALLOUTS = [
  {
    id: 'rls',
    position: 'lg:left-4 lg:top-10',
    title: '事务级行安全上下文',
    desc: '每个请求在 PostgreSQL 事务起点自动注入执业律师身份，连接池复用零串号。',
    code: "set_config('app.current_lawyer_id', uid, true);",
  },
  {
    id: 'conflict',
    position: 'lg:right-4 lg:top-8',
    title: '3 跳递归穿透与咨询锁',
    desc: '单事务双向遍历母子股权图谱，并用实体对咨询锁序列化对立抢单。',
    code: 'sp_check_and_create_case_conflict_safe(...);',
  },
  {
    id: 'rag',
    position: 'lg:left-6 lg:bottom-10',
    title: '时态法规混合检索',
    desc: '单条 SQL 融合 pgvector HNSW、GIN 全文与 daterange 有效法条时间窗。',
    code: "hybrid_legal_search(as_of_date => '2025-05-01');",
  },
  {
    id: 'redink',
    position: 'lg:right-6 lg:bottom-10',
    title: '不可变账簿负向红冲',
    desc: '收款流水禁改删，错账严格生成负向红冲凭证并同步回退账单余额。',
    code: "sp_reverse_payment(ledger_id, 'REVERSAL_RED_INK');",
  },
] as const;

/**
 * Stripe Screenshot-6 inspired vibrant gradient showcase with embedded workbench mockup
 * and 4 floating code/mechanism annotation cards — built specifically as a live defense aid.
 */
export function ArchitectureCalloutStage({ onStartDemo }: ArchitectureCalloutStageProps) {
  const [activeId, setActiveId] = useState<string>('rls');

  return (
    <section id="architecture" className="relative z-10 bg-white py-20 lg:py-28">
      <div className="mx-auto max-w-[1240px] px-6 sm:px-10 space-y-12">
        {/* Two-column editorial header matching Screenshot 6 */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-start">
          <div className="lg:col-span-6 space-y-5">
            <h2 className="font-legal text-3xl sm:text-[36px] font-bold leading-snug tracking-[-0.02em] text-[#0A2540]">
              把复杂数据库内核机制，
              <br />
              封装成清晰直观的律所工作台
            </h2>
            <button
              type="button"
              onClick={onStartDemo}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#635BFF] px-5 py-2.5 text-sm font-semibold text-white shadow-[0_8px_20px_-6px_rgba(99,91,255,0.45)] transition-all hover:bg-[#4F46E5] cursor-pointer"
            >
              登录体验完整工作台
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
          <p className="lg:col-span-6 text-[15px] leading-[1.8] text-[#425466]">
            答辩讲解架构时，无需反复切回静态 PPT——悬停或点击下方四张悬浮机制卡片，即可对照真实工作台界面，直接向评委指出每一项核心能力背后对应的 PostgreSQL 存储过程与安全守卫。
          </p>
        </div>

        {/* Vibrant Luminous Gradient Stage + Embedded Browser + 4 Floating Callouts */}
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#A855F7] via-[#F472B6] to-[#F59E0B] p-5 sm:p-8 lg:p-14 shadow-[0_26px_60px_-20px_rgba(99,91,255,0.32)]">
          {/* Embedded LexVault Workbench Mockup */}
          <div className="mx-auto max-w-3xl overflow-hidden rounded-2xl border border-white/60 bg-white shadow-[0_24px_60px_-14px_rgba(10,37,64,0.28)]">
            <div className="flex items-center justify-between border-b border-[#EEF2F6] bg-[#F9FBFD] px-4 py-2.5">
              <div className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full bg-[#FDA4AF]" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#FCD34D]" />
                <span className="h-2.5 w-2.5 rounded-full bg-[#6EE7B7]" />
              </div>
              <div className="rounded bg-white border border-[#E3E8EE] px-4 py-0.5 font-data text-[11px] text-[#697386]">
                vault.starlaw.cn / workspace
              </div>
              <div className="w-8" />
            </div>

            <div className="grid grid-cols-12 min-h-[340px]">
              {/* Left mini nav rail */}
              <div className="col-span-3 border-r border-[#EEF2F6] bg-[#F9FBFD] p-4 space-y-2.5 text-xs">
                <div className="font-legal font-bold text-[#0A2540] text-sm mb-3">LexVault</div>
                {['股权穿透', '并发抢单', '时态审理', 'AI 审批', '红冲财务', '保密墙'].map(
                  (item, i) => (
                    <div
                      key={item}
                      className={cn(
                        'rounded-lg px-2.5 py-1.5 font-medium',
                        i === 2
                          ? 'bg-[#EEF2FF] text-[#4F46E5]'
                          : 'text-[#697386]',
                      )}
                    >
                      {item}
                    </div>
                  ),
                )}
              </div>

              {/* Right workspace preview highlighting active callout */}
              <div className="col-span-9 p-5 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-sm font-bold text-[#0A2540]">
                      您好，张伟 · 主管合伙人
                    </div>
                    <div className="text-[11px] text-[#697386]">
                      当前案件：LX-2026-COM-001 · 星河智能科技诉宏远精密
                    </div>
                  </div>
                  <span
                    className={cn(
                      'inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold transition-all',
                      activeId === 'rls'
                        ? 'bg-[#635BFF] text-white ring-4 ring-[#635BFF]/20'
                        : 'bg-[#ECFDF5] text-[#0E7C66]',
                    )}
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    FORCE RLS 生效中
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div
                    className={cn(
                      'rounded-xl border p-3.5 transition-all',
                      activeId === 'conflict'
                        ? 'border-[#635BFF] bg-[#F5F7FF] ring-4 ring-[#635BFF]/15'
                        : 'border-[#E3E8EE] bg-[#F9FBFD]',
                    )}
                  >
                    <div className="text-[11px] text-[#697386]">利益冲突状态</div>
                    <div className="mt-1 font-data text-base font-bold text-[#0A2540]">
                      3 跳核查 · 0 脏案
                    </div>
                  </div>
                  <div
                    className={cn(
                      'rounded-xl border p-3.5 transition-all',
                      activeId === 'redink'
                        ? 'border-[#EC4899] bg-[#FDF2F8] ring-4 ring-[#EC4899]/15'
                        : 'border-[#E3E8EE] bg-[#F9FBFD]',
                    )}
                  >
                    <div className="text-[11px] text-[#697386]">本案应收实收</div>
                    <div className="mt-1 font-data text-base font-bold text-[#0E7C66]">
                      ¥100,000.00
                    </div>
                  </div>
                </div>

                <div
                  className={cn(
                    'rounded-xl border p-3.5 space-y-2 transition-all',
                    activeId === 'rag'
                      ? 'border-[#F59E0B] bg-[#FFFBEB] ring-4 ring-[#F59E0B]/15'
                      : 'border-[#E3E8EE] bg-white',
                  )}
                >
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-semibold text-[#0A2540]">
                      时态法律 RAG 溯源结果（基准日 2025-05-01）
                    </span>
                    <span className="font-data text-[#0E7C66]">5.18ms</span>
                  </div>
                  <div className="text-[11.5px] text-[#425466] leading-relaxed">
                    依据《民法典》第 585 条与本案合同 [卷宗 P.3 §2]，45% 违约金显著高于实际损失，建议提交酌减代理意见。
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* 4 Floating White Mechanism & SQL Callout Cards (Desktop floating, Mobile clean grid) */}
          <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 gap-4 lg:mt-0 lg:block">
            {CALLOUTS.map((item) => {
              const isActive = activeId === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onMouseEnter={() => setActiveId(item.id)}
                  onClick={() => setActiveId(item.id)}
                  className={cn(
                    'text-left rounded-xl border bg-white/98 p-4 shadow-[0_18px_36px_-10px_rgba(10,37,64,0.22)] transition-all cursor-pointer lg:absolute lg:w-[300px]',
                    item.position,
                    isActive
                      ? 'border-[#635BFF] scale-[1.02] ring-4 ring-white/50 z-20'
                      : 'border-white/80 hover:border-[#635BFF]/60 z-10',
                  )}
                >
                  <div className="text-xs font-bold text-[#0A2540]">{item.title}</div>
                  <p className="mt-1 text-[11.5px] leading-relaxed text-[#425466]">{item.desc}</p>
                  <div className="mt-2.5 rounded-lg bg-[#F6F9FC] border border-[#E3E8EE] px-2.5 py-1.5 font-data text-[10.5px] text-[#4F46E5] truncate">
                    {item.code}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>
    </section>
  );
}
