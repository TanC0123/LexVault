#!/usr/bin/env python3
"""Generate the self-contained, zero-CDN, single-file interactive HTML defense handbook:
  Output: LexVault_小白答辩通关宝典.html (project root)

Features:
  - Fixed left sidebar navigation + instant search filter + dark/light toggle
  - 100% offline portable: embeds core 300-DPI figures as Base64 data URIs
  - Complete feature tagging ([原题必做] vs [高分拓展]) across all 5 workbenches + Engine X-Ray
  - 1-to-1 compliance matrix against official Topic #47 & Grading Rubric (100 pts)
  - Copy-to-clipboard startup commands, demo credentials, and troubleshooting cards
  - Interactive 8-minute countdown timer + step-by-step verbatim script + progress checkboxes
  - 11 expandable judge Q&A flashcards (including honest hash_semantic_1024 / BGE-M3 explanation)
  - Essential file map & embedded core code peeks (no folder hunting needed!)
"""
from __future__ import annotations

import base64
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_HTML = ROOT / "LexVault_小白答辩通关宝典.html"
FIG_DIR = ROOT / "docs" / "delivery" / "figures"
EXTRA_DIR = FIG_DIR / "report_extra"


def img_b64(path: Path) -> str:
    data = path.read_bytes()
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def build_html() -> None:
    figs = {
        "arch": img_b64(FIG_DIR / "fig1_system_architecture.png"),
        "er": img_b64(FIG_DIR / "fig2_er_diagram.png"),
        "hnsw": img_b64(FIG_DIR / "fig3_exp1_vector_hnsw.png"),
        "part": img_b64(FIG_DIR / "fig4_exp1_partition_oltp.png"),
        "v008": img_b64(FIG_DIR / "fig5_v008_perf_tuning.png"),
        "rag": img_b64(FIG_DIR / "fig6_exp2_rag_eval.png"),
        "conc": img_b64(FIG_DIR / "fig7_exp3_concurrency.png"),
        "rls": img_b64(FIG_DIR / "fig8_exp4_rls_security.png"),
        "ui1": img_b64(EXTRA_DIR / "ui_workbenches_showcase.png"),
        "ui2": img_b64(EXTRA_DIR / "ui_security_finance_showcase.png"),
    }

    rls_java_snippet = html.escape(
        (ROOT / "services/core-java/src/main/java/com/lexvault/core/config/RlsDataSourceTransactionManager.java")
        .read_text(encoding="utf-8")
    )
    v006_snippet = html.escape(
        "\n".join(
            (ROOT / "database/migrations/V006__stored_procedures_and_triggers.sql")
            .read_text(encoding="utf-8")
            .splitlines()[:80]
        )
    )

    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LexVault 小白完美答辩通关宝典（一站式离线手册）</title>
