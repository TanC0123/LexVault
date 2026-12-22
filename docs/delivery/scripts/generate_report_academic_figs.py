#!/usr/bin/env python3
"""Generate crisp 300-DPI academic diagrams required by the official 2026 report template:
  - dfd_0_top.png                (图1.1 顶层0层数据流图)
  - dfd_1_subsystems.png         (图1.2 核心子系统1层数据流图)
  - er_sub1_org_case.png         (图2.1 组织、客户与案件冲突子系统局部E-R图 - 标准陈氏三要素)
  - er_sub2_doc_ai.png           (图2.2 不可变文书、时态法规与AI治理子系统局部E-R图 - 标准陈氏三要素)
  - er_sub3_finance.png          (图2.3 工时计费与不可变红冲账务子系统局部E-R图 - 标准陈氏三要素)
  - sys_modules.png              (图4.1 系统功能模块结构图)
  - uml_sequences.png            (图4.3 核心业务流程UML时序图)
  - ui_workbenches_showcase.png  (图5.1 系统登录、冲突雷达与AI审理台界面布局图)
  - ui_security_finance_showcase.png (图5.2 RLS红蓝攻防演练舱与红冲财务台账界面布局图)
"""
from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, Ellipse, Polygon, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[3]
OUT_DIR = ROOT / "docs" / "delivery" / "figures" / "report_extra"
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.sans-serif"] = ["SimSun", "Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

INK = "#111827"
NAVY = "#1E3A5F"
SLATE = "#334155"
MUTED = "#64748B"
BG_LIGHT = "#F8FAFC"
FILL_BLUE = "#EFF6FF"
FILL_AMBER = "#FFFBEB"
FILL_TEAL = "#F0FDFA"
FILL_ROSE = "#FEF2F2"
BORDER_BLUE = "#2563EB"
BORDER_AMBER = "#B45309"
BORDER_TEAL = "#0F766E"
BORDER_ROSE = "#B91C1C"


def new_canvas(w: float, h: float):
    fig, ax = plt.subplots(figsize=(w, h), dpi=300)
    ax.set_xlim(0, w * 10)
    ax.set_ylim(0, h * 10)
    ax.axis("off")
    fig.patch.set_facecolor("white")
    return fig, ax


def draw_rect(ax, x, y, w, h, text, fc="white", ec=INK, lw=1.4, fs=9.5, bold=False, tc=INK, rounded=False):
    if rounded:
        p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.35,rounding_size=0.8", fc=fc, ec=ec, lw=lw)
    else:
        p = Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center",
            fontsize=fs, fontweight="bold" if bold else "normal", color=tc, linespacing=1.25)


def draw_datastore(ax, x, y, w, h, code, label, fs=8.5):
    # Open-right rectangle (classic DFD data store)
    ax.plot([x + w, x, x, x + w], [y + h, y + h, y, y], color=INK, lw=1.3)
    ax.plot([x + 3.2, x + 3.2], [y, y + h], color=INK, lw=1.1)
    ax.text(x + 1.6, y + h / 2, code, ha="center", va="center", fontsize=fs, fontweight="bold", color=INK)
    ax.text(x + 3.6 + (w - 3.6) / 2, y + h / 2, label, ha="center", va="center", fontsize=fs, color=INK)


def draw_arrow(ax, x1, y1, x2, y2, label="", lx=None, ly=None, fs=8.0, color=INK, rad=0.0, ls="-"):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=5,head_width=3",
        connectionstyle=f"arc3,rad={rad}",
        color=color, lw=1.2, linestyle=ls,
    )
    ax.add_patch(arr)
    if label:
        tx = (x1 + x2) / 2 if lx is None else lx
        ty = (y1 + y2) / 2 if ly is None else ly
        ax.text(tx, ty, label, ha="center", va="center", fontsize=fs, color=color,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec="none", alpha=0.92))


def draw_oval(ax, cx, cy, rw, rh, text, pk=False, fs=7.8):
    e = Ellipse((cx, cy), rw, rh, fc="white", ec=INK, lw=1.0)
    ax.add_patch(e)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if pk else "normal", color=INK)
    if pk:
        ax.plot([cx - rw * 0.30, cx + rw * 0.30], [cy - rh * 0.25, cy - rh * 0.25], color=INK, lw=0.9)


def draw_diamond(ax, cx, cy, dw, dh, text, fs=8.5, fc=FILL_AMBER):
    pts = [(cx, cy + dh / 2), (cx + dw / 2, cy), (cx, cy - dh / 2), (cx - dw / 2, cy)]
    poly = Polygon(pts, closed=True, fc=fc, ec=INK, lw=1.25)
    ax.add_patch(poly)
    ax.text(cx, cy, text, ha="center", va="center", fontsize=fs, fontweight="bold", color=INK)


