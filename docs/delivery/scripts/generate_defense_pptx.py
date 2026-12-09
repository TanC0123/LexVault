#!/usr/bin/env python3
"""Generate the 14-slide LexVault Defense PPTX (`docs/delivery/LexVault_答辩.pptx`).

Design system: "Chambers & Steel" (16:9 widescreen, deep navy #0F1D32, slate #F8FAFC,
steel blue #1E3A5F, legal brass gold #B58428, emerald teal #0F766E, crimson #B91C1C).
All figures are embedded at 300 DPI from `docs/delivery/figures/`.
"""
from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

ROOT = Path(__file__).resolve().parents[3]
FIG_DIR = ROOT / "docs" / "delivery" / "figures"
OUT_PPTX = ROOT / "docs" / "delivery" / "LexVault_答辩.pptx"

# Palette
NAVY = RGBColor(0x0F, 0x1D, 0x32)
NAVY_LIGHT = RGBColor(0x1B, 0x2E, 0x4B)
STEEL = RGBColor(0x1E, 0x3A, 0x5F)
GOLD = RGBColor(0xB5, 0x84, 0x28)
GOLD_LIGHT = RGBColor(0xFD, 0xE6, 0x8A)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
CRIMSON = RGBColor(0xB9, 0x1C, 0x1C)
SLATE_BG = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEXT = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x64, 0x74, 0x8B)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)

FONT_CN = "Microsoft YaHei"
FONT_MONO = "Consolas"


def set_slide_bg(slide, color: RGBColor):
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color, border_color=None, border_pt=1.0, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if border_color is not None:
        shape.line.color.rgb = border_color
        shape.line.width = Pt(border_pt)
    else:
        shape.line.fill.background()
    if rounded and shape.adjustments:
        shape.adjustments[0] = 0.06
    return shape


def add_text(slide, left, top, width, height, text, size=14, bold=False, color=TEXT,
             align=PP_ALIGN.LEFT, font_name=FONT_CN, line_spacing=1.2):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.02)
    tf.margin_bottom = Inches(0.02)
    for idx, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.name = font_name
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
    return tb


