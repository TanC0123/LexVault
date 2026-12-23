import { ChevronRight, Layers, Lock, RotateCcw } from 'lucide-react';

interface LandingClosingBandProps {
  onGoLogin: () => void;
  onGoBenchmarks: () => void;
}

/**
 * Stripe Screenshot-7 inspired spacious editorial quote + crisp midnight closing band.
 */
export function LandingClosingBand({ onGoLogin, onGoBenchmarks }: LandingClosingBandProps) {
  return (
    <div className="relative z-10">
      {/* Spacious White Editorial Pillars + Authoritative Quote */}
      <section className="bg-white py-20 lg:py-28 border-t border-[#EEF2F6]">
        <div className="mx-auto max-w-[1240px] px-6 sm:px-10 space-y-20">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-10">
            {[
              {
                icon: Layers,
                title: '多模融合，零数据孤岛',
                desc: '关系表、3 跳股权图谱、pgvector 向量检索、daterange 时态法条与按月分区日志全部统一在一个 PostgreSQL 17 事务引擎内。',
              },
              {
                icon: Lock,
                title: '内核级零信任保密墙',
                desc: '非特权账号 lexvault_app 强制受 FORCE RLS 约束，财务流水权限加触发器双重禁改删，把安全底线写进数据库内核。',
              },
              {
                icon: RotateCcw,
                title: '随时可复原的流畅演练',
                desc: '每次刷新浏览器或点击「复原数据」，200ms 即可回归初始金标准演练状态，同时完整保留 84 万满载压测数据。',
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div key={item.title} className="space-y-3">
                  <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#EEF2FF] text-[#635BFF]">
                    <Icon className="h-4.5 w-4.5" />
                  </div>
                  <h3 className="text-base font-bold text-[#0A2540]">{item.title}</h3>
                  <p className="text-sm leading-relaxed text-[#425466]">{item.desc}</p>
                </div>
              );
            })}
          </div>

          {/* Centered Keynote Quote */}
          <div className="mx-auto max-w-3xl text-center space-y-5 py-6">
            <blockquote className="font-legal text-xl sm:text-2xl leading-[1.7] text-[#425466]">
              “真正面向律师事务所的核心系统，必须同时守住两条底线：前台像现代企业工作台一样从容清晰，后台由数据库内核以数学般的严谨保证零冲突、零篡改、零泄密。”
            </blockquote>
            <div className="text-xs sm:text-sm text-[#697386]">
              <strong className="text-[#0A2540]">LexVault 架构设计准则</strong> · 数据库应用系统课程设计旗舰项目
            </div>
          </div>
        </div>
      </section>

      {/* Crisp Deep Midnight Closing Band (exact Screenshot-7 Keynote finale) */}
      <section className="bg-[#0A2540] text-white py-20 lg:py-24">
        <div className="mx-auto max-w-[1240px] px-6 sm:px-10">
          <div className="max-w-3xl space-y-6">
            <h2 className="font-legal text-3xl sm:text-[38px] font-bold leading-snug tracking-[-0.02em]">
              可靠、可验证的法律数据基础设施。{' '}
              <span className="text-[#94A3B8] font-normal">
                现在登录执业账号，沿着引导路线一步步体验完整内核能力。
              </span>
            </h2>

            <div className="flex flex-wrap items-center gap-3 pt-2">
              <button
                type="button"
                onClick={onGoLogin}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#635BFF] px-6 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-6px_rgba(99,91,255,0.5)] transition-all hover:bg-[#5349F0] cursor-pointer"
              >
                使用执业账号登录
                <ChevronRight className="h-4 w-4" />
              </button>
              <button
                type="button"
                onClick={onGoBenchmarks}
                className="inline-flex items-center gap-1.5 rounded-lg border border-white/20 bg-white/5 px-6 py-3 text-sm font-semibold text-white/90 transition-colors hover:bg-white/12 cursor-pointer"
              >
                直接查看 84 万压测报告
              </button>
            </div>
          </div>

          <div className="mt-16 flex flex-wrap items-center justify-between gap-4 border-t border-white/10 pt-6 text-xs text-[#8EA2BC]">
            <span>© 2026 星辰律师事务所 · LexVault Legal Operating System</span>
            <span className="font-data text-[11px] text-[#64748B]">
              PostgreSQL 17 · pgvector 0.8.7 · Spring Boot 3.4 · FastAPI · Redis 7
            </span>
          </div>
        </div>
      </section>
    </div>
  );
}
