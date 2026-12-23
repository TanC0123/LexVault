import { ChevronRight } from 'lucide-react';

interface ScaleMetricsBannerProps {
  onStartDemo: () => void;
}

const METRICS = [
  { value: '200,002', label: '1024 维高维法律卷宗向量切片', accent: 'text-[#0A2540]' },
  { value: '217x', label: 'V008 调优后单 SQL 混合检索提速', accent: 'text-[#697386]' },
  { value: '0 行', label: '95 次跨案越权探测绝密数据泄露', accent: 'text-[#697386]' },
  { value: '100%', label: '15,001 张应收账单借贷守恒率', accent: 'text-[#697386]' },
];

/**
 * Stripe Screenshot-4 inspired realistic photography banner + oversized 4-column metrics foundation.
 */
export function ScaleMetricsBanner({ onStartDemo }: ScaleMetricsBannerProps) {
  return (
    <section id="benchmarks-overview" className="relative z-10 bg-white pt-10 pb-20 lg:pb-28">
      <div className="mx-auto max-w-[1240px] px-6 sm:px-10 space-y-20">
        {/* Realistic Legal-Tech Summit Photo Banner */}
        <div className="relative overflow-hidden rounded-3xl min-h-[340px] sm:min-h-[400px] bg-[#0A2540] shadow-[0_24px_56px_-18px_rgba(10,37,64,0.34)] flex flex-col justify-between p-8 sm:p-12">
          <img
            src="/images/law-summit-hero.jpg"
            alt="星辰律师事务所法律科技峰会现场"
            className="absolute inset-0 h-full w-full object-cover object-center"
          />
          {/* Balanced dark scrim for crisp white typography readability */}
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-r from-[#0A2540]/85 via-[#0A2540]/45 to-[#0A2540]/20" />
          <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-[#0A2540]/60 via-transparent to-transparent" />

          <div className="relative z-10 max-w-xl space-y-5">
            <h2 className="font-legal text-3xl sm:text-[38px] font-bold leading-snug text-white tracking-[-0.02em]">
              为现代律所构建
              <br />
              多模一体化数据库底座
            </h2>
            <p className="text-sm sm:text-[15px] leading-relaxed text-white/85">
              无需拼凑独立向量库与外挂权限中间件——在一个 PostgreSQL 17 事务引擎内，同时交付关系型强一致、图谱递归穿透、高维语义检索与内核级行安全防火墙。
            </p>
            <div>
              <button
                type="button"
                onClick={onStartDemo}
                className="inline-flex items-center gap-1.5 rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-[#0A2540] shadow-md transition-all hover:bg-[#F5F7FF] hover:text-[#635BFF] cursor-pointer"
              >
                进入工作台体验
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>

          <div className="relative z-10 flex items-center justify-end pt-8">
            <span className="font-legal text-lg sm:text-xl font-semibold tracking-wide text-white/90">
              LexVault <span className="font-sans font-light text-white/75">defense keynote</span>
            </span>
          </div>
        </div>

        {/* Pure White Oversized 4-Column Metrics Foundation */}
        <div className="space-y-12 text-center">
          <h2 className="font-legal text-3xl sm:text-[40px] font-bold tracking-[-0.02em] text-[#0A2540]">
            真实 84 万满载压测验证的法律数据底座
          </h2>

          <div className="grid grid-cols-2 lg:grid-cols-4 gap-8 border-t border-b border-[#EEF2F6] py-10">
            {METRICS.map((m) => (
              <div key={m.label} className="space-y-2 px-2">
                <div
                  className={`font-data text-3xl sm:text-[42px] font-bold tracking-tight ${m.accent}`}
                >
                  {m.value}
                </div>
                <div className="text-xs sm:text-[13px] leading-relaxed text-[#697386]">
                  {m.label}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </section>
  );
}
