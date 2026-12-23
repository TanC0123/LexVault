import { ArrowUpRight, CheckCircle2, RotateCcw } from 'lucide-react';
import { cn } from '@/lib/utils';

interface EnterpriseLedgerShowcaseProps {
  onExplore: () => void;
}

const ENTERPRISE_ROWS = [
  {
    code: '星',
    color: 'bg-[#635BFF] text-white',
    client: '星河智能科技有限公司',
    caseType: '商事诉讼',
    paid: '¥100,000.00',
    total: '¥200,000.00',
    highlight: true,
  },
  {
    code: '蓝',
    color: 'bg-[#EC4899] text-white',
    client: '蓝鲸资本管理合伙企业',
    caseType: '并购重组 · 绝密',
    paid: '¥385,000.00',
    total: '¥500,000.00',
    highlight: false,
  },
  {
    code: '宏',
    color: 'bg-[#F59E0B] text-white',
    client: '宏远精密制造有限公司',
    caseType: '供应链纠纷',
    paid: '¥68,000.00',
    total: '¥120,000.00',
    highlight: false,
  },
  {
    code: '晨',
    color: 'bg-[#0E7C66] text-white',
    client: '晨曦新能源科技有限公司',
    caseType: '常年顾问',
    paid: '¥150,000.00',
    total: '¥150,000.00',
    highlight: false,
  },
  {
    code: '鼎',
    color: 'bg-[#3B82F6] text-white',
    client: '鼎盛物流集团有限公司',
    caseType: '框架协议',
    paid: '¥45,000.00',
    total: '¥90,000.00',
    highlight: false,
  },
  {
    code: '云',
    color: 'bg-[#8B5CF6] text-white',
    client: '云巅半导体有限公司',
    caseType: '知识产权',
    paid: '¥210,000.00',
    total: '¥280,000.00',
    highlight: false,
  },
];

/**
 * Stripe Screenshot-3 inspired enterprise table & overlapping voucher detail card.
 * Demonstrates the visual gulf between a student CRUD demo and an enterprise legal ledger.
 */
