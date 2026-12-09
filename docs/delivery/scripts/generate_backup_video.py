#!/usr/bin/env python3
"""Generate a crisp 1920x1080 (1080P) offline fallback walkthrough video (`docs/delivery/backup_demo.mp4`).

Uses Pillow + OpenCV to compose 11 Full-HD Chambers & Steel presentation & demo scenes
integrating all 8 real 300-DPI architecture/experiment charts, Engine X-Ray telemetry overlays,
and subtitle callouts so the team always has an emergency offline 1080P backup video.
"""
from __future__ import annotations

from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[3]
FIG_DIR = ROOT / "docs" / "delivery" / "figures"
OUT_MP4 = ROOT / "docs" / "delivery" / "backup_demo.mp4"

W, H = 1920, 1080
FPS = 12

NAVY = (15, 29, 50)
NAVY_LIGHT = (27, 46, 75)
STEEL = (30, 58, 95)
GOLD = (181, 132, 40)
GOLD_LIGHT = (253, 230, 138)
TEAL = (15, 118, 110)
CRIMSON = (185, 28, 28)
SLATE_BG = (248, 250, 252)
WHITE = (255, 255, 255)
TEXT = (30, 41, 59)
MUTED = (100, 116, 139)

FONT_BOLD = "C:/Windows/Fonts/msyhbd.ttc"
FONT_REG = "C:/Windows/Fonts/msyh.ttc"
FONT_MONO = "C:/Windows/Fonts/consola.ttf"


def get_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def render_cover_frame() -> Image.Image:
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 32, H], fill=GOLD)
    d.rounded_rectangle([100, 110, 680, 175], radius=10, fill=NAVY_LIGHT, outline=GOLD, width=2)
    d.text((126, 126), "LexVault · 1080P 离线答辩兜底演示视频", font=get_font(FONT_BOLD, 24), fill=GOLD_LIGHT)

    d.text((100, 245), "LexVault", font=get_font(FONT_BOLD, 88), fill=WHITE)
    d.text((100, 365), "面向星辰律师事务所的智能案件协作、\n合规台账与法律 RAG 审理系统",
           font=get_font(FONT_BOLD, 48), fill=GOLD_LIGHT, spacing=18)
    d.text((100, 535), "PostgreSQL 17 多模一体化引擎 · 内核级 FORCE RLS 法律防火墙 · 时态混合检索 · HITL Agent",
           font=get_font(FONT_REG, 26), fill=(203, 213, 225))

    kpis = [
        ("22 张表 + 1 MV", "V001~V008 · 9表 FORCE RLS"),
        ("84 万满载库", "20万向量 · 50万分区日志"),
        ("217x / 96.7x", "V008 调优 · HNSW 5.91ms"),
        ("0 脏案 · 0 泄露", "100并发守恒 · 95探针拦截"),
    ]
    for i, (v, s) in enumerate(kpis):
        x = 100 + i * 445
        d.rounded_rectangle([x, 660, x + 415, 845], radius=14, fill=NAVY_LIGHT, outline=STEEL, width=2)
        d.rectangle([x, 660, x + 415, 672], fill=GOLD)
        d.text((x + 26, 700), v, font=get_font(FONT_BOLD, 34), fill=GOLD_LIGHT)
        d.text((x + 26, 768), s, font=get_font(FONT_REG, 21), fill=(226, 232, 240))

    d.text((100, 965), "基线版本：v1.0-defense  |  校企参考题 #47  |  L1~L5 自动化验收全绿",
           font=get_font(FONT_REG, 22), fill=(148, 163, 184))
    return img


def render_chart_scene(step_badge: str, title: str, subtitle: str, fig_name: str,
                       xray_line: str, caption: str, idx: int, total: int) -> Image.Image:
    img = Image.new("RGB", (W, H), SLATE_BG)
    d = ImageDraw.Draw(img)

    # Top header bar
    d.rectangle([0, 0, W, 128], fill=NAVY)
    d.rectangle([0, 128, W, 136], fill=GOLD)
    d.rounded_rectangle([46, 24, 330, 68], radius=8, fill=NAVY_LIGHT, outline=GOLD, width=2)
    d.text((64, 33), step_badge, font=get_font(FONT_BOLD, 21), fill=GOLD_LIGHT)
    d.text((352, 22), title, font=get_font(FONT_BOLD, 34), fill=WHITE)
    d.text((352, 74), subtitle, font=get_font(FONT_REG, 21), fill=(203, 213, 225))
    d.text((W - 170, 44), f"{idx:02d} / {total:02d}", font=get_font(FONT_MONO, 28), fill=GOLD_LIGHT)

    # Main figure area (white card)
    d.rounded_rectangle([46, 158, W - 46, 868], radius=14, fill=WHITE, outline=(203, 213, 225), width=2)
    fig_path = FIG_DIR / fig_name
    with Image.open(fig_path) as fg:
        fg_rgb = fg.convert("RGB")
        max_w, max_h = W - 130, 680
        scale = min(max_w / fg_rgb.width, max_h / fg_rgb.height)
        nw, nh = int(fg_rgb.width * scale), int(fg_rgb.height * scale)
        resized = fg_rgb.resize((nw, nh), Image.Resampling.LANCZOS)
        px = (W - nw) // 2
        py = 172 + (max_h - nh) // 2
        img.paste(resized, (px, py))

    # Bottom Engine X-Ray + Narration subtitle bar
    d.rounded_rectangle([46, 886, W - 46, 1044], radius=12, fill=NAVY, outline=GOLD, width=2)
    d.text((72, 900), "Engine X-Ray 遥测轨迹：", font=get_font(FONT_BOLD, 20), fill=GOLD_LIGHT)
    d.text((318, 902), xray_line, font=get_font(FONT_MONO, 19), fill=(167, 243, 208))
    d.line([(72, 944), (W - 72, 944)], fill=STEEL, width=2)
    d.text((72, 962), f"旁白要点：{caption}", font=get_font(FONT_BOLD, 23), fill=WHITE)
    return img