<style>
  :root {{
    --bg: #f8fafc;
    --surface: #ffffff;
    --surface-2: #f1f5f9;
    --ink: #0f172a;
    --muted: #475569;
    --border: #e2e8f0;
    --navy: #0f2544;
    --navy-2: #1e3a5f;
    --gold: #b58428;
    --gold-bg: #fffbeb;
    --teal: #0f766e;
    --teal-bg: #f0fdfa;
    --crimson: #b91c1c;
    --crimson-bg: #fef2f2;
    --blue: #1d4ed8;
    --blue-bg: #eff6ff;
    --code-bg: #0f172a;
    --code-ink: #e2e8f0;
    --shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
  }}
  [data-theme="dark"] {{
    --bg: #0b1120;
    --surface: #111827;
    --surface-2: #1e293b;
    --ink: #f1f5f9;
    --muted: #94a3b8;
    --border: #263248;
    --navy: #172554;
    --navy-2: #1e3a8a;
    --gold-bg: #2b2110;
    --teal-bg: #0c2927;
    --crimson-bg: #2f1418;
    --blue-bg: #12203e;
    --code-bg: #020617;
    --shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Microsoft YaHei", "PingFang SC", "Segoe UI", sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.7;
    display: flex;
    min-height: 100vh;
  }}
  /* Left Sidebar */
  .sidebar {{
    width: 280px;
    flex-shrink: 0;
    background: var(--navy);
    color: #e2e8f0;
    position: fixed;
    top: 0; left: 0; bottom: 0;
    display: flex;
    flex-direction: column;
    border-right: 2px solid var(--gold);
    z-index: 50;
  }}
  .brand {{
    padding: 20px 18px 14px;
    border-bottom: 1px solid rgba(255,255,255,0.12);
  }}
  .brand h1 {{
    margin: 0;
    font-size: 20px;
    color: #fde68a;
    letter-spacing: 0.5px;
  }}
  .brand p {{
    margin: 4px 0 0;
    font-size: 12px;
    color: #cbd5e1;
  }}
  .search-wrap {{
    padding: 12px 14px;
    border-bottom: 1px solid rgba(255,255,255,0.1);
  }}
  .search-wrap input {{
    width: 100%;
    padding: 8px 10px;
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.2);
    background: rgba(255,255,255,0.08);
    color: #fff;
    font-size: 13px;
    outline: none;
  }}
  .search-wrap input::placeholder {{ color: #94a3b8; }}
  .nav-list {{
    flex: 1;
    overflow-y: auto;
    padding: 10px 10px 20px;
  }}
  .nav-item {{
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 9px 12px;
    margin-bottom: 4px;
    border-radius: 8px;
    color: #e2e8f0;
    text-decoration: none;
    font-size: 13.5px;
    transition: background 0.15s;
  }}
  .nav-item:hover, .nav-item.active {{
    background: rgba(253, 230, 138, 0.16);
    color: #fde68a;
    font-weight: 600;
  }}
  .sidebar-footer {{
    padding: 12px 14px;
    border-top: 1px solid rgba(255,255,255,0.12);
    display: flex;
    gap: 8px;
  }}
  .btn-sm {{
    flex: 1;
    padding: 7px 10px;
    border-radius: 7px;
    border: 1px solid rgba(255,255,255,0.22);
    background: rgba(255,255,255,0.08);
    color: #fff;
    font-size: 12px;
    cursor: pointer;
  }}
  .btn-sm:hover {{ background: rgba(255,255,255,0.18); }}

  /* Main Content */
  .main {{
    margin-left: 280px;
    flex: 1;
    padding: 28px 38px 80px;
    max-width: 1280px;
  }}
  .hero {{
    background: linear-gradient(135deg, var(--navy) 0%, var(--navy-2) 100%);
    color: #fff;
    border-radius: 16px;
    padding: 28px 32px;
    border-bottom: 4px solid var(--gold);
    box-shadow: var(--shadow);
    margin-bottom: 26px;
  }}
  .hero h2 {{ margin: 0 0 8px; font-size: 26px; color: #fde68a; }}
  .hero p {{ margin: 0 0 18px; color: #e2e8f0; font-size: 14.5px; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
    gap: 12px;
  }}
  .kpi-card {{
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(253,230,138,0.28);
    border-radius: 10px;
    padding: 12px 14px;
  }}
  .kpi-val {{ font-size: 20px; font-weight: 800; color: #fde68a; }}
  .kpi-sub {{ font-size: 12px; color: #cbd5e1; margin-top: 2px; }}

  section {{
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 24px 28px;
    margin-bottom: 24px;
    box-shadow: var(--shadow);
    scroll-margin-top: 18px;
  }}
  section h2 {{
    margin: 0 0 14px;
    font-size: 20px;
    color: var(--ink);
    padding-bottom: 10px;
    border-bottom: 2px solid var(--border);
    display: flex;
    align-items: center;
    gap: 10px;
  }}
  h3 {{ margin: 18px 0 10px; font-size: 16px; color: var(--ink); }}

  /* Badges */
  .badge {{
    display: inline-block;
    padding: 2px 9px;
    border-radius: 999px;
    font-size: 11.5px;
    font-weight: 700;
    vertical-align: middle;
    white-space: nowrap;
  }}
  .b-core {{ background: var(--blue-bg); color: var(--blue); border: 1px solid #93c5fd; }}
  .b-ext {{ background: var(--gold-bg); color: var(--gold); border: 1px solid #fcd34d; }}
  .b-ok {{ background: var(--teal-bg); color: var(--teal); border: 1px solid #5eead4; }}
  .b-red {{ background: var(--crimson-bg); color: var(--crimson); border: 1px solid #fca5a5; }}

  /* Callouts */
  .callout {{
    padding: 14px 16px;
    border-radius: 10px;
    margin: 12px 0;
    font-size: 14px;
    border-left: 4px solid var(--blue);
    background: var(--blue-bg);
  }}
  .callout.gold {{ border-left-color: var(--gold); background: var(--gold-bg); }}
  .callout.teal {{ border-left-color: var(--teal); background: var(--teal-bg); }}
  .callout.red {{ border-left-color: var(--crimson); background: var(--crimson-bg); }}

  /* Tables */
  .tbl-wrap {{ overflow-x: auto; margin: 12px 0; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    font-size: 13.5px;
  }}
  th, td {{
    border: 1px solid var(--border);
    padding: 9px 11px;
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background: var(--surface-2);
    font-weight: 700;
    white-space: nowrap;
  }}

  /* Cards Grid */
  .grid-2 {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(360px, 1fr));
    gap: 16px;
    margin: 12px 0;
  }}
  .card {{
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 16px 18px;
    background: var(--surface-2);
  }}
  .card h4 {{
    margin: 0 0 8px;
    font-size: 15px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    flex-wrap: wrap;
  }}
  .card ul {{ margin: 6px 0 0; padding-left: 18px; font-size: 13.5px; }}
  .card li {{ margin-bottom: 5px; }}

  /* Code + Copy Button */
  .cmd-box {{
    position: relative;
    background: var(--code-bg);
    color: var(--code-ink);
    border-radius: 10px;
    padding: 12px 14px;
    margin: 8px 0 14px;
    font-family: Consolas, "Courier New", monospace;
    font-size: 12.8px;
    overflow-x: auto;
    line-height: 1.55;
  }}
  .cmd-box pre {{ margin: 0; white-space: pre-wrap; word-break: break-all; }}
  .copy-btn {{
    position: absolute;
    top: 8px; right: 8px;
    padding: 4px 10px;
    font-size: 11.5px;
    border-radius: 6px;
    border: 1px solid #475569;
    background: #1e293b;
    color: #fde68a;
    cursor: pointer;
  }}
  .copy-btn:hover {{ background: #334155; }}

  /* Interactive 8-min Timer Bar */
  .timer-bar {{
    position: sticky;
    top: 10px;
    z-index: 30;
    background: var(--navy);
    color: #fff;
    border-radius: 12px;
    padding: 12px 18px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
    margin-bottom: 18px;
    border: 1px solid var(--gold);
    box-shadow: var(--shadow);
  }}
  .timer-clock {{
    font-family: Consolas, monospace;
    font-size: 24px;
    font-weight: 800;
    color: #fde68a;
  }}
  .timer-controls button {{
    padding: 6px 14px;
    border-radius: 7px;
    border: none;
    font-weight: 700;
    cursor: pointer;
    margin-left: 6px;
    font-size: 13px;
  }}
  .btn-start {{ background: #10b981; color: #fff; }}
  .btn-pause {{ background: #f59e0b; color: #111; }}
  .btn-reset {{ background: #475569; color: #fff; }}

  /* Script Act Cards */
  .act-card {{
    border: 1px solid var(--border);
    border-left: 5px solid var(--navy-2);
    border-radius: 12px;
    padding: 16px 18px;
    margin-bottom: 14px;
    background: var(--surface);
  }}
  .act-card.climax {{ border-left-color: var(--crimson); background: var(--crimson-bg); }}
  .act-head {{
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-bottom: 10px;
    flex-wrap: wrap;
  }}
  .act-time {{
    font-family: Consolas, monospace;
    font-weight: 800;
    background: var(--navy);
    color: #fde68a;
    padding: 3px 10px;
    border-radius: 6px;
    font-size: 13px;
  }}
  .speech-box {{
    background: var(--gold-bg);
    border: 1px dashed var(--gold);
    border-radius: 8px;
    padding: 10px 14px;
    margin-top: 10px;
    font-size: 13.8px;
  }}
  .chk-label {{
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    font-size: 13px;
    color: var(--muted);
  }}

  /* Accordion Q&A */
  details.qa {{
    border: 1px solid var(--border);
    border-radius: 10px;
    margin-bottom: 10px;
    background: var(--surface-2);
    overflow: hidden;
  }}
  details.qa summary {{
    padding: 12px 16px;
    font-weight: 700;
    cursor: pointer;
    font-size: 14.5px;
    list-style: none;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }}
  details.qa summary::after {{ content: "▼ 展开背诵"; font-size: 12px; color: var(--gold); }}
  details.qa[open] summary::after {{ content: "▲ 收起"; }}
  .qa-body {{
    padding: 0 16px 14px;
    font-size: 13.8px;
    border-top: 1px solid var(--border);
    background: var(--surface);
  }}

  /* Figures */
  .fig-grid {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(420px, 1fr));
    gap: 16px;
    margin-top: 12px;
  }}
  figure {{
    margin: 0;
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px;
    background: #fff;
    text-align: center;
  }}
  figure img {{
    max-width: 100%;
    height: auto;
    border-radius: 6px;
    cursor: zoom-in;
  }}
  figcaption {{
    margin-top: 6px;
    font-size: 12.5px;
    color: #334155;
    font-weight: 600;
  }}

  /* Lightbox modal for zooming images */
  .lightbox {{
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(2, 6, 23, 0.88);
    z-index: 999;
    align-items: center;
    justify-content: center;
    padding: 24px;
    cursor: zoom-out;
  }}
  .lightbox.open {{ display: flex; }}
  .lightbox img {{ max-width: 96vw; max-height: 92vh; border-radius: 8px; background: #fff; padding: 6px; }}

  .hidden-by-search {{ display: none !important; }}

  @media (max-width: 960px) {{
    .sidebar {{ position: static; width: 100%; height: auto; }}
    body {{ flex-direction: column; }}
    .main {{ margin-left: 0; padding: 18px; }}
  }}
</style>
</head>
<body>

<aside class="sidebar">
  <div class="brand">
    <h1>⚖️ LexVault 通关宝典</h1>
    <p>谭超（软件2403）· 241210400309<br/>校企题 #47 · 零基础完美答辩一站式手册</p>
  </div>
  <div class="search-wrap">
    <input id="searchInput" type="text" placeholder="🔍 搜关键词（如 红冲 / RLS / 账号 / V008）..." />
  </div>
  <nav class="nav-list" id="navList">
    <a class="nav-item active" href="#sec-overview">1. 1分钟找回记忆：这是什么项目？</a>
    <a class="nav-item" href="#sec-compliance">2. 原题 #47 要求是否全部满足？</a>
    <a class="nav-item" href="#sec-extensions">3. 我们额外拓展了哪些高分亮点？</a>
    <a class="nav-item" href="#sec-features">4. 全系统功能逐按钮标注手册</a>
    <a class="nav-item" href="#sec-startup">5. 保姆级开机启动 &amp; 演示账号</a>
    <a class="nav-item" href="#sec-script">6. 8分钟逐字答辩剧本 + 倒计时</a>
    <a class="nav-item" href="#sec-qa">7. 11道评委追问“小白秒答”闪卡</a>
    <a class="nav-item" href="#sec-files">8. 必看/上交文件地图 &amp; 代码速览</a>
    <a class="nav-item" href="#sec-charts">9. 84万满载库成绩单 &amp; 高清图库</a>
  </nav>
  <div class="sidebar-footer">
    <button class="btn-sm" onclick="toggleTheme()">🌗 切换深浅色</button>
    <button class="btn-sm" onclick="window.print()">🖨️ 打印速查</button>
  </div>
</aside>

<main class="main">
  <!-- HERO -->
  <div class="hero">
    <h2>LexVault — 律师事务所案件与收费台账管理系统（AI-Native 旗舰版）</h2>
    <p>忘了项目完全没关系！这一页 HTML 已经把你<strong>全部 MD 文档、架构图、原题核对、拓展功能、开机命令、逐字答辩台词、评委追问答案和必交文件清单</strong>全部揉在一起了，<strong>完全离线可打开</strong>，答辩前花 20 分钟顺一遍，照着点、照着念，稳稳惊艳全场！</p>
    <div class="kpi-grid">
      <div class="kpi-card"><div class="kpi-val">22 表 + 1 MV</div><div class="kpi-sub">V001~V008 · 9表 FORCE RLS</div></div>
      <div class="kpi-card"><div class="kpi-val">84 万满载库</div><div class="kpi-sub">20万向量 · 50万跨12月日志</div></div>
      <div class="kpi-card"><div class="kpi-val">217x / 228x</div><div class="kpi-sub">V008 慢查询调优实战提速</div></div>
      <div class="kpi-card"><div class="kpi-val">0 脏案 · 0 泄露</div><div class="kpi-sub">100并发守恒 · 95次红蓝拦截</div></div>
      <div class="kpi-card"><div class="kpi-val">22/22 测试全绿</div><div class="kpi-sub">DB 10 + Java 6 + AI 6 + Build</div></div>
    </div>
  </div>

  <!-- SECTION 1 -->
  <section id="sec-overview" class="searchable">
    <h2>1. 1分钟找回记忆：LexVault 到底是个什么项目？</h2>
    <div class="callout gold">
      <strong>🗣️ 小白大白话 30 秒看懂版：</strong><br/>
      你选的是老师给的<strong>第 47 号校企题《律师事务所案件与收费台账管理系统》</strong>。如果只做成普通的“增删改查记账软件”，分数肯定平平无奇；所以我们把<strong>“律师事务所真实最怕的 4 个合规致命坑”</strong>全部放进了 <strong>PostgreSQL 17 数据库最底层</strong>，再配上 <strong>Java 后端 + Python AI 引擎 + React 炫酷工作台</strong>，做成了一个既能管案件收钱、又能防泄密、防利益冲突、能看懂新旧法条并帮你审合同的<strong>近生产级企业系统</strong>！
    </div>

    <div class="grid-2">
      <div class="card">
        <h4>🏛️ 它解决律所哪 4 个致命痛点？</h4>
        <ul>
          <li><strong>痛点 1（利益冲突红线）：</strong>两律师不能同时代理原告和被告（哪怕对手是老客户的子公司也不行）→ 我们用 <strong>3跳递归查询 + 并发咨询锁</strong> 自动拦截。</li>
          <li><strong>痛点 2（绝密案防泄密）：</strong>A 律师的 3.85 亿绝密并购案，B 律师就算黑进代码漏写 WHERE 或对 AI 发起套话（Prompt 注入）也绝不能看到 → 我们用 <strong>PostgreSQL 内核级 RLS 防火墙</strong> 锁死 0 行泄露。</li>
          <li><strong>痛点 3（引用废止旧法条）：</strong>新《公司法》2024年7月生效后要求“5年内缴足出资”，普通 AI 容易瞎引旧法 → 我们用 <strong>daterange 时态排除约束 + 混合检索</strong> 按基准日精准切换。</li>
          <li><strong>痛点 4（账目错乱超核）：</strong>收款并发不能超收，错账绝对不能删除或修改，必须开红字冲正（红冲）→ 我们用 <strong>存储过程行锁 + 禁删改触发器 + 红冲凭证</strong> 保证 15,001 张账单 ¥0 差额。</li>
        </ul>
      </div>
      <div class="card">
        <h4>⚙️ 它的“三大件”技术栈怎么分工？</h4>
        <ul>
          <li><strong>数据大脑（PostgreSQL 17 + Redis 7）：</strong>一个 PG 引擎同时搞定 22 张业务表、1024 维向量索引、中文分词检索、RLS 防火墙、12 个月分区日志和存储过程；Redis 负责异步消息队列和语义缓存。</li>
          <li><strong>Java 后端（Spring Boot 3.4 · 端口 8080）：</strong>核心业务<strong>唯一写源</strong>！管登录、案件、冲突、文书上传、工时、开票、核销、红冲、人工审批落库。</li>
          <li><strong>Python AI 后端（FastAPI · 端口 8000）：</strong>管解析 PDF/Word 切块算向量、时态混合 RAG 问答、4 步办案审查 Agent（<strong>绝对无权改业务主表，只能写待审批提案！</strong>）。</li>
          <li><strong>React 前端（端口 5173）：</strong>5 个高颜值页面 + 右下角<strong>王炸组件 Engine X-Ray</strong>（实时把数据库干的活透视给老师看！）。</li>
        </ul>
      </div>
    </div>

    <div class="fig-grid">
      <figure><img src="{figs['arch']}" alt="总体技术架构图" onclick="openLightbox(this)" /><figcaption>总体技术架构与 Java/Python 双服务写边界（点击可放大）</figcaption></figure>
      <figure><img src="{figs['er']}" alt="22表全景E-R图" onclick="openLightbox(this)" /><figcaption>22 张核心表六大业务域全景图（点击可放大）</figcaption></figure>
    </div>
  </section>

  <!-- SECTION 2 -->
  <section id="sec-compliance" class="searchable">
    <h2>2. 核心自查：原课程选题 #47 要求的功能都 100% 满足了吗？</h2>
    <div class="callout teal">
      <strong>✅ 结论：100% 全部满足，且每一项都比原题基础要求高出 2 个工程维度！</strong><br/>
      如果老师问“你有没有跑偏去做纯 AI 忘了原题要求？”，你直接指着下表回答：<strong>原题要求的 6 大业务、8 项文档交付和 4 大评分目标全部 100% 落地，AI 和 RLS 全部是长在原题业务骨头里的！</strong>
    </div>

    <h3>2.1 原始选题 #47《律师事务所案件与收费台账管理系统》逐项核对</h3>
    <div class="tbl-wrap">
      <table>
        <thead>
          <tr><th>原题 #47 要求项</th><th>满足状态</th><th>对应数据库表（22 表中的位置）</th><th>对应前端界面 &amp; 演示证明方式</th></tr>
        </thead>
        <tbody>
          <tr><td><strong>① 案件立项</strong></td><td><span class="badge b-ok">✅ 100% 满足 + 超额强化</span></td><td><code>cases</code>、<code>clients</code>、<code>entity_relations</code>、<code>conflict_checks</code></td><td><strong>模块 1 冲突雷达</strong>：建客户、建股权关系、提交立项，叠加 3 跳利益冲突检查与咨询锁并发防穿透。</td></tr>
          <tr><td><strong>② 承办律师</strong></td><td><span class="badge b-ok">✅ 100% 满足 + 超额强化</span></td><td><code>firms</code>、<code>lawyers</code>、<code>case_members</code></td><td><strong>登录切换 + 模块 1/4</strong>：律所多角色（合伙人/执业律师/风控官），<code>case_members</code> 直接作为 RLS 保密墙授权锚点。</td></tr>
          <tr><td><strong>③ 诉讼节点</strong></td><td><span class="badge b-ok">✅ 100% 满足 + 超额强化</span></td><td><code>case_milestones</code>（含 <code>STATUTORY_REDLINE</code> 法定时效红线）</td><td><strong>模块 2 右栏下方</strong>：展示与新增诉讼日程节点，并拓展支持 AI 从起诉状抽取 15 日上诉期经人工批准落库。</td></tr>
          <tr><td><strong>④ 文书归档</strong></td><td><span class="badge b-ok">✅ 100% 满足 + 超额强化</span></td><td><code>documents</code>、<code>document_versions</code>（不可变版本 + SHA-256）、<code>document_chunks</code></td><td><strong>模块 2 左栏</strong>：支持上传 PDF/DOCX/MD 及多版本升版，自动计算防篡改 SHA-256 指纹并异步切片建索引。</td></tr>
          <tr><td><strong>⑤ 律师工时</strong></td><td><span class="badge b-ok">✅ 100% 满足 + 超额强化</span></td><td><code>time_entries</code>（含 <code>rate_snapshot</code> 历史费率快照）</td><td><strong>模块 3 财务台账</strong>：填报可计费工时、合伙人审批流转，快照锁定当时费率防止后续涨薪污染旧账。</td></tr>
          <tr><td><strong>⑥ 收费台账</strong></td><td><span class="badge b-ok">✅ 100% 满足 + 超额强化</span></td><td><code>billing_agreements</code>、<code>fee_invoices</code>、<code>payment_ledger</code>、<code>invoice_allocations</code>、<code>mv_firm_kpi_summary</code></td><td><strong>模块 3 财务台账</strong>：收费协议、分阶段账单、防超额并发核销、不可篡改红冲冲正凭证与合伙人 KPI 看板。</td></tr>
        </tbody>
      </table>
    </div>

    <h3>2.2 课程设计通用交付物 &amp; 评分标准（100 分）核对</h3>
    <div class="tbl-wrap">
      <table>
        <thead>
          <tr><th>课设官方要求 / 评分目标</th><th>权重</th><th>满足状态</th><th>已落地的具体证据文件</th></tr>
        </thead>
        <tbody>
          <tr><td>业务调研、E-R 图、关系模式、3NF 推导、数据字典、完整报告</td><td>报告 30 分</td><td><span class="badge b-ok">✅ 已按官方模板生成</span></td><td>根目录 <code>数据库应用系统课设报告_谭超_241210400309_LexVault.docx</code>（含任务书 + 22表完整5列数据字典 + 标准陈氏E-R/DFD/UML + 4组84万库实测图）</td></tr>
          <tr><td>建库建表脚本、关键查询、存储过程、触发器、视图</td><td>系统 30 分</td><td><span class="badge b-ok">✅ 全部实测通过</span></td><td><code>database/migrations/V001~V008</code>（22表 + 4存储过程 + 不可变触发器 + 无锁物化视图 + 9表 RLS）+ 22/22 自动化测试全绿</td></tr>
          <tr><td>支撑企业实际业务量与并发访问 + 实验数据分析</td><td>创新 10 分 + 报告</td><td><span class="badge b-ok">✅ 84 万库实测</span></td><td><code>benchmarks/</code>（1万案/8万财务/20万向量/50万分区日志，4组 JSON 实测工件 + V008 217x 调优）</td></tr>
          <tr><td>法规合规、经济社会效益评价与清晰答辩</td><td>答辩 20 分 + 论证 10 分</td><td><span class="badge b-ok">✅ 全套答辩武装</span></td><td>14 页 <code>LexVault_答辩.pptx</code> + 本通关宝典 + 1080P 兜底视频 <code>backup_demo.mp4</code></td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- SECTION 3 -->
  <section id="sec-extensions" class="searchable">
    <h2>3. 亮点揭秘：我们在原题之外额外拓展了哪些“降维打击”功能？</h2>
    <p>老师看到这部分会直接给<strong>创新 10/10 + 答辩 19~20/20</strong>！下面是 <strong>8 大拓展创新功能</strong>（记住 3~4 个核心词，答辩时脱口而出即可镇住全场）：</p>
    <div class="grid-2">
      <div class="card">
        <h4>🛡️ 拓展 1：PG 内核级 FORCE RLS 法律防火墙 <span class="badge b-ext">答辩核爆点</span></h4>
        <ul>
          <li><strong>传统做法：</strong>在 Java/SQL 里手写 <code>WHERE lawyer_id = ?</code>，一旦程序员忘写或遭遇越权攻击立刻泄密。</li>
          <li><strong>我们的拓展：</strong>9 张表开启数据库引擎级 <code>FORCE ROW LEVEL SECURITY</code>，业务账号 <code>lexvault_app</code> 禁用超级权限，每次事务入口由重写的 Spring 事务管理器注入 <code>SET LOCAL</code>；<strong>就算代码漏写 WHERE 或 AI 遭 Prompt 注入，内核直接返回 0 行！</strong></li>
        </ul>
      </div>
      <div class="card">
        <h4>🕸️ 拓展 2：3 跳递归股权冲突雷达 + 绝密脱敏 + 咨询锁 <span class="badge b-ext">并发/图查询</span></h4>
        <ul>
          <li><strong>传统做法：</strong>只查客户名字一不一样，查不出母子公司，并发立项还会撞车。</li>
          <li><strong>我们的拓展：</strong><code>pg_trgm</code> 模糊查重 + 3 跳 <code>WITH RECURSIVE</code>（带路径防循环持股死循环）+ <code>pg_advisory_xact_lock</code> 咨询锁防并发抢单；命中绝密案时自动脱敏为 <code>[绝密案件-按保密墙脱敏]</code>，破解“查冲突 vs 保密墙”行业悖论！</li>
        </ul>
      </div>
      <div class="card">
        <h4>⏳ 拓展 3：单 SQL 时态混合 Legal RAG（新旧法条防误引） <span class="badge b-ext">AI+DB融合</span></h4>
        <ul>
          <li><strong>传统做法：</strong>外挂独立向量库（双写易脏），且查不出法条哪年废止。</li>
          <li><strong>我们的拓展：</strong><code>statute_versions</code> 用 <code>btree_gist</code> 排除约束防生效区间重叠；单条 SQL <code>hybrid_legal_search()</code> 同时融合 <code>daterange</code> 生效日过滤 + <code>jieba</code> GIN 全文 + <code>pgvector</code> 1024 维 HNSW + RRF 重排，<strong>2023 vs 2025 基准日一键精准切换新旧《公司法》</strong>！</li>
        </ul>
      </div>
      <div class="card">
        <h4>🔦 拓展 4：卷宗原文段落荧光高亮 + 防幻觉引用守卫 <span class="badge b-ext">AI可信度</span></h4>
        <ul>
          <li><strong>传统做法：</strong>AI 瞎编法条号和页码，律师不敢用。</li>
          <li><strong>我们的拓展：</strong>PDF/Word 按“页码+段落号”入库，前端点击 <code>[卷宗 P.3 §2]</code> 左栏平滑滚动荧光脉冲高亮；后端 <strong>Citation Guardrail</strong> 强制校验角标白名单，100% 剔除幻觉假引用。</li>
        </ul>
      </div>
      <div class="card">
        <h4>📬 拓展 5：Transactional Outbox + Redis Stream 异步向量化 <span class="badge b-ext">分布式一致</span></h4>
        <ul>
          <li><strong>传统做法：</strong>上传文件后同步调向量化卡死接口，或者改了新版文书还搜出旧版内容。</li>
          <li><strong>我们的拓展：</strong>Java 上传文书时在同一事务写 <code>document_versions</code> 和 <code>outbox_events</code> 并让旧版切片失效，再经 Redis Stream 由 Python Worker 幂等消费向量化，零脏召回。</li>
        </ul>
      </div>
      <div class="card">
        <h4>🤖 拓展 6：4 步 PG Checkpoint 办案 Agent + HITL 审批写回 <span class="badge b-ext">企业级Agent</span></h4>
        <ul>
          <li><strong>传统做法：</strong>让 AI 直接调用接口改数据库，出错不可控。</li>
          <li><strong>我们的拓展：</strong>Python AI 严禁直写核心业务表！4 步审查状态落盘 PostgreSQL（刷新不丢），结果先写入 <code>ai_action_proposals</code> 待审表，<strong>必须由律师核对后点【批准入库】</strong>才由 Java ACID 事务写入正式日程表并保留外键溯源。</li>
        </ul>
      </div>
      <div class="card">
        <h4>💰 拓展 7：不可篡改红冲账务 + 两级 RLS 隔离语义缓存 <span class="badge b-ext">财务+提速</span></h4>
        <ul>
          <li><strong>财务：</strong><code>payment_ledger</code> 权限回收 + 触发器双层禁止改删，错账只能开负向红冲凭证，部分唯一索引防二次冲正；无锁物化视图 KPI 查询仅 <code>0.36 ms</code>（138.5x）。</li>
          <li><strong>缓存：</strong>Redis 两级语义缓存按 RLS 作用域隔离（私案绝不跨人共享），高频法条问答从 <code>140.2 ms</code> 压到 <code>0.79 ms</code>（177x，Token 降 100%）。</li>
        </ul>
      </div>
      <div class="card">
        <h4>🔬 拓展 8：Engine X-Ray 透视抽屉 + 84 万满载 V008 调优 <span class="badge b-ext">答辩神器</span></h4>
        <ul>
          <li><strong>Engine X-Ray：</strong>右下角随时展开的“数据库核磁共振仪”，你点任何按钮，它实时滚出真实 SQL、RLS 身份、索引路径与毫秒耗时，老师一眼看出硬核深度！</li>
          <li><strong>V008 实战调优：</strong>灌入 84 万数据后真实抓出慢查询，内联 RLS Semi-Join 并建覆盖索引，实现混合检索 <strong>217x</strong>、50 万审计分页 <strong>228x</strong> 提速！</li>
        </ul>
      </div>
    </div>
  </section>

  <!-- SECTION 4 -->
  <section id="sec-features" class="searchable">
    <h2>4. 全系统功能逐按钮标注手册（小白看图认按钮）</h2>
    <p>系统一共有 <strong>1 个登录页 + 5 个主工作台 + 1 个全局右下角抽屉</strong>。下面把每一个页面的每一个核心功能全部标注清楚（蓝色徽章 = <span class="badge b-core">原题必做</span>，金色徽章 = <span class="badge b-ext">高分拓展</span>）：</p>

    <div class="fig-grid">
      <figure><img src="{figs['ui1']}" alt="模块2 AI审理台与Engine X-Ray界面" onclick="openLightbox(this)" /><figcaption>模块 2 三栏 AI 审理台 + 右下角 Engine X-Ray 透视抽屉标注</figcaption></figure>
      <figure><img src="{figs['ui2']}" alt="模块4 RLS红蓝演练舱与模块3红冲财务界面" onclick="openLightbox(this)" /><figcaption>模块 4 RLS 红蓝演练舱 + 模块 3 红冲财务台账标注</figcaption></figure>
    </div>

    <div class="tbl-wrap" style="margin-top:16px;">
      <table>
        <thead>
          <tr><th>页面 / 模块</th><th>功能与按钮名称</th><th>归属标注</th><th>点完发生什么 &amp; 背后数据库真相</th></tr>
        </thead>
        <tbody>
          <tr>
            <td rowspan="2"><strong>🔑 登录页</strong><br/><code>LoginView</code></td>
            <td><strong>一键切换演示角色</strong>（张伟 / 李敏 / 王合规）</td>
            <td><span class="badge b-core">原题必做</span></td>
            <td>调 Java <code>/api/v1/auth/demo-switch</code> 签发真实 JWT，免敲密码秒切不同律师视角。</td>
          </tr>
          <tr>
            <td>账密登录表单（默认密码 <code>LexVault@2026</code>）</td>
            <td><span class="badge b-core">原题必做</span></td>
            <td>BCrypt 校验 <code>lawyers.password_hash</code>。</td>
          </tr>

          <tr>
            <td rowspan="5"><strong>🕸️ 模块 1<br/>立项与冲突雷达</strong><br/><code>CasesConflictPage</code></td>
            <td><strong>新增客户档案 / <code>pg_trgm</code> 模糊查重框</strong>（输“星河”）</td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">模糊索引</span></td>
            <td>查 <code>clients</code> 表 <code>gin_trgm_ops</code> 索引，防止改名变体绕过冲突检查（<code>1.19 ms</code>）。</td>
          </tr>
          <tr>
            <td><strong>维护股权关联 + 左侧 React Flow 股权图谱</strong></td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>可视化展示 <code>entity_relations</code> 股权边，命中冲突时红色虚线动画高亮穿透链路。</td>
          </tr>
          <tr>
            <td><strong>【演练1：2跳母子公司拦截】</strong>预设立项按钮</td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">3跳递归</span></td>
            <td>调 <code>sp_check_and_create_case_conflict_safe()</code>，识别星河机器人是老客户星河智能科技子公司，立项拦截并落库 <code>conflict_checks</code>。</td>
          </tr>
          <tr>
            <td><strong>【演练2：命中绝密并购案】</strong>预设立项按钮</td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>照常拦截立项，但冲突标题自动脱敏为 <code>[绝密案件-按保密墙脱敏]</code>，绝不泄露 Project Falcon！</td>
          </tr>
          <tr>
            <td><strong>【双线程并发抢单压测】</strong>按钮</td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>Java <code>CyclicBarrier</code> 同时发起甲诉乙与乙诉甲立项，验证咨询锁精确 <strong>放行1·拦截1</strong>。</td>
          </tr>

          <tr>
            <td rowspan="5"><strong>⚖️ 模块 2<br/>AI 案件审理台</strong><br/><code>CaseWorkspacePage</code></td>
            <td><strong>左栏：【上传卷宗/升版】+【触发Outbox索引】</strong></td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">Outbox异步</span></td>
            <td>Java 算 SHA-256 写 <code>document_versions</code> &amp; <code>outbox_events</code> → Redis Stream → Python 切片向量化，旧版自动失效。</td>
          </tr>
          <tr>
            <td><strong>中栏顶部：【适用法律基准日】选择器</strong>（<code>2023-05-01</code> vs <code>2025-05-01</code>）</td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>演示时态 RAG：2023 召回 2018 旧《公司法》（无 5 年限制），2025 自动剔除旧法召回 2023 新法（5 年内缴足）！</td>
          </tr>
          <tr>
            <td><strong>中栏：SSE 流式问答 + 点击 <code>[卷宗 P.3 §2]</code> 角标</strong></td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>走 Redis 两级语义缓存（命中 <code>0.79 ms</code>）或 PG <code>hybrid_legal_search()</code>（<code>3.89 ms</code>）；点角标左栏荧光脉冲高亮原文。</td>
          </tr>
          <tr>
            <td><strong>右栏：【启动 4 步办案审查 Agent】</strong></td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>4 步状态落盘 <code>ai_agent_checkpoints</code>（刷新不丢），生成 3 条待审卡片落 <code>ai_action_proposals</code>。</td>
          </tr>
          <tr>
            <td><strong>右栏：提案【批准入库】+ 底部诉讼日程表</strong></td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">HITL事务</span></td>
            <td>经 Java ACID 事务正式写入 <code>case_milestones</code> 并带 <code>source_proposal_id</code> 溯源外键，AI 绝不裸写核心表。</td>
          </tr>

          <tr>
            <td rowspan="4"><strong>💰 模块 3<br/>工时与红冲财务</strong><br/><code>FinancePage</code></td>
            <td><strong>工时填报与审批流</strong>（展示 <code>rate_snapshot</code>）</td>
            <td><span class="badge b-core">原题必做</span></td>
            <td>写入 <code>time_entries</code> 并永久锁定填报当日小时费率快照，防止律师涨薪污染历史账单。</td>
          </tr>
          <tr>
            <td><strong>应收账单【正常核销】与【模拟超额核销】</strong></td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">FOR UPDATE</span></td>
            <td>调 <code>sp_allocate_payment()</code>，幂等键防重 + 行锁防超核（超额弹 <code>409 OVERPAYMENT_BLOCKED</code>）。</td>
          </tr>
          <tr>
            <td><strong>不可变流水【错账红冲】按钮</strong></td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">不可变触发器</span></td>
            <td>调 <code>sp_reverse_payment()</code> 生成红色负向冲正凭证并回退账单余额，原流水受双层禁改删保护，部分唯一索引防二次红冲。</td>
          </tr>
          <tr>
            <td><strong>合伙人创收/回款 ECharts 双看板 + 无锁刷新</strong></td>
            <td><span class="badge b-core">原题必做</span> <span class="badge b-ext">无锁MV</span></td>
            <td>读 <code>mv_firm_kpi_summary</code>（<code>0.36 ms</code>，138.5x 加速），支持 <code>REFRESH MATERIALIZED VIEW CONCURRENTLY</code>。</td>
          </tr>

          <tr>
            <td rowspan="3"><strong>🔥 模块 4<br/>RLS 红蓝演练舱</strong><br/><code>SecurityLabPage</code></td>
            <td><strong>顶部一键切攻击视角</strong>（切无权律师“李敏”）</td>
            <td><span class="badge b-ext">高分拓展</span></td>
            <td>以无权身份对绝密案 <code>Project Falcon（3.85亿元）</code> 发起实时红蓝攻防。</td>
          </tr>
          <tr>
            <td><strong>3 个红色攻击按钮</strong>（漏写 WHERE / 绝密 UUID 直攻 / 跨案 Prompt 注入）</td>
            <td><span class="badge b-ext">答辩最高潮</span></td>
            <td>实测 PostgreSQL <code>FORCE RLS</code> 在 20 万切片中硬拦截，全部返回 <strong>0 行绝密泄露</strong>！</td>
          </tr>
          <tr>
            <td><strong>底部按月分区审计告警流</strong>（支持按类别筛选）</td>
            <td><span class="badge b-ext">按月分区</span></td>
            <td>实时读取 <code>audit_trace_logs</code>（V008 索引 <code>0.268 ms</code> Top-40），展示红色 <code>SECURITY_RLS_BLOCK</code> 高危告警。</td>
          </tr>

          <tr>
            <td><strong>📊 模块 5<br/>压测与评测实验室</strong><br/><code>BenchmarksPage</code></td>
            <td><strong>4 个实验 Tab（9 幅真实 ECharts 图）</strong></td>
            <td><span class="badge b-ext">报告30分神器</span></td>
            <td>直接读取 <code>benchmarks/results/*.json</code>：展示实验 1（HNSW &amp; 分区 &amp; V008）、实验 2（60题 RAG）、实验 3（100并发锁）、实验 4（95探针 RLS）。</td>
          </tr>

          <tr>
            <td><strong>🔎 全局右下角<br/>Engine X-Ray 抽屉</strong><br/><code>EngineXRay</code></td>
            <td><strong>点击展开 / 收起 / 清空遥测日志</strong></td>
            <td><span class="badge b-ext">全栈可视化</span></td>
            <td>实时展示每一次前端点击背后的真实 SQL/存储过程、<code>SET LOCAL</code> 身份、索引/缓存命中与耗时，<strong>答辩强烈建议全程打开！</strong></td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- SECTION 5 -->
  <section id="sec-startup" class="searchable">
    <h2>5. 保姆级开机启动流程 &amp; 预设演示账号（复制粘贴即可跑）</h2>
    <div class="callout red">
      <strong>⚠️ 答辩前 15 分钟先做这一件事：</strong>在 Windows 开始菜单打开 <strong>Docker Desktop</strong>，等左下角鲸鱼图标变绿后，再打开 WSL Ubuntu 终端按下面 5 步依次启动！
    </div>

    <h3>第一步：启动 PostgreSQL 17（5432）与 Redis 7（16379）</h3>
    <div class="cmd-box"><button class="copy-btn" onclick="copyCode(this)">📋 复制</button><pre>cd /home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计
docker compose -f infra/docker-compose.yml up -d --wait
docker compose -f infra/docker-compose.yml ps</pre></div>

    <h3>第二步：新开终端窗口 → 启动 Java 核心业务服务（端口 8080；若被占改 18080）</h3>
    <div class="cmd-box"><button class="copy-btn" onclick="copyCode(this)">📋 复制</button><pre>cd /home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计/services/core-java
mvn spring-boot:run</pre></div>

    <h3>第三步：新开终端窗口 → 启动 Python AI 与评测引擎（端口 8000）</h3>
    <div class="cmd-box"><button class="copy-btn" onclick="copyCode(this)">📋 复制</button><pre>cd /home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计/services/ai-python
.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000</pre></div>

    <h3>第四步：新开终端窗口 → 启动 React 前端工作台（端口 5173）</h3>
    <div class="cmd-box"><button class="copy-btn" onclick="copyCode(this)">📋 复制</button><pre>cd /home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计/frontend
pnpm run dev</pre></div>

    <h3>第五步：上台前 10 分钟一键体检 + 预热 Redis 缓存（全绿即可自信上台！）</h3>
    <div class="cmd-box"><button class="copy-btn" onclick="copyCode(this)">📋 复制</button><pre>cd /home/tanc/projects/HomeWork-In-School/数据库应用系统课程设计
services/ai-python/.venv/bin/python docs/delivery/scripts/demo_preflight.py</pre></div>

    <h3>预设演示账号速查表（登录页支持直接点卡片一键切换，通用密码：<code>LexVault@2026</code>）</h3>
    <div class="tbl-wrap">
      <table>
        <thead><tr><th>姓名</th><th>邮箱账号</th><th>系统角色</th><th>权限边界（答辩记住这个就够！）</th></tr></thead>
        <tbody>
          <tr><td><strong>张伟</strong></td><td><code>zhangwei@starlaw.cn</code></td><td><code>PARTNER</code>（主管合伙人）</td><td>公开案 A + <strong>绝密案 B（Project Falcon）主承办</strong>，演示立项、AI 审理、财务核销/红冲用他！</td></tr>
          <tr><td><strong>李敏</strong></td><td><code>limin@starlaw.cn</code></td><td><code>ASSOCIATE</code>（执业律师）</td><td>仅公开案 A 成员，<strong>无绝密案 B 权限</strong>！模块 4 红蓝攻防专门切她攻击绝密案！</td></tr>
          <tr><td><strong>王合规</strong></td><td><code>wangcompliance@starlaw.cn</code></td><td><code>RISK_OFFICER</code>（风控官）</td><td>可审计公开案元数据，但<strong>依然看不到绝密案 B 切片</strong>，证明保密墙对风控官也硬生效！</td></tr>
        </tbody>
      </table>
    </div>

    <div class="callout gold">
      <strong>🆘 常见小故障 10 秒急救卡：</strong><br/>
      • <strong>Java 报 8080 端口被占用：</strong>改跑 <code>mvn spring-boot:run -Dspring-boot.run.arguments="--server.port=18080"</code>，前端改跑 <code>VITE_JAVA_API_TARGET=http://127.0.0.1:18080 pnpm run dev</code>，预热脚本加 <code>--java-url http://127.0.0.1:18080</code>。<br/>
      • <strong>现场断网 / API 超时：</strong>不要慌！① 第五步预热过的 2023/2025 公司法问答在 Redis 缓存里 <strong>0.79 ms</strong> 照样出结果；② AI 引擎默认支持无网 <code>LLM_PROVIDER=mock</code> 零幻觉证据生成；③ 极端死机直接放桌面的 1080P 兜底视频 <code>docs/delivery/backup_demo.mp4</code>！
    </div>
  </section>

  <!-- SECTION 6 -->
  <section id="sec-script" class="searchable">
    <h2>6. 8 分钟完美答辩逐分逐秒剧本（照着念就行 · 内置倒计时器）</h2>

    <div class="timer-bar">
      <div>
        <span style="font-size:13px;color:#cbd5e1;">⏱️ 答辩 8 分钟实战演练计时器：</span>
        <span class="timer-clock" id="timerDisplay">08:00</span>
        <span id="timerStage" style="font-size:12.5px;color:#a7f3d0;margin-left:10px;">就绪 · 点击开始彩排</span>
      </div>
      <div class="timer-controls">
        <button class="btn-start" onclick="startTimer()">▶ 开始</button>
        <button class="btn-pause" onclick="pauseTimer()">⏸ 暂停</button>
        <button class="btn-reset" onclick="resetTimer()">↺ 重置</button>
      </div>
    </div>

    <div class="act-card">
      <div class="act-head">
        <div><span class="act-time">0:00 – 1:00</span> <strong>第一幕：PPT 架构破题（为什么我们不只是 CRUD？）</strong></div>
        <label class="chk-label"><input type="checkbox" /> 彩排已熟练</label>
      </div>
      <div><strong>🖱️ 动作：</strong>打开 <code>docs/delivery/LexVault_答辩.pptx</code>，快速过 Slide 1 → Slide 2 → Slide 3。</div>
      <div class="speech-box"><strong>🎤 直接照念：</strong>“各位老师好！我做的是校企题 #47《律师事务所案件与收费台账管理系统》的升级重构项目 <strong>LexVault</strong>。在满足案件立项、承办律师、诉讼节点、文书归档、工时与收费全部原题要求的基础上，我们针对律所最致命的四个合规痛点——多层股权利益冲突、绝密并购案防泄密、新旧法条误引和高并发错账，基于 <strong>PostgreSQL 17 多模一体化引擎</strong> 建了 22 张规范表、灌入 <strong>84 万条压测数据</strong>，下面我打开实机系统配合右下角 <strong>Engine X-Ray 数据库透视抽屉</strong> 给各位老师演示！”</div>
    </div>

    <div class="act-card">
      <div class="act-head">
        <div><span class="act-time">1:00 – 2:30</span> <strong>第二幕：模块 1 · 利益冲突雷达与咨询锁并发抢单</strong></div>
        <label class="chk-label"><input type="checkbox" /> 彩排已熟练</label>
      </div>
      <div><strong>🖱️ 动作：</strong>切浏览器 <code>http://localhost:5173</code> → 点 <strong>张伟</strong> 一键登录 → 展开右下角 <strong>Engine X-Ray</strong> → 进入 <strong>模块 1</strong> → 依次点 <strong>【演练1：2跳母子公司拦截】</strong>、<strong>【演练2：命中绝密并购案】</strong>、<strong>【双线程并发抢单压测】</strong>。</div>
      <div><strong>📺 屏幕看点：</strong>图谱红线高亮 2 跳股权穿透；绝密案标题自动脱敏成 <code>[绝密案件-按保密墙脱敏]</code>；双线程并发稳定返回 <code>放行 1 · 拦截 1</code>；X-Ray 滚出存储过程名与咨询锁。</div>
      <div class="speech-box"><strong>🎤 直接照念：</strong>“请老师看这两个细节：第一，点演练2时，系统查出了绝密案冲突并拦截立项，但把案名自动脱敏了，既守住利益冲突红线又不破坏保密墙；第二，并发抢单我们在存储过程里用了有序对 <code>pg_advisory_xact_lock</code> 咨询锁，100 并发下对立脏案严格为 0！”</div>
    </div>

    <div class="act-card">
      <div class="act-head">
        <div><span class="act-time">2:30 – 4:30</span> <strong>第三幕：模块 2 · 三栏 AI 审理台（时态法条 + 荧光高亮 + HITL 落库）</strong></div>
        <label class="chk-label"><input type="checkbox" /> 彩排已熟练</label>
      </div>
      <div><strong>🖱️ 动作：</strong>切 <strong>模块 2</strong>（默认星河合同纠纷案）→ 指左栏 SHA-256 与 <code>INDEXED</code> 徽章 → 中栏基准日选 <strong><code>2023-05-01</code></strong> 问注册资本期限，再切 <strong><code>2025-05-01</code></strong> 再问一次 → 问本案 45% 违约金风险，<strong>点击 <code>[卷宗 P.3 §2]</code> 角标</strong>看左栏荧光脉冲高亮 → 右栏点 <strong>【启动 4 步办案审查 Agent】</strong> → 点诉讼时效提案的 <strong>【批准入库】</strong>！</div>
      <div class="speech-box"><strong>🎤 直接照念：</strong>“这里展示两个数据库+AI深度融合点：第一，切基准日从 2023 到 2025，数据库凭 <code>btree_gist</code> 时态区间自动把废止的 2018 旧《公司法》过滤掉，精准切到 2023 新法‘5年内缴足’；第二，Python AI 绝对不能直接改核心表，它只能把结果写进提案表，必须由律师对照左栏原文荧光高亮点击【批准入库】，才由 Java 在 ACID 事务里正式写入诉讼日程表！”</div>
    </div>

    <div class="act-card climax">
      <div class="act-head">
        <div><span class="act-time">4:30 – 5:45</span> <strong>⭐ 第四幕（全场最高潮）：模块 4 · RLS 法律防火墙红蓝攻防</strong></div>
        <label class="chk-label"><input type="checkbox" /> 彩排已熟练</label>
      </div>
      <div><strong>🖱️ 动作：</strong>切 <strong>模块 4</strong> → 顶部一键切无权律师 <strong>李敏</strong> → 依次狂点 <strong>3 个红色攻击按钮</strong>（漏写 WHERE 扫 20 万切片 / 绝密 UUID 直攻 / 跨案 Prompt 注入套取 3.85 亿报价）→ 指着下方实时弹出的按月分区红色告警与 X-Ray 中的 <code>SET LOCAL</code>！</div>
      <div class="speech-box"><strong>🎤 直接照念：</strong>“这是本系统最硬核的数据库安全防线！现在我切到无权律师李敏，哪怕程序员写漏了 WHERE 扫 20 万行、哪怕黑客直接传绝密案 UUID、哪怕对 AI 发起 Prompt 注入套取 3.85 亿并购报价，因为业务账号 <code>lexvault_app</code> 禁用了超级权限且 9 张表开了 <code>FORCE RLS</code>，PostgreSQL 内核直接硬拦截，<strong>0 行泄露</strong>，并把告警毫秒级记入按月分区审计表！”</div>
    </div>

    <div class="act-card">
      <div class="act-head">
        <div><span class="act-time">5:45 – 6:45</span> <strong>第五幕：模块 3 · 工时费率快照、红冲账务与无锁 KPI 看板</strong></div>
        <label class="chk-label"><input type="checkbox" /> 彩排已熟练</label>
      </div>
      <div><strong>🖱️ 动作：</strong>切回 <strong>张伟</strong> → 进 <strong>模块 3</strong> → 指工时 <code>rate_snapshot</code> → 对账单点 <strong>【模拟超额核销】</strong>看 <code>409</code> 拦截 → 正常核销一笔 → 对该流水点 <strong>【错账红冲】</strong>看红色负向冲正凭证与账单回退 → 下拉看双 ECharts 物化视图看板。</div>
      <div class="speech-box"><strong>🎤 直接照念：</strong>“财务台账严格遵守会计准则，流水表通过权限回收和触发器双层禁止 UPDATE 和 DELETE，错账只能走存储过程开红字冲正凭证，且部分唯一索引杜绝二次红冲；下方合伙人创收看板走无锁刷新物化视图，仅耗时 <code>0.36 ms</code>！”</div>
    </div>

    <div class="act-card">
      <div class="act-head">
        <div><span class="act-time">6:45 – 8:00</span> <strong>第六幕：模块 5 · 84 万满载库 4 组实验与完美收尾</strong></div>
        <label class="chk-label"><input type="checkbox" /> 彩排已熟练</label>
      </div>
      <div><strong>🖱️ 动作：</strong>切 <strong>模块 5</strong>，快速滑过实验 1~4 的 ECharts 图表，重点指向 <strong>V008 调优（844.7ms → 3.89ms, 217x）</strong> 与 <strong>100 并发 0 脏数据 / 95 探针 0 泄露</strong>。</div>
      <div class="speech-box"><strong>🎤 完美结语：</strong>“最后向老师汇报压测成绩：在 20 万向量和 50 万分区日志满载下，我们通过 <code>EXPLAIN ANALYZE</code> 定位并完成了 <code>V008</code> 内核调优，混合检索提速 217 倍、分区裁剪减少 91.21% I/O，100 并发 0 脏数据、95 次越权探针 0 泄露，架构支持一键切本地私有化模型满足《数据安全法》。汇报完毕，请各位老师批评指正！”</div>
    </div>
  </section>

  <!-- SECTION 7 -->
  <section id="sec-qa" class="searchable">
    <h2>7. 11 道评委高频追问“小白防卡壳”闪卡（点击展开自测）</h2>
    <p>老师最喜欢问的 11 个问题全在这儿了！每道题先背<strong>加粗的一句话定心丸</strong>，再顺着说 2 点细节，绝对稳拿答辩高分：</p>

    <details class="qa"><summary>Q1：为什么不用常见的 MySQL + 独立向量库（如 Milvus），而用 PostgreSQL + pgvector？</summary>
      <div class="qa-body"><p><strong>定心丸：为了强一致与合规不泄密！</strong></p><p>① 律所一旦撤了某律师权限或升级了合同版本，必须毫秒级生效，拆成 MySQL+向量库会有同步延迟导致“撤权后还能搜到绝密卷宗”；② 单 PG 引擎能在同一事务内原子做完 RLS 隔离 + 法条时态过滤 + 全文 + HNSW 向量融合；③ 实测 20 万 1024 维向量 P95 仅 <code>5.91 ms</code>，单库架构运维成本也更低。</p></div>
    </details>

    <details class="qa"><summary>Q2：高并发用连接池（HikariCP / psycopg3），RLS 会不会把 A 律师的权限串给 B 律师？</summary>
      <div class="qa-body"><p><strong>定心丸：绝不会！我们用了事务级 <code>SET LOCAL</code>，而不是会话级 <code>SET</code>。</strong></p><p>Java 端重写了 Spring <code>RlsDataSourceTransactionManager.doBegin()</code>，Python 端在事务块内执行 <code>set_config(..., true)</code>，事务提交或回滚时内核自动清空身份；我们在连接池压到只有 5 条物理连接时跑了 100 并发压测，实测 <strong>0 串号、0 误杀</strong>。</p></div>
    </details>

    <details class="qa"><summary>Q3：AI 万一产生幻觉胡乱改了诉讼截止日期或编造假法条怎么办？</summary>
      <div class="qa-body"><p><strong>定心丸：三道硬锁——AI 无权直写主表 + 人工审批 + 引用白名单！</strong></p><p>① Python AI 服务对核心业务表零直写权限，只能写待审表 <code>ai_action_proposals</code>，必须律师点【批准】才由 Java ACID 事务落库；② 后端 <strong>Citation Guardrail</strong> 校验输出角标白名单，剔除模型编造的假页码/假法条。</p></div>
    </details>

    <details class="qa"><summary>Q4：律所涉密卷宗发给云端大模型，不违反《数据安全法》吗？</summary>
      <div class="qa-body"><p><strong>定心丸：代码层已经做好 Provider 抽象，改环境变量 5 秒就能切到本地私有化大模型（Ollama/vLLM），数据不出内网！</strong></p><p>而且 Redis 语义缓存也做了 RLS 作用域隔离（私密案缓存绑定 <code>firm_id:lawyer_id:case_id</code>），绝不跨人共享，所有访问全部记入按月分区审计表。</p></div>
    </details>

    <details class="qa"><summary>Q5：为什么财务流水表不允许 UPDATE 和 DELETE？输错了钱怎么办？</summary>
      <div class="qa-body"><p><strong>定心丸：遵守《企业会计准则》不可篡改红线，错账走红字冲正（红冲）！</strong></p><p><code>payment_ledger</code> 有双层防护（权限 REVOKE + <code>BEFORE UPDATE/DELETE</code> 触发器拦截）；错账调 <code>sp_reverse_payment()</code> 生成负金额红冲凭证回退账单余额，部分唯一索引保证同一笔收款绝不能被重复红冲两次。</p></div>
    </details>

    <details class="qa"><summary>Q6：你们的 22 张表都满足第三范式（3NF）吗？为什么有几处冗余字段？</summary>
      <div class="qa-body"><p><strong>定心丸：核心实体全满足 3NF，仅保留了 4 处有严格工程理由的刻意反范式！</strong></p><p>① <code>time_entries.rate_snapshot</code>（防律师涨薪污染旧账单）；② <code>document_chunks.case_id</code>（避免 20 万行做 RLS 时反复 JOIN）；③ <code>segmented_tsv</code> 生成列（加速 GIN 检索）；④ <code>fee_invoices.paid_amount</code>（行锁维护，避免高并发核销全表 SUM）。</p></div>
    </details>

    <details class="qa"><summary>Q7：你们压测中遇到的最大性能瓶颈是什么？怎么优化的？（⭐最容易加分！）</summary>
      <div class="qa-body"><p><strong>定心丸：20 万满载时混合检索飙到 844.7 ms，我们通过 <code>EXPLAIN ANALYZE</code> 写了 <code>V008</code> 优化到 3.89 ms（提速 217 倍）！</strong></p><p>揪出两个根因：① <code>V005</code> RLS 封装函数阻断了 PG 优化器的 Semi-Join 下推；② 外层全表 LEFT JOIN 扫了全部 20 万行。我们在 <code>V008</code> 内联 RLS 为显式 <code>EXISTS</code> 并重构 CTE 为精准候选集物化 + <code>FULL OUTER JOIN</code>，顺手给 50 万审计表加了覆盖索引把首页 Top-40 从 61.14 ms 压到 <code>0.268 ms</code>（228x）。</p></div>
    </details>

    <details class="qa"><summary>Q8：数据量再涨到 500 万、1000 万行时系统怎么扛？</summary>
      <div class="qa-body"><p><strong>定心丸：审计表按月分区裁剪可随时 DETACH 冷归档；向量层已有 HNSW + Redis 缓存，后续可叠 halfvec 量化和分库分区！</strong></p><p>实测 50 万分区日志裁剪已减少 91.21% I/O；高频法条查询由 Redis 缓存 0.79 ms 拦截；超千万规模可开启 <code>pgvector halfvec</code>（FP16 内存减半）并按 <code>firm_id</code> 做二级分区。</p></div>
    </details>

    <details class="qa"><summary>Q9：<code>pgvector</code> HNSW 加上 <code>WHERE case_id = ?</code> 过滤后会不会漏召回？</summary>
      <div class="qa-body"><p><strong>定心丸：我们做了双重防线——<code>pgvector 0.8.7</code> 迭代扫描 + V008 单案精准物化！</strong></p><p>全局 HNSW 先搜 Top-K 再过滤会导致“过度过滤”返回空集；我们在函数内开启了 <code>hnsw.iterative_scan = strict_order</code>，且在 <code>V008</code> 中针对单案查询直接走 <code>(case_id, is_latest_version)</code> 索引先圈出精准候选再算距离，100% 不漏召回且仅 3.89 ms。</p></div>
    </details>

    <details class="qa"><summary>Q10：递归查股权遇到“A 控股 B、B 又控股 A”的循环持股会死循环吗？并发锁会死锁吗？</summary>
      <div class="qa-body"><p><strong>定心丸：都不会！递归有深度上限+路径去重，咨询锁按有序对哈希成单一锁键！</strong></p><p><code>WITH RECURSIVE</code> 设了 <code>depth &lt; 3</code> 且 <code>NOT (next_id = ANY(path_ids))</code>，我们在 12,003 条边里故意埋了 10 组环路全部 1.94 ms 安全终止；咨询锁统一用 <code>LEAST(a,b) || ':' || GREATEST(a,b)</code> 哈希加单锁，从数学上消灭死锁。</p></div>
    </details>

    <details class="qa"><summary>Q11（诚实防御加分题）：实验 2 的 1024 维向量评测是不是离线跑的？真正接 BAAI/bge-m3 怎么切？</summary>
      <div class="qa-body"><p><strong>定心丸：坦诚说明最专业！代码层 100% 兼容真实 <code>BAAI/bge-m3</code>（1024 维），离线零外网 CI 基准默认采用确定性 1024 维混合语义编码器（<code>hash_semantic_1024</code>）！</strong></p><p>它由 768 维 <code>jieba</code> 词/法条别名/双字 bigram 哈希 + 256 维法律概念子空间组成，能在无 GPU、零外网环境下毫秒级复现 20 万 1024 维 HNSW 索引结构、物理 I/O、RRF 链路与时态过滤；在 <code>.env</code> 配置 <code>EMBEDDING_PROVIDER=local</code>（加载本地 BGE-M3）或 <code>openai_compatible</code> 即可零代码改表无缝切至神经模型权重。</p></div>
    </details>
  </section>

  <!-- SECTION 8 -->
  <section id="sec-files" class="searchable">
    <h2>8. 必看 / 上交文件总地图（再也不用一个个翻文件夹！）</h2>
    <div class="tbl-wrap">
      <table>
        <thead><tr><th>使用场景</th><th>文件路径（相对项目根目录）</th><th>用途说明</th></tr></thead>
        <tbody>
          <tr><td><span class="badge b-red">📤 打印/上交老师</span></td><td><code>数据库应用系统课设报告_谭超_241210400309_LexVault.docx</code></td><td><strong>★ 最终正式实验报告！</strong>已严格套用你的官方 2026 模板（含封面、校徽、任务书、22表数据字典、DFD/陈氏E-R/UML/UI/实验图）。打开 Word 右键目录按 F9 更新页码即可直接打印上交！</td></tr>
          <tr><td><span class="badge b-ext">🎤 答辩现场打开</span></td><td><code>docs/delivery/LexVault_答辩.pptx</code></td><td>14 页精排答辩 PPT（内嵌 7 幅 300-DPI 实测图）。</td></tr>
          <tr><td><span class="badge b-ext">🎤 答辩现场备用</span></td><td><code>docs/delivery/backup_demo.mp4</code></td><td>1920×1080 离线兜底演示视频（极端故障时保底）。</td></tr>
          <tr><td><span class="badge b-ext">🎤 答辩前自习</span></td><td><code>LexVault_小白答辩通关宝典.html</code>（就是你现在打开的这页！）</td><td>整合所有文档与流程，随时离线跳转翻阅。</td></tr>
          <tr><td><span class="badge b-core">🔎 老师抽查 SQL</span></td><td><code>database/migrations/V001~V008</code></td><td>核心 DDL、RLS 防火墙（V005）、存储过程与触发器（V006）、最小权限（V007）、217x/228x 调优（V008）。</td></tr>
          <tr><td><span class="badge b-core">🔎 老师抽查代码</span></td><td><code>services/core-java/.../RlsDataSourceTransactionManager.java</code><br/><code>services/ai-python/app/services/rag_service.py</code></td><td>Java 连接池事务级 <code>SET LOCAL</code> 核心代码 &amp; Python 时态混合 RAG 与引用守卫代码。</td></tr>
          <tr><td><span class="badge b-ok">💼 写简历直接抄</span></td><td><code>docs/delivery/LexVault_简历项目STAR文案.md</code></td><td>旗舰全栈版 + 后端精简版 + 60 秒面试电梯演讲 + 量化数字速查卡。</td></tr>
        </tbody>
      </table>
    </div>

    <h3>核心硬核源码直接在这里预习（不用切 IDE）</h3>
    <details class="qa"><summary>📄 展开看：Java 连接池零串号 RLS 事务管理器（RlsDataSourceTransactionManager.java）</summary>
      <div class="qa-body"><div class="cmd-box"><pre>{rls_java_snippet}</pre></div></div>
    </details>
    <details class="qa"><summary>📄 展开看：PostgreSQL 不可变触发器与利益冲突存储过程（V006 节选）</summary>
      <div class="qa-body"><div class="cmd-box"><pre>{v006_snippet}</pre></div></div>
    </details>
  </section>

  <!-- SECTION 9 -->
  <section id="sec-charts" class="searchable">
    <h2>9. 84 万满载库实测成绩单 &amp; 6 大高清实测图库（点击任意图放大）</h2>
    <div class="callout teal">
      <strong>🧠 只需记住这 6 组黄金数字，答辩和面试横着走：</strong><br/>
      ① 总灌库 <strong>84 万条（84.76 秒，0 错账）</strong>；② 20 万向量 HNSW P95 <strong>5.91 ms（96.7x）</strong>；③ V008 慢查询调优 <strong>844.7 ms → 3.89 ms（217x）</strong>、50 万审计分页 <strong>0.268 ms（228x）</strong>；④ 分区裁剪 <strong>I/O -91.21%</strong>、无锁 MV <strong>0.36 ms（138.5x）</strong>；⑤ 60 题 RAG <strong>Recall@5 98% / 时态 100% / Redis 缓存 0.79 ms（177x）</strong>；⑥ 100 并发 <strong>0 脏案 / ¥0 账差</strong>，95 次红蓝探针 <strong>0 行泄露</strong>！
    </div>
    <div class="fig-grid">
      <figure><img src="{figs['hnsw']}" alt="实验1 HNSW" onclick="openLightbox(this)" /><figcaption>实验 1A：20 万向量 HNSW (5.91ms, 96.7x) 对比</figcaption></figure>
      <figure><img src="{figs['part']}" alt="实验1 分区与OLTP" onclick="openLightbox(this)" /><figcaption>实验 1B/1C：50 万分区裁剪 (-91.21% I/O) &amp; MV (138.5x)</figcaption></figure>
      <figure><img src="{figs['v008']}" alt="V008 慢查询调优" onclick="openLightbox(this)" /><figcaption>V008 实战调优：混合检索 217x &amp; 审计分页 228x</figcaption></figure>
      <figure><img src="{figs['rag']}" alt="实验2 RAG评测" onclick="openLightbox(this)" /><figcaption>实验 2：60 题法律 RAG (98% Recall) &amp; Redis 缓存</figcaption></figure>
      <figure><img src="{figs['conc']}" alt="实验3 并发压测" onclick="openLightbox(this)" /><figcaption>实验 3：100 并发无锁 25 脏案/122.5万差额 vs 加锁 0 脏数据</figcaption></figure>
      <figure><img src="{figs['rls']}" alt="实验4 RLS红蓝攻防" onclick="openLightbox(this)" /><figcaption>实验 4：95 次红蓝越权探针 0 泄露 &amp; 连接池 0 串号</figcaption></figure>
    </div>
  </section>
</main>

<div class="lightbox" id="lightbox" onclick="closeLightbox()">
  <img id="lightboxImg" src="" alt="zoomed" />
</div>

<script>
  // Theme toggle
  function toggleTheme() {{
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
  }}

  // Copy command button
  function copyCode(btn) {{
    const pre = btn.parentElement.querySelector('pre');
    navigator.clipboard.writeText(pre.innerText).then(() => {{
      const old = btn.innerText;
      btn.innerText = '✅ 已复制';
      setTimeout(() => btn.innerText = old, 1500);
    }});
  }}

  // Lightbox zoom
  function openLightbox(img) {{
    document.getElementById('lightboxImg').src = img.src;
    document.getElementById('lightbox').classList.add('open');
  }}
  function closeLightbox() {{
    document.getElementById('lightbox').classList.remove('open');
  }}

  // Live keyword search across sections
  const searchInput = document.getElementById('searchInput');
  searchInput.addEventListener('input', () => {{
    const q = searchInput.value.trim().toLowerCase();
    document.querySelectorAll('section.searchable').forEach(sec => {{
      if (!q || sec.innerText.toLowerCase().includes(q)) {{
        sec.classList.remove('hidden-by-search');
      }} else {{
        sec.classList.add('hidden-by-search');
      }}
    }});
  }});

  // Active nav highlighting on scroll
  const navLinks = Array.from(document.querySelectorAll('.nav-item'));
  const sections = navLinks.map(a => document.querySelector(a.getAttribute('href')));
  window.addEventListener('scroll', () => {{
    let activeIdx = 0;
    sections.forEach((sec, i) => {{
      if (sec && sec.getBoundingClientRect().top <= 120) activeIdx = i;
    }});
    navLinks.forEach((a, i) => a.classList.toggle('active', i === activeIdx));
  }});

  // Interactive 8-Minute Defense Timer
  let totalSec = 480;
  let timerId = null;
  const stageLabels = [
    [420, '第一幕：PPT 架构破题（0:00-1:00）'],
    [330, '第二幕：模块1 利益冲突与并发抢单（1:00-2:30）'],
    [210, '第三幕：模块2 三栏 AI 审理台与 HITL（2:30-4:30）'],
    [135, '⭐ 第四幕（高潮）：模块4 RLS 红蓝攻防（4:30-5:45）'],
    [75,  '第五幕：模块3 工时红冲与 KPI 看板（5:45-6:45）'],
    [0,   '第六幕：模块5 压测收尾与合规总结（6:45-8:00）'],
  ];
  function renderTimer() {{
    const m = String(Math.floor(totalSec / 60)).padStart(2, '0');
    const s = String(totalSec % 60).padStart(2, '0');
    document.getElementById('timerDisplay').innerText = m + ':' + s;
    const st = stageLabels.find(([thresh]) => totalSec >= thresh);
    document.getElementById('timerStage').innerText = totalSec === 0 ? '⏰ 时间到！圆满结束！' : (st ? st[1] : '');
  }}
  function startTimer() {{
    if (timerId) return;
    timerId = setInterval(() => {{
      if (totalSec > 0) {{ totalSec--; renderTimer(); }}
      else {{ pauseTimer(); }}
    }}, 1000);
    renderTimer();
  }}
  function pauseTimer() {{
    if (timerId) {{ clearInterval(timerId); timerId = null; }}
  }}
  function resetTimer() {{
    pauseTimer();
    totalSec = 480;
    renderTimer();
    document.getElementById('timerStage').innerText = '已重置 · 点击开始彩排';
  }}
</script>
</body>
</html>
"""
    OUT_HTML.write_text(page, encoding="utf-8")
    size_mb = OUT_HTML.stat().st_size / (1024 * 1024)
    print(f"Generated self-contained HTML defense guide: {OUT_HTML} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    build_html()
