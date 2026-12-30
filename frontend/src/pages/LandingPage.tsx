 import { useEffect, useState } from 'react';
import { ChevronRight, Scale } from 'lucide-react';
import { HeroSilkRibbon } from '@/components/landing/HeroSilkRibbon';
import { AnimatedFlowCards } from '@/components/landing/AnimatedFlowCards';
import { EnterpriseLedgerShowcase } from '@/components/landing/EnterpriseLedgerShowcase';
import { ScaleMetricsBanner } from '@/components/landing/ScaleMetricsBanner';
import { FurryVectorSphere } from '@/components/landing/FurryVectorSphere';
import { ArchitectureCalloutStage } from '@/components/landing/ArchitectureCalloutStage';
import { LandingClosingBand } from '@/components/landing/LandingClosingBand';
import { useAuth } from '@/context/AuthContext';

interface LandingPageProps {
  onGoLogin: () => void;
  onEnterWorkbench: () => void;
  onQuickBenchmarks: () => void;
}

const TECH_LOGOS = [
  'PostgreSQL 17',
  'pgvector 0.8.7',
  'Spring Boot 3.4',
  'FastAPI',
  'Redis 7',
  'BAAI/bge-m3',
  'React 19',
];

export function LandingPage({
  onGoLogin,
  onEnterWorkbench,
  onQuickBenchmarks,
}: LandingPageProps) {
  const { lawyer } = useAuth();
  const [liveCount, setLiveCount] = useState(200002);

  // 模拟 Stripe 全球 GDP 计数器的细腻实时滚动计数效果
  useEffect(() => {
    const id = window.setInterval(() => {
      setLiveCount((n) => (n >= 200018 ? 200002 : n + 1));
    }, 2800);
    return () => window.clearInterval(id);
  }, []);

  const primaryAction = lawyer ? onEnterWorkbench : onGoLogin;

  return (
    <div className="min-h-screen bg-white text-[#0A2540] overflow-x-hidden">
      {/* =====================================================================
          第 1 幕：纯净品牌首屏 + 流动 3D 丝绸彩带（对应参考图 1）
         ===================================================================== */}
      <div className="relative overflow-hidden bg-white">
        {/* 沿右侧呈对角线倾泻而下的 3D 立体流动丝绸彩带 */}
        <HeroSilkRibbon />

        {/* 细腻的 Stripe 风格垂直编辑参考边线 */}
        <div className="pointer-events-none absolute inset-0 mx-auto max-w-[1240px] border-x border-[#0A2540]/[0.045]" />

        {/* 极简透明品牌顶栏 */}
        <header className="relative z-20 mx-auto flex h-20 max-w-[1240px] items-center justify-between px-6 sm:px-10">
          <div className="flex items-center gap-10">
            <a href="#" className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#0A2540] text-[#F5C16C]">
                <Scale className="h-4 w-4" />
              </div>
              <span className="font-legal text-lg font-bold tracking-tight text-[#0A2540]">
                LexVault
              </span>
            </a>

            <nav className="hidden md:flex items-center gap-7 text-[13.5px] font-medium text-[#0A2540]/85">
              <a href="#capabilities" className="hover:text-[#635BFF] transition-colors">
                核心能力
              </a>
              <a href="#benchmarks-overview" className="hover:text-[#635BFF] transition-colors">
                压测规模
              </a>
              <a href="#architecture" className="hover:text-[#635BFF] transition-colors">
                内核架构
              </a>
              <button
                type="button"
                onClick={onQuickBenchmarks}
                className="hover:text-[#635BFF] transition-colors cursor-pointer"
              >
                评测中心
              </button>
            </nav>
          </div>

          <div className="flex items-center gap-2.5">
            {lawyer ? (
              <button
                type="button"
                onClick={onEnterWorkbench}
                className="inline-flex items-center gap-1 rounded-lg bg-[#635BFF] px-4 py-2 text-xs sm:text-[13px] font-semibold text-white shadow-[0_6px_16px_-4px_rgba(99,91,255,0.45)] hover:bg-[#4F46E5] transition-all cursor-pointer"
              >
                进入工作台（{lawyer.fullName}）
                <ChevronRight className="h-3.5 w-3.5" />
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={onGoLogin}
                  className="rounded-lg bg-white/90 px-4 py-2 text-xs sm:text-[13px] font-semibold text-[#0A2540] border border-[#E3E8EE] shadow-2xs hover:bg-white hover:border-[#C7D2E0] transition-colors cursor-pointer"
                >
                  登录
                </button>
                <button
                  type="button"
                  onClick={onGoLogin}
                  className="inline-flex items-center gap-1 rounded-lg bg-[#635BFF] px-4 py-2 text-xs sm:text-[13px] font-semibold text-white shadow-[0_6px_16px_-4px_rgba(99,91,255,0.45)] hover:bg-[#4F46E5] transition-all cursor-pointer"
                >
                  开始演练
                  <ChevronRight className="h-3.5 w-3.5" />
                </button>
              </>
            )}
          </div>
        </header>

        {/* 首屏一句话编辑风核心主张（遵循参考图 1 的排版节奏与留白比例） */}
        <section className="relative z-10 mx-auto max-w-[1240px] px-6 sm:px-10 pt-20 pb-24 sm:pt-28 sm:pb-32 lg:pt-32 lg:pb-36">
          <div className="max-w-3xl space-y-8">
            {/* 细腻的实时守护遥测指标行 */}
            <div className="inline-flex flex-wrap items-center gap-2.5 text-xs text-[#425466]">
              <span className="font-semibold text-[#0A2540]">
                PostgreSQL 17 实时守护高维法律向量：
              </span>
              <span className="font-data font-medium text-[#635BFF]">
                {liveCount.toLocaleString()} 条
              </span>
              <span className="text-[#CBD5E1]">|</span>
              <span>越权泄露率：</span>
              <span className="font-data font-semibold text-[#0E7C66]">0.000000%</span>
            </div>

            {/* 经典 Stripe 双色调首屏主标题主张 */}
            <h1 className="font-legal text-3xl sm:text-[46px] lg:text-[54px] font-bold leading-[1.24] tracking-[-0.025em] text-[#0A2540]">
              法律数据基础设施，护航律所合规协作。
              <span className="font-normal text-[#546380]">
                从 3 跳股权利益冲突穿透、时态法规智能审理，到不可变红冲账簿与内核级保密墙，一站式承载现代律师事务所核心业务。
              </span>
            </h1>

            {/* 单一克制的主行动号召按钮（Primary CTA） */}
            <div className="pt-2 flex flex-wrap items-center gap-4">
              <button
                type="button"
                onClick={primaryAction}
                className="inline-flex items-center gap-1.5 rounded-lg bg-[#635BFF] px-6 py-3 text-sm font-semibold text-white shadow-[0_10px_24px_-6px_rgba(99,91,255,0.48)] transition-all hover:bg-[#4F46E5] cursor-pointer"
              >
                {lawyer ? '进入执业工作台' : '使用执业账号登录'}
                <ChevronRight className="h-4 w-4" />
              </button>
              <a
                href="#capabilities"
                className="text-sm font-medium text-[#425466] hover:text-[#635BFF] transition-colors"
              >
                向下浏览核心亮点 ↓
              </a>
            </div>
          </div>
        </section>

        {/* 细腻的技术栈信任背书横条 */}
        <div className="relative z-10 border-t border-[#EEF2F6] bg-white/85 backdrop-blur-xs">
          <div className="mx-auto flex max-w-[1240px] flex-wrap items-center justify-between gap-6 px-6 sm:px-10 py-6">
            {TECH_LOGOS.map((name) => (
              <span
                key={name}
                className="font-data text-xs sm:text-[13px] font-semibold tracking-tight text-[#697386]/80"
              >
                {name}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* 第 2 幕：3 张实时动态数据流转卡片（对应参考图 2） */}
      <AnimatedFlowCards onExplore={primaryAction} />

      {/* 第 3 幕：企业级浏览器台账窗口 + 悬浮收款核销凭证卡（对应参考图 3） */}
      <EnterpriseLedgerShowcase onExplore={primaryAction} />

      {/* 第 4 幕：写实峰会摄影横幅 + 四列超大字号量化指标（对应参考图 4） */}
      <ScaleMetricsBanner onStartDemo={primaryAction} />

      {/* 第 5 幕：交互式辐射绒毛向量球画布（对应参考图 5） */}
      <FurryVectorSphere />

      {/* 第 6 幕：渐变发光舞台 + 内嵌工作台模型 + 4 张悬浮 SQL 机制标注卡（对应参考图 6） */}
      <ArchitectureCalloutStage onStartDemo={primaryAction} />

      {/* 第 7 幕：宽敞引言区 + 深午夜蓝发布会收尾横幅（对应参考图 7） */}
      <LandingClosingBand onGoLogin={primaryAction} onGoBenchmarks={onQuickBenchmarks} />
    </div>
  );
}
