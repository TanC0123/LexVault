import { useEffect, useState } from 'react';
import { ArrowUpRight, CheckCircle2, ShieldAlert, Wifi } from 'lucide-react';
import { cn } from '@/lib/utils';

interface AnimatedFlowCardsProps {
  onExplore: () => void;
}

const FLOW_NODES = [
  { id: 'java', label: 'Java 核心', badge: 'SHA-256 落盘', x: 24, y: 26 },
  { id: 'redis', label: 'Redis Stream', badge: '0.79ms 语义缓存', x: 76, y: 34 },
  { id: 'pg', label: 'PG17 HNSW', badge: '1024维 向量入库', x: 34, y: 78 },
];

export function AnimatedFlowCards({ onExplore }: AnimatedFlowCardsProps) {
  // Card 1 animation cycle: 0=filling, 1=scanning, 2=verdict shown
  const [scanPhase, setScanPhase] = useState<0 | 1 | 2>(2);
  const [scanPct, setScanPct] = useState(100);

  // Card 2 interactive 3D tilt + active persona cycle
  const [cardTilt, setCardTilt] = useState({ rx: -4, ry: 6 });
  const [activeHolder, setActiveHolder] = useState(0);

  // Card 3 animated packet pulse index
  const [pulseStep, setPulseStep] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setScanPhase((prev) => {
        const next = ((prev + 1) % 3) as 0 | 1 | 2;
        if (next === 0) setScanPct(22);
        if (next === 1) setScanPct(74);
        if (next === 2) setScanPct(100);
        return next;
      });
    }, 2400);
    return () => window.clearInterval(timer);
  }, []);

  useEffect(() => {
    const holderTimer = window.setInterval(() => {
      setActiveHolder((v) => (v + 1) % 3);
    }, 3400);
    const pulseTimer = window.setInterval(() => {
      setPulseStep((v) => (v + 1) % 3);
    }, 1800);
    return () => {
      window.clearInterval(holderTimer);
      window.clearInterval(pulseTimer);
    };
  }, []);

  const holders = [
    { name: '张伟 · 主管合伙人', scope: 'SET LOCAL · 白名单全权授权', id: '4402 · FALCON' },
    { name: '李敏 · 执业律师', scope: 'SET LOCAL · 绝密案硬隔离', id: '4401 · ACTIVE' },
    { name: '王合规 · 风控合规官', scope: 'SET LOCAL · 全所合规审计', id: 'AUDIT · GUARD' },
  ];
  const holder = holders[activeHolder];

  return (
    <section id="capabilities" className="relative z-10 py-20 lg:py-28 bg-white">
      <div className="mx-auto max-w-[1240px] px-6 sm:px-10">
        <div className="max-w-2xl mb-12 space-y-3">
          <div className="text-xs font-semibold uppercase tracking-[0.14em] text-[#635BFF]">
            LIVE DATA FLOW · 数据流转一目了然
          </div>
          <h2 className="font-legal text-3xl sm:text-[36px] font-bold tracking-[-0.02em] text-[#0A2540] leading-snug">
            把数据库内核里的隐形能力，
            <br />
            变成清晰直观的实时动态流转
          </h2>
        </div>

        {/* 3 Tall Stripe-style Animated Feature Cards */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* CARD 1: Live Conflict Risk Scan Animation (inspired by Screenshot 2 Left) */}
          <div className="group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-[#E3E8EE] bg-white lex-card-shadow transition-shadow hover:shadow-[0_18px_40px_-14px_rgba(10,37,64,0.14)]">
            <div className="flex items-start justify-between gap-3 p-7 pb-4">
              <h3 className="text-lg font-semibold leading-snug text-[#0A2540]">
                在不泄露绝密案的前提下
                <br />
                阻断 3 跳股权利益冲突
              </h3>
              <button
                type="button"
                onClick={onExplore}
                aria-label="进入利益冲突核查"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F5F7FF] text-[#635BFF] transition-colors hover:bg-[#635BFF] hover:text-white cursor-pointer"
              >
                <ArrowUpRight className="h-4 w-4" />
              </button>
            </div>

            <div className="relative mx-4 mb-4 flex-1 overflow-hidden rounded-xl bg-gradient-to-br from-[#F9FBFF] via-[#FFF7ED] to-[#FCE7F3] p-5 pt-6">
              {/* Simulated live intake + scanning widget */}
              <div className="rounded-xl border border-[#E3E8EE]/90 bg-white/95 p-4 shadow-[0_12px_28px_-8px_rgba(10,37,64,0.12)] space-y-3">
                <div className="space-y-1.5">
                  <div className="text-[10.5px] font-medium text-[#697386]">拟委托方</div>
                  <div className="rounded-lg border border-[#E3E8EE] bg-[#F9FBFD] px-3 py-1.5 text-xs font-medium text-[#0A2540]">
                    宏远精密制造有限公司
                  </div>
                </div>

                <div className="space-y-1.5">
                  <div className="text-[10.5px] font-medium text-[#697386]">拟相对方（穿透目标）</div>
                  <div className="rounded-lg border border-[#E3E8EE] bg-[#F9FBFD] px-3 py-1.5 text-xs font-medium text-[#0A2540]">
                    星河机器人有限公司
                  </div>
                </div>

                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-lg border border-[#E3E8EE] bg-[#F9FBFD] px-2.5 py-1.5 font-data text-[11px] text-[#425466]">
                    MAX_DEPTH: 3
                  </div>
                  <div className="rounded-lg border border-[#E3E8EE] bg-[#F9FBFD] px-2.5 py-1.5 font-data text-[11px] text-[#425466]">
                    ADVISORY LOCK
                  </div>
                </div>

                {/* Live Animated Risk Analysis Section */}
                <div className="border-t border-[#EEF2F6] pt-3 space-y-2.5">
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="inline-flex items-center gap-1.5 font-semibold text-[#0A2540]">
                      {scanPhase === 2 ? (
                        <CheckCircle2 className="h-3.5 w-3.5 text-[#635BFF]" />
                      ) : (
                        <ShieldAlert className="h-3.5 w-3.5 text-[#F59E0B] animate-pulse" />
                      )}
                      {scanPhase === 2 ? '递归股权穿透已完成' : 'WITH RECURSIVE 穿透扫描中...'}
                    </span>
                    <span className="font-data font-semibold text-[#425466]">{scanPct}%</span>
                  </div>

                  {/* Gradient Progress Bar */}
                  <div className="h-2 w-full overflow-hidden rounded-full bg-[#EEF2F6]">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-[#635BFF] via-[#EC4899] to-[#F59E0B] transition-all duration-700 ease-out"
                      style={{ width: `${scanPct}%` }}
                    />
                  </div>

                  {/* Risk Verdict Rows */}
                  <div
                    className={cn(
                      'space-y-1.5 transition-all duration-500',
                      scanPhase === 0 ? 'opacity-45 translate-y-1' : 'opacity-100 translate-y-0',
                    )}
                  >
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-[#425466]">母子公司 2 跳关联</span>
                      <span className="rounded-md bg-[#FEF2F2] px-2 py-0.5 font-semibold text-[#DF1B41]">
                        高风险拦截 · 98
                      </span>
                    </div>
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="text-[#425466]">绝密案信息脱敏</span>
                      <span className="rounded-md bg-[#ECFDF5] px-2 py-0.5 font-semibold text-[#0E7C66]">
                        保密墙保护 · 安全
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 2: 3D Iridescent Lawyer Security Credential Card (inspired by Screenshot 2 Center) */}
          <div className="group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-[#E3E8EE] bg-white lex-card-shadow transition-shadow hover:shadow-[0_18px_40px_-14px_rgba(10,37,64,0.14)]">
            <div className="flex items-start justify-between gap-3 p-7 pb-4">
              <h3 className="text-lg font-semibold leading-snug text-[#0A2540]">
                事务级执业安全凭证
                <br />
                与内核行级保密墙
              </h3>
              <button
                type="button"
                onClick={onExplore}
                aria-label="进入保密墙演练"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F5F7FF] text-[#635BFF] transition-colors hover:bg-[#635BFF] hover:text-white cursor-pointer"
              >
                <ArrowUpRight className="h-4 w-4" />
              </button>
            </div>

            <div
              onMouseMove={(e) => {
                const r = e.currentTarget.getBoundingClientRect();
                const x = (e.clientX - r.left) / r.width - 0.5;
                const y = (e.clientY - r.top) / r.height - 0.5;
                setCardTilt({ rx: +(-y * 14).toFixed(1), ry: +(x * 16).toFixed(1) });
              }}
              onMouseLeave={() => setCardTilt({ rx: -4, ry: 6 })}
              className="relative mx-4 mb-4 flex-1 min-h-[320px] flex items-center justify-center overflow-hidden rounded-xl bg-gradient-to-br from-[#F5F3FF] via-[#FFF1F2] to-[#FFFBEB] p-6 lex-perspective-stage"
            >
              {/* Soft rotating aura behind the floating card */}
              <div className="pointer-events-none absolute h-52 w-52 rounded-full bg-gradient-to-tr from-[#635BFF]/25 via-[#EC4899]/25 to-[#F59E0B]/25 blur-2xl" />

              {/* Floating Vertical 3D Iridescent Security Card */}
              <div
                style={{
                  transform: `rotateX(${cardTilt.rx}deg) rotateY(${cardTilt.ry}deg)`,
                  transition: 'transform 0.25s ease-out',
                }}
                className="relative h-[268px] w-[196px] rounded-2xl overflow-hidden border border-white/60 shadow-[0_24px_48px_-14px_rgba(99,91,255,0.34)] bg-gradient-to-br from-[#F472B6] via-[#A855F7] to-[#FB923C] p-4 flex flex-col justify-between text-white"
              >
                {/* Flowing diagonal silk wave band across the card */}
                <div
                  className="pointer-events-none absolute -inset-x-8 top-14 h-28 -rotate-12 bg-gradient-to-r from-white/35 via-[#635BFF]/40 to-white/25 blur-md"
                />
                <div className="pointer-events-none absolute bottom-0 left-0 right-0 h-20 bg-white/92" />

                {/* Top metallic chip + contactless wave */}
                <div className="relative z-10 flex items-center justify-between pt-2">
                  <div className="h-8 w-10 rounded-md border border-white/70 bg-gradient-to-br from-slate-100 via-slate-300 to-slate-200 shadow-inner grid grid-cols-3 gap-px p-1 opacity-95">
                    <span className="rounded-xs border border-slate-400/50" />
                    <span className="rounded-xs border border-slate-400/50" />
                    <span className="rounded-xs border border-slate-400/50" />
                  </div>
                  <Wifi className="h-4.5 w-4.5 rotate-90 text-white/90" />
                </div>

                {/* Middle live identity badge */}
                <div className="relative z-10 space-y-1 pt-2">
                  <div className="font-data text-[10px] tracking-widest uppercase text-white/85">
                    {holder.id}
                  </div>
                  <div className="text-xs font-bold leading-snug drop-shadow-xs">
                    {holder.name}
                  </div>
                </div>

                {/* Bottom white strip (Visa-style crisp branding bar) */}
                <div className="relative z-10 flex items-end justify-between text-[#0A2540] pt-3">
                  <div>
                    <div className="font-data text-[9px] text-[#697386]">{holder.scope}</div>
                    <div className="mt-0.5 text-[11px] font-bold text-[#0A2540]">FORCE RLS</div>
                  </div>
                  <span className="font-legal text-sm font-bold tracking-tight text-[#4F46E5]">
                    LexVault
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* CARD 3: Animated Particle Globe & Cross-Service Data Flow Arcs (inspired by Screenshot 2 Right) */}
          <div className="group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-[#E3E8EE] bg-white lex-card-shadow transition-shadow hover:shadow-[0_18px_40px_-14px_rgba(10,37,64,0.14)]">
            <div className="flex items-start justify-between gap-3 p-7 pb-4">
              <h3 className="text-lg font-semibold leading-snug text-[#0A2540]">
                跨服务 Outbox 异步向量化
                <br />
                与亚毫秒语义缓存流转
              </h3>
              <button
                type="button"
                onClick={onExplore}
                aria-label="进入 AI 审理台"
                className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#F5F7FF] text-[#635BFF] transition-colors hover:bg-[#635BFF] hover:text-white cursor-pointer"
              >
                <ArrowUpRight className="h-4 w-4" />
              </button>
            </div>

            <div className="relative mx-4 mb-4 flex-1 min-h-[320px] overflow-hidden rounded-xl bg-gradient-to-b from-[#FFFFFF] via-[#F8FAFF] to-[#F5F3FF]">
              {/* Dotted Sphere + Animated Glowing Data Arcs SVG */}
              <svg
                viewBox="0 0 360 320"
                className="h-full w-full"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
              >
                <defs>
                  <radialGradient id="sphereHalo" cx="50%" cy="62%" r="48%">
                    <stop offset="0%" stopColor="#635BFF" stopOpacity="0.14" />
                    <stop offset="60%" stopColor="#EC4899" stopOpacity="0.09" />
                    <stop offset="100%" stopColor="#FFFFFF" stopOpacity="0" />
                  </radialGradient>
                  <linearGradient id="arc1" x1="0%" y1="0%" x2="100%" y2="0%">
                    <stop offset="0%" stopColor="#635BFF" />
                    <stop offset="100%" stopColor="#EC4899" />
                  </linearGradient>
                  <linearGradient id="arc2" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#EC4899" />
                    <stop offset="100%" stopColor="#F59E0B" />
                  </linearGradient>
                </defs>

                {/* Halo */}
                <circle cx="180" cy="200" r="145" fill="url(#sphereHalo)" />

                {/* Procedural dot-matrix globe texture */}
                {Array.from({ length: 120 }).map((_, idx) => {
                  const angle = idx * 2.39996;
                  const radius = Math.sqrt(idx / 120) * 136;
                  const cx = 180 + Math.cos(angle) * radius;
                  const cy = 205 + Math.sin(angle) * radius * 0.92;
                  const isPink = idx % 3 === 0;
                  return (
                    <circle
                      key={idx}
                      cx={cx}
                      cy={cy}
                      r={idx % 5 === 0 ? 1.8 : 1.15}
                      fill={isPink ? '#EC4899' : '#635BFF'}
                      fillOpacity={0.22 + (idx % 4) * 0.14}
                    />
                  );
                })}

                {/* Glowing curved data-flow arcs */}
                <path
                  d="M 88 92 Q 180 42 272 114"
                  stroke="url(#arc1)"
                  strokeWidth="2"
                  strokeDasharray="6 4"
                  className="lex-dash-flow"
                />
                <path
                  d="M 272 114 Q 230 220 124 252"
                  stroke="url(#arc2)"
                  strokeWidth="2"
                  strokeDasharray="6 4"
                  className="lex-dash-flow"
                />
                <path
                  d="M 124 252 Q 62 180 88 92"
                  stroke="url(#arc1)"
                  strokeWidth="1.6"
                  strokeOpacity="0.65"
                />

                {/* Animated travelling light orbs along the arcs */}
                <circle r="4.5" fill="#635BFF">
                  <animateMotion dur="3.2s" repeatCount="indefinite" path="M 88 92 Q 180 42 272 114" />
                </circle>
                <circle r="4.5" fill="#EC4899">
                  <animateMotion dur="3.6s" repeatCount="indefinite" path="M 272 114 Q 230 220 124 252" />
                </circle>
                <circle r="4" fill="#F59E0B">
                  <animateMotion dur="4.1s" repeatCount="indefinite" path="M 124 252 Q 62 180 88 92" />
                </circle>
              </svg>

              {/* Floating Live Data Pills synced with pulse */}
              {FLOW_NODES.map((node, idx) => {
                const active = pulseStep === idx;
                return (
                  <div
                    key={node.id}
                    style={{ left: `${node.x}%`, top: `${node.y}%` }}
                    className={cn(
                      'absolute -translate-x-1/2 -translate-y-1/2 rounded-xl border bg-white/95 px-3 py-1.5 shadow-[0_8px_20px_-6px_rgba(10,37,64,0.16)] transition-all duration-500',
                      active
                        ? 'border-[#635BFF] scale-105 ring-4 ring-[#635BFF]/12'
                        : 'border-[#E3E8EE]',
                    )}
                  >
                    <div className="flex items-center gap-1.5 whitespace-nowrap">
                      <span
                        className={cn(
                          'h-2 w-2 rounded-full',
                          idx === 0
                            ? 'bg-[#635BFF]'
                            : idx === 1
                              ? 'bg-[#EC4899]'
                              : 'bg-[#F59E0B]',
                        )}
                      />
                      <span className="font-data text-[10.5px] font-bold text-[#0A2540]">
                        {node.badge}
                      </span>
                    </div>
                    <div className="text-[10px] text-[#697386]">{node.label}</div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
