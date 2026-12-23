import { useEffect, useRef } from 'react';
import { Sparkles } from 'lucide-react';

interface Fiber {
  baseAngle: number;
  lengthFactor: number;
  phase: number;
  speed: number;
  thickness: number;
  angleOffset: number;
  angularVelocity: number;
  hueMix: number;
}

/**
 * Interactive "Furry Radial Vector Sphere" inspired by Stripe's playful fiber-sphere canvas.
 * Represents LexVault's 1024-dimensional BAAI/bge-m3 legal semantic space × pgvector HNSW graph.
 * Fibers gently breathe and bend with smooth spring physics when the pointer moves nearby.
 */
export function FurryVectorSphere() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    let rafId = 0;
    let width = 0;
    let height = 0;
    const pointer = { x: -9999, y: -9999, active: false };

    const fibers: Fiber[] = Array.from({ length: 230 }, (_, i) => {
      // Spread across semi-circle arc (-PI + 0.06 to -0.06)
      const spread = (i / 229) * (Math.PI - 0.14) + 0.07;
      return {
        baseAngle: -spread,
        lengthFactor: 0.42 + ((i * 73) % 100) / 172, // organic varied lengths
        phase: (i * 0.41) % (Math.PI * 2),
        speed: 0.7 + ((i * 19) % 10) * 0.08,
        thickness: 0.8 + ((i * 13) % 5) * 0.24,
        angleOffset: 0,
        angularVelocity: 0,
        hueMix: (i * 37) % 100,
      };
    });

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const handleMove = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      pointer.x = e.clientX - rect.left;
      pointer.y = e.clientY - rect.top;
      pointer.active = true;
    };

    const handleLeave = () => {
      pointer.active = false;
    };

    resize();
    window.addEventListener('resize', resize, { passive: true });
    canvas.addEventListener('mousemove', handleMove, { passive: true });
    canvas.addEventListener('mouseleave', handleLeave, { passive: true });

    const render = (timeMs: number) => {
      const t = reducedMotion ? 0 : timeMs * 0.0012;
      ctx.clearRect(0, 0, width, height);

      const originX = width * 0.5;
      const originY = height * 1.02;
      const maxRadius = Math.min(width * 0.46, height * 0.88);

      // Luminous warm-gold + sky-blue atmospheric halo matching Screenshot 5
      const bgHalo = ctx.createRadialGradient(
        originX,
        originY,
        maxRadius * 0.05,
        originX,
        originY,
        maxRadius * 1.25,
      );
      bgHalo.addColorStop(0, 'rgba(251, 191, 36, 0.52)');
      bgHalo.addColorStop(0.32, 'rgba(253, 186, 116, 0.34)');
      bgHalo.addColorStop(0.65, 'rgba(147, 197, 253, 0.28)');
      bgHalo.addColorStop(1, 'rgba(255, 255, 255, 0)');
      ctx.fillStyle = bgHalo;
      ctx.fillRect(0, 0, width, height);

      for (let i = 0; i < fibers.length; i++) {
        const f = fibers[i];
        const sway = Math.sin(t * f.speed + f.phase) * 0.022;
        const len = maxRadius * f.lengthFactor * (0.96 + 0.04 * Math.cos(t * 1.3 + f.phase));

        // Spring physics push away from mouse pointer
        if (pointer.active && !reducedMotion) {
          const tipX = originX + Math.cos(f.baseAngle + f.angleOffset) * len;
          const tipY = originY + Math.sin(f.baseAngle + f.angleOffset) * len;
          const dx = tipX - pointer.x;
          const dy = tipY - pointer.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 130 && dist > 1) {
            const pointerAngle = Math.atan2(pointer.y - originY, pointer.x - originX);
            let diff = f.baseAngle - pointerAngle;
            if (diff > Math.PI) diff -= Math.PI * 2;
            if (diff < -Math.PI) diff += Math.PI * 2;
            const force = ((130 - dist) / 130) * 0.032 * (diff >= 0 ? 1 : -1);
            f.angularVelocity += force;
          }
        }

        // Hooke's law spring return + smooth damping
        f.angularVelocity += -f.angleOffset * 0.085;
        f.angularVelocity *= 0.84;
        f.angleOffset += f.angularVelocity;

        const angle = f.baseAngle + sway + f.angleOffset;
        const tipX = originX + Math.cos(angle) * len;
        const tipY = originY + Math.sin(angle) * len;

        // Slight quadratic curve gives organic soft furry hair feel
        const ctrlAngle = f.baseAngle + (sway + f.angleOffset) * 0.45;
        const ctrlX = originX + Math.cos(ctrlAngle) * (len * 0.54);
        const ctrlY = originY + Math.sin(ctrlAngle) * (len * 0.54);

        const grad = ctx.createLinearGradient(originX, originY, tipX, tipY);
        grad.addColorStop(0, 'rgba(245, 158, 11, 0.78)');
        grad.addColorStop(0.45, f.hueMix > 55 ? 'rgba(236, 72, 153, 0.55)' : 'rgba(217, 119, 6, 0.58)');
        grad.addColorStop(0.82, 'rgba(99, 91, 255, 0.72)');
        grad.addColorStop(1, 'rgba(79, 70, 229, 0.92)');

        ctx.beginPath();
        ctx.moveTo(originX, originY);
        ctx.quadraticCurveTo(ctrlX, ctrlY, tipX, tipY);
        ctx.strokeStyle = grad;
        ctx.lineWidth = f.thickness;
        ctx.stroke();

        // Glowing vector node tip
        ctx.beginPath();
        ctx.arc(tipX, tipY, 1.85 + (f.hueMix > 78 ? 0.8 : 0), 0, Math.PI * 2);
        ctx.fillStyle = f.hueMix > 68 ? '#635BFF' : f.hueMix > 35 ? '#4F46E5' : '#EC4899';
        ctx.fill();
      }

      if (!reducedMotion) {
        rafId = requestAnimationFrame(render);
      }
    };

    rafId = requestAnimationFrame(render);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('resize', resize);
      canvas.removeEventListener('mousemove', handleMove);
      canvas.removeEventListener('mouseleave', handleLeave);
    };
  }, []);

  return (
    <section className="relative z-10 overflow-hidden border-y border-[#E3E8EE] bg-gradient-to-b from-white via-[#F5F9FF] to-[#EEF5FF] pt-16 sm:pt-20">
      <div className="mx-auto max-w-[1240px] px-6 sm:px-10 text-center space-y-3">
        <div className="inline-flex items-center gap-2 rounded-full border border-[#D8E0FF] bg-white/90 px-3.5 py-1 text-xs font-semibold text-[#4F46E5] shadow-2xs">
          <Sparkles className="h-3.5 w-3.5" />
          BAAI/bge-m3 · 1024 维高维法律语义向量场（可移动鼠标互动）
        </div>
        <h2 className="font-legal text-2xl sm:text-3xl font-bold text-[#0A2540]">
          200,002 条卷宗语义向量，5.91ms 精准定位近邻法条
        </h2>
        <p className="mx-auto max-w-2xl text-sm text-[#425466]">
          每一根辐射纤维象征一个高维法律语义方向——PostgreSQL 17 原生 <code className="font-data text-xs text-[#4F46E5]">pgvector HNSW</code> 索引在单库内完成近邻检索与时态融合，移动鼠标即可感受语义场的波浪共振。
        </p>
      </div>

      <div className="relative mx-auto mt-4 h-[340px] sm:h-[420px] w-full max-w-[1380px]">
        <canvas ref={canvasRef} className="h-full w-full cursor-crosshair" />
      </div>
    </section>
  );
}