export function EnterpriseLedgerShowcase({ onExplore }: EnterpriseLedgerShowcaseProps) {
  return (
    <section className="relative z-10 py-16 lg:py-24 bg-[#F6F9FC]">
      <div className="mx-auto max-w-[1240px] px-6 sm:px-10">
        <div className="relative overflow-hidden rounded-3xl border border-[#E3E8EE] bg-white p-6 sm:p-10 lg:p-12 lex-card-shadow">
          {/* Signature Screenshot-3 diagonal pastel corner accents */}
          <div className="pointer-events-none absolute -bottom-12 -left-12 h-64 w-80 lex-diagonal-stripes-pink opacity-90" />
          <div className="pointer-events-none absolute -top-12 -right-12 h-72 w-96 lex-diagonal-stripes-indigo opacity-90" />
          <div className="pointer-events-none absolute bottom-0 left-0 h-28 w-44 bg-gradient-to-tr from-[#EC4899]/25 to-transparent" />
          <div className="pointer-events-none absolute top-0 right-0 h-32 w-56 bg-gradient-to-bl from-[#635BFF]/22 to-transparent" />

          {/* Section Title Row */}
          <div className="relative z-10 flex items-start justify-between gap-4 mb-10">
            <div className="space-y-1.5">
              <div className="text-xs font-semibold uppercase tracking-[0.14em] text-[#635BFF]">
                IMMUTABLE LEGAL LEDGER · 企业级合规账务
              </div>
              <h2 className="font-legal text-2xl sm:text-3xl font-bold text-[#0A2540]">
                不可变财务流水、行锁核销与规范负向红冲
              </h2>
            </div>
            <button
              type="button"
              onClick={onExplore}
              aria-label="进入财务与红冲台账"
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-white border border-[#E3E8EE] text-[#635BFF] shadow-xs hover:bg-[#635BFF] hover:text-white transition-colors cursor-pointer"
            >
              <ArrowUpRight className="h-4.5 w-4.5" />
            </button>
          </div>

          {/* Overlapping Composition: Floating Voucher Detail (Left) + Enterprise Browser Table (Right) */}
          <div className="relative z-10 grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            {/* Left Floating Enterprise Voucher Card */}
            <div className="lg:col-span-4 lg:-mr-12 relative z-20">
              <div className="rounded-2xl border border-[#DCE4EE] bg-white p-6 shadow-[0_24px_48px_-14px_rgba(10,37,64,0.18)] space-y-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#635BFF] to-[#8B5CF6] text-white font-bold text-sm shadow-xs">
                    星
                  </div>
                  <div>
                    <div className="text-sm font-bold text-[#0A2540]">星河智能科技</div>
                    <div className="text-[11px] text-[#697386]">INV-2026-0001 · 实时核销凭证</div>
                  </div>
                </div>

                <div className="rounded-xl bg-[#ECFDF5]/70 border border-[#A7F3D0] px-3.5 py-2.5 text-xs text-[#0E7C66] flex items-center gap-2">
                  <CheckCircle2 className="h-4 w-4 shrink-0" />
                  <span>FOR UPDATE 行锁校验通过 · 幂等防重</span>
                </div>

                <div className="divide-y divide-[#EEF2F6] text-xs">
                  <div className="flex items-center justify-between py-2.5">
                    <span className="text-[#697386]">凭证编号</span>
                    <span className="font-data font-medium text-[#0A2540]">#PAY-2026-0001</span>
                  </div>
                  <div className="flex items-center justify-between py-2.5">
                    <span className="text-[#697386]">入账类型</span>
                    <span className="font-medium text-[#0E7C66]">实收凭证 (不可删改)</span>
                  </div>
                  <div className="flex items-center justify-between py-2.5">
                    <span className="text-[#697386]">错账冲正机制</span>
                    <span className="inline-flex items-center gap-1 font-medium text-[#DF1B41]">
                      <RotateCcw className="h-3 w-3" />
                      负向红冲 RED_INK
                    </span>
                  </div>
                  <div className="flex items-center justify-between py-2.5">
                    <span className="text-[#697386]">合同分期总额</span>
                    <span className="font-data text-[#425466]">¥200,000.00</span>
                  </div>
                  <div className="flex items-center justify-between pt-3 font-semibold text-sm">
                    <span className="text-[#0A2540]">本次核销实收</span>
                    <span className="font-data text-[#0A2540]">¥100,000.00</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Right Enterprise Browser Window with Clean Generous Ledger Rows */}
            <div className="lg:col-span-8 relative z-10">
              <div className="overflow-hidden rounded-2xl border border-[#DCE4EE] bg-white shadow-[0_18px_40px_-14px_rgba(10,37,64,0.12)]">
                {/* macOS Browser Chrome */}
                <div className="flex items-center justify-between border-b border-[#EEF2F6] bg-[#F9FBFD] px-5 py-3">
                  <div className="flex items-center gap-1.5">
                    <span className="h-2.5 w-2.5 rounded-full bg-[#E2E8F0]" />
                    <span className="h-2.5 w-2.5 rounded-full bg-[#E2E8F0]" />
                    <span className="h-2.5 w-2.5 rounded-full bg-[#E2E8F0]" />
                  </div>
                  <div className="rounded-md bg-white border border-[#E3E8EE] px-4 py-1 font-data text-[11px] text-[#697386]">
                    vault.starlaw.cn / finance / ledger
                  </div>
                  <div className="w-10" />
                </div>

                <div className="p-6 sm:pl-14">
                  <div className="mb-4 flex items-center justify-between">
                    <h3 className="text-sm font-bold text-[#0A2540]">全所案件收款与不可变台账</h3>
                    <span className="text-[11px] font-medium text-[#697386]">
                      15,001 张账单借贷守恒
                    </span>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-[#EEF2F6] text-[11px] text-[#8792A2]">
                          <th className="pb-2.5 font-medium">委托客户主体</th>
                          <th className="pb-2.5 font-medium">业务类型</th>
                          <th className="pb-2.5 font-medium text-right">已核销实收</th>
                          <th className="pb-2.5 font-medium text-right">应收合同额</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#F1F5F9]">
                        {ENTERPRISE_ROWS.map((row) => (
                          <tr
                            key={row.client}
                            className={cn(
                              'transition-colors',
                              row.highlight ? 'bg-[#F5F7FF]/90' : 'hover:bg-[#F9FBFD]',
                            )}
                          >
                            <td className="py-3 pr-3">
                              <div className="flex items-center gap-2.5">
                                <span
                                  className={cn(
                                    'flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-bold',
                                    row.color,
                                  )}
                                >
                                  {row.code}
                                </span>
                                <span className="font-medium text-[#0A2540] whitespace-nowrap">
                                  {row.client}
                                </span>
                              </div>
                            </td>
                            <td className="py-3 pr-3 text-[#697386] whitespace-nowrap">
                              {row.caseType}
                            </td>
                            <td className="py-3 pr-3 text-right font-data font-medium text-[#0A2540] whitespace-nowrap">
                              {row.paid}
                            </td>
                            <td className="py-3 text-right font-data text-[#425466] whitespace-nowrap">
                              {row.total}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