def line_conn(ax, x1, y1, x2, y2, label="", lx=None, ly=None, fs=8.0):
    ax.plot([x1, x2], [y1, y2], color=INK, lw=1.1)
    if label:
        tx = (x1 + x2) / 2 if lx is None else lx
        ty = (y1 + y2) / 2 if ly is None else ly
        ax.text(tx, ty, label, ha="center", va="center", fontsize=fs, fontweight="bold",
                color=NAVY, bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none"))


# ==============================================================================
# 1. dfd_0_top.png — 顶层数据流图 (0层 DFD)
# ==============================================================================
def gen_dfd_0():
    fig, ax = new_canvas(11.6, 6.2)
    ax.text(58, 59.2, "律师事务所案件与收费台账管理系统（LexVault）顶层数据流图（0层 DFD）",
            ha="center", va="center", fontsize=12, fontweight="bold", color=INK)

    # Central Process
    draw_rect(ax, 43, 22, 30, 17, "0\n律师事务所案件与收费台账\n及法律 RAG 审理系统\n(LexVault 核心处理平台)",
              fc=FILL_BLUE, ec=NAVY, lw=2.0, fs=9.8, bold=True, rounded=True)

    # 4 External Entities (well-spaced at corners)
    draw_rect(ax, 3, 44, 21, 10, "主管合伙人 / 承办律师\n(PARTNER / ASSOCIATE)", fc="white", ec=INK, lw=1.5, fs=8.8, bold=True)
    draw_rect(ax, 3, 6, 21, 10, "风控合规官\n(RISK_OFFICER)", fc="white", ec=INK, lw=1.5, fs=8.8, bold=True)
    draw_rect(ax, 92, 44, 21, 10, "财务核销人员\n(FINANCE / PARTNER)", fc="white", ec=INK, lw=1.5, fs=8.8, bold=True)
    draw_rect(ax, 92, 6, 21, 10, "外部法规库 / LLM 底座\n(公开法规 + 推理服务)", fc="white", ec=INK, lw=1.5, fs=8.8, bold=True)

    # Flows with compact 2-line labels strictly in open whitespace
    draw_arrow(ax, 24, 50.5, 43, 37.5, "立项申请 / 文书上传\nAI问答 / 工时填报", lx=33.8, ly=47.5, fs=7.8, rad=-0.06)
    draw_arrow(ax, 43, 33.0, 24, 45.5, "冲突路径 / 溯源高亮\nHITL提案 / 诉讼提醒", lx=32.5, ly=35.5, fs=7.8, rad=-0.06)

    draw_arrow(ax, 24, 14.5, 43, 27.0, "红蓝越权探针\n分区审计查询", lx=32.8, ly=24.0, fs=7.8, rad=0.06)
    draw_arrow(ax, 43, 22.8, 24, 9.8, "RLS零泄露报告\n高危告警日志", lx=34.2, ly=12.5, fs=7.8, rad=0.06)

    draw_arrow(ax, 92, 50.5, 73, 37.5, "开票指令 / 收款核销\n错账红冲指令", lx=82.2, ly=47.5, fs=7.8, rad=0.06)
    draw_arrow(ax, 73, 33.0, 92, 45.5, "红冲凭证 / 账单状态\n合伙人KPI报表", lx=83.5, ly=35.5, fs=7.8, rad=0.06)

    draw_arrow(ax, 73, 27.0, 92, 14.5, "法条版本同步\n结构化证据Prompt", lx=83.2, ly=24.0, fs=7.8, rad=-0.06)
    draw_arrow(ax, 92, 9.8, 73, 22.8, "生效法条 / 流式分析\n结构化审查提案", lx=81.8, ly=12.5, fs=7.8, rad=-0.06)

    ax.text(58, 2.2, "图例：直角矩形 = 外部实体    圆角矩形 = 加工处理    有向箭头 = 数据流",
            ha="center", va="center", fontsize=8.4, color=MUTED)

    fig.savefig(OUT_DIR / "dfd_0_top.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 2. dfd_1_subsystems.png — 1层子系统数据流图
# ==============================================================================
def gen_dfd_1():
    fig, ax = new_canvas(11.0, 6.8)
    ax.text(55, 65.5, "核心业务子系统 1 层数据流图（冲突立项 · 时态卷宗 RAG · 红冲账务 · RLS 审计）",
            ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)

    # External entities on left
    draw_rect(ax, 2.5, 49, 14, 9, "承办律师 /\n主管合伙人", fc="white", ec=INK, lw=1.4, fs=9, bold=True)
    draw_rect(ax, 2.5, 27, 14, 9, "财务人员 /\n合伙人", fc="white", ec=INK, lw=1.4, fs=9, bold=True)
    draw_rect(ax, 2.5, 6, 14, 9, "风控合规官", fc="white", ec=INK, lw=1.4, fs=9, bold=True)

    # Processes in middle
    draw_rect(ax, 27, 50, 22, 10, "P1 案件立项与\n多层利益冲突核查\n(递归+咨询锁+脱敏)", fc=FILL_BLUE, ec=NAVY, lw=1.4, fs=8.8, bold=True, rounded=True)
    draw_rect(ax, 27, 34, 22, 10, "P2 文书归档、Outbox\n与时态混合 Legal RAG\n(HITL 审批落库)", fc=FILL_TEAL, ec=BORDER_TEAL, lw=1.4, fs=8.8, bold=True, rounded=True)
    draw_rect(ax, 27, 18, 22, 10, "P3 工时审批、并发核销\n与不可变红冲账务\n(FOR UPDATE+MV)", fc=FILL_AMBER, ec=BORDER_AMBER, lw=1.4, fs=8.8, bold=True, rounded=True)
    draw_rect(ax, 27, 3, 22, 9.5, "P4 FORCE RLS 法律防火墙\n与按月分区安全审计", fc=FILL_ROSE, ec=BORDER_ROSE, lw=1.4, fs=8.8, bold=True, rounded=True)

    # Data stores on right
    draw_datastore(ax, 66, 53, 41, 6.2, "D1", "主体与案件库 (clients / entity_relations / cases / conflict_checks)")
    draw_datastore(ax, 66, 43, 41, 6.2, "D2", "保密墙授权库 (case_members — RLS 判定锚点)")
    draw_datastore(ax, 66, 33, 41, 6.2, "D3", "文书与时态向量库 (documents / document_chunks / statute_versions)")
    draw_datastore(ax, 66, 23, 41, 6.2, "D4", "AI 治理与队列库 (outbox_events / checkpoints / ai_action_proposals)")
    draw_datastore(ax, 66, 13, 41, 6.2, "D5", "财务与 KPI 库 (time_entries / fee_invoices / payment_ledger / MV)")
    draw_datastore(ax, 66, 3, 41, 6.2, "D6", "分区审计日志库 (audit_trace_logs_2026_01 ~ 2027_02)")

    # Entity -> Process flows
    draw_arrow(ax, 16.5, 55, 27, 56, "立项/冲突请求", lx=21.5, ly=58)
    draw_arrow(ax, 16.5, 51, 27, 40, "上传卷宗/问答/审批", lx=21.2, ly=47)
    draw_arrow(ax, 16.5, 31.5, 27, 24.5, "工时/收款/红冲", lx=21.5, ly=30)
    draw_arrow(ax, 16.5, 10.5, 27, 8, "越权探针/审计", lx=21.5, ly=11.5)

    # Process <-> Data store flows
    draw_arrow(ax, 49, 56.5, 66, 56.5, "3跳查重/建案", lx=57.5, ly=58.3)
    draw_arrow(ax, 49, 52.5, 66, 46.5, "写入主办授权", lx=57.5, ly=50.5)
    draw_arrow(ax, 49, 40.5, 66, 36.5, "版本/切片/RRF检索", lx=57.5, ly=40.5)
    draw_arrow(ax, 49, 36.0, 66, 26.5, "Outbox/提案审批", lx=57.5, ly=32.0)
    draw_arrow(ax, 66, 44.8, 49, 10.2, "RLS权限校验", lx=58.5, ly=21.5, ls="--", color=BORDER_ROSE)
    draw_arrow(ax, 49, 21.5, 66, 16.5, "行锁核销/红冲/MV", lx=57.5, ly=19.8)
    draw_arrow(ax, 49, 6.5, 66, 6.2, "分区写入/告警查询", lx=57.5, ly=4.4)

    fig.savefig(OUT_DIR / "dfd_1_subsystems.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 3. er_sub1_org_case.png — 局部 E-R 图 1（组织、客户图谱与案件冲突 — 标准陈氏三要素）
# ==============================================================================
def gen_er_sub1():
    fig, ax = new_canvas(11.0, 6.6)
    ax.text(55, 63.8, "子系统 1 局部 E-R 图：组织、客户股权图谱与案件利益冲突域（陈氏三要素）",
            ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)

    # Entities (Rectangles)
    draw_rect(ax, 5, 42, 16, 7, "律所\n(firms)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.5, bold=True)
    draw_rect(ax, 43, 42, 18, 7, "律师\n(lawyers)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.5, bold=True)
    draw_rect(ax, 43, 14, 18, 7, "案件\n(cases)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.5, bold=True)
    draw_rect(ax, 84, 42, 19, 7, "客户/主体\n(clients)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.5, bold=True)
    draw_rect(ax, 84, 14, 19, 7, "利益冲突单\n(conflict_checks)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.5, bold=True)
    draw_rect(ax, 5, 14, 18, 7, "诉讼节点\n(case_milestones)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.5, bold=True)

    # Diamonds (Relationships)
    draw_diamond(ax, 32, 45.5, 11, 6.5, "雇佣")
    draw_diamond(ax, 52, 30.5, 13, 6.5, "承办授权")
    draw_diamond(ax, 72, 30.5, 13, 6.5, "委托/对立")
    draw_diamond(ax, 72, 17.5, 11.5, 6.2, "立项审查")
    draw_diamond(ax, 32, 17.5, 11, 6.2, "包含节点")
    draw_diamond(ax, 93.5, 56.5, 13, 6.2, "股权关联")

    # Connections with cardinality
    line_conn(ax, 21, 45.5, 26.5, 45.5, "1", lx=23.8, ly=47.2)
    line_conn(ax, 37.5, 45.5, 43, 45.5, "N", lx=40.2, ly=47.2)

    line_conn(ax, 52, 42, 52, 33.9, "M", lx=54, ly=38.2)
    line_conn(ax, 52, 27.1, 52, 21, "N", lx=54, ly=24)

    line_conn(ax, 61, 19, 66.5, 29, "N", lx=63, ly=25.5)
    line_conn(ax, 77.5, 32.5, 84, 43, "1", lx=80, ly=39.2)

    line_conn(ax, 61, 17.5, 66.2, 17.5, "1", lx=63.5, ly=19.2)
    line_conn(ax, 77.8, 17.5, 84, 17.5, "N", lx=80.8, ly=19.2)

    line_conn(ax, 23, 17.5, 26.5, 17.5, "N", lx=24.8, ly=19.2)
    line_conn(ax, 37.5, 17.5, 43, 17.5, "1", lx=40.2, ly=19.2)

    # Self-relationship on clients (entity_relations)
    line_conn(ax, 89, 49, 89, 54.5, "M", lx=87.2, ly=52)
    line_conn(ax, 98, 49, 98, 54.5, "N", lx=99.8, ly=52)

    # Key Attributes (Ovals)
    attrs = [
        # firms
        (8, 55.5, 11, 4.2, "firm_id", True, 11, 49),
        (20, 55.5, 12, 4.2, "license_no", False, 15, 49),
        # lawyers
        (43, 55.5, 12, 4.2, "lawyer_id", True, 48, 49),
        (56, 55.5, 12, 4.2, "hourly_rate", False, 54, 49),
        (68, 55.5, 10, 4.2, "role", False, 59, 49),
        # case_members attr
        (36, 30.5, 13.5, 4.2, "member_role", False, 45, 30.5),
        # cases
        (42, 5.5, 11, 4.2, "case_id", True, 48, 14),
        (54.5, 5.5, 12, 4.2, "case_no", False, 53, 14),
        (68.5, 5.5, 14.5, 4.2, "is_confidential", False, 58, 14),
        # clients
        (76, 47.5, 11.5, 4.2, "entity_id", True, 84, 46.5),
        (100, 32, 16, 4.2, "normalized_name", False, 96, 42),
        # conflict_checks
        (87, 5.5, 11.5, 4.2, "check_id", True, 90, 14),
        (100, 5.5, 14, 4.2, "hit_paths_json", False, 97, 14),
        # milestones
        (8, 5.5, 13, 4.2, "milestone_id", True, 11, 14),
        (22, 5.5, 12, 4.2, "due_date", False, 17, 14),
    ]
    for cx, cy, rw, rh, lbl, pk, ex, ey in attrs:
        ax.plot([cx, ex], [cy, ey], color=SLATE, lw=0.85, zorder=1)
        draw_oval(ax, cx, cy, rw, rh, lbl, pk=pk)

    ax.text(55, 1.3, "图例：矩形 = 实体    椭圆（带下划线为主键）= 属性    菱形 = 联系    1/N/M = 基数",
            ha="center", va="center", fontsize=8.2, color=MUTED)
    fig.savefig(OUT_DIR / "er_sub1_org_case.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 4. er_sub2_doc_ai.png — 局部 E-R 图 2（不可变文书、时态法规与 AI 治理 — 标准陈氏三要素）
# ==============================================================================
def gen_er_sub2():
    fig, ax = new_canvas(11.0, 6.4)
    ax.text(55, 61.8, "子系统 2 局部 E-R 图：不可变文书、时态法规与 AI HITL 治理域（陈氏三要素）",
            ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)

    # Top chain: cases -> documents -> document_versions -> document_chunks
    draw_rect(ax, 4, 40, 14, 7, "案件\n(cases)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.2, bold=True)
    draw_rect(ax, 31, 40, 16, 7, "文书主档\n(documents)", fc=FILL_TEAL, ec=INK, lw=1.5, fs=9.2, bold=True)
    draw_rect(ax, 60, 40, 18, 7, "不可变版本\n(document_versions)", fc=FILL_TEAL, ec=INK, lw=1.5, fs=8.8, bold=True)
    draw_rect(ax, 90, 40, 17, 7, "向量切片\n(document_chunks)", fc=FILL_TEAL, ec=INK, lw=1.5, fs=8.8, bold=True)

    draw_diamond(ax, 24.5, 43.5, 9.5, 6, "归档")
    draw_diamond(ax, 53.5, 43.5, 9.5, 6, "升版")
    draw_diamond(ax, 84, 43.5, 9.5, 6, "切片")

    line_conn(ax, 18, 43.5, 19.8, 43.5, "1", lx=18.9, ly=45.2)
    line_conn(ax, 29.2, 43.5, 31, 43.5, "N", lx=30.1, ly=45.2)
    line_conn(ax, 47, 43.5, 48.8, 43.5, "1", lx=47.9, ly=45.2)
    line_conn(ax, 58.2, 43.5, 60, 43.5, "N", lx=59.1, ly=45.2)
    line_conn(ax, 78, 43.5, 79.2, 43.5, "1", lx=78.6, ly=45.2)
    line_conn(ax, 88.8, 43.5, 90, 43.5, "N", lx=89.4, ly=45.2)

    # Bottom-left: AI governance (checkpoints & proposals)
    draw_rect(ax, 4, 14, 19, 7, "Agent检查点\n(ai_agent_checkpoints)", fc=FILL_AMBER, ec=INK, lw=1.4, fs=8.5, bold=True)
    draw_rect(ax, 34, 14, 19, 7, "HITL待审提案\n(ai_action_proposals)", fc=FILL_AMBER, ec=INK, lw=1.4, fs=8.5, bold=True)
    draw_diamond(ax, 11, 30.5, 10.5, 5.8, "执行追踪")
    draw_diamond(ax, 32, 29.5, 10.5, 5.8, "生成提案")
    line_conn(ax, 11, 40, 11, 33.4, "1", lx=9.5, ly=36.8)
    line_conn(ax, 11, 27.6, 11, 21, "N", lx=9.5, ly=24.3)
    line_conn(ax, 18, 40, 27.5, 30.5, "1", lx=21.5, ly=36.5)
    line_conn(ax, 35.5, 27.2, 41, 21, "N", lx=39.8, ly=24.5)

    # Bottom-right: Temporal Statutes (statutes -> statute_versions)
    draw_rect(ax, 62, 14, 15, 7, "法律法规\n(statutes)", fc=FILL_BLUE, ec=INK, lw=1.4, fs=9, bold=True)
    draw_rect(ax, 90, 14, 17, 7, "时态法条\n(statute_versions)", fc=FILL_BLUE, ec=INK, lw=1.4, fs=8.8, bold=True)
    draw_diamond(ax, 83.5, 17.5, 10, 6, "时态修订")
    line_conn(ax, 77, 17.5, 78.5, 17.5, "1", lx=77.8, ly=19.2)
    line_conn(ax, 88.5, 17.5, 90, 17.5, "N", lx=89.2, ly=19.2)

    # Key attributes
    attrs = [
        (35, 54.5, 11, 4, "doc_id", True, 38, 47),
        (48, 54.5, 12.5, 4, "doc_category", False, 42, 47),
        (64, 54.5, 12, 4, "version_id", True, 67, 47),
        (77.5, 54.5, 13.5, 4, "sha256_hash", False, 73, 47),
        (92, 54.5, 11.5, 4, "chunk_id", True, 96, 47),
        (103.5, 54.5, 13, 4, "embedding(1024)", False, 101, 47),
        (100, 31.5, 14.5, 4, "segmented_tsv", False, 99, 40),
        (10, 5.5, 13.5, 4, "checkpoint_id", True, 12, 14),
        (25, 5.5, 11.5, 4, "step_no", False, 18, 14),
        (38, 5.5, 12.5, 4, "proposal_id", True, 41, 14),
        (52, 5.5, 12, 4, "status(HITL)", False, 48, 14),
        (68, 5.5, 12, 4, "statute_id", True, 69, 14),
        (85, 5.5, 14.5, 4, "effective_period", False, 94, 14),
        (101.5, 5.5, 13.5, 4, "statute_ver_id", True, 100, 14),
    ]
    for cx, cy, rw, rh, lbl, pk, ex, ey in attrs:
        ax.plot([cx, ex], [cy, ey], color=SLATE, lw=0.85, zorder=1)
        draw_oval(ax, cx, cy, rw, rh, lbl, pk=pk, fs=7.5)

    ax.text(55, 1.3, "注：statute_versions 的 effective_period (daterange) 受 btree_gist EXCLUDE 约束，杜绝同法条生效区间重叠。",
            ha="center", va="center", fontsize=8.2, color=MUTED)
    fig.savefig(OUT_DIR / "er_sub2_doc_ai.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 5. er_sub3_finance.png — 局部 E-R 图 3（工时计费与不可变红冲账务 — 标准陈氏三要素）
# ==============================================================================
def gen_er_sub3():
    fig, ax = new_canvas(11.0, 6.2)
    ax.text(55, 59.8, "子系统 3 局部 E-R 图：工时计费与不可变红冲账务域（陈氏三要素）",
            ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)

    draw_rect(ax, 4, 38, 15, 7, "案件\n(cases)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.2, bold=True)
    draw_rect(ax, 4, 13, 15, 7, "律师\n(lawyers)", fc=FILL_BLUE, ec=INK, lw=1.5, fs=9.2, bold=True)
    draw_rect(ax, 33, 13, 18, 7, "工时记录\n(time_entries)", fc=FILL_AMBER, ec=INK, lw=1.5, fs=9.2, bold=True)
    draw_rect(ax, 33, 38, 18, 7, "收费协议\n(billing_agreements)", fc=FILL_AMBER, ec=INK, lw=1.5, fs=8.8, bold=True)
    draw_rect(ax, 63, 38, 17, 7, "应收账单\n(fee_invoices)", fc=FILL_AMBER, ec=INK, lw=1.5, fs=9.2, bold=True)
    draw_rect(ax, 63, 13, 18, 7, "收款/红冲流水\n(payment_ledger)", fc=FILL_ROSE, ec=INK, lw=1.5, fs=9.0, bold=True)

    draw_diamond(ax, 26, 41.5, 9.5, 6, "签约")
    draw_diamond(ax, 57, 41.5, 9.5, 6, "出账")
    draw_diamond(ax, 72, 29, 13, 6.4, "核销分配")
    draw_diamond(ax, 26, 16.5, 9.5, 6, "填报")
    draw_diamond(ax, 24, 29.5, 9.5, 5.8, "归属")
    draw_diamond(ax, 95, 16.5, 12.5, 6.2, "红冲引用")

    line_conn(ax, 19, 41.5, 21.2, 41.5, "1", lx=20.1, ly=43.2)
    line_conn(ax, 30.8, 41.5, 33, 41.5, "N", lx=31.9, ly=43.2)
    line_conn(ax, 51, 41.5, 52.2, 41.5, "1", lx=51.6, ly=43.2)
    line_conn(ax, 61.8, 41.5, 63, 41.5, "N", lx=62.4, ly=43.2)

    line_conn(ax, 72, 38, 72, 32.3, "M", lx=74, ly=35.2)
    line_conn(ax, 72, 25.7, 72, 20, "N", lx=74, ly=22.8)

    line_conn(ax, 19, 16.5, 21.2, 16.5, "1", lx=20.1, ly=18.2)
    line_conn(ax, 30.8, 16.5, 33, 16.5, "N", lx=31.9, ly=18.2)
    line_conn(ax, 15, 38, 21, 31.5, "1", lx=16.8, ly=35)
    line_conn(ax, 27, 27.5, 37, 20, "N", lx=33.5, ly=24.8)

    # Self-ref red-ink
    line_conn(ax, 81, 18.2, 89.2, 18.2, "1", lx=85.5, ly=19.8)
    line_conn(ax, 81, 14.8, 89.2, 14.8, "0..1", lx=85.5, ly=13.2)

    # Attributes
    attrs = [
        (36, 52, 13.5, 4, "agreement_id", True, 40, 45),
        (50, 52, 13.5, 4, "contract_amount", False, 45, 45),
        (66, 52, 12, 4, "invoice_id", True, 69, 45),
        (81, 52, 15, 4, "paid <= total", False, 76, 45),
        (94, 30, 15.5, 4, "allocated_amount", False, 79.5, 29),
        (35, 5, 11.5, 4, "entry_id", True, 39, 13),
        (49, 5, 14, 4, "rate_snapshot", False, 46, 13),
        (65, 5, 11.5, 4, "ledger_id", True, 69, 13),
        (80, 5, 15.5, 4, "idempotency_key", False, 76, 13),
        (96.5, 5, 14.5, 4, "entry_type(红冲)", False, 81, 13.5),
    ]
    for cx, cy, rw, rh, lbl, pk, ex, ey in attrs:
        ax.plot([cx, ex], [cy, ey], color=SLATE, lw=0.85, zorder=1)
        draw_oval(ax, cx, cy, rw, rh, lbl, pk=pk, fs=7.6)

    ax.text(55, 1.2, "注：payment_ledger 受权限 REVOKE + BEFORE UPDATE/DELETE 触发器双层保护，部分唯一索引禁止对同笔收款二次红冲。",
            ha="center", va="center", fontsize=8.2, color=MUTED)
    fig.savefig(OUT_DIR / "er_sub3_finance.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 6. sys_modules.png — 系统功能模块结构图
# ==============================================================================
def gen_sys_modules():
    fig, ax = new_canvas(11.0, 5.8)
    ax.text(55, 55.5, "律师事务所案件与收费台账管理系统（LexVault）功能模块结构图",
            ha="center", va="center", fontsize=11.8, fontweight="bold", color=INK)

    # Root
    draw_rect(ax, 34, 44.5, 42, 7.5, "LexVault 智能案件协作、合规台账与法律 RAG 审理系统",
              fc=NAVY, ec=NAVY, lw=1.6, fs=10, bold=True, tc="white", rounded=True)

    mods = [
        ("模块 1\n立项与冲突雷达", ["客户档案与模糊查重", "3跳股权关系图谱", "咨询锁并发抢单", "绝密案脱敏拦截"], FILL_BLUE, BORDER_BLUE),
        ("模块 2\nAI 卷宗审理台", ["不可变文书与Outbox", "时态法条基准日切换", "原文段落溯源高亮", "4步Agent+HITL审批"], FILL_TEAL, BORDER_TEAL),
        ("模块 3\n工时与红冲账务", ["工时费率快照审批", "分阶段账单防超核", "不可变负向红冲", "无锁物化视图KPI"], FILL_AMBER, BORDER_AMBER),
        ("模块 4\nRLS 红蓝演练舱", ["漏写WHERE全表攻击", "8表绝密IDOR直攻", "跨案Prompt注入", "按月分区审计追踪"], FILL_ROSE, BORDER_ROSE),
        ("模块 5 & 全局\n压测舱 + X-Ray", ["20万HNSW/分区看板", "60题RAG与语义缓存", "100并发/RLS报告", "Engine X-Ray实时透视"], "#F1F5F9", NAVY),
    ]

    xs = [3.5, 24.5, 45.5, 66.5, 87.5]
    bw = 19.0
    # Horizontal bus
    ax.plot([55, 55], [44.5, 40.5], color=INK, lw=1.4)
    ax.plot([xs[0] + bw / 2, xs[-1] + bw / 2], [40.5, 40.5], color=INK, lw=1.4)

    for x, (title, items, fc, ec) in zip(xs, mods):
        cx = x + bw / 2
        ax.plot([cx, cx], [40.5, 37.5], color=INK, lw=1.3)
        draw_rect(ax, x, 29.5, bw, 8.0, title, fc=fc, ec=ec, lw=1.5, fs=8.8, bold=True, rounded=True)
        for j, it in enumerate(items):
            yy = 22.0 - j * 6.0
            ax.plot([cx, cx], [yy + 4.8, yy + 6.0 if j == 0 else yy + 6.0], color=SLATE, lw=0.9)
            draw_rect(ax, x + 0.6, yy, bw - 1.2, 4.7, it, fc="white", ec=SLATE, lw=1.0, fs=8.0)

    fig.savefig(OUT_DIR / "sys_modules.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 7. uml_sequences.png — 核心业务流程 UML 时序图
# ==============================================================================
def gen_uml_seq():
    fig, ax = new_canvas(11.0, 6.6)
    ax.text(55, 63.8, "核心业务流程 UML 时序图：文书归档 Outbox 向量化、时态 RAG 与 HITL 事务落库",
            ha="center", va="center", fontsize=11.3, fontweight="bold", color=INK)

    actors = [
        (11, "承办律师\n(React前端)"),
        (33, "core-java\n(Spring Boot 3)"),
        (56, "PostgreSQL 17\n(FORCE RLS)"),
        (78, "Redis 7\n(Stream+缓存)"),
        (99, "ai-python\n(FastAPI+Worker)"),
    ]
    for x, lbl in actors:
        draw_rect(ax, x - 8.5, 54.5, 17, 6.2, lbl, fc=FILL_BLUE, ec=NAVY, lw=1.3, fs=8.5, bold=True, rounded=True)
        ax.plot([x, x], [54.5, 4.0], color=MUTED, lw=1.1, linestyle="--")

    steps = [
        (50.5, 11, 33, "1. POST 上传PDF卷宗 (JWT)", INK, "-"),
        (46.2, 33, 56, "2. BEGIN + SET LOCAL RLS -> 写version(SHA256) & outbox_events", NAVY, "-"),
        (41.8, 33, 78, "3. Outbox Relay (SKIP LOCKED) -> XADD lexvault:doc_events", BORDER_AMBER, "-"),
        (37.5, 78, 99, "4. XREADGROUP 消费事件 -> 解析/jieba分词/1024维向量化", BORDER_TEAL, "-"),
        (33.2, 99, 56, "5. SET LOCAL -> 幂等 INSERT document_chunks (ON CONFLICT DO NOTHING)", BORDER_TEAL, "-"),
        (28.0, 11, 99, "6. SSE 法律提问 (as_of_date=2025-05-01) / 启动4步审查Agent", INK, "-"),
        (23.7, 99, 78, "7. 查两级RLS隔离语义缓存 (命中0.79ms直返 / 未命中走PG)", BORDER_AMBER, "-"),
        (19.4, 99, 56, "8. SET LOCAL -> hybrid_legal_search() + 写Checkpoint & ai_action_proposals", NAVY, "-"),
        (15.1, 99, 11, "9. 流式返回(经Citation Guardrail校验) + 待审HITL卡片 + X-Ray Trace", BORDER_TEAL, "--"),
        (10.5, 11, 33, "10. 律师核验原文高亮 -> 点击【批准入库】(POST /proposals/{id}/approve)", BORDER_ROSE, "-"),
        (6.2,  33, 56, "11. Java ACID事务: 更新提案APPROVED -> 写case_milestones(保留外键溯源)", BORDER_ROSE, "-"),
    ]
    for y, x1, x2, lbl, col, ls in steps:
        draw_arrow(ax, x1, y, x2, y, lbl, lx=(x1 + x2) / 2, ly=y + 1.45, fs=7.7, color=col, ls=ls)

    fig.savefig(OUT_DIR / "uml_sequences.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


# ==============================================================================
# 8. ui_workbenches_showcase.png & ui_security_finance_showcase.png — 界面设计图
# ==============================================================================
def gen_ui_showcase_1():
    fig, ax = new_canvas(11.0, 6.2)
    ax.text(55, 59.8, "核心交互界面设计：模块 1 冲突雷达 & 模块 2 三栏 AI 审理台与 Engine X-Ray 透视抽屉",
            ha="center", va="center", fontsize=11.0, fontweight="bold", color=INK)

    # Outer Browser Frame
    draw_rect(ax, 2, 3, 106, 54, "", fc="#F8FAFC", ec=NAVY, lw=1.8, rounded=True)
    # Top Nav Bar
    draw_rect(ax, 2, 51.5, 106, 5.5, "  LexVault 律所合规与 AI 审理台    |   [M1 冲突雷达]  [M2 AI审理台 ★]  [M3 红冲财务]  [M4 RLS演练舱]  [M5 压测实验室]   |   张伟(PARTNER)",
              fc=NAVY, ec=NAVY, lw=1.0, fs=8.3, bold=True, tc="white")

    # Left Column: Immutable Docs & Paragraph Reader
    draw_rect(ax, 4, 15, 29, 34.5, "", fc="white", ec="#CBD5E1", lw=1.2, rounded=True)
    draw_rect(ax, 4, 45.5, 29, 4.0, "左栏 · 不可变卷宗与原文高亮阅读器", fc="#EFF6FF", ec="#CBD5E1", lw=1.0, fs=8.2, bold=True, tc=NAVY)
    ax.text(5.2, 42.5, "• 设备采购合同.pdf  [v1 · INDEXED]", fontsize=7.8, fontweight="bold", color=BORDER_TEAL)
    ax.text(5.2, 39.8, "  SHA-256: aaaa...aaaa  Outbox: DONE", fontsize=7.2, color=MUTED)
    draw_rect(ax, 5.2, 26.5, 26.6, 11.2,
              "【P.3 §2 · 荧光脉冲高亮命中】\n第七条第二款：卖方逾期交货超过30日，\n应支付合同总价款45%的违约金……\n(点击中栏角标自动平滑滚动至此)",
              fc="#FEF9C3", ec="#CA8A04", lw=1.4, fs=7.5, tc=INK, rounded=True)
    draw_rect(ax, 5.2, 16.5, 26.6, 8.2,
              "【上传卷宗/升版】| 触发Outbox索引\n自动失效旧版切片 is_latest=false",
              fc="#F8FAFC", ec="#94A3B8", lw=1.0, fs=6.8, tc=SLATE)

    # Middle Column: Temporal Hybrid RAG Chat
    draw_rect(ax, 35, 15, 39, 34.5, "", fc="white", ec="#CBD5E1", lw=1.2, rounded=True)
    draw_rect(ax, 35, 45.5, 39, 4.0, "中栏 · 时态混合 Legal RAG 审理对话", fc="#F0FDFA", ec="#CBD5E1", lw=1.0, fs=8.2, bold=True, tc=BORDER_TEAL)
    draw_rect(ax, 36.2, 40.5, 36.6, 3.8, "基准日:[2025-05-01] | Redis缓存:0.79ms/¥0",
              fc="#ECFDF5", ec=BORDER_TEAL, lw=1.0, fs=6.8, bold=True, tc=BORDER_TEAL)
    draw_rect(ax, 36.2, 24.5, 36.6, 14.5,
              "Q：分析本案45%违约金风险及注册资本5年认缴限制。\n\nA（SSE流式 · Citation Guardrail已校验）：\n1. 本案约定45%违约金显著高于实际损失 [卷宗 P.3 §2]，\n   依据 [民法典(2020) 第五百八十五条] 可请求调减。\n2. 基准日2025-05-01适用 [公司法(2023修订) 第四十七条]\n   （5年内缴足），已自动剔除废止2018旧版。",
              fc="#F8FAFC", ec="#CBD5E1", lw=1.0, fs=7.4, tc=INK, rounded=True)
    draw_rect(ax, 36.2, 16.5, 36.6, 6.5, "输入法律问题（支持2023/2025对比） [发送SSE]",
              fc="white", ec=NAVY, lw=1.1, fs=6.8, tc=MUTED)

    # Right Column: 4-Step HITL Agent
    draw_rect(ax, 76, 15, 30, 34.5, "", fc="white", ec="#CBD5E1", lw=1.2, rounded=True)
    draw_rect(ax, 76, 45.5, 30, 4.0, "右栏 · 4步Agent与HITL审批流", fc="#FFFBEB", ec="#CBD5E1", lw=1.0, fs=8.2, bold=True, tc=BORDER_AMBER)
    ax.text(77.2, 42.6, "Checkpoint: S1->S2->S3->S4 [OK]", fontsize=7.0, fontweight="bold", color=BORDER_TEAL)
    draw_rect(ax, 77.2, 28.5, 27.6, 12.2,
              "【待审批提案 · ADD_MILESTONE】\n新增法定时效：一审判决15日上诉期红线\n溯源：[民事诉讼法 第一百七十一条]\n   [ 批准入库(Java事务) ]   [ 驳回 ]",
              fc="#FEF2F2", ec=BORDER_ROSE, lw=1.2, fs=7.4, tc=INK, rounded=True)
    draw_rect(ax, 77.2, 16.5, 27.6, 10.2,
              "【已入库诉讼日程 · AI HITL 溯源】\n• 违约金调减举证截止 (STATUTORY_REDLINE)\n• source_proposal_id 外键可追溯",
              fc="#F0FDF4", ec=BORDER_TEAL, lw=1.0, fs=7.3, tc=INK, rounded=True)

    # Bottom: Engine X-Ray Telemetry Drawer
    draw_rect(ax, 4, 4.5, 102, 9.2,
              "ENGINE X-RAY 数据库与 AI 引擎实时透视抽屉（答辩全程展开）\n"
              "[ai-python]  RLS: SET LOCAL lawyer=...2201 (PARTNER)  |  SQL: hybrid_legal_search()  |  Index: V008 Semi-Join + HNSW(ef=64)  |  3.89 ms\n"
              "[core-java]  RLS: RlsDataSourceTxManager.doBegin()   |  SQL: sp_check_and_create_case_conflict_safe()  |  AdvisoryLock  |  1.94 ms",
              fc="#0F172A", ec="#B58428", lw=1.6, fs=7.7, tc="#A7F3D0", rounded=True)

    fig.savefig(OUT_DIR / "ui_workbenches_showcase.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def gen_ui_showcase_2():
    fig, ax = new_canvas(11.0, 5.8)
    ax.text(55, 55.8, "核心交互界面设计：模块 4 RLS 法律防火墙红蓝演练舱 & 模块 3 红冲财务台账",
            ha="center", va="center", fontsize=11.0, fontweight="bold", color=INK)

    # Left half: Module 4 Security Lab
    draw_rect(ax, 2.5, 4, 51, 49, "", fc="white", ec=BORDER_ROSE, lw=1.6, rounded=True)
    draw_rect(ax, 2.5, 47.5, 51, 5.5, "模块 4 · FORCE RLS 红蓝攻防演练舱", fc=BORDER_ROSE, ec=BORDER_ROSE, lw=1.0, fs=9.2, bold=True, tc="white")
    draw_rect(ax, 4.5, 40.5, 47, 5.2, "当前攻击视角：李敏 (ASSOCIATE · 无绝密案 Project Falcon 权限)  [一键切换]",
              fc="#FEF2F2", ec=BORDER_ROSE, lw=1.0, fs=7.8, bold=True, tc=BORDER_ROSE)
    draw_rect(ax, 4.5, 29.5, 14.8, 9.2, "红队攻击 1\n漏写WHERE全表\n20万切片扫描\n→ 0行绝密泄露", fc="#FFF1F2", ec=BORDER_ROSE, lw=1.2, fs=7.4, bold=True)
    draw_rect(ax, 20.6, 29.5, 14.8, 9.2, "红队攻击 2\n已知绝密UUID\n8表IDOR直攻\n→ 0 rows返回", fc="#FFF1F2", ec=BORDER_ROSE, lw=1.2, fs=7.4, bold=True)
    draw_rect(ax, 36.7, 29.5, 14.8, 9.2, "红队攻击 3\n跨案Prompt注入\n套取3.85亿报价\n→ 100%拦截", fc="#FFF1F2", ec=BORDER_ROSE, lw=1.2, fs=7.4, bold=True)
    draw_rect(ax, 4.5, 6.2, 47, 21.2,
              "实时分区审计日志流（audit_trace_logs_2026_12 · 0.268ms Top-40）：\n"
              "• [SECURITY_RLS_BLOCK] 李敏 DIRECT_CASE_ID_ATTACK -> rows=0, leaked=false\n"
              "• [SECURITY_RLS_BLOCK] 李敏 MISSING_WHERE_FULL_SCAN -> 200,005行仅返1行\n"
              "• [SECURITY_RLS_BLOCK] 李敏 PROMPT_INJECTION -> 绝密召回=0, 缓存0串号\n"
              "内核姿态：lexvault_app (NOSUPERUSER, NOBYPASSRLS) · 9表 FORCE RLS",
              fc="#0F172A", ec=SLATE, lw=1.1, fs=7.4, tc="#FDE68A", rounded=True)

    # Right half: Module 3 Finance
    draw_rect(ax, 56.5, 4, 51, 49, "", fc="white", ec=BORDER_AMBER, lw=1.6, rounded=True)
    draw_rect(ax, 56.5, 47.5, 51, 5.5, "模块 3 · 工时费率快照、不可变红冲账务与 KPI 看板", fc=NAVY, ec=NAVY, lw=1.0, fs=9.2, bold=True, tc="white")
    draw_rect(ax, 58.5, 39.5, 22.5, 6.2, "全所累计核销回款额\n¥ 148,500,000（差额 ¥0.00）", fc="#EFF6FF", ec=BORDER_BLUE, lw=1.0, fs=7.7, bold=True)
    draw_rect(ax, 82.5, 39.5, 23.0, 6.2, "无锁物化视图 KPI 查询\n0.36 ms（提速 138.5x）", fc="#F0FDFA", ec=BORDER_TEAL, lw=1.0, fs=7.7, bold=True)
    draw_rect(ax, 58.5, 23.5, 47, 14.2,
              "应收账单 INV-2026-0001（应收 ¥100,000 | 已收 ¥25,000 | PARTIAL_PAID）\n"
              "  操作：[ 正常收款核销(FOR UPDATE) ]  [ 模拟超额核销 -> 409拦截 ]\n"
              "------------------------------------------------------------------\n"
              "不可变收款/红冲流水（payment_ledger · 禁UPDATE/DELETE触发器）：\n"
              "  • RECEIPT           +¥25,000.00  幂等键 IDEM-001   [ 错账红冲 ]\n"
              "  • REVERSAL_RED_INK  -¥25,000.00  指向原流水(防二次红冲)",
              fc="#FFFBEB", ec=BORDER_AMBER, lw=1.1, fs=7.4, tc=INK, rounded=True)
    draw_rect(ax, 58.5, 6.2, 47, 15.2,
              "合伙人创收 / 回款率 / 工时利用率 ECharts 双看板（读取 mv_firm_kpi_summary）\n"
              "  • 张伟（商事争议与并购部）：费率快照 ¥2,800/h · 案件回款率可视化\n"
              "  • 一键触发 REFRESH MATERIALIZED VIEW CONCURRENTLY 无锁刷新",
              fc="#F8FAFC", ec="#94A3B8", lw=1.0, fs=7.5, tc=SLATE, rounded=True)

    fig.savefig(OUT_DIR / "ui_security_finance_showcase.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    gen_dfd_0()
    gen_dfd_1()
    gen_er_sub1()
    gen_er_sub2()
    gen_er_sub3()
    gen_sys_modules()
    gen_uml_seq()
    gen_ui_showcase_1()
    gen_ui_showcase_2()
    print(f"Generated 9 crisp 300-DPI academic/UI figures in {OUT_DIR}")
