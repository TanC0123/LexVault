#!/usr/bin/env python3
"""Generate the chapter-by-chapter Report + IDEA Code + Database-Focused Beginner Defense Guide:
  Output: LexVault_对照报告与代码逐章答辩扫盲全书.html (project root)

Strictly follows the exact chapter order of:
  数据库应用系统课设报告_谭超_241210400309_LexVault.docx (Chapters 1..8)
plus Chapter 0 (One-Click Launch + IntelliJ IDEA WSL Setup + IDEA PostgreSQL Connection +
12 Database Terms Plain-Chinese Glossary), with verified exact line numbers and
plain-Chinese line-by-line annotated SQL/Java/Python code directly embedded.
"""
from __future__ import annotations

import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT_HTML = ROOT / "LexVault_对照报告与代码逐章答辩扫盲全书.html"


def read_lines(rel_path: str, start: int, end: int) -> str:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    out = []
    for idx in range(start, min(end, len(lines)) + 1):
        out.append(f"{idx:>4d} | {lines[idx - 1]}")
    return html.escape("\n".join(out))


def build_guide() -> None:
    # Real verified code excerpts with exact line numbers matching IntelliJ IDEA!
    code_v003 = read_lines("database/migrations/V003__documents_statutes_and_vectors.sql", 54, 134)
    code_v004_ledger = read_lines("database/migrations/V004__finance_ai_outbox_and_partitions.sql", 78, 106)
    code_v004_part_mv = read_lines("database/migrations/V004__finance_ai_outbox_and_partitions.sql", 222, 272)
    code_v005_rls = read_lines("database/migrations/V005__rls_chinese_wall_policies.sql", 67, 140)
    code_v006_trig_conflict = read_lines("database/migrations/V006__stored_procedures_and_triggers.sql", 12, 118)
    code_v006_pay = read_lines("database/migrations/V006__stored_procedures_and_triggers.sql", 234, 305)
    code_v007 = read_lines("database/migrations/V007__grants_and_least_privilege.sql", 1, 53)
    code_v008 = read_lines("database/migrations/V008__sprint5_scale_perf_tuning.sql", 1, 68)
    code_v008_hybrid = read_lines("database/migrations/V008__sprint5_scale_perf_tuning.sql", 157, 232)
    code_java_rls = read_lines("services/core-java/src/main/java/com/lexvault/core/config/RlsDataSourceTransactionManager.java", 26, 65)
    code_java_conflict = read_lines("services/core-java/src/main/java/com/lexvault/core/conflict/ConflictService.java", 54, 128)
    code_java_finance = read_lines("services/core-java/src/main/java/com/lexvault/core/finance/FinanceService.java", 158, 215)
    code_java_proposal = read_lines("services/core-java/src/main/java/com/lexvault/core/proposal/ProposalApprovalService.java", 74, 140)
    code_py_db = read_lines("services/ai-python/app/db.py", 62, 106)
    code_py_rag = read_lines("services/ai-python/app/services/rag_service.py", 105, 146)

    page = rf"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>LexVault 对照报告与代码逐章答辩扫盲全书（紧扣数据库版）</title>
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
    --purple: #6d28d9;
    --purple-bg: #f5f3ff;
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
    --purple-bg: #21153b;
    --code-bg: #020617;
    --shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
  }}
  * {{ box-sizing: border-box; }}
  html {{ scroll-behavior: smooth; }}
  body {{
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Microsoft YaHei", "PingFang SC", sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.72;
    display: flex;
    min-height: 100vh;
  }}
  /* Sidebar */
  .sidebar {{
    width: 295px;
    flex-shrink: 0;
    background: var(--navy);
    color: #e2e8f0;
    position: fixed;
    top: 0; left: 0; bottom: 0;
    display: flex;
    flex-direction: column;
    border-right: 3px solid var(--gold);
    z-index: 50;
  }}
  .brand {{ padding: 18px 16px 12px; border-bottom: 1px solid rgba(255,255,255,0.12); }}
  .brand h1 {{ margin: 0; font-size: 18.5px; color: #fde68a; }}
  .brand p {{ margin: 4px 0 0; font-size: 12px; color: #cbd5e1; }}
  .search-wrap {{ padding: 10px 14px; border-bottom: 1px solid rgba(255,255,255,0.1); }}
  .search-wrap input {{
    width: 100%; padding: 8px 10px; border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.22); background: rgba(255,255,255,0.08);
    color: #fff; font-size: 13px; outline: none;
  }}
  .search-wrap input::placeholder {{ color: #94a3b8; }}
  .nav-list {{ flex: 1; overflow-y: auto; padding: 8px 10px 18px; }}
  .nav-group {{ font-size: 11px; text-transform: uppercase; letter-spacing: 0.6px; color: #94a3b8; margin: 10px 8px 4px; font-weight: 700; }}
  .nav-item {{
    display: block; padding: 7.5px 11px; margin-bottom: 3px; border-radius: 7px;
    color: #e2e8f0; text-decoration: none; font-size: 13px; transition: background 0.15s;
  }}
  .nav-item:hover, .nav-item.active {{ background: rgba(253,230,138,0.18); color: #fde68a; font-weight: 600; }}
  .sidebar-footer {{ padding: 10px 12px; border-top: 1px solid rgba(255,255,255,0.12); display: flex; gap: 8px; }}
  .btn-sm {{
    flex: 1; padding: 7px 8px; border-radius: 7px; border: 1px solid rgba(255,255,255,0.22);
    background: rgba(255,255,255,0.08); color: #fff; font-size: 12px; cursor: pointer;
  }}
  .btn-sm:hover {{ background: rgba(255,255,255,0.18); }}

  /* Main */
  .main {{ margin-left: 295px; flex: 1; padding: 26px 36px 80px; max-width: 1300px; }}
  .hero {{
    background: linear-gradient(135deg, var(--navy) 0%, var(--navy-2) 100%);
    color: #fff; border-radius: 16px; padding: 24px 28px;
    border-bottom: 4px solid var(--gold); box-shadow: var(--shadow); margin-bottom: 24px;
  }}
  .hero h2 {{ margin: 0 0 8px; font-size: 24px; color: #fde68a; }}
  .hero p {{ margin: 0; font-size: 14px; color: #e2e8f0; }}

  section {{
    background: var(--surface); border: 1px solid var(--border); border-radius: 14px;
    padding: 22px 26px; margin-bottom: 22px; box-shadow: var(--shadow); scroll-margin-top: 16px;
  }}
  section h2 {{
    margin: 0 0 14px; font-size: 19.5px; color: var(--ink);
    padding-bottom: 10px; border-bottom: 2px solid var(--border);
    display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px;
  }}
  h3 {{ margin: 18px 0 8px; font-size: 15.8px; color: var(--ink); }}

  .badge {{
    display: inline-block; padding: 2px 9px; border-radius: 999px;
    font-size: 11.5px; font-weight: 700; white-space: nowrap;
  }}
  .b-db {{ background: var(--blue-bg); color: var(--blue); border: 1px solid #93c5fd; }}
  .b-idea {{ background: var(--purple-bg); color: var(--purple); border: 1px solid #c4b5fd; }}
  .b-gold {{ background: var(--gold-bg); color: var(--gold); border: 1px solid #fcd34d; }}
  .b-teal {{ background: var(--teal-bg); color: var(--teal); border: 1px solid #5eead4; }}
  .b-red {{ background: var(--crimson-bg); color: var(--crimson); border: 1px solid #fca5a5; }}

  /* 4-part Synced Teaching Grid */
  .sync-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr));
    gap: 14px; margin: 12px 0;
  }}
  .panel {{
    border: 1px solid var(--border); border-radius: 10px; padding: 14px 16px; background: var(--surface-2);
    font-size: 13.6px;
  }}
  .panel.p-report {{ border-top: 4px solid var(--blue); }}
  .panel.p-idea {{ border-top: 4px solid var(--purple); }}
  .panel.p-speech {{ border-top: 4px solid var(--gold); background: var(--gold-bg); }}
  .panel.p-qa {{ border-top: 4px solid var(--crimson); background: var(--crimson-bg); }}
  .panel h4 {{ margin: 0 0 8px; font-size: 14.2px; }}
  .panel ul {{ margin: 6px 0 0; padding-left: 18px; }}
  .panel li {{ margin-bottom: 4px; }}

  .callout {{
    padding: 13px 16px; border-radius: 10px; margin: 12px 0; font-size: 13.8px;
    border-left: 4px solid var(--blue); background: var(--blue-bg);
  }}
  .callout.gold {{ border-left-color: var(--gold); background: var(--gold-bg); }}
  .callout.teal {{ border-left-color: var(--teal); background: var(--teal-bg); }}
  .callout.red {{ border-left-color: var(--crimson); background: var(--crimson-bg); }}

  .step-box {{
    border: 1px solid var(--border); border-left: 4px solid var(--teal);
    border-radius: 10px; padding: 13px 16px; margin: 10px 0; background: var(--surface-2);
    font-size: 13.8px;
  }}
  .step-num {{
    display: inline-block; background: var(--teal); color: #fff; font-weight: 800;
    padding: 1px 8px; border-radius: 6px; margin-right: 6px; font-size: 12px;
  }}

  .cmd-box {{
    position: relative; background: var(--code-bg); color: var(--code-ink);
    border-radius: 10px; padding: 12px 14px; margin: 8px 0 12px;
    font-family: Consolas, "Courier New", monospace; font-size: 12.4px;
    overflow-x: auto; line-height: 1.5;
  }}
  .cmd-box pre {{ margin: 0; white-space: pre; }}
  .copy-btn {{
    position: absolute; top: 7px; right: 8px; padding: 4px 10px; font-size: 11.5px;
    border-radius: 6px; border: 1px solid #475569; background: #1e293b; color: #fde68a; cursor: pointer;
  }}
  .copy-btn:hover {{ background: #334155; }}

  details.code-fold {{
    border: 1px solid var(--border); border-radius: 10px; margin: 10px 0;
    background: var(--surface-2); overflow: hidden;
  }}
  details.code-fold summary {{
    padding: 10px 14px; font-weight: 700; cursor: pointer; font-size: 13.8px;
    display: flex; justify-content: space-between; align-items: center; list-style: none;
  }}
  details.code-fold summary::after {{ content: "▼ 展开真实源码 + 逐行白话翻译"; font-size: 12px; color: var(--purple); }}
  details.code-fold[open] summary::after {{ content: "▲ 收起源码"; }}
  .code-inner {{ padding: 0 14px 14px; border-top: 1px solid var(--border); background: var(--surface); }}
  .line-explain {{
    background: var(--teal-bg); border: 1px solid #99f6e4; border-radius: 8px;
    padding: 10px 13px; margin-top: 8px; font-size: 13.2px;
  }}
  .line-explain ul {{ margin: 4px 0 0; padding-left: 18px; }}

  .tbl-wrap {{ overflow-x: auto; margin: 10px 0; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.3px; }}
  th, td {{ border: 1px solid var(--border); padding: 8px 10px; text-align: left; vertical-align: top; }}
  th {{ background: var(--surface-2); font-weight: 700; }}

  code {{
    background: rgba(148,163,184,0.18); padding: 1px 5px; border-radius: 4px;
    font-family: Consolas, monospace; font-size: 12.6px;
  }}
  .cmd-box code {{ background: none; padding: 0; }}
  .hidden-by-search {{ display: none !important; }}

  @media (max-width: 960px) {{
    .sidebar {{ position: static; width: 100%; height: auto; }}
    body {{ flex-direction: column; }}
    .main {{ margin-left: 0; padding: 16px; }}
  }}
</style>
</head>
<body>

<aside class="sidebar">
  <div class="brand">
    <h1>📘 报告×代码逐章扫盲全书</h1>
    <p>紧扣《数据库应用系统》答辩核心<br/>左手翻 Word 报告 · 右手点 IDEA 代码</p>
  </div>
  <div class="search-wrap">
    <input id="searchInput" type="text" placeholder="🔍 搜章节/文件名/术语（如 IDEA / V006 / 3NF）..." />
  </div>
  <nav class="nav-list" id="navList">
    <div class="nav-group">第 0 篇 · 小白上手与扫盲</div>
    <a class="nav-item active" href="#ch0-oneclick">0.1 一键启动项目 &amp; 自动进页面</a>
    <a class="nav-item" href="#ch0-idea">0.2 IntelliJ IDEA 打开与连数据库</a>
    <a class="nav-item" href="#ch0-glossary">0.3 数据库 12 个核心术语大白话</a>

    <div class="nav-group">严格按实验报告第 1~8 章顺序讲</div>
    <a class="nav-item" href="#ch1">第 1 章 · 需求分析与 DFD</a>
    <a class="nav-item" href="#ch2">第 2 章 · 概念结构与陈氏 E-R</a>
    <a class="nav-item" href="#ch3-tables">第 3 章上 · 22表 / 3NF / 反范式</a>
    <a class="nav-item" href="#ch3-objects">第 3 章下 · 视图 / 存储过程 / 触发器 / RLS</a>
    <a class="nav-item" href="#ch4">第 4 章 · 系统概要与双服务写边界</a>
    <a class="nav-item" href="#ch5">第 5 章 · 详细设计（Java/Python真代码）</a>
    <a class="nav-item" href="#ch6">第 6 章 · 系统测试与 84 万库 V008 调优</a>
    <a class="nav-item" href="#ch7-8">第 7~8 章 · 心得体会（4大真坑）&amp; 收尾</a>
  </nav>
  <div class="sidebar-footer">
    <button class="btn-sm" onclick="toggleTheme()">🌗 深浅切换</button>
    <button class="btn-sm" onclick="window.print()">🖨️ 打印带进场</button>
  </div>
</aside>

<main class="main">
  <div class="hero">
    <h2>对着 Word 报告 + IntelliJ IDEA 代码逐章讲透《数据库应用系统》</h2>
    <p>这本手册专为<strong>“还没点进项目看过页面、想紧扣数据库原理稳拿高分”</strong>的你设计：先教你<strong>双击 1 个文件一键打开网页</strong> + <strong>IDEA 正确打开与连库</strong>，再严格沿着你的报告 <strong>第 1 章 → 第 8 章</strong>，每一节都标死“报告翻哪页 → IDEA 搜哪个文件第几行 → 每行代码什么意思 → 怎么对着老师讲数据库原理”！</p>
  </div>

  <!-- ================= CHAPTER 0.1 ONE-CLICK ================= -->
  <section id="ch0-oneclick" class="searchable">
    <h2>0.1 如何“一键启动”并进入网页查看系统页面？ <span class="badge b-teal">双击即用</span></h2>
    <div class="callout teal">
      <strong>🚀 最省事方案（零命令输入）：</strong><br/>
      我已经在你的项目根目录放好了两个批处理文件，打开 Windows 文件资源管理器，进入路径：<br/>
      <code>\\wsl.localhost\Ubuntu\home\tanc\projects\HomeWork-In-School\数据库应用系统课程设计</code>
    </div>

    <div class="step-box">
      <span class="step-num">第 1 步</span><strong>双击根目录的 <code>一键启动LexVault.bat</code></strong>
      <br/>它会全自动替你干完 5 件事：① 自动检查并拉起 Docker Desktop；② 启动 PostgreSQL 17（5432）和 Redis 7（16379）；③ 自动检测 8080 端口（如果被占自动改用 18080！）；④ 在后台同时启动 Java、Python AI 和 React 前端；⑤ 跑完 <code>demo_preflight.py</code> 体检预热后，<strong>自动用浏览器打开 <code>http://localhost:5173</code>！</strong>（首次启动等约 25~40 秒即可）
    </div>
    <div class="step-box">
      <span class="step-num">第 2 步</span><strong>进入网页怎么玩？（零门槛登录）</strong>
      <br/>浏览器打开 <code>http://localhost:5173</code> 后，<strong>不用敲密码！</strong>直接点页面上的角色卡片 <strong>「张伟（主管合伙人）」</strong> 一键登录，就能依次点顶部 5 个导航栏模块（M1 冲突雷达 / M2 AI 审理台 / M3 红冲财务 / M4 RLS 演练舱 / M5 压测实验室），并点右下角金色按钮 <strong><code>ENGINE X-RAY</code></strong> 展开实时数据库透视抽屉！（如果手动输密码，密码统一是 <code>LexVault@2026</code>）
    </div>
    <div class="step-box">
      <span class="step-num">第 3 步</span><strong>看完或答辩结束后，双击 <code>一键停止LexVault.bat</code></strong>
      <br/>干净关闭 Java / Python / 前端后台进程，同时安全保留 PostgreSQL 里的 84 万条满载数据！
    </div>

    <div class="callout gold">
      <strong>💡 额外送你 2 个可以给老师炫耀的接口文档地址（一键启动后浏览器都能直接开）：</strong><br/>
      • Java 核心业务 Swagger 接口文档：<code>http://localhost:8080/swagger-ui.html</code>（若切换了 18080 则把 8080 改成 18080）<br/>
      • Python AI 引擎 OpenAPI 文档：<code>http://localhost:8000/docs</code>
    </div>
  </section>

  <!-- ================= CHAPTER 0.2 IDEA GUIDE ================= -->
  <section id="ch0-idea" class="searchable">
    <h2>0.2 保姆级教程：如何用 IntelliJ IDEA 打开项目 &amp; 现场连数据库？ <span class="badge b-idea">IDEA 必看</span></h2>
    <div class="callout red">
      <strong>⚠️ 小白最大避坑点：</strong>这个项目放在 <strong>WSL2 Ubuntu</strong> 里，所以用 Windows 上的 IntelliJ IDEA 打开时，<strong>一定要通过 <code>\\wsl.localhost\Ubuntu\...</code> 路径打开，且 SDK 选 WSL 里的 Java 21</strong>，千万不要用 Windows 的本地 JDK 瞎编译！
    </div>

    <div class="step-box">
      <span class="step-num">步骤 1</span><strong>在 IDEA 中打开整个项目根目录（不是只开 core-java！）</strong><br/>
      打开 IntelliJ IDEA → 点 <strong><code>Open</code></strong> → 在顶部路径栏粘贴下面整段路径回车 → 点 <strong><code>Trust Project</code></strong>：
      <div class="cmd-box"><button class="copy-btn" onclick="copyCode(this)">📋 复制路径</button><pre>\\wsl.localhost\Ubuntu\home\tanc\projects\HomeWork-In-School\数据库应用系统课程设计</pre></div>
      <em>为什么开根目录？</em> 因为答辩时老师既要看 <code>database/migrations/V001~V008</code> 的 SQL，又要看 <code>services/core-java</code> 的 Java 代码、<code>services/ai-python</code> 的 Python 代码和 <code>benchmarks/</code> 的压测脚本，开根目录全部都在左侧一棵树里！
    </div>

    <div class="step-box">
      <span class="step-num">步骤 2</span><strong>让 IDEA 识别 Java Maven 模块（消除红色波浪线）</strong><br/>
      1. 在 IDEA 左侧项目树展开 <code>services → core-java</code>，找到 <strong><code>pom.xml</code></strong> → <strong>右键点击 → 选择 <code>Add as Maven Project</code></strong>（如果右上角已经弹出 “Load Maven Project”，直接点 Load 即可）。<br/>
      2. 按 <strong><code>Ctrl + Alt + Shift + S</code></strong> 打开 <code>Project Structure</code> → 左侧点 <code>Project</code> → <code>SDK</code> 下拉选 <code>Add SDK → JDK</code> → 选择 WSL 里的 Java 21（路径通常是 <code>\\wsl.localhost\Ubuntu\usr\lib\jvm\java-21-openjdk-amd64</code>）。<br/>
      3. 打开 <code>Settings (Ctrl + Alt + S) → Build, Execution, Deployment → Build Tools → Maven</code>，确认 <code>Maven home path</code> 为 WSL 的 <code>/usr/share/maven</code>（或 IDEA 自带 Bundled Maven）。
    </div>

    <div class="step-box">
      <span class="step-num">步骤 3</span><strong>⭐ 答辩王炸技巧：在 IDEA 右侧直接连上 PostgreSQL 17 数据库！</strong><br/>
      如果老师答辩时说：“把你的数据库表打开我看看 / 跑一条 SQL 给我看！”——你不用切黑框，直接在 IDEA 里秀：<br/>
      1. 点 IDEA 窗口最右侧边栏的 <strong><code>Database</code>（数据库图标）</strong>（社区版若无此插件，可用免费软件 DBeaver 或 PgAdmin，参数完全相同）；<br/>
      2. 点左上角 <strong><code>+</code> → <code>Data Source</code> → <code>PostgreSQL</code></strong>；<br/>
      3. 填入下方参数 → 点底部 <code>Download missing driver files</code>（如有提示）→ 点 <strong><code>Test Connection</code></strong> 出现绿色对勾 → 点 <code>OK</code>！
      <div class="tbl-wrap">
        <table>
          <thead><tr><th>Host</th><th>Port</th><th>Database</th><th>User（看全库/结构用）</th><th>Password</th></tr></thead>
          <tbody>
            <tr><td><code>127.0.0.1</code></td><td><code>5432</code></td><td><code>lexvault</code></td><td><code>lexvault_migrator</code></td><td><code>lexvault_migrator_dev_pwd</code></td></tr>
          </tbody>
        </table>
      </div>
      连上后展开 <code>lexvault → schemas → public → tables</code>，22 张表、14 个月分区、物化视图 <code>mv_firm_kpi_summary</code>、全部存储过程/触发器清清楚楚！
    </div>

    <div class="step-box">
      <span class="step-num">步骤 4</span><strong>答辩现场 IDEA 极速跳代码只需要背 2 个快捷键！</strong><br/>
      • <strong>连按两下 <code>Shift</code> 键（Search Everywhere）</strong>：输入文件名关键字秒开，比如输 <code>V006</code>、<code>V008</code>、<code>RlsData</code>、<code>FinanceService</code>、<code>rag_service</code>！<br/>
      • <strong>按 <code>Ctrl + G</code></strong>：输入行号回车，光标瞬间跳到下面各章为你标好的精确代码行！
    </div>
  </section>

  <!-- ================= CHAPTER 0.3 GLOSSARY ================= -->
  <section id="ch0-glossary" class="searchable">
    <h2>0.3 小白必背：数据库 12 个核心高频术语“1 句话大白话”词典 <span class="badge b-db">紧扣数据库</span></h2>
    <p>老师听答辩最看重你<strong>是不是真懂数据库概念</strong>。背熟下面 12 句大白话，问到哪个都不慌：</p>
    <div class="tbl-wrap">
      <table>
        <thead><tr><th>数据库专业词</th><th>大白话 1 句话翻译（给小白秒懂）</th><th>在 LexVault 里的真实例子</th></tr></thead>
        <tbody>
          <tr><td><strong>3NF（第三范式）</strong></td><td>每张表只管一件事，不重复存别表的属性，防止改一处忘改另一处导致数据打架。</td><td><code>cases</code> 只存 <code>client_entity_id</code>，不冗余存客户公司名。</td></tr>
          <tr><td><strong>受控反范式</strong></td><td>为了“历史审计不能变”或“少连表提速”，故意多存一列，并有机制保证不出错。</td><td><code>time_entries.rate_snapshot</code>（存当时费率，防律师涨薪改坏旧账单）。</td></tr>
          <tr><td><strong>FORCE RLS（行级安全）</strong></td><td>在数据库表最底层装“保安门禁”，每次查表内核自动给你加上隐藏的权限过滤，就算写漏 <code>WHERE</code> 也查不到别人的行。</td><td>9 张敏感表全开 <code>FORCE RLS</code>，李敏查绝密案 <code>3.85亿元</code> 永远返 0 行。</td></tr>
          <tr><td><strong><code>SET LOCAL</code> 事务变量</strong></td><td>只对“当前这一笔事务”生效的临时身份牌，事务结束立刻销毁，彻底杜绝连接池复用串号。</td><td>Java 重写 <code>doBegin()</code> 注入 <code>set_config(..., true)</code>。</td></tr>
          <tr><td><strong><code>WITH RECURSIVE</code></strong></td><td>SQL 里的“顺藤摸瓜”递归查询，能沿股权边一层层查母公司、子公司、孙公司。</td><td>3 跳利益冲突核查，用 <code>NOT (id = ANY(path))</code> 防止循环持股死循环。</td></tr>
          <tr><td><strong><code>pg_advisory_xact_lock</code></strong></td><td>数据库事务级“排号咨询锁”：把原被告按字典序拼成一个锁号，同时抢单只能一前一后排队。</td><td>100 并发同时代理甲诉乙和乙诉甲，严格放行 1 笔、拦截 99 笔。</td></tr>
          <tr><td><strong><code>SELECT ... FOR UPDATE</code></strong></td><td>悲观行锁：核销账单前先锁住这行账单，算完余额提交前谁也别想同时扣款。</td><td>10 万账单并发涌入 100 笔 2.5 万收款，精确只成功 4 笔、绝不超收。</td></tr>
          <tr><td><strong>不可变红冲 + 触发器</strong></td><td>财务流水像会计账本，只准加新页不准拿涂改液改旧页；触发器拦截删改，错账开负金额红字凭证冲抵。</td><td><code>trg_payment_ledger_immutable</code> 禁删改；<code>sp_reverse_payment()</code> 开负流水。</td></tr>
          <tr><td><strong><code>btree_gist</code> 排除约束</strong></td><td>给时间段加“防撞车锁”：保证同一条法律的旧版和新版生效日期绝对不能有重叠天数。</td><td><code>statute_versions</code> 的 <code>effective_period</code>（2018版 vs 2023版《公司法》）。</td></tr>
          <tr><td><strong>HNSW + <code>iterative_scan</code></strong></td><td>给 20 万条 1024 维向量建“高速公路导航图”把 571ms 压到 5.91ms；迭代扫描防止加 <code>WHERE case_id</code> 后把结果滤空。</td><td><code>idx_chunks_embedding_hnsw</code> + <code>hnsw.iterative_scan = strict_order</code>。</td></tr>
          <tr><td><strong>按月 Range 分区裁剪</strong></td><td>把 50 万条审计日志按月份拆进 12 个独立抽屉；查 6 月数据时优化器直接只拉开 6 月抽屉，I/O 省掉 91.21%。</td><td><code>audit_trace_logs_2026_01</code> ~ <code>2026_12</code>。</td></tr>
          <tr><td><strong>无锁物化视图 &amp; Semi-Join</strong></td><td>物化视图 = 提前算好的“报表快照”（<code>CONCURRENTLY</code> 刷新时不锁查询）；Semi-Join = 优化器用索引快速判断 <code>EXISTS</code> 不扫全表。</td><td><code>mv_firm_kpi_summary</code>（0.36ms）；<code>V008</code> 内联 RLS 提速 217 倍！</td></tr>
        </tbody>
      </table>
    </div>
  </section>

  <!-- ================= CHAPTER 1 ================= -->
  <section id="ch1" class="searchable">
    <h2>第 1 章 · 需求分析与数据流图（DFD） <span class="badge b-db">报告 P.第1章 · 预计讲 45 秒</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>1.1 需求分析概述</strong>（表1.1 六大业务域源数据汇总表）</li>
          <li><strong>1.2 最高层数据流图</strong>（图1.1 0层 DFD）</li>
          <li><strong>1.3 各子系统数据流图</strong>（图1.2 1层 DFD：P1~P4 与 D1~D6）</li>
        </ul>
      </div>
      <div class="panel p-idea">
        <h4>💻 IDEA 同步看哪个文件？</h4>
        <ul>
          <li><code>选题与要求/数据库课设选题 (2026).docx</code>（对应题 #47）</li>
          <li><code>docs/01_项目立项与总体技术设计蓝图.md</code>（第 1 节痛点分析）</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么讲？（照念版）</h4>
        “老师，第 1 章我们没有把律所系统做成简单 CRUD，而是从数据库视角提炼了<strong>四大合规需求</strong>：多层股权利益冲突、涉密案行级隔离、新旧法条时态不重叠、以及不可篡改红冲账务。表 1.1 梳理了 6 大业务域源数据，图 1.1 和图 1.2 把业务拆成了 4 个核心处理（P1~P4）和 6 类持久化数据存储（D1~D6），直接驱动后面的概念与逻辑建模。”
      </div>
      <div class="panel p-qa">
        <h4>🛡️ 老师看第 1 章可能问什么？</h4>
        <strong>问：你把原题 #47 要求的功能都做全了吗？</strong><br/>
        <strong>答：</strong>100% 全做！案件立项、承办律师、诉讼节点、文书归档、工时、收费全在表 1.1 对应的 22 张表里，AI 和 RLS 都是为解决这些业务里的合规痛点服务的。
      </div>
    </div>
  </section>

  <!-- ================= CHAPTER 2 ================= -->
  <section id="ch2" class="searchable">
    <h2>第 2 章 · 概念结构设计（标准陈氏三要素 E-R 图） <span class="badge b-db">报告 P.第2章 · 预计讲 1 分钟</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>2.1 子系统 E-R 图</strong>（图2.1 组织与冲突、图2.2 文书与AI、图2.3 工时与红冲财务——全部是标准矩形实体/椭圆属性/菱形联系！）</li>
          <li><strong>2.2 系统整体 E-R 图</strong>（集成冲突消解说明 + 图2.4 全景 22 表 E-R 图）</li>
        </ul>
      </div>
      <div class="panel p-idea">
        <h4>💻 IDEA 同步看哪个文件？</h4>
        <ul>
          <li>直接对照报告里的 <strong>图 2.1 ~ 图 2.4</strong> 讲（若老师问脚本位置，指出 <code>database/migrations/V001~V004</code> 就是由这 4 张图严格映射出的建表脚本）。</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么讲？（照念版）</h4>
        “第 2 章我们按教科书标准自底向上先画了 3 个子系统的陈氏三要素局部 E-R 图，再通过命名与结构冲突消解集成为图 2.4。这里有 <strong>3 个最体现数据库功底的抽象</strong>：① 把客户和对手方合并成统一主体实体 <code>clients</code>，加自反关联 <code>entity_relations</code> 才能穿透查股权冲突；② 把律师与案件的 M:N 授权独立成 <code>case_members</code> 作为 RLS 防火墙锚点；③ 把账单与收款的 M:N 核销拆出 <code>invoice_allocations</code>，同时给收款流水加自反红冲引用。”
      </div>
      <div class="panel p-qa">
        <h4>🛡️ 老师看第 2 章可能问什么？</h4>
        <strong>问：为什么要把客户和对手方合并成一张 <code>clients</code> 表？</strong><br/>
        <strong>答：</strong>因为商业社会里 A 公司今天是我的客户，明天可能是另一桩案子的被告！拆成两张表会导致同一家企业存两份、股权图断裂、根本查不出利益冲突。
      </div>
    </div>
  </section>

  <!-- ================= CHAPTER 3 PART 1 ================= -->
  <section id="ch3-tables" class="searchable">
    <h2>第 3 章（上）· 逻辑结构设计：22 张表、3NF 推导与 4 处反范式 <span class="badge b-db">⭐ 核心重头戏 · 报告 3.1~3.2</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>3.1 关系模式的转换</strong>（四步转换规则 + <strong>表3.1 ~ 表3.22</strong> 全部 22 张表结构）</li>
          <li><strong>3.2 关系模式的优化</strong>（1NF→2NF→3NF 严格判定 + <strong>4 处刻意反范式工程理由</strong>）</li>
        </ul>
      </div>
      <div class="panel p-idea">
        <h4>💻 IDEA 同步点开哪个文件 + 行号？</h4>
        <ul>
          <li><code>Shift×2</code> 搜 <strong><code>V003</code></strong> → <code>Ctrl+G</code> 跳 <strong>第 54 行</strong>（<code>document_chunks</code>）、<strong>第 105~125 行</strong>（<code>statute_versions</code> 时态排除约束！）</li>
          <li><code>Shift×2</code> 搜 <strong><code>V004</code></strong> → <code>Ctrl+G</code> 跳 <strong>第 78~102 行</strong>（<code>payment_ledger</code> 约束与防二次红冲唯一索引）、<strong>第 223 行</strong>（按月分区！）</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么讲？（照念版）</h4>
        “第 3 章是数据库设计核心。我们按标准规则把 E-R 图转成 22 张表并从 PG 17 系统目录自动导出了零误差的 表3.1~3.22。全部核心实体都满足 <strong>3NF</strong>，同时我们针对真实业务刻意保留了 <strong>4 处受控反范式</strong>：① <code>time_entries.rate_snapshot</code> 锁历史费率防涨薪污染旧账；② <code>document_chunks</code> 冗余 <code>case_id</code> 避免 20 万行做 RLS 时频繁 JOIN；③ <code>segmented_tsv</code> 生成列免查时分词；④ <code>fee_invoices.paid_amount</code> 配合行锁避免高并发核销全表 SUM。”
      </div>
      <div class="panel p-qa">
        <h4>🛡️ 老师看这段 SQL 必问什么？</h4>
        <strong>问：<code>EXCLUDE USING gist</code> 是什么语法？</strong><br/>
        <strong>答：</strong>这是 PostgreSQL 的排他约束！它比普通 <code>UNIQUE</code> 更强，专门管时间区间 <code>daterange</code>——只要同一部法律的同一条法条生效日期有哪怕 1 天重叠（<code>&amp;&amp;</code>），数据库内核直接拒绝插入，从源头杜绝时态脏数据！
      </div>
    </div>

    <details class="code-fold">
      <summary>💻 源码精读 1：V003__documents_statutes_and_vectors.sql（L54~L134 · 向量切片 + 时态排除约束）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_v003}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行大白话翻译（对着 IDEA 指给老师看）：</strong>
          <ul>
            <li><strong>第 63 行 <code>segmented_tsv GENERATED ALWAYS AS ... STORED</code>：</strong>数据库自动维护的生成列，把 Python <code>jieba</code> 分好词的文本变成倒排索引列，给 GIN 全文检索用。</li>
            <li><strong>第 64 行 <code>embedding vector(1024)</code> &amp; 第 76 行 <code>USING hnsw</code>：</strong>存放 1024 维语义向量，并建 HNSW 图索引（<code>m=16, ef_construction=64</code>）。</li>
            <li><strong>第 67 行 <code>UNIQUE (version_id, page_no, para_index)</code>：</strong>幂等防重约束！异步 Worker 哪怕把同一份 PDF 重复消费两次，也绝不会插出重复切片。</li>
            <li><strong>第 119~124 行 <code>EXCLUDE USING gist (... effective_period WITH &amp;&amp;)</code>：</strong><strong>老师最爱看的硬核约束！</strong>保证同一法律同一法条的生效日期区间绝对不能重叠！</li>
          </ul>
        </div>
      </div>
    </details>

    <details class="code-fold">
      <summary>💻 源码精读 2：V004__finance_ai_outbox_and_partitions.sql（L78~L106 红冲约束 &amp; L222~L272 分区/物化视图）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_v004_ledger}

--- (以下为第 222~272 行：按月 Range 分区审计表 + 无锁刷新物化视图) ---

{code_v004_part_mv}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行大白话翻译：</strong>
          <ul>
            <li><strong>第 82 行 <code>idempotency_key UNIQUE</code>：</strong>幂等键，防止用户连点两次收款按钮扣两遍账。</li>
            <li><strong>第 89~94 行 <code>CHECK (...)</code>：</strong>硬性业务规则——收款金额必须 <code>&gt; 0</code> 且不能填原流水；红冲金额必须 <code>&lt; 0</code> 且必须指向被冲正的原流水 <code>ref_ledger_id</code>！</li>
            <li><strong>第 98~100 行 <code>CREATE UNIQUE INDEX ... WHERE entry_type = 'REVERSAL_RED_INK'</code>：</strong><strong>部分唯一索引神技！</strong>从数据库引擎层杜绝把同一笔收款重复红冲两次！</li>
            <li><strong>第 223~239 行 <code>PARTITION BY RANGE (created_at)</code>：</strong>50 万条审计日志按月拆进 14 个独立子表，查某月时优化器自动分区裁剪，少扫 91.21% 磁盘块！</li>
          </ul>
        </div>
      </div>
    </details>
  </section>

  <!-- ================= CHAPTER 3 PART 2 ================= -->
  <section id="ch3-objects" class="searchable">
    <h2>第 3 章（下）· 用户子模式、存储过程、触发器与 RLS 安全 <span class="badge b-red">⭐ 最高分核心 · 报告 3.3~3.6</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>3.3 设计用户子模式</strong>（无锁物化视图 <code>mv_firm_kpi_summary</code> + 9 表 RLS 隔离）</li>
          <li><strong>3.4 设计存储过程</strong>（冲突立项、收款核销、红冲、时态混合检索 4 大过程）</li>
          <li><strong>3.5 设计触发器</strong>（<code>trg_payment_ledger_immutable</code> 禁改删）</li>
          <li><strong>3.6 SQL 代码实现</strong>（三类完整性约束 + 最小权限 <code>lexvault_app</code> + 代码清单 3.1~3.3）</li>
        </ul>
      </div>
      <div class="panel p-idea">
        <h4>💻 IDEA 同步点开哪个文件 + 行号？</h4>
        <ul>
          <li><strong><code>V005</code></strong>：L70（<code>cases</code> RLS）、L129（<code>document_chunks</code> RLS）</li>
          <li><strong><code>V006</code></strong>：L22（不可变触发器）、L33（冲突存储过程）、L78（咨询锁）、L81（递归 CTE）、L234（核销存储过程）、L330（红冲）</li>
          <li><strong><code>V007</code></strong>：L35（显式 <code>REVOKE UPDATE, DELETE</code> 最小权限授权）</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么讲？（照念版）</h4>
        “3.3 到 3.6 节是我们把企业级合规彻底下沉到数据库内核的集中体现：<strong>视图层</strong>做了支持 <code>CONCURRENTLY</code> 无锁刷新的合伙人 KPI 物化视图；<strong>安全层</strong>给运行账号 <code>lexvault_app</code> 禁用超级权限并启用 9 表 <code>FORCE RLS</code>，不设上下文默认 Fail-Closed 返回 0 行；<strong>规则层</strong>用 4 个 PL/pgSQL 存储过程锁死并发立项穿透与财务超核，再用 <code>BEFORE UPDATE OR DELETE</code> 触发器叠加 <code>REVOKE</code> 实现双层账务不可篡改！”
      </div>
      <div class="panel p-qa">
        <h4>🛡️ 老师看 V005/V006 必问什么？</h4>
        <strong>问：为什么冲突检查存储过程要用 <code>SECURITY DEFINER</code>，而检索函数用 <code>SECURITY INVOKER</code>？</strong><br/>
        <strong>答：</strong>超经典设计！因为冲突检查必须排查<strong>全所</strong>活跃案件（含自己看不见的绝密案），所以用 <code>SECURITY DEFINER</code> 穿透查全所但把绝密标题脱敏返回；而检索函数必须严格遵守个人保密墙，所以用 <code>SECURITY INVOKER</code> 继承调用者的 RLS 策略！
      </div>
    </div>

    <details class="code-fold">
      <summary>💻 源码精读 3：V005 RLS 法律防火墙 + V007 最小权限授权（L67~L140 / L1~L53）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_v005_rls}

--- (以下为 V007__grants_and_least_privilege.sql 全部 53 行) ---

{code_v007}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行大白话翻译：</strong>
          <ul>
            <li><strong>V005 第 67~68 行 <code>ENABLE + FORCE ROW LEVEL SECURITY</code>：</strong>强制连表所有者访问时也受行级策略检查（仅 superuser 例外，所以 V001 建了无 superuser 的 <code>lexvault_app</code>）。</li>
            <li><strong>V005 第 76 行 <code>(NOT is_confidential AND app_current_role() IN ('ADMIN', 'RISK_OFFICER'))</code>：</strong>风控官可以看公开案元数据，但绝密案（<code>is_confidential=true</code>）连风控官都不给看！</li>
            <li><strong>V007 第 35、38 行 <code>REVOKE UPDATE, DELETE</code>：</strong>权限层第一道锁——运行期账号压根没有修改和删除财务流水、审计日志的权限！</li>
          </ul>
        </div>
      </div>
    </details>

    <details class="code-fold">
      <summary>💻 源码精读 4：V006 不可变触发器 + 递归冲突与咨询锁 + 并发核销存储过程（关键段）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_v006_trig_conflict}

--- (以下为 V006 第 234~305 行：sp_allocate_payment 并发幂等收款核销) ---

{code_v006_pay}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行大白话翻译：</strong>
          <ul>
            <li><strong>第 22~25 行 <code>CREATE TRIGGER trg_payment_ledger_immutable</code>：</strong>权限之外的第二道锁！哪怕管理员账号手抖 <code>UPDATE/DELETE</code> 流水，触发器直接报错拦截！</li>
            <li><strong>第 72~78 行 <code>pg_advisory_xact_lock(hashtextextended(LEAST || GREATEST))</code>：</strong>不管传“(甲,乙)”还是“(乙,甲)”，排序后生成<strong>同一个锁号</strong>，杜绝死锁并让并发立项强制排队！</li>
            <li><strong>第 81~106 行 <code>WITH RECURSIVE opp_graph</code>：</strong>最多递归 3 跳（<code>depth &lt; 3</code>），用 <code>NOT (next_ent.entity_id = ANY(og.path_ids))</code> 防循环持股死循环！</li>
            <li><strong>第 259~266 行 <code>SELECT ... FOR UPDATE</code> + 超核判断：</strong>锁住目标账单这一行再校验 <code>paid_amount + p_amount &lt;= total_amount</code>，彻底杜绝并发超收！</li>
          </ul>
        </div>
      </div>
    </details>
  </section>

  <!-- ================= CHAPTER 4 ================= -->
  <section id="ch4" class="searchable">
    <h2>第 4 章 · 系统概要设计（架构、功能模块与 UML 时序） <span class="badge b-db">报告 P.第4章 · 预计讲 45 秒</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>4.1 系统功能模块划分与总体架构</strong>（图4.1 功能模块图、图4.2 总体技术架构与双服务写边界）</li>
          <li><strong>4.2 核心业务流程设计</strong>（图4.3 Outbox 异步向量化 + 时态 RAG + HITL 审批 UML 时序图）</li>
        </ul>
      </div>
      <div class="panel p-idea">
        <h4>💻 IDEA 同步看哪个目录？</h4>
        <ul>
          <li>在 IDEA 左侧展开 <code>services/</code> 指给老师看两个独立服务目录：<code>core-java</code>（核心唯一写源）与 <code>ai-python</code>（只写切片/提案/审计），以及 <code>frontend/src/pages/</code> 里的 5 个工作台页面。</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么讲？（照念版）</h4>
        “第 4 章最值得强调的是<strong>数据写权限边界设计</strong>（图 4.2 和图 4.3）：我们在架构上严禁 Python AI 服务直接修改案件、日程和财务表。文书上传时由 Java 在同一数据库事务中写入文书版本与 <code>outbox_events</code> 发件箱表，再由 Redis Stream 异步推给 Python 切片向量化，保证最终一致；AI 审查结果也只能写入待审提案表，经人工批准后由 Java ACID 事务正式入库。”
      </div>
      <div class="panel p-qa">
        <h4>🛡️ 老师看第 4 章可能问什么？</h4>
        <strong>问：为什么文书上传不直接发 Redis，非要多建一张 <code>outbox_events</code> 表？</strong><br/>
        <strong>答：</strong>这就是经典的 <strong>Transactional Outbox（本地事务发件箱）模式</strong>！如果直接写完 PG 再发 Redis，万一 Redis 挂了或断电，数据库里存了文件但向量永远没建；把事件和文书放在<strong>同一个 PG 事务</strong>里提交，就能保证要么全成功要么全回滚，后续 Relay 定时扫描补发，100% 不丢消息！
      </div>
    </div>
  </section>

  <!-- ================= CHAPTER 5 ================= -->
  <section id="ch5" class="searchable">
    <h2>第 5 章 · 系统详细设计（手把手对着 Java/Python 源码讲数据库访问） <span class="badge b-idea">⭐ 代码抽查重点 · 报告 P.第5章</span></h2>
    <div class="callout gold">
      <strong>💡 记住老师查代码的铁律：</strong>数据库课设答辩时，老师<strong>不会</strong>一行行看你的前端 CSS，他只会让你在 IDEA 里点开 <strong>“应用程序怎么连接数据库、怎么保证事务和权限安全、怎么调用存储过程”</strong> 这 5 个最硬核的代码文件！全部行号都在下面标好了：
    </div>

    <div class="tbl-wrap">
      <table>
        <thead><tr><th>代码抽查站</th><th>IDEA 快捷搜索（<code>Shift×2</code>）</th><th>跳到第几行（<code>Ctrl+G</code>）</th><th>一句话告诉老师这段代码干嘛的</th></tr></thead>
        <tbody>
          <tr><td><strong>站 1 · 连接池零串号 RLS</strong></td><td><code>RlsDataSourceTransactionManager.java</code></td><td><strong>L26 ~ L65</strong></td><td>重写 Spring 事务管理器 <code>doBegin()</code>，事务一开就注入 <code>SET LOCAL</code>，事务结束自动清除，防 HikariCP 连接复用串号！</td></tr>
          <tr><td><strong>站 2 · 冲突立项与并发抢单</strong></td><td><code>ConflictService.java</code></td><td><strong>L54 / L101</strong></td><td>调用 PG 存储过程 <code>sp_check_and_create_case_conflict_safe</code>，并在 L101 用 <code>CyclicBarrier</code> 做双线程真并发抢单演练！</td></tr>
          <tr><td><strong>站 3 · 财务核销与不可变红冲</strong></td><td><code>FinanceService.java</code></td><td><strong>L160 / L190</strong></td><td><code>@Transactional</code> 内调用 <code>sp_allocate_payment</code> 与 <code>sp_reverse_payment</code>，同时记录 <code>EngineTraceContext</code> 推给前端 X-Ray！</td></tr>
          <tr><td><strong>站 4 · HITL 人工审批落库</strong></td><td><code>ProposalApprovalService.java</code></td><td><strong>L76</strong></td><td>律师点【批准】后，Java 在一个 ACID 事务里把提案标为 <code>APPROVED</code> 并正式插入 <code>case_milestones</code>（带外键溯源）！</td></tr>
          <tr><td><strong>站 5 · Python 事务 RLS &amp; RAG</strong></td><td><code>db.py</code> &amp; <code>rag_service.py</code></td><td><strong><code>db.py</code> L64 / <code>rag_service.py</code> L111</strong></td><td>Python <code>psycopg3</code> 同样事务内 <code>SET LOCAL</code>，并且 <code>prepare=False</code> 防止 PostgreSQL Generic Plan 退化回全表扫描！</td></tr>
        </tbody>
      </table>
    </div>

    <details class="code-fold">
      <summary>💻 站 1 源码：RlsDataSourceTransactionManager.java（L26~L65 · 面试&amp;答辩双杀代码！）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_java_rls}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行翻译（对着第 28~58 行讲给老师听）：</strong>
          <ul>
            <li><strong>第 28~31 行：</strong>准备好 SQL，注意第三个参数是 <strong><code>true</code></strong>（代表 <code>is_local = true</code>，只在当前事务有效！）。</li>
            <li><strong>第 39 行 <code>super.doBegin(...)</code>：</strong>让 Spring 先从 HikariCP 池子里拿一条物理连接并关闭自动提交（开启事务）。</li>
            <li><strong>第 53~58 行：</strong>在业务 SQL 执行前，立刻在这条物理连接上注入当前律师的 <code>firmId / lawyerId / role</code>，并把上下文写进 <code>EngineTraceContext</code> 传回前端 <code>Engine X-Ray</code> 抽屉！</li>
          </ul>
        </div>
      </div>
    </details>

    <details class="code-fold">
      <summary>💻 站 2 &amp; 3 源码：ConflictService.java（L54~L128）与 FinanceService.java（L158~L215）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_java_conflict}

--- (以下为 FinanceService.java 第 158~215 行) ---

{code_java_finance}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行翻译：</strong>
          <ul>
            <li><strong>ConflictService L54 / L101：</strong><code>intakeCase</code> 通过 MyBatis 直接调 PG 存储过程 <code>sp_check_and_create_case_conflict_safe</code>；<code>runConcurrentDemo</code> 启动两条并发线程卡在 <code>CyclicBarrier</code> 同时起跑，现场验证 PG 咨询锁！</li>
            <li><strong>FinanceService L160 / L190：</strong>收款核销与错账红冲都加了 <code>@Transactional</code>，由 <code>RlsDataSourceTransactionManager</code> 自动护航，再调 PG 存储过程保证原子性。</li>
          </ul>
        </div>
      </div>
    </details>

    <details class="code-fold">
      <summary>💻 站 4 &amp; 5 源码：ProposalApprovalService.java（L74~L140）+ Python db.py / rag_service.py</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_java_proposal}

--- (以下为 Python ai-python/app/db.py 第 62~106 行 &amp; rag_service.py 第 105~146 行) ---

{code_py_db}

{code_py_rag}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白逐行翻译：</strong>
          <ul>
            <li><strong>ProposalApprovalService L76：</strong>展示“AI 不直接写业务表”的落地代码——只有人工审核通过，Java 才在事务内把结构化 JSON 写入正式 <code>case_milestones</code> 或 <code>time_entries</code>。</li>
            <li><strong>Python <code>db.py</code> L81~83：</strong>Python 端与 Java 端一模一样，全部在 <code>async with conn.transaction():</code> 内执行 <code>set_config(..., true)</code>。</li>
            <li><strong>Python <code>rag_service.py</code> L125 附近：</strong>显式调用 PG 里的 <code>hybrid_legal_search(...)</code> 并配 <code>prepare=False</code> 防止 Generic Plan 计划退化！</li>
          </ul>
        </div>
      </div>
    </details>
  </section>

  <!-- ================= CHAPTER 6 ================= -->
  <section id="ch6" class="searchable">
    <h2>第 6 章 · 系统测试、84 万库 4 组实验与 V008 慢查询调优 <span class="badge b-gold">⭐ 降维打击 30 分报告 · 报告 P.第6章</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>6.1 功能与数据库内核测试</strong>（表6.1：22/22 项自动化测试全部 PASS）</li>
          <li><strong>6.2.1 实验 1 &amp; V008 调优</strong>（表6.2、图6.1 HNSW 96.7x、图6.2 分区裁剪 -91.21% I/O、图6.3 <strong>V008 217x/228x 提速</strong>）</li>
          <li><strong>6.2.2 实验 2 RAG 评测</strong>（表6.3、图6.4：60 题 98% Recall + 缓存 0.79ms）</li>
          <li><strong>6.2.3 实验 3 &amp; 4</strong>（表6.4、图6.5 100并发 0 脏数据、图6.6 95次红蓝 0 泄露）</li>
        </ul>
      </div>
      <div class="panel p-idea">
        <h4>💻 IDEA 同步点开哪个文件 + 行号？</h4>
        <ul>
          <li><strong><code>V008__sprint5_scale_perf_tuning.sql</code></strong>（<strong>L22</strong> RLS 内联 Semi-Join、<strong>L157</strong> 重写 <code>hybrid_legal_search</code>、<strong>L307</strong> 分区覆盖索引 <code>idx_audit_firm_time</code>）</li>
          <li><strong><code>database/tests/test_db_kernel.py</code></strong>（10 项内核自动化测试，老师要看可现场跑 <code>pytest</code> 0.7 秒全绿！）</li>
          <li><strong><code>benchmarks/results/</code></strong>（全部真实压测 JSON 原始证据！）</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么讲？（照念版 · 老师最爱听这段！）</h4>
        “第 6 章是我们最有含金量的实战验证。我们用 <code>BINARY COPY</code> 在 84.76 秒内灌入 <strong>84 万条满载数据</strong>（含 20 万 1024 维向量和 50 万跨 12 月分区日志），结果马上揪出两处真实慢查询：混合检索飙到 <strong>844.7 ms</strong>，50 万审计首页查了 <strong>61.14 ms</strong>！我们打开 <code>EXPLAIN (ANALYZE, BUFFERS)</code> 定位到是因为 RLS 封装函数阻断了 PG 优化器的 Semi-Join 下推、且审计表缺覆盖索引，于是写了 <strong><code>V008</code> 调优脚本</strong>，分别压降到 <strong>3.89 ms（217 倍）</strong>和 <strong>0.268 ms（228 倍）</strong>！”
      </div>
      <div class="panel p-qa">
        <h4>🛡️ 老师看第 6 章必问什么？</h4>
        <strong>问：你这 20 万条向量哪来的？没有调 API 花大价钱吧？</strong><br/>
        <strong>答：</strong>报告里写得很透明：L1 核心法规和演示卷宗用确定性 1024 维语义编码器生成锚点向量，L3 的 20 万条压测向量在真实锚点周围叠加小方差高斯微扰再 L2 归一化，既保留真实语义聚类几何特征（不像纯随机向量会让 HNSW 失真），又能在普通电脑上 0 费用 41 秒建成 1.56GB HNSW 索引！
      </div>
    </div>

    <details class="code-fold">
      <summary>💻 王牌调优源码：V008__sprint5_scale_perf_tuning.sql（217x / 228x 提速真相！）</summary>
      <div class="code-inner">
        <div class="cmd-box"><pre>{code_v008}

--- (以下为 V008 第 157~232 行：重构后的 hybrid_legal_search) ---

{code_v008_hybrid}</pre></div>
        <div class="line-explain">
          <strong>🧠 小白 3 句话讲懂 217 倍提速（面试也能吹爆！）：</strong>
          <ul>
            <li><strong>改前（V005/V006 为什么慢到 844ms）：</strong>RLS 策略里套了一层函数 <code>app_is_case_member()</code>，优化器看不透函数内部，只能把 20 万行切片全扫一遍逐行判断权限！</li>
            <li><strong>改后（V008 L22~30 + L171~194）：</strong>把 RLS 直接内联写成明文 <code>EXISTS (...)</code> 让优化器走 <strong>Index Semi-Join</strong>，同时用 <code>authorized_cases MATERIALIZED</code> 和 <code>candidate_chunks MATERIALIZED</code> 先按索引把几万行缩小到几十行再算全文和向量 RRF！</li>
            <li><strong>顺手加的覆盖索引（V008 L307）：</strong>给 50 万行 <code>audit_trace_logs</code> 加 <code>(firm_id, created_at DESC)</code>，查最新 40 条从扫 10,723 块变成只读 54 块，延迟从 61.14 ms 暴降到 <strong>0.268 ms（228x）</strong>！</li>
          </ul>
        </div>
      </div>
    </details>
  </section>

  <!-- ================= CHAPTER 7 & 8 ================= -->
  <section id="ch7-8" class="searchable">
    <h2>第 7 章 心得体会 &amp; 第 8 章 参考文献（完美收尾的 4 个真实深坑故事） <span class="badge b-teal">报告 P.第7~8章 · 预计讲 30 秒</span></h2>
    <div class="sync-grid">
      <div class="panel p-report">
        <h4>📖 报告翻到哪里？</h4>
        <ul>
          <li><strong>第 7 章 心得体会</strong>：4 个真实数据库底层深坑 + 理论与反范式领悟 + 3 点客观不足与演进方向（展现极高工程成熟度！）</li>
          <li><strong>第 8 章 参考文献</strong>：10 篇权威文献（含数据库教材、PostgreSQL 17、pgvector 0.8、RRF、BGE-M3、新《公司法》与《数据安全法》）。</li>
        </ul>
      </div>
      <div class="panel p-speech">
        <h4>🎤 紧扣数据库怎么收尾？（照念版）</h4>
        “最后汇报一下第 7 章心得：这次课设最大的收获是踩通了 4 个真正在生产级 PostgreSQL 才会遇到的坑——<strong>连接池 <code>SET LOCAL</code> 零串号、Docker <code>/dev/shm</code> 2GB 建 1.56GB HNSW 索引、禁用 Generic Plan 防止向量索引退化、以及 <code>V008</code> 内联 RLS 解锁 Semi-Join</strong>。同时我们也客观看待当前局限，比如离线基准使用了确定性 1024 维编码器（代码已预留无缝切真实 BGE-M3）、单机部署后续可扩展二级分区与 <code>halfvec</code> 量化。感谢各位老师聆听！”
      </div>
    </div>

    <div class="callout teal">
      <strong>🏁 上台前最后 3 分钟检查：</strong><br/>
      1. 桌面放好 3 个文件：① <code>数据库应用系统课设报告_谭超_241210400309_LexVault.docx</code> ② <code>docs/delivery/LexVault_答辩.pptx</code> ③ <code>docs/delivery/backup_demo.mp4</code>（兜底）；<br/>
      2. 双击过 <code>一键启动LexVault.bat</code>，浏览器已停在 <code>http://localhost:5173</code> 且右下角知道点 <code>ENGINE X-RAY</code>；<br/>
      3. IntelliJ IDEA 已打开根目录且提前在顶部标签页开好 <strong><code>V005</code>、<code>V006</code>、<code>V008</code>、<code>RlsDataSourceTransactionManager.java</code></strong> 这 4 个核武器文件，老师一问代码秒切过去，满分稳了！
    </div>
  </section>
</main>

<script>
  function toggleTheme() {{
    const cur = document.documentElement.getAttribute('data-theme');
    document.documentElement.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
  }}
  function copyCode(btn) {{
    const pre = btn.parentElement.querySelector('pre');
    navigator.clipboard.writeText(pre.innerText).then(() => {{
      const old = btn.innerText;
      btn.innerText = '✅ 已复制';
      setTimeout(() => btn.innerText = old, 1500);
    }});
  }}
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
  const navLinks = Array.from(document.querySelectorAll('.nav-item'));
  const sections = navLinks.map(a => document.querySelector(a.getAttribute('href')));
  window.addEventListener('scroll', () => {{
    let activeIdx = 0;
    sections.forEach((sec, i) => {{
      if (sec && sec.getBoundingClientRect().top <= 120) activeIdx = i;
    }});
    navLinks.forEach((a, i) => a.classList.toggle('active', i === activeIdx));
  }});
</script>
</body>
</html>
"""
    OUT_HTML.write_text(page, encoding="utf-8")
    size_kb = OUT_HTML.stat().st_size / 1024
    print(f"Generated Report+Code Defense Guide: {OUT_HTML} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    build_guide()