def render_closing_frame() -> Image.Image:
    img = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 18], fill=GOLD)
    d.text((100, 120), "全栈五层测试金字塔验收总览（v1.0-defense）", font=get_font(FONT_BOLD, 46), fill=WHITE)
    d.text((100, 192), "所有核心指标均可经 benchmarks/ 与 pytest / mvn test 一键零误差复现",
           font=get_font(FONT_REG, 24), fill=GOLD_LIGHT)

    rows = [
        ("L1 数据库内核验收", "10 / 10 PASS", "FORCE RLS / 时态排除约束 / 咨询锁 / 禁改红冲 / 分区裁剪 / 无锁 MV"),
        ("L2 Java & Python 服务集成", "12 / 12 PASS", "连接池多并发 SET LOCAL 零串号 / Outbox Redis Stream / HITL 原子落库"),
        ("L3 20万/50万性能与并发压测", "ALL PASS", "HNSW 96.7x / V008 217x & 228x / 100 并发 0 脏数据 / 95 探针 0 泄露"),
        ("L4 60 题法律 RAG 离线评测", "ALL PASS", "Recall@5 98.0% / MRR 0.9217 / 新旧法条时态 100% / Redis 缓存 0.79ms"),
        ("L5 React 5 大工作台 E2E", "7 / 7 PASS", "tsc -b && vite build 0 错误 / 满载浏览器实测 0 Console 报错"),
    ]
    for i, (k, badge, desc) in enumerate(rows):
        y = 280 + i * 118
        d.rounded_rectangle([100, y, W - 100, y + 96], radius=12, fill=NAVY_LIGHT, outline=STEEL, width=2)
        d.rounded_rectangle([126, y + 22, 340, y + 74], radius=8, fill=TEAL)
        d.text((155, y + 32), badge, font=get_font(FONT_BOLD, 24), fill=WHITE)
        d.text((370, y + 18), k, font=get_font(FONT_BOLD, 26), fill=GOLD_LIGHT)
        d.text((370, y + 54), desc, font=get_font(FONT_REG, 20), fill=(226, 232, 240))

    d.text((100, 935), "感谢各位评委老师聆听！欢迎进入现场提问与源码审阅环节。",
           font=get_font(FONT_BOLD, 34), fill=GOLD_LIGHT)
    return img


def pil_to_bgr(im: Image.Image) -> np.ndarray:
    return cv2.cvtColor(np.array(im), cv2.COLOR_RGB2BGR)