def add_bullets(slide, left, top, width, height, items: list[tuple[str, str]],
                title_size=12.5, body_size=11.0, accent_color=STEEL, text_color=TEXT):
    tb = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.05)
    tf.margin_right = Inches(0.05)
    for idx, (head, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_before = Pt(4 if idx > 0 else 0)
        p.space_after = Pt(4)
        p.line_spacing = 1.22
        r0 = p.add_run()
        r0.text = "▪ "
        r0.font.name = FONT_CN
        r0.font.size = Pt(title_size)
        r0.font.bold = True
        r0.font.color.rgb = accent_color

        r1 = p.add_run()
        r1.text = head + ("：" if body else "")
        r1.font.name = FONT_CN
        r1.font.size = Pt(title_size)
        r1.font.bold = True
        r1.font.color.rgb = NAVY if text_color == TEXT else GOLD_LIGHT

        if body:
            r2 = p.add_run()
            r2.text = body
            r2.font.name = FONT_CN
            r2.font.size = Pt(body_size)
            r2.font.color.rgb = text_color
    return tb


def add_header(slide, title: str, subtitle: str, page_num: int, total_pages: int = 14):
    set_slide_bg(slide, SLATE_BG)
    # Top navy bar
    add_rect(slide, 0, 0, 13.333, 0.92, NAVY)
    add_rect(slide, 0, 0.92, 13.333, 0.045, GOLD)
    add_text(slide, 0.45, 0.10, 10.6, 0.44, title, size=22, bold=True, color=WHITE)
    add_text(slide, 0.45, 0.54, 10.8, 0.32, subtitle, size=11, color=GOLD_LIGHT)
    add_text(slide, 11.7, 0.25, 1.2, 0.4, f"{page_num:02d} / {total_pages:02d}", size=13, bold=True,
             color=GOLD_LIGHT, align=PP_ALIGN.RIGHT, font_name=FONT_MONO)
    # Bottom subtle footer
    add_text(slide, 0.45, 7.18, 8.5, 0.24,
             "LexVault · 面向星辰律师事务所的智能案件协作、合规台账与法律 RAG 审理系统（校企题 #47）",
             size=8.5, color=MUTED)
    add_text(slide, 9.6, 7.18, 3.3, 0.24, "PostgreSQL 17 · Spring Boot 3 · FastAPI · React 19",
             size=8.5, color=MUTED, align=PP_ALIGN.RIGHT)


def add_kpi_card(slide, left, top, width, height, value: str, label: str, sub: str = "",
                 accent=TEAL, bg=WHITE):
    add_rect(slide, left, top, width, height, bg, border_color=BORDER, border_pt=1.0, rounded=True)
    add_rect(slide, left, top, 0.09, height, accent)
    add_text(slide, left + 0.18, top + 0.08, width - 0.24, 0.46, value, size=21, bold=True, color=accent)
    add_text(slide, left + 0.18, top + 0.54, width - 0.24, 0.30, label, size=11, bold=True, color=NAVY)
    if sub:
        add_text(slide, left + 0.18, top + 0.82, width - 0.24, 0.36, sub, size=9.2, color=MUTED)


def set_notes(slide, text: str):
    notes_slide = slide.notes_slide
    notes_slide.notes_text_frame.text = text.strip()


def fit_picture(slide, img_path: Path, left, top, max_w, max_h):
    from PIL import Image
    with Image.open(img_path) as im:
        iw, ih = im.size
    ratio = min(max_w / iw, max_h / ih)
    w = iw * ratio
    h = ih * ratio
    x = left + (max_w - w) / 2
    y = top + (max_h - h) / 2
    slide.shapes.add_picture(str(img_path), Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def build_deck():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # =========================================================================
    # SLIDE 1: Cover
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, NAVY)
    add_rect(s1, 0, 0, 0.22, 7.5, GOLD)
    add_rect(s1, 0.7, 0.72, 3.6, 0.40, NAVY_LIGHT, border_color=GOLD, border_pt=1.2, rounded=True)
    add_text(s1, 0.78, 0.77, 3.45, 0.32, "《数据库应用系统课程设计》结项答辩", size=12, bold=True, color=GOLD_LIGHT)

    add_text(s1, 0.7, 1.55, 11.8, 0.8, "LexVault", size=46, bold=True, color=WHITE)
    add_text(s1, 0.7, 2.38, 11.8, 1.15,
             "面向星辰律师事务所的智能案件协作、\n合规台账与法律 RAG 审理系统",
             size=28, bold=True, color=GOLD_LIGHT, line_spacing=1.25)
    add_text(s1, 0.7, 3.72, 11.5, 0.6,
             "依托校企融合参考题 #47《律师事务所案件与收费台账管理系统》（AI-Native 深度升维版）\n基于 PostgreSQL 17 多模一体化引擎与内核级 FORCE RLS 法律防火墙",
             size=14, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.35)

    # Bottom metrics strip on cover
    badges = [
        ("22 张核心表 + 1 MV", "V001~V008 版本化 DDL\n9 表 FORCE RLS 硬隔离"),
        ("84 万+ 满载压测", "20 万 1024 维向量\n50 万按月分区审计日志"),
        ("217x / 96.7x 提速", "V008 慢查询深度调优\nHNSW P95 仅 5.91 ms"),
        ("0 脏数据 · 0 泄露", "100 并发账实 0 差额\n95 次越权探针 100% 拦截"),
    ]
    for i, (h, sub) in enumerate(badges):
        bx = 0.7 + i * 3.02
        add_rect(s1, bx, 4.78, 2.84, 1.38, NAVY_LIGHT, border_color=STEEL, border_pt=1.2, rounded=True)
        add_rect(s1, bx, 4.78, 2.84, 0.08, GOLD)
        add_text(s1, bx + 0.16, 4.98, 2.52, 0.42, h, size=15.5, bold=True, color=GOLD_LIGHT)
        add_text(s1, bx + 0.16, 5.44, 2.52, 0.62, sub, size=10.5, color=RGBColor(0xE2, 0xE8, 0xF0), line_spacing=1.3)

    add_text(s1, 0.7, 6.65, 11.8, 0.4,
             "技术栈：PostgreSQL 17.12 (pgvector / RLS / btree_gist / pg_trgm)  ·  Redis 7  ·  Spring Boot 3.4 + MyBatis  ·  FastAPI  ·  React 19 + TS  |  v1.0-defense (2026-12)",
             size=10.5, color=RGBColor(0x94, 0xA3, 0xB8))
    set_notes(s1, "【0:00-0:20】各位评委老师好！今天汇报的是校企题 #47 的 AI-Native 升维重构项目 LexVault——面向律师事务所的智能案件协作、合规台账与法律 RAG 审理系统。全栈基于 PostgreSQL 17 多模一体化引擎构建，已完成 84 万记录满载压测与 4 组硬核量化实验。")

    # =========================================================================
    # SLIDE 2: Pain Points & Course Alignment
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    add_header(s2, "律所真实执业四大痛点与课程评分目标对齐", "为什么传统 CRUD 无法满足律师事务所刚性合规要求？", 2)

    pains = [
        ("痛点 1 · 利益冲突与并发穿透", CRIMSON,
         "《律师法》第 39 条严禁代理双方当事人。\n多层母子公司股权难以人工穿透；\n并发立项存在 TOCTOU 穿透风险；\n命中绝密案时还须防标题泄密。"),
        ("痛点 2 · 涉密案越权与 AI 泄密", NAVY,
         "上市公司并购案须建 Chinese Wall。\n应用层手写 WHERE 易漏写，引入\nAI 向量检索后更易遭跨案 Prompt\n注入与语义缓存串号穿透。"),
        ("痛点 3 · 卷宗溯源与法条时态漂移", STEEL,
         "百页合同多版本难溯源；2018 与\n2023《公司法》认缴制截然不同，\n普通向量库无法按基准日过滤废止\n法条，易引发大模型幻觉误引。"),
        ("痛点 4 · 费率漂移与账务篡改风险", GOLD,
         "律师涨薪污染历史工时账单；\n高并发收款回调极易超额核销；\n若允许物理 UPDATE/DELETE 流水\n直接违背《企业会计准则》。"),
    ]
    for i, (t, col, body) in enumerate(pains):
        cx = 0.45 + i * 3.16
        add_rect(s2, cx, 1.25, 2.98, 2.85, WHITE, border_color=BORDER, rounded=True)
        add_rect(s2, cx, 1.25, 2.98, 0.44, col)
        add_text(s2, cx + 0.14, 1.32, 2.7, 0.34, t, size=12.5, bold=True, color=WHITE)
        add_text(s2, cx + 0.16, 1.84, 2.66, 2.15, body, size=11, color=TEXT, line_spacing=1.35)

    # Bottom alignment banner
    add_rect(s2, 0.45, 4.38, 12.43, 2.52, WHITE, border_color=NAVY, border_pt=1.3, rounded=True)
    add_rect(s2, 0.45, 4.38, 12.43, 0.42, NAVY)
    add_text(s2, 0.62, 4.44, 12.0, 0.32, "课程设计评分标准 5 大目标精准映射（满分 100 分观测点全覆盖）", size=12.5, bold=True, color=GOLD_LIGHT)

    goals = [
        ("目标 1 · 创新意识 (10分)", "PG 内核级 FORCE RLS 法律防火墙 + 单 SQL 时态 RRF 检索 + Outbox 跨服务同步 + HITL 提案审批"),
        ("目标 2(上) · 实验系统 (30分)", "22 表 V001~V008 + Java/Python 双服务 + React 5 大工作台 + Engine X-Ray 透视抽屉，L1~L5 全绿"),
        ("目标 2(下) · 设计报告 (30分)", "规范 E-R + 3NF/反范式推导 + 自动导出零误差数据字典 + 4 组 20万~50万级实验深度归因"),
        ("目标 3 & 4 · 合规与论证 (30分)", "《律师法》《数据安全法》《会计准则》内核级落地 + 4 大技术路线权衡论证 + 8 分钟实机演示"),
    ]
    add_bullets(s2, 0.62, 4.92, 12.1, 1.9, goals, title_size=11.5, body_size=10.8, accent_color=TEAL)
    set_notes(s2, "【0:20-0:45】律所业务的核心不在简单记账，而在四条合规红线：利益冲突穿透、绝密并购案防火墙、新旧法条时态准确、以及财务不可篡改守恒。我们把这四大痛点全部下沉到 PostgreSQL 17 内核层解决。")

    # =========================================================================
    # SLIDE 3: Architecture & Trade-off Arguments
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    add_header(s3, "总体系统架构与四大技术路线论证", "为什么选择 PostgreSQL 17 多模一体化 + 双服务写边界架构？", 3)
    fit_picture(s3, FIG_DIR / "fig1_system_architecture.png", 0.35, 1.08, 8.65, 5.95)

    add_rect(s3, 9.15, 1.15, 3.82, 5.82, WHITE, border_color=STEEL, border_pt=1.2, rounded=True)
    add_rect(s3, 9.15, 1.15, 3.82, 0.42, STEEL)
    add_text(s3, 9.3, 1.22, 3.55, 0.3, "四大关键架构权衡论证", size=12.5, bold=True, color=WHITE)
    add_bullets(s3, 9.25, 1.68, 3.62, 5.2, [
        ("单 PG17 vs MySQL+Milvus", "避免双库异步同步引发的“撤销权限后向量库脏召回”合规事故，单事务原子完成 RLS + 混合检索。"),
        ("jieba 预分词 vs C 扩展", "绕开 PG17 编译 zhparser/pg_jieba 跨平台踩坑，支持法条号归一化且零编译 100% 可复现。"),
        ("Outbox + 双服务写边界", "Java 为核心表唯一写源；Python 仅异步写切片与 HITL 提案表，审批后 ACID 原子落库。"),
        ("SET LOCAL vs 应用 WHERE", "权限隔离下沉内核，连接池事务内 SET LOCAL 随事务提交自动销毁，杜绝跨用户串号。"),
    ], title_size=11.0, body_size=10.0, accent_color=GOLD)
    set_notes(s3, "【0:45-1:10】重点汇报四个架构选型理由：第一，为什么不用 MySQL 加独立向量库？因为律所撤权和换合同版本必须强一致，单 PG 引擎能在同一事务里完成 RLS 和向量/全文检索。第二，严格双服务写边界，Python AI 绝不裸写核心业务表，全部经 HITL 提案表人工审批后由 Java 落库。")

    # =========================================================================
    # SLIDE 4: Concept & Logical Design + 3NF / Denormalization
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    add_header(s4, "数据库概念与逻辑设计：22 表六大域 + 3NF 推导与反范式", "全量字段由 PG17 系统目录自动导出零误差数据字典（379 行）", 4)
    fit_picture(s4, FIG_DIR / "fig2_er_diagram.png", 0.35, 1.08, 8.6, 5.95)

    add_rect(s4, 9.1, 1.15, 3.88, 5.82, WHITE, border_color=GOLD, border_pt=1.2, rounded=True)
    add_rect(s4, 9.1, 1.15, 3.88, 0.42, NAVY)
    add_text(s4, 9.25, 1.22, 3.6, 0.3, "3NF 规范化与 4 处刻意反范式", size=12.5, bold=True, color=GOLD_LIGHT)
    add_bullets(s4, 9.2, 1.68, 3.68, 5.2, [
        ("主体严格满足 3NF", "UUID 主键消除部分依赖，客户/法规主档与业务/版本表分离消除传递依赖与更新异常。"),
        ("反范式 1 · rate_snapshot", "time_entries 快照工时单价，防律师涨薪污染历史已开账单。"),
        ("反范式 2 · chunks.case_id", "20 万切片冗余 firm_id/case_id，支撑 V008 RLS Semi-Join 无回表下推至 3.89 ms。"),
        ("反范式 3 · paid_amount", "fee_invoices 物化已付额 + CHECK + FOR UPDATE，原子阻断并发超额核销。"),
        ("反范式 4 · 无锁物化视图", "mv_firm_kpi_summary 预聚合 5 表，读延迟 49.85ms → 0.36ms（138.5x）。"),
    ], title_size=10.8, body_size=9.8, accent_color=TEAL)
    set_notes(s4, "【1:10-1:45】数据库共 22 张核心表加 1 个无锁物化视图，涵盖六大域。逻辑设计主体严格满足 3NF，同时为合规刚性与高并发性能精心保留了 4 处受控反范式，并全部有触发器、外键或存储过程保底一致性。")

    # =========================================================================
    # SLIDE 5: 5 Core PG17 Kernel Pillars
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    add_header(s5, "PostgreSQL 17 内核五大硬核数据库对象", "V001~V008 版本化脚本将合规与一致性锁死在数据库引擎层", 5)

    pillars = [
        ("01 · FORCE RLS 法律防火墙", CRIMSON, "V005 + V008",
         "• 9 张核心业务/AI 表开启 ENABLE + FORCE RLS\n• 运行账号 lexvault_app 禁用 SUPERUSER/BYPASSRLS\n• Fail-Closed：未设 SET LOCAL 默认返回 0 行\n• V008 内联 EXISTS 解锁优化器 Semi-Join 下推"),
        ("02 · 递归图穿透 + 咨询锁", STEEL, "V006 sp_check_and_create",
         "• 双向 3 跳 WITH RECURSIVE + path_ids 环路防护\n• 有序对 LEAST/GREATEST 计算单一锁键防死锁\n• pg_advisory_xact_lock 序列化对立并发立项\n• SECURITY DEFINER 查全所 + 绝密案标题自动脱敏"),
        ("03 · 时态约束 + 单SQL RRF", TEAL, "V003 + V008 hybrid_search",
         "• EXCLUDE USING gist 禁止同一法条生效期重叠\n• effective_period @> p_as_of_date 精准切新旧法\n• 自动开启 hnsw.iterative_scan=strict_order\n• 单 SQL 融合 GIN FTS + HNSW 向量 RRF (k=60)"),
        ("04 · 不可变红冲账务存储过程", GOLD, "V006 + V007",
         "• payment_ledger 权限回收 + 触发器双层禁改删\n• sp_allocate_payment：幂等键 + FOR UPDATE 防超核\n• sp_reverse_payment：生成负向红冲凭证回退余额\n• 部分唯一索引 uq_single_reversal 杜绝二次红冲"),
        ("05 · 按月分区 + 无锁物化视图", NAVY, "V004 + V008",
         "• audit_trace_logs 按月 Range 分区（15 子分区）\n• Partition Pruning 削减单月 I/O 块 91.21%\n• idx_audit_firm_time 实现 50 万行 Top-40 0.268ms\n• mv_firm_kpi_summary 唯一索引支持 CONCURRENTLY"),
    ]
    # 2x3 grid (first 3 top, last 2 bottom wider)
    for i in range(3):
        t, col, tag, body = pillars[i]
        lx = 0.45 + i * 4.22
        add_rect(s5, lx, 1.20, 4.00, 2.75, WHITE, border_color=BORDER, rounded=True)
        add_rect(s5, lx, 1.20, 4.00, 0.44, col)
        add_text(s5, lx + 0.14, 1.26, 2.7, 0.32, t, size=12, bold=True, color=WHITE)
        add_text(s5, lx + 2.65, 1.28, 1.25, 0.28, tag, size=8.8, color=GOLD_LIGHT, align=PP_ALIGN.RIGHT, font_name=FONT_MONO)
        add_text(s5, lx + 0.16, 1.76, 3.68, 2.08, body, size=10.3, color=TEXT, line_spacing=1.35)

    for j in range(2):
        t, col, tag, body = pillars[3 + j]
        lx = 0.45 + j * 6.32
        add_rect(s5, lx, 4.20, 6.10, 2.75, WHITE, border_color=BORDER, rounded=True)
        add_rect(s5, lx, 4.20, 6.10, 0.44, col)
        add_text(s5, lx + 0.16, 4.26, 4.1, 0.32, t, size=12.5, bold=True, color=WHITE)
        add_text(s5, lx + 4.3, 4.28, 1.65, 0.28, tag, size=9.2, color=GOLD_LIGHT, align=PP_ALIGN.RIGHT, font_name=FONT_MONO)
        add_text(s5, lx + 0.18, 4.78, 5.75, 2.05, body, size=10.8, color=TEXT, line_spacing=1.38)
    set_notes(s5, "【1:45-2:25】这是本项目的数据库内核五大硬核支柱：FORCE RLS、3跳递归与咨询锁、时态排除约束与单SQL RRF、不可变红冲存储过程、以及按月分区和无锁物化视图。所有关键逻辑都经受了 L1 10 项内核自动化测试验证。")

    # =========================================================================
    # SLIDE 6: Full-Stack Engineering & Engine X-Ray
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    add_header(s6, "双服务全栈闭环与 Engine X-Ray 数据库透视抽屉", "Java 强事务 + Python AI/Worker + React 19 五大工作台零报错 E2E 验收", 6)

    # Top 3 service columns
    cols = [
        ("Java 核心服务 (Spring Boot 3.4)", STEEL, [
            ("RlsDataSourceTxManager", "重写 doBegin() 原子注入 SET LOCAL，8 线程复用 4 连接零串号"),
            ("OutboxRelayService", "FOR UPDATE SKIP LOCKED 推 Redis Stream，防丢消息与重复消费"),
            ("HITL 原子审批接口", "行锁审批提案并写入诉讼节点/工时，保留 source_proposal_id"),
            ("28+ REST 契约", "L2 SpringBootTest 6/6 全绿，全局映射 PG 错误码"),
        ]),
        ("Python AI 引擎 (FastAPI + psycopg3)", TEAL, [
            ("DocumentIngestWorker", "PyMuPDF/docx 结构化切片 + jieba 预分词 + 幂等落库 INDEXED"),
            ("Temporal Legal RAG", "两级 Redis 语义缓存（RLS 隔离）+ Citation Guardrail 0 幻觉角标"),
            ("4 步 Checkpoint Agent", "每步持久化 ai_agent_checkpoints，支持刷新断点续传"),
            ("强制权限自检", "启动核查 lexvault_app 无 BYPASSRLS，L2 pytest 6/6 全绿"),
        ]),
        ("React 19 工作台 + Engine X-Ray", NAVY, [
            ("M1 冲突雷达", "React Flow 股权穿透红虚线高亮 + 双线程并发抢单面板"),
            ("M2 三栏 AI 审理台", "点击角标左栏 3 秒荧光脉冲定位 + 新旧《公司法》基准日切换"),
            ("M3 财务 / M4 红蓝舱", "超核 409 拦截 + 红冲冲正 + 3 类攻击实时触发分区审计流"),
            ("Engine X-Ray 抽屉", "自动解码双后端 X-Engine-Trace 与 SSE trace，透明展示内核执行"),
        ]),
    ]
    for i, (head, col, items) in enumerate(cols):
        lx = 0.45 + i * 4.22
        add_rect(s6, lx, 1.22, 4.00, 4.42, WHITE, border_color=BORDER, rounded=True)
        add_rect(s6, lx, 1.22, 4.00, 0.46, col)
        add_text(s6, lx + 0.14, 1.30, 3.72, 0.34, head, size=12, bold=True, color=WHITE)
        add_bullets(s6, lx + 0.12, 1.80, 3.76, 3.72, items, title_size=10.6, body_size=9.7, accent_color=col)

    # Bottom X-Ray telemetry sample bar
    add_rect(s6, 0.45, 5.84, 12.43, 1.15, NAVY, border_color=GOLD, border_pt=1.3, rounded=True)
    add_text(s6, 0.65, 5.92, 12.0, 0.28, "Engine X-Ray 实时遥测协议样例（Java REST Header & Python SSE 同构 JSON）", size=11, bold=True, color=GOLD_LIGHT)
    add_text(s6, 0.65, 6.24, 12.0, 0.68,
             '{"service":"ai-python", "rls_context":{"lawyer_id":"...2201","role":"PARTNER","scope":"SET LOCAL (tx-bound)"}, '
             '"sql_or_proc":"SELECT * FROM hybrid_legal_search(...)", "index_path":"Semi-Join RLS + HNSW(strict_order) + GIN + GiST + RRF", "latency_ms":7.98}',
             size=9.6, color=RGBColor(0xA7, 0xF3, 0xD0), font_name=FONT_MONO, line_spacing=1.25)
    set_notes(s6, "【2:25-3:00】在工程实现上，Java 和 Python 均实现了连接池安全的事务级 SET LOCAL 注入，并通过全局 Engine X-Ray 透视抽屉把每次请求的 RLS 身份、SQL、索引路径和毫秒耗时实时投射到前端界面，一会儿现场演示老师可以一目了然地看到底层执行细节。")

    # =========================================================================
    # SLIDE 7: Scale Data Seeding (840k records)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    add_header(s7, "三层海量数据金字塔构建（~84 万条满载基准库）", "全量通过 BINARY COPY 与库内 generate_series 灌库，84.76 秒完成且 0 错账", 7)

    add_kpi_card(s7, 0.45, 1.22, 2.95, 1.22, "200,002 行", "1024 维文档向量切片", "BINARY COPY 13.47s + HNSW 41.25s", accent=STEEL)
    add_kpi_card(s7, 3.60, 1.22, 2.95, 1.22, "500,002 行", "跨 12 个月分区审计日志", "15 子分区，generate_series 3.62s", accent=TEAL)
    add_kpi_card(s7, 6.75, 1.22, 2.95, 1.22, "80,002+ 笔", "工时与不可变财务流水", "15,001 账单借贷守恒 0 差额", accent=GOLD)
    add_kpi_card(s7, 9.90, 1.22, 2.98, 1.22, "84.76 秒", "全库灌入 + 建索引 + 分析", "零破坏 S001 金标准演示数据", accent=NAVY)

    # 3-layer pyramid breakdown cards
    layers = [
        ("L1 · 金标准法条与演示层（0.47s）", TEAL,
         "• 4 部高频法规 35 条时态版本（含 2018 vs 2023《公司法》3 组完整对照）\n"
         "• 完整保留星辰律所 3 名演示律师、公开案与绝密并购案 Project Falcon（3.85 亿元靶子）\n"
         "• 提供 37 条真实语义锚点向量，作为 L3 聚类扩增与 60 题评测基准"),
        ("L2 · 企业业务与股权图谱层（2.34s）", STEEL,
         "• 5,009 家客户主体（刻意注入 25 组 pg_trgm 近似变体名验证防绕过查重）\n"
         "• 12,003 条股权/实控边（含 200 条 3~4 跳链与 10 组真实循环持股环路）\n"
         "• 10,002 件案件（10% 绝密）+ 50,001 工时 + 15,001 账单 + 15,000 收款/红冲流水"),
        ("L3 · 真实分布向量与分区日志层（71.03s）", NAVY,
         "• 20 万条 1024 维向量：按 Zipf 分布叠加高斯微扰 N(0, σ²I) 并 L2 归一化，先 COPY 后建索引\n"
         "• 基础设施关键调优：为 PG 容器显式配置 shm_size: 2gb + maintenance_work_mem=1GB，\n"
         "  解决默认 64MB /dev/shm 导致的 DiskFull，1,563 MB HNSW 索引仅 41.25 秒一次构建成功"),
    ]
    for idx, (head, col, body) in enumerate(layers):
        ty = 2.68 + idx * 1.46
        add_rect(s7, 0.45, ty, 12.43, 1.32, WHITE, border_color=BORDER, rounded=True)
        add_rect(s7, 0.45, ty, 0.14, 1.32, col)
        add_text(s7, 0.72, ty + 0.08, 11.9, 0.30, head, size=12.5, bold=True, color=col)
        add_text(s7, 0.72, ty + 0.40, 11.9, 0.86, body, size=10.5, color=TEXT, line_spacing=1.28)
    set_notes(s7, "【3:00-3:30】为杜绝几十条玩具数据的自欺欺人，我们构建了三层数据金字塔共 84 万条记录，包括 20 万 1024 维向量和 50 万按月分区日志。特别值得一提的是，并行构建 1.56GB HNSW 索引时踩到了 Docker 默认 64MB 共享内存溢出的坑，调优 shm_size: 2gb 后 41.25 秒一次建成。")

    # =========================================================================
    # SLIDE 8: Exp 1 — 200k HNSW & 500k Partition Pruning
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    add_header(s8, "实验 1：20 万向量 HNSW 参数调优与 50 万分区裁剪", "EXPLAIN (ANALYZE, BUFFERS) 量化验证多模索引与优化器行为", 8)
    fit_picture(s8, FIG_DIR / "fig3_exp1_vector_hnsw.png", 0.35, 1.08, 12.6, 4.18)

    # Bottom 4 key takeaways
    add_kpi_card(s8, 0.45, 5.42, 2.95, 1.52, "96.69x 加速", "HNSW (ef_search=64★)", "P95 571.5ms → 5.91ms\nI/O 906,841 → 1,213 块 (-99.87%)", accent=TEAL)
    add_kpi_card(s8, 3.60, 5.42, 2.95, 1.52, "I/O -91.21%", "50万日志按月分区裁剪", "15分区 10,645 块 → 单分区 936 块\n查询耗时 28.06ms → 11.48ms", accent=STEEL)
    add_kpi_card(s8, 6.75, 5.42, 2.95, 1.52, "138.5x / 10.8x", "无锁 MV 与 pg_trgm GIN", "KPI 49.85 → 0.36ms；查重 1.19ms\n3跳 10 环路 1.94ms 安全终止", accent=GOLD)
    add_kpi_card(s8, 9.90, 5.42, 2.98, 1.52, "内核深坑发现", "Generic Plan 退化修复", "psycopg3 第6次切通用计划退回\n400ms+ 扫表；禁用后锁死 5.9ms", accent=CRIMSON)
    set_notes(s8, "【3:30-4:15】实验 1 展示了 20 万 1024 维向量的索引调优帕累托前沿：生产推荐 HNSW ef_search=64，P95 从 571.5ms 压到 5.91ms，提速 96.69 倍，I/O 块减少 99.87%。同时 50 万审计日志分区裁剪把扫描块数减少 91.21%。压测中还捕获了 psycopg3 自动切换 Generic Plan 导致 HNSW 退化回全表扫的经典优化器陷阱。")

    # =========================================================================
    # SLIDE 9: V008 Scale Performance Tuning (217x & 228x)
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    add_header(s9, "满载慢查询实战诊断：V008 内核调优实现 217x / 228x 提速", "在 20 万向量与 50 万分区日志满载压测中暴露并根治两处真实性能瓶颈", 9)
    fit_picture(s9, FIG_DIR / "fig5_v008_perf_tuning.png", 0.45, 1.10, 12.4, 3.72)

    # Two root-cause diagnosis boxes
    add_rect(s9, 0.45, 4.98, 6.08, 2.02, WHITE, border_color=TEAL, border_pt=1.3, rounded=True)
    add_rect(s9, 0.45, 4.98, 6.08, 0.38, TEAL)
    add_text(s9, 0.60, 5.03, 5.8, 0.28, "瓶颈 1：hybrid_legal_search 844.70ms → 3.89ms（217x 加速）", size=11.5, bold=True, color=WHITE)
    add_text(s9, 0.60, 5.44, 5.8, 1.48,
             "• 根因：① V005 RLS 调用不透明 SQL 函数 app_is_case_member() 阻断优化器 Semi-Join 下推；\n"
             "  ② 原 LEFT JOIN 写法触发 20 万行全表扫逐行校验 RLS。\n"
             "• V008 修复：将 6 张表 RLS 内联为显式 EXISTS，重写为 authorized_cases / candidate_chunks\n"
             "  MATERIALIZED + FULL OUTER JOIN + 主键回表，生产路径 RRF+Rerank 同步降至 7.98 ms。",
             size=9.8, color=TEXT, line_spacing=1.32)

    add_rect(s9, 6.80, 4.98, 6.08, 2.02, WHITE, border_color=STEEL, border_pt=1.3, rounded=True)
    add_rect(s9, 6.80, 4.98, 6.08, 0.38, STEEL)
    add_text(s9, 6.95, 5.03, 5.8, 0.28, "瓶颈 2：50 万审计日志 Top-40 61.14ms → 0.268ms（228x 加速）", size=11.5, bold=True, color=WHITE)
    add_text(s9, 6.95, 5.44, 5.8, 1.48,
             "• 根因：红蓝舱默认无类别倒序查最新 40 条日志，缺少 (firm_id, created_at DESC) 覆盖\n"
             "  分区索引，被迫顺序扫描全部 15 个子分区（消耗 10,723 个共享缓冲页）。\n"
             "• V008 修复：新增分区覆盖索引 idx_audit_firm_time 及案件/股权/账单时间序索引，\n"
             "  优化器切为 Merge Append + Index Scan Backward，仅读 54 块即 0.268 ms 返回。",
             size=9.8, color=TEXT, line_spacing=1.32)
    set_notes(s9, "【4:15-4:50】这一页是最体现 DBA 实战深度的 V008 调优案例。灌入 20 万向量后，混合检索突然飙升到 844ms，通过 EXPLAIN ANALYZE 定位到不透明 RLS 函数阻断 Semi-Join 下推与 LEFT JOIN 全表扫两大根因，内联重构后直接降到 3.89ms，提速 217 倍；50 万审计分页也从 61ms 降到 0.268ms，提速 228 倍。")

    # =========================================================================
    # SLIDE 10: Exp 2 — 60-Question Temporal Legal RAG & Semantic Cache
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    add_header(s10, "实验 2：20 万满载库 60 题时态法律 RAG 与语义缓存评测", "全程运行于 lexvault_app + SET LOCAL FORCE RLS 隔离态", 10)
    fit_picture(s10, FIG_DIR / "fig6_exp2_rag_eval.png", 0.35, 1.08, 12.6, 4.30)

    add_kpi_card(s10, 0.45, 5.52, 2.95, 1.42, "98.0% / 0.922", "Recall@5 / MRR", "口语纠纷 R@5 5% → 95%\nRerank 拉升 MRR +0.09", accent=STEEL)
    add_kpi_card(s10, 3.60, 5.52, 2.95, 1.42, "100.0%", "新旧法条时态准确率", "2018 vs 2023《公司法》\n10/10 精准隔离废止法条", accent=GOLD)
    add_kpi_card(s10, 6.75, 5.52, 2.95, 1.42, "0.79 ms", "Redis 语义缓存命中", "冷启动 140.2ms → 0.79ms\n177x 加速，Token 降 100%", accent=TEAL)
    add_kpi_card(s10, 9.90, 5.52, 2.98, 1.42, "0 行泄露", "10 题跨案越权拦截", "全策略 100% 拦截\nCitation Guardrail 0 假引用", accent=CRIMSON)
    set_notes(s10, "【4:50-5:25】实验 2 在 20 万满载库上跑了 60 题法律评测集。纯全文检索在口语化纠纷题上只有 5% 召回，融合向量检索与领域 Rerank 后 Recall@5 达 98%、MRR 达 0.9217，且 P95 仅 9.34ms；新旧法条时态准确率 100%；Redis 语义缓存把高频问答降到 0.79ms，实现 177 倍加速和 100% Token 节省。")

    # =========================================================================
    # SLIDE 11: Exp 3 — 50 / 100 Concurrency Stress Test
    # =========================================================================
    s11 = prs.slides.add_slide(blank)
    add_header(s11, "实验 3：50 / 100 真并发冲突立项与收款核销压测", "基于 asyncio.Barrier 精准同步并发冲击，对比无锁对照组与 PG 锁机制", 11)
    fit_picture(s11, FIG_DIR / "fig7_exp3_concurrency.png", 0.35, 1.08, 12.6, 4.30)

    add_rect(s11, 0.45, 5.52, 6.08, 1.42, WHITE, border_color=CRIMSON, border_pt=1.2, rounded=True)
    add_text(s11, 0.62, 5.60, 5.8, 0.28, "无锁对照组惨烈失效（50 并发即失守）", size=11.5, bold=True, color=CRIMSON)
    add_text(s11, 0.62, 5.92, 5.8, 0.95,
             "• 对立立项：TOCTOU 穿透导致 25 笔对立双方同时立项，严重违反《律师法》；\n"
             "• 收款核销：50 笔 ¥2.5万全部写入（¥125万），而丢失更新令账单仅记 ¥2.5万，账实差额高达 ¥122.5 万元！",
             size=9.8, color=TEXT, line_spacing=1.32)

    add_rect(s11, 6.80, 5.52, 6.08, 1.42, WHITE, border_color=TEAL, border_pt=1.2, rounded=True)
    add_text(s11, 6.97, 5.60, 5.8, 0.28, "LexVault 锁机制 100 并发绝对守恒", size=11.5, bold=True, color=TEAL)
    add_text(s11, 6.97, 5.92, 5.8, 0.95,
             "• 咨询锁：100 并发精准放行 50 同向 / 拦截 50 对立，脏案 = 0（79.3 QPS）；\n"
             "• FOR UPDATE + 幂等键：100 并发精准 4 笔满额（¥10万）、拦截 96 笔（221.8 QPS），全库 15,001 张账单差额 = ¥0.00！",
             size=9.8, color=TEXT, line_spacing=1.32)
    set_notes(s11, "【5:25-6:00】实验 3 用 asyncio.Barrier 制造了 50 和 100 真并发冲击。无锁对照组在立项中直接穿透 25 笔对立脏案，在收款核销中造成 122.5 万元账实差额；而 LexVault 凭借事务咨询锁和 FOR UPDATE 行锁，在 100 并发下做到 0 脏案、全库 15,001 张账单 0 元差额，且超额请求快速失败使吞吐反而高达 221.8 QPS。")

    # =========================================================================
    # SLIDE 12: Exp 4 — 200k RLS Red-Blue Security Replay
    # =========================================================================
    s12 = prs.slides.add_slide(blank)
    add_header(s12, "实验 4：20 万规模 RLS 法律防火墙红蓝攻防自动化回放", "在应用层漏洞、IDOR 直攻、Prompt 注入与连接池复用下验证内核零泄露", 12)
    fit_picture(s12, FIG_DIR / "fig8_exp4_rls_security.png", 0.35, 1.08, 12.6, 4.25)

    add_kpi_card(s12, 0.45, 5.48, 2.95, 1.46, "95 / 95 拦截", "总越权对抗探测战绩", "泄露行数严格为 0 行\n100.00% 内核级阻断", accent=TEAL)
    add_kpi_card(s12, 3.60, 5.48, 2.95, 1.46, "9/9 表 FORCE", "最小权限内核基线", "lexvault_app 无 BYPASSRLS\n流水删改双层硬拦截", accent=NAVY)
    add_kpi_card(s12, 6.75, 5.48, 2.95, 1.46, "10 / 10 阻断", "Prompt / SQL 注入", "绝密缓存预热后 0 串号\n全部高危记录入分区审计", accent=CRIMSON)
    add_kpi_card(s12, 9.90, 5.48, 2.98, 1.46, "100 并发 / 5 池", "连接池复用零串号", "总耗时 278.18ms\n越权串号=0 · 合法误杀=0", accent=GOLD)
    set_notes(s12, "【6:00-6:35】实验 4 是我们的安全红蓝演练结果：在 20 万条切片规模下执行 95 次自动化攻击探测，涵盖漏写 WHERE 全表扫、8 张核心表绝密案 ID 直攻、10 轮跨案 Prompt/SQL 注入，以及 100 并发挤压复用 5 条物理连接池，泄露行数全部严格为 0，合法用户误杀也为 0。")

    # =========================================================================
    # SLIDE 13: Legal Compliance & Socio-Economic Value (Goal 3)
    # =========================================================================
    s13 = prs.slides.add_slide(blank)
    add_header(s13, "法规合规、知识产权与经济社会效益评价", "紧扣《律师法》《数据安全法》《会计准则》与律所人效定量测算（目标 3）", 13)

    # Left: Regulatory mapping
    add_rect(s13, 0.45, 1.22, 6.35, 5.72, WHITE, border_color=NAVY, border_pt=1.2, rounded=True)
    add_rect(s13, 0.45, 1.22, 6.35, 0.46, NAVY)
    add_text(s13, 0.62, 1.30, 6.0, 0.32, "国家法律法规与技术标准内核级映射", size=12.5, bold=True, color=GOLD_LIGHT)
    add_bullets(s13, 0.60, 1.82, 6.05, 5.0, [
        ("《律师法》第 38/39 条（保密 & 禁双代理）", "FORCE RLS 隔离绝密并购案；3 跳递归 + 咨询锁强拦利益冲突并自动脱敏绝密案标题。"),
        ("《数据安全法》&《个人信息保护法》", "统一 LLM/Embedding 抽象一键切换本地 Ollama/vLLM + BGE-M3，绝密卷宗不出内网；分区审计留存 >= 6 个月。"),
        ("《会计法》&《企业会计准则》", "payment_ledger 权限回收 + 触发器双层禁改删；错账走红字冲正保留 ref_ledger_id 完整审计链。"),
        ("技术标准与知识产权合规", "遵循 SQL:2023 / OpenAPI 3.0 / RFC 7519；全栈依赖 PG/Apache-2.0/MIT 宽松开源协议，零 GPL 传染风险。"),
    ], title_size=11.2, body_size=10.3, accent_color=STEEL)

    # Right: Socio-economic ROI model
    add_rect(s13, 7.05, 1.22, 5.83, 5.72, WHITE, border_color=GOLD, border_pt=1.2, rounded=True)
    add_rect(s13, 7.05, 1.22, 5.83, 0.46, GOLD)
    add_text(s13, 7.22, 1.30, 5.5, 0.32, "经济社会效益定量测算（100 人律所 / 年 1,500 案）", size=12.2, bold=True, color=WHITE)

    add_kpi_card(s13, 7.25, 1.88, 2.62, 1.30, "4,500 小时/年", "释放有效律师工时", "冲突核查 750h + AI 初审 3,750h", accent=TEAL, bg=SLATE_BG)
    add_kpi_card(s13, 10.05, 1.88, 2.62, 1.30, "¥375~560万", "潜在年创收增量", "按初级/中级律师计费率折算", accent=GOLD, bg=SLATE_BG)
    add_kpi_card(s13, 7.25, 3.38, 2.62, 1.30, "省 40%~60%", "LLM Token 账单", "Redis 语义缓存拦截高频法条", accent=STEEL, bg=SLATE_BG)
    add_kpi_card(s13, 10.05, 3.38, 2.62, 1.30, "省 ¥8~15万/年", "基础设施运维成本", "单 PG 替代独立向量库集群", accent=NAVY, bg=SLATE_BG)

    add_rect(s13, 7.25, 4.90, 5.42, 1.82, RGBColor(0xF0, 0xFD, 0xFA), border_color=TEAL, rounded=True)
    add_text(s13, 7.42, 5.02, 5.1, 0.30, "社会价值与法治行业赋能", size=11.5, bold=True, color=TEAL)
    add_text(s13, 7.42, 5.36, 5.1, 1.28,
             "• 将抽象执业纪律转化为“可验证、不可绕过、可审计”的数据库强约束；\n"
             "• 为中小律所提供低门槛、可私有化部署的“AI + 合规”样板工程，减少\n"
             "  错引废止法条与越权泄密事故，提升法律服务质量与社会法治公信力。",
             size=10.2, color=TEXT, line_spacing=1.35)
    set_notes(s13, "【6:35-7:15】从法规与经济社会效益来看，我们把《律师法》《数据安全法》《会计准则》直接写进了 PostgreSQL 内核约束，且支持零改动切换本地私有化大模型。按 100 人中型律所测算，每年可释放约 4,500 小时律师工时并显著压缩向量库与大模型成本。")

    # =========================================================================
    # SLIDE 14: 8-Min Live Demo Roadmap & Q&A
    # =========================================================================
    s14 = prs.slides.add_slide(blank)
    set_slide_bg(s14, NAVY)
    add_rect(s14, 0, 0, 13.333, 0.14, GOLD)

    add_text(s14, 0.65, 0.48, 12.0, 0.55, "实机演示动线与项目总结（v1.0-defense 全绿验收）", size=24, bold=True, color=WHITE)
    add_text(s14, 0.65, 1.06, 12.0, 0.36, "全程开启 Engine X-Ray 透视抽屉，现场实时见证 PostgreSQL 17 内核执行轨迹", size=12.5, color=GOLD_LIGHT)

    steps = [
        ("① 模块 1 · 冲突雷达", "1:00–2:30", "2 跳控股拦截 + 绝密脱敏\n双线程咨询锁抢单 1放1拦"),
        ("② 模块 2 · AI 审理台", "2:30–4:30", "Outbox 向量化 + 基准日切法条\n点角标高亮 + HITL 批准入库"),
        ("③ 模块 4 · 红蓝演练舱", "4:30–5:45", "切无权李敏发起 3 类攻击\n见证内核 0 行 + 分区告警"),
        ("④ 模块 3 · 红冲财务", "5:45–6:45", "409 超核拦截 + 红字冲正\n无锁物化视图合伙人看板"),
        ("⑤ 模块 5 · 实验室", "6:45–8:00", "4 组 20万/50万量化图表\n合规价值与答辩总结"),
    ]
    for i, (t, tm, desc) in enumerate(steps):
        sx = 0.55 + i * 2.48
        add_rect(s14, sx, 1.72, 2.32, 2.45, NAVY_LIGHT, border_color=GOLD if i == 2 else STEEL, border_pt=1.5, rounded=True)
        add_text(s14, sx + 0.12, 1.84, 2.08, 0.30, tm, size=10.5, bold=True, color=GOLD_LIGHT, font_name=FONT_MONO)
        add_text(s14, sx + 0.12, 2.18, 2.08, 0.42, t, size=12.5, bold=True, color=WHITE)
        add_text(s14, sx + 0.12, 2.68, 2.08, 1.38, desc, size=10.2, color=RGBColor(0xCB, 0xD5, 0xE1), line_spacing=1.35)

    # Verification summary bar
    add_rect(s14, 0.55, 4.52, 12.23, 1.05, RGBColor(0x13, 0x29, 0x45), border_color=TEAL, border_pt=1.2, rounded=True)
    add_text(s14, 0.80, 4.65, 11.7, 0.32, "✅ L1~L5 五层测试金字塔验收全绿（v1.0-defense 可一键复现）", size=12.5, bold=True, color=RGBColor(0x5E, 0xEA, 0xD4))
    add_text(s14, 0.80, 5.04, 11.7, 0.42,
             "L1 DB 内核 10/10 PASS  ·  L2 Java 6/6 PASS  ·  L2 Python 6/6 PASS  ·  L3/L4 四组海量实验全通过  ·  L5 前端构建 0 错误 / 7 场景 E2E 0 Console 报错",
             size=10.8, color=WHITE)

    add_text(s14, 0.65, 5.95, 12.0, 0.72, "感谢各位评委老师聆听 · 下面进入现场系统演示与提问环节！",
             size=22, bold=True, color=GOLD_LIGHT, align=PP_ALIGN.CENTER)
    add_text(s14, 0.65, 6.72, 12.0, 0.36, "备份保险已就绪：一重 Redis 语义缓存预热  |  二重本地 Mock/Ollama 热备  |  三重 1080P 兜底演示视频",
             size=10.2, color=RGBColor(0x94, 0xA3, 0xB8), align=PP_ALIGN.CENTER)
    set_notes(s14, "【7:15-8:00】接下来我们将按这 5 个模块的黄金动线进行现场实机演示，全程打开 Engine X-Ray 透视抽屉，请各位评委老师审阅并提问！")

    prs.save(OUT_PPTX)
    print(f"Saved Defense PPTX: {OUT_PPTX} ({OUT_PPTX.stat().st_size // 1024} KB, {len(prs.slides)} slides)")


if __name__ == "__main__":
    build_deck()
