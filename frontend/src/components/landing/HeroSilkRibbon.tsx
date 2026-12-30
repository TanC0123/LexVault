import { useEffect, useRef } from 'react';

/**
 * 灵感源自 Stripe 首页的 3D 立体流动丝绸彩带，沿画面右侧呈对角线倾泻而下。
 * 基于高 DPI HTML5 Canvas 以 60fps 渲染多层扭转贝塞尔丝带束，
 * 呈现靛紫 → 天蓝 → 暖琥珀金 → 亮玫粉的多段镜面高光渐变。
 */
export function HeroSilkRibbon() {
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
    let scrollFactor = 0;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    const onScroll = () => {
      scrollFactor = Math.min(1.5, window.scrollY / 600);
    };

    resize();
    onScroll();
    window.addEventListener('resize', resize, { passive: true });
    window.addEventListener('scroll', onScroll, { passive: true });

    const strandCount = 46;

    const draw = (timeMs: number) => {
      const t = reducedMotion ? 0 : timeMs * 0.00055;
      ctx.clearRect(0, 0, width, height);

      // 丝绸彩带背后的柔和环境氛围光晕
      const glow = ctx.createRadialGradient(
        width * 0.72,
        height * 0.42,
        width * 0.04,
        width * 0.72,
        height * 0.48,
        width * 0.56,
      );
      glow.addColorStop(0, 'rgba(255, 166, 61, 0.20)');
      glow.addColorStop(0.45, 'rgba(236, 72, 153, 0.14)');
      glow.addColorStop(0.75, 'rgba(99, 91, 255, 0.12)');
      glow.addColorStop(1, 'rgba(255, 255, 255, 0)');
      ctx.fillStyle = glow;
      ctx.fillRect(0, 0, width, height);

      // 将 3D 立体扭转丝绸彩带拆分为 46 条精细分层叠加的发光丝束进行渲染
      const steps = 64;
      for (let s = 0; s < strandCount; s++) {
        const u = s / (strandCount - 1); // 横跨彩带宽度的归一化位置（0..1）
        const centered = u - 0.5; // 相对彩带中心轴的对称偏移（-0.5..0.5）

        ctx.beginPath();
        for (let i = 0; i <= steps; i++) {
          const p = i / steps; // 沿路径进度：0（中上部起点）→ 1（右下部终点）

          // 主干对角线脊柱：从中偏右上方平滑弯曲延伸至右下方
          const baseX =
            width * (0.42 + p * 0.52) +
            Math.sin(p * Math.PI * 1.45 + t * 1.15 - scrollFactor * 0.8) * width * 0.095;
          const baseY =
            height * (-0.08 + p * 1.18) +
            Math.cos(p * Math.PI * 1.1 + t * 0.8) * height * 0.03;

          // 3D 丝带扭转计算：彩带沿长度方向平滑旋转，使各丝束相互交叠翻转
          const twistAngle = p * Math.PI * 1.35 + t * 0.95 + scrollFactor * 0.65;
          const ribbonHalfWidth = width * (0.145 + 0.055 * Math.sin(p * Math.PI));

          // 将扭转后的 3D 横向偏移投影到 2D 画布平面
          const offsetX = Math.cos(twistAngle) * centered * ribbonHalfWidth * 1.55;
          const offsetY = Math.sin(twistAngle) * centered * ribbonHalfWidth * 0.42;

          // 轻柔的丝绸飘动波纹扰动
          const ripple = Math.sin(p * 7.0 - t * 2.1 + u * 4.5) * 7;

          const x = baseX + offsetX + ripple;
          const y = baseY + offsetY;

          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
        }

        // 为每条丝束配置丰富的多色标丝绸渐变（天蓝 → 靛紫 → 玫红 → 暖琥珀金）
        const grad = ctx.createLinearGradient(width * 0.34, 0, width * 0.98, height);
        if (u < 0.28) {
          grad.addColorStop(0, 'rgba(99, 179, 237, 0.55)');
          grad.addColorStop(0.38, 'rgba(124, 92, 255, 0.58)');
          grad.addColorStop(0.74, 'rgba(236, 72, 153, 0.52)');
          grad.addColorStop(1, 'rgba(251, 146, 60, 0.55)');
        } else if (u < 0.68) {
          grad.addColorStop(0, 'rgba(255, 138, 76, 0.58)');
          grad.addColorStop(0.32, 'rgba(245, 158, 11, 0.65)');
          grad.addColorStop(0.68, 'rgba(244, 63, 94, 0.56)');
          grad.addColorStop(1, 'rgba(139, 92, 246, 0.58)');
        } else {
          grad.addColorStop(0, 'rgba(244, 114, 182, 0.52)');
          grad.addColorStop(0.45, 'rgba(251, 113, 133, 0.56)');
          grad.addColorStop(0.8, 'rgba(251, 191, 36, 0.58)');
          grad.addColorStop(1, 'rgba(99, 91, 255, 0.52)');
        }

        // 彩带中轴区域的镜面高光加权，呈现真实的 3D 丝绸光泽质感
        const sheen = 1 - Math.abs(centered) * 1.4;
        ctx.strokeStyle = grad;
        ctx.lineWidth = Math.max(2.2, (width / 170) * (0.7 + sheen * 0.55));
        ctx.lineCap = 'round';
        ctx.globalAlpha = 0.24 + Math.max(0, sheen) * 0.28;
        ctx.stroke();
      }

      // 清晰明亮的丝绸中轴高光脊线
      ctx.globalAlpha = 0.45;
      ctx.beginPath();
      for (let i = 0; i <= steps; i++) {
        const p = i / steps;
        const x =
          width * (0.43 + p * 0.51) +
          Math.sin(p * Math.PI * 1.45 + t * 1.15 - scrollFactor * 0.8) * width * 0.095;
        const y =
          height * (-0.08 + p * 1.18) +
          Math.cos(p * Math.PI * 1.1 + t * 0.8) * height * 0.03;
        if (i === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }
      const highlightGrad = ctx.createLinearGradient(width * 0.4, 0, width * 0.95, height);
      highlightGrad.addColorStop(0, 'rgba(255, 255, 255, 0.65)');
      highlightGrad.addColorStop(0.45, 'rgba(255, 237, 213, 0.72)');
      highlightGrad.addColorStop(0.8, 'rgba(252, 231, 243, 0.55)');
      highlightGrad.addColorStop(1, 'rgba(224, 231, 255, 0.45)');
      ctx.strokeStyle = highlightGrad;
      ctx.lineWidth = 3.5;
      ctx.stroke();
      ctx.globalAlpha = 1;

      if (!reducedMotion) {
        rafId = requestAnimationFrame(draw);
      }
    };

    rafId = requestAnimationFrame(draw);
    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener('resize', resize);
      window.removeEventListener('scroll', onScroll);
    };
  }, []);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full"
    />
  );
}