def main():
    scenes: list[tuple[Image.Image, float]] = [
        (render_cover_frame(), 5.0),
        (render_chart_scene(
            "01 · 总体技术架构", "单 PostgreSQL 17 多模一体化 + Java/Python 双服务写边界",
            "React 19 五大工作台 + Engine X-Ray + Transactional Outbox + HITL 人工审批",
            "fig1_system_architecture.png",
            "service=core-java & ai-python | db_user=lexvault_app (NOBYPASSRLS) | scope=SET LOCAL",
            "Java 为核心表唯一写源，Python 仅异步写切片与提案表，审批后 ACID 原子落库。",
            2, 10), 6.0),
        (render_chart_scene(
            "02 · 概念与逻辑设计", "22 张核心表六大业务域 + 3NF 推导与 4 处刻意反范式",
            "9 张敏感表开启 ENABLE + FORCE RLS · 379 行自动导出零误差数据字典",
            "fig2_er_diagram.png",
            "schema=V001~V008 | tables=22 + mv_firm_kpi_summary | excl=btree_gist(effective_period)",
            "严格 3NF 消除更新异常，并以 rate_snapshot / case_id 冗余 / paid_amount / 无锁 MV 保障性能合规。",
            3, 10), 6.0),
        (render_chart_scene(
            "03 · 实验 1A 向量调优", "20 万条 1024 维文档切片：Exact vs HNSW vs IVFFlat",
            "生产推荐 HNSW (m=16, ef_c=64, ef_s=64)：P95 5.91ms（96.69x 加速，I/O -99.87%）",
            "fig3_exp1_vector_hnsw.png",
            "Index Scan using idx_chunks_embedding_hnsw | shared hit=1213 (vs 906,841) | 5.91ms",
            "显式配置 shm_size: 2gb 41.25s 建成 1,563MB 索引，并修复 Generic Plan 退化陷阱。",
            4, 10), 6.5),
        (render_chart_scene(
            "04 · 实验 1B & 1C", "50 万按月分区裁剪与企业级 OLTP 索引 / 物化视图基准",
            "单月聚合扫描从 15 分区 10,645 块降至 1 分区 936 块（I/O -91.21%）",
            "fig4_exp1_partition_oltp.png",
            "Partition Pruning -> audit_trace_logs_2026_06 (936 blks) | MV KPI read=0.36ms (138.5x)",
            "pg_trgm 模糊查重 10.8x，12k 边 3 跳递归含 10 环路 1.94ms 安全终止，无锁 MV 提速 138.5 倍。",
            5, 10), 6.0),
        (render_chart_scene(
            "05 · V008 慢查询调优", "EXPLAIN ANALYZE 驱动的满载内核深度调优（217x / 228x）",
            "RLS Semi-Join 内联 + 混合检索 CTE 重构 + 50 万日志分区覆盖索引",
            "fig5_v008_perf_tuning.png",
            "V008: hybrid_legal_search 844.70ms -> 3.89ms (217x) | audit Top-40 61.14ms -> 0.268ms (228x)",
            "定位不透明 RLS 函数阻断 Semi-Join 下推与 LEFT JOIN 全表扫，V008 一次实现两百倍跃升。",
            6, 10), 6.5),
        (render_chart_scene(
            "06 · 实验 2 法律 RAG", "20 万满载库 60 题时态法律 RAG 评测与 Redis 语义缓存",
            "Recall@5 98.0% · MRR 0.9217 · 新旧《公司法》时态 100% · 缓存 0.79ms (177x)",
            "fig6_exp2_rag_eval.png",
            "hybrid_rrf_rerank avg=7.98ms | temporal_accuracy=100% | redis_cache=0.79ms (-100% tokens)",
            "基准日切换精准隔离废止旧法条；Citation Guardrail 100% 拦截大模型幻觉引用。",
            7, 10), 6.5),
        (render_chart_scene(
            "07 · 实验 3 并发锁压测", "50 / 100 真并发利益冲突立项与收款核销压测对照",
            "无锁对照组 25 脏案 / ¥122.5 万差额 vs LexVault 0 脏案 / 15,001 账单 ¥0 差额",
            "fig7_exp3_concurrency.png",
            "pg_advisory_xact_lock(100c): 0 dirty | FOR UPDATE(100c): 4 paid / 96 blocked / diff=0.00",
            "有序对咨询锁杜绝死锁与 TOCTOU；FOR UPDATE + 幂等键实现 221.8 QPS 与绝对借贷守恒。",
            8, 10), 6.5),
        (render_chart_scene(
            "08 · 实验 4 安全攻防", "20 万规模 PostgreSQL FORCE RLS 法律防火墙红蓝回放",
            "漏写 WHERE / 8表 IDOR / 10轮 Prompt 注入 / 100并发复用5连接池 — 95/95 零泄露",
            "fig8_exp4_rls_security.png",
            "rls_probes=95 | leaked_rows=0 | pool_100c_5conn=0 bleed / 0 false_deny | 278.18ms",
            "哪怕应用层漏写 WHERE 或遭遇 Prompt 注入，PG 内核最底层仍严格守死 0 行泄露。",
            9, 10), 6.5),
        (render_closing_frame(), 5.5),
    ]

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(OUT_MP4), fourcc, FPS, (W, H))
    if not writer.isOpened():
        raise RuntimeError(f"Failed to open VideoWriter for {OUT_MP4}")

    frames_bgr = [(pil_to_bgr(im), dur) for im, dur in scenes]
    fade_frames = 6  # 0.5s smooth crossfade
    total_written = 0

    for idx, (frame, dur) in enumerate(frames_bgr):
        hold = max(1, int(round(dur * FPS)) - (fade_frames if idx < len(frames_bgr) - 1 else 0))
        for _ in range(hold):
            writer.write(frame)
            total_written += 1
        if idx < len(frames_bgr) - 1:
            nxt = frames_bgr[idx + 1][0]
            for f in range(1, fade_frames + 1):
                alpha = f / (fade_frames + 1)
                blended = cv2.addWeighted(frame, 1.0 - alpha, nxt, alpha, 0)
                writer.write(blended)
                total_written += 1

    writer.release()
    size_mb = OUT_MP4.stat().st_size / (1024 * 1024)
    print(f"Generated 1080P backup demo video: {OUT_MP4} ({size_mb:.2f} MB, {total_written / FPS:.1f}s, {W}x{H}@{FPS}fps)")


if __name__ == "__main__":
    main()
