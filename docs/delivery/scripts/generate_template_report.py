#!/usr/bin/env python3
"""生成严格符合高校官方 2026 模板规范的课程设计报告 DOCX 文档：
  输入模板：数据库应用系统课设报告（含任务书）模板2026.docx
  输出报告：数据库应用系统课设报告_谭超_241210400309_LexVault.docx

严格保留官方封面页（校徽、标题、学生信息、指导教师）与任务书（表格 T0），
修正封面日期笔误（2024->2026），清除全部蓝色/红色模板填写提示文字，
插入可自动更新的目录域与正文阿拉伯数字页脚页码，并完整填充全部 8 章要求内容：
  - 22 张表实时导出的 5 列完整数据字典（严格对齐模板表 1.1 格式）
  - 标准 DFD、陈氏三要素 E-R 图、系统功能模块图、UML 时序图与界面布局图
  - 真实 SQL（DDL、RLS、视图、存储过程、触发器、V008 调优）及 Java/Python/React 核心代码片段
  - L1/L2 软件功能测试表与 4 组大规模实验（84 万行 PostgreSQL 17 实测 JSON 指标）
  - 100% 纯黑可打印排版规范：一级标题黑体小三加粗、二级标题黑体四号加粗、
    正文宋体小四 1.5 倍行距、表格与图题表题宋体五号居中 + Times New Roman。
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parents[3]
TEMPLATE_PATH = ROOT / "选题与要求" / "数据库应用系统课设报告（含任务书）模板2026.docx"
OUT_DOCX = ROOT / "数据库应用系统课设报告_谭超_241210400309_LexVault.docx"
DATA_DICT_MD = ROOT / "docs" / "05_数据库数据字典_自动导出.md"
FIG_DIR = ROOT / "docs" / "delivery" / "figures"
EXTRA_FIG_DIR = FIG_DIR / "report_extra"
UI_LIVE_DIR = FIG_DIR / "ui_live"
BENCH_DIR = ROOT / "benchmarks" / "results"

BLACK = RGBColor(0x00, 0x00, 0x00)


# ------------------------------------------------------------------------------
# 底层 DOCX 排版辅助函数（严格遵循模板纯黑打印规范样式）
# ------------------------------------------------------------------------------
def set_run_font(run, cn_font: str = "宋体", en_font: str = "Times New Roman",
                 size_pt: float = 12.0, bold: bool = False):
    run.font.name = en_font
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = BLACK
    rpr = run._r.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    rfonts.set(qn("w:ascii"), en_font)
    rfonts.set(qn("w:hAnsi"), en_font)
    rfonts.set(qn("w:eastAsia"), cn_font)
    rfonts.set(qn("w:cs"), en_font)


def set_outline_level(p, level: int):
    ppr = p._p.get_or_add_pPr()
    ol = ppr.find(qn("w:outlineLvl"))
    if ol is None:
        ol = OxmlElement("w:outlineLvl")
        ppr.append(ol)
    ol.set(qn("w:val"), str(level))


def add_h1(doc: Document, text: str, page_break: bool = False):
    if page_break:
        doc.add_page_break()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(9)   # 段前约 0.5 行间距
    p.paragraph_format.space_after = Pt(9)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.keep_with_next = True
    set_outline_level(p, 0)
    r = p.add_run(text)
    set_run_font(r, cn_font="黑体", en_font="Times New Roman", size_pt=15.0, bold=True)
    return p


def add_h2(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.keep_with_next = True
    set_outline_level(p, 1)
    r = p.add_run(text)
    set_run_font(r, cn_font="黑体", en_font="Times New Roman", size_pt=14.0, bold=True)
    return p


def add_h3(doc: Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.keep_with_next = True
    set_outline_level(p, 2)
    r = p.add_run(text)
    set_run_font(r, cn_font="黑体", en_font="Times New Roman", size_pt=12.0, bold=True)
    return p


def add_body(doc: Document, text: str, indent: bool = True, bold_prefix: str | None = None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        set_run_font(rb, cn_font="宋体", en_font="Times New Roman", size_pt=12.0, bold=True)
    r = p.add_run(text)
    set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=12.0, bold=False)
    return p


def add_bullet(doc: Document, prefix: str, text: str):
    return add_body(doc, text, indent=True, bold_prefix=prefix)


def set_cell_borders(table):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is not None:
        tbl_pr.remove(borders)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6" if side in ("top", "bottom") else "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tbl_pr.append(borders)


def shade_cell(cell, fill_hex: str = "F2F2F2"):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


def set_repeat_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))


def add_table_caption(doc: Document, caption: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.keep_with_next = True
    r = p.add_run(caption)
    set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5, bold=True)


def add_table(doc: Document, caption: str, headers: list[str], rows: list[list[str]],
              col_widths_cm: list[float] | None = None, font_pt: float = 10.5):
    add_table_caption(doc, caption)
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    set_cell_borders(tbl)

    # 表头行样式与跨页重复设置
    hdr_row = tbl.rows[0]
    set_repeat_header(hdr_row)
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        shade_cell(cell, "EAEAEA")
        if col_widths_cm:
            cell.width = Cm(col_widths_cm[j])
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.line_spacing = 1.15
        r = p.add_run(str(h))
        set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=font_pt, bold=True)

    for i, row_vals in enumerate(rows):
        row = tbl.rows[i + 1]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for j, val in enumerate(row_vals):
            cell = row.cells[j]
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if col_widths_cm:
                cell.width = Cm(col_widths_cm[j])
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if len(str(val)) <= 22 else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(1.5)
            p.paragraph_format.line_spacing = 1.15
            r = p.add_run(str(val))
            set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=font_pt, bold=False)

    # 表格下方微间距空段
    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)
    return tbl


def add_figure(doc: Document, img_path: Path, caption: str, width_cm: float = 14.8):
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(6)
    p_img.paragraph_format.space_after = Pt(2)
    p_img.paragraph_format.keep_with_next = True
    run = p_img.add_run()
    run.add_picture(str(img_path), width=Cm(width_cm))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_before = Pt(0)
    p_cap.paragraph_format.space_after = Pt(6)
    p_cap.paragraph_format.line_spacing = 1.25
    r = p_cap.add_run(caption)
    set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5, bold=False)


def add_code_block(doc: Document, title: str, code_text: str):
    p_t = doc.add_paragraph()
    p_t.paragraph_format.space_before = Pt(4)
    p_t.paragraph_format.space_after = Pt(2)
    p_t.paragraph_format.keep_with_next = True
    rt = p_t.add_run(title)
    set_run_font(rt, cn_font="黑体", en_font="Times New Roman", size_pt=10.5, bold=True)

    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_cell_borders(tbl)
    cell = tbl.rows[0].cells[0]
    cell.width = Cm(15.2)
    shade_cell(cell, "F7F7F7")
    p = cell.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(2.5)
    p.paragraph_format.space_after = Pt(2.5)
    p.paragraph_format.line_spacing = 1.04
    r = p.add_run(code_text.strip())
    set_run_font(r, cn_font="宋体", en_font="Consolas", size_pt=8.0, bold=False)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(3)


def add_field(p, field_instruction: str):
    run_begin = p.add_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = p.add_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {field_instruction} "
    run_instr._r.append(instr)

    run_sep = p.add_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    run_end = p.add_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def configure_body_footer_page_numbers(doc: Document):
    # 确保全部前置节（封面、任务书、目录页）不显示任何页码，
    # 仅在最后一节正文部分（目录后自第 1 章起始）显示居中阿拉伯数字页码，
    # 且页码从 1 重新编号（<w:pgNumType w:start="1"/>）。
    for idx, sec in enumerate(doc.sections):
        sec.different_first_page_header_footer = False
        sec.footer.is_linked_to_previous = False
        ftr_el = sec.footer._element
        for child in list(ftr_el):
            ftr_el.remove(child)
        if idx == len(doc.sections) - 1:
            fp = sec.footer.add_paragraph()
            fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            fp.paragraph_format.space_before = Pt(0)
            fp.paragraph_format.space_after = Pt(0)
            add_field(fp, "PAGE")
            for r in fp.runs:
                set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5)
            pg = sec._sectPr.find(qn("w:pgNumType"))
            if pg is None:
                pg = OxmlElement("w:pgNumType")
                sec._sectPr.append(pg)
            pg.set(qn("w:fmt"), "decimal")
            pg.set(qn("w:start"), "1")
        else:
            sec.footer.add_paragraph()
            pg = sec._sectPr.find(qn("w:pgNumType"))
            if pg is not None:
                sec._sectPr.remove(pg)


# ------------------------------------------------------------------------------
# 将实时导出的 22 表数据字典 Markdown 解析为结构化 5 列数据行
# ------------------------------------------------------------------------------
def parse_data_dictionary() -> list[tuple[str, str, list[list[str]]]]:
    text = DATA_DICT_MD.read_text(encoding="utf-8")
    sections = re.split(r"\n### `([^`]+)`\n", text)
    tables: list[tuple[str, str, list[list[str]]]] = []
    # 映射各数据表对应的简明中文表题说明
    cn_names = {
        "firms": "律所租户主表",
        "lawyers": "律师档案与费率表",
        "clients": "客户与主体实体表",
        "entity_relations": "主体关联关系图边表",
        "cases": "案件主表",
        "case_members": "案件团队授权与RLS锚点表",
        "conflict_checks": "利益冲突审查单表",
        "case_milestones": "诉讼节点与法定时效表",
        "documents": "文书主档表",
        "document_versions": "不可变文书版本表",
        "document_chunks": "文书切片与1024维向量检索表",
        "statutes": "法律法规主表",
        "statute_versions": "法条时态版本表",
        "time_entries": "律师工时与费率快照表",
        "billing_agreements": "收费协议表",
        "fee_invoices": "应收账单表",
        "payment_ledger": "不可变收款与红冲流水表",
        "invoice_allocations": "收款核销明细表",
        "outbox_events": "事务发件箱表",
        "ai_agent_checkpoints": "Agent状态机检查点表",
        "ai_action_proposals": "AI待审批提案表",
        "audit_trace_logs": "按月分区审计与AI追踪表",
    }
    for i in range(1, len(sections), 2):
        tname = sections[i].strip()
        body = sections[i + 1]
        desc_m = re.search(r"^> (.+)$", body, re.M)
        tdesc = desc_m.group(1).strip() if desc_m else cn_names.get(tname, tname)
        rows: list[list[str]] = []
        for line in body.splitlines():
            if not line.startswith("| `"):
                continue
            parts = [p.strip().strip("`") for p in line.strip("|").split("|")]
            if len(parts) < 5:
                continue
            col, dtype, is_null, default_v, comment = parts[:5]
            nullable_cn = "是" if is_null.upper() == "YES" else "否"
            remark = "" if default_v in ("—", "") else f"默认:{default_v[:28]}"
            if col.endswith("_id") and len(rows) == 0:
                remark = ("主键; " + remark).strip("; ")
            elif col == "idempotency_key" or col in ("license_no", "bar_no", "case_no", "invoice_no", "email"):
                remark = ("唯一约束; " + remark).strip("; ")
            desc_clean = comment if comment else col
            rows.append([col, dtype, nullable_cn, desc_clean, remark or "—"])
        tables.append((tname, cn_names.get(tname, tdesc), rows))
    return tables


def read_excerpt(rel_path: str, start_line: int, end_line: int) -> str:
    lines = (ROOT / rel_path).read_text(encoding="utf-8").splitlines()
    return "\n".join(lines[start_line - 1 : end_line])


def build_report():
    doc = Document(str(TEMPLATE_PATH))

    # 1. 修正封面明显日期笔误（2024.12.18 -> 2026.12.18），兼容文本被拆分至多个 XML Run 的情况
    for p in doc.paragraphs[:20]:
        if "2024.12.18" in p.text:
            runs = list(p.runs)
            # 将冒号后的所有 Run 合并到冒号后的第一个 Run 中，以精确保留原有的下划线样式
            colon_idx = next((i for i, r in enumerate(runs) if "：" in r.text or ":" in r.text), -1)
            if colon_idx >= 0 and colon_idx + 1 < len(runs):
                tail = "".join(r.text for r in runs[colon_idx + 1 :]).replace("2024.12.18", "2026.12.18")
                runs[colon_idx + 1].text = tail
                for r in runs[colon_idx + 2 :]:
                    r.text = ""
            else:
                # 回退方案：在完整段落文本中直接替换并清空后续冗余 Run
                p.runs[0].text = p.text.replace("2024.12.18", "2026.12.18")
                for r in runs[1:]:
                    r.text = ""

    # 2. 移除从模板占位目录 `<w:sdt>`（紧随分节符段落 P22 之后）开始的全部模板正文元素，
    #    同时完整保留封面页、任务书及末尾 sectPr 节点！
    body = doc.element.body
    keep_until_elem = doc.paragraphs[22]._element
    removing = False
    for child in list(body):
        if removing and child.tag != qn("w:sectPr"):
            body.remove(child)
        if child is keep_until_elem:
            removing = True

    # （页脚页码将在下文插入目录后的分节符之后统一配置）

    # --------------------------------------------------------------------------
    # 目 录 页
    # --------------------------------------------------------------------------
    p_toc_title = doc.add_paragraph()
    p_toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_toc_title.paragraph_format.space_before = Pt(6)
    p_toc_title.paragraph_format.space_after = Pt(12)
    r_toc = p_toc_title.add_run("目    录")
    set_run_font(r_toc, cn_font="黑体", en_font="Times New Roman", size_pt=16.0, bold=True)

    p_toc_field = doc.add_paragraph()
    p_toc_field.paragraph_format.line_spacing = 1.5
    add_field(p_toc_field, 'TOC \\o "1-3" \\h \\z \\u')

    toc_hint = doc.add_paragraph()
    toc_hint.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rh = toc_hint.add_run("（在 Word 中右键本目录选择“更新域”或按 F9 即可自动生成精确页码）")
    set_run_font(rh, cn_font="宋体", en_font="Times New Roman", size_pt=9.5)

    # 在目录后插入下一页分节符，使正文从阿拉伯数字第 1 页起编且前置页无页码
    from docx.enum.section import WD_SECTION
    body_sec = doc.add_section(WD_SECTION.NEW_PAGE)
    prev_sec = doc.sections[-2]
    body_sec.page_width = prev_sec.page_width
    body_sec.page_height = prev_sec.page_height
    body_sec.top_margin = prev_sec.top_margin
    body_sec.bottom_margin = prev_sec.bottom_margin
    body_sec.left_margin = prev_sec.left_margin
    body_sec.right_margin = prev_sec.right_margin
    body_sec.header_distance = prev_sec.header_distance
    body_sec.footer_distance = prev_sec.footer_distance
    configure_body_footer_page_numbers(doc)

    # ==========================================================================
    # 第 1 章 需求分析
    # ==========================================================================
    add_h1(doc, "1 需求分析", page_break=False)

    add_h2(doc, "1.1 需求分析概述")
    add_body(
        doc,
        "本课程设计依托软件工程专业校企融合参考题 #47《律师事务所案件与收费台账管理系统》，面向合作企业“星辰律师事务所（上海总所）”的真实执业流程，设计并实现了近生产级的企业级数据库应用系统——LexVault（智能案件协作、合规台账与法律 RAG 审理系统）。系统全面覆盖任务书要求的案件立项、承办律师团队授权、诉讼节点管理、文书归档、律师工时计费与分阶段收费台账等全部核心业务，并针对现代律所执业中的合规痛点进行了数据库内核级深度拓展。"
    )
    add_body(
        doc,
        "通过对律师事务所执业规范（《中华人民共和国律师法》《律师事务所管理办法》《数据安全法》及《企业会计准则》）的深入调研，识别出传统 CRUD 律所系统难以根治的四大核心痛点：（1）多层股权穿透利益冲突隐患：对方当事人常通过母子公司或实际控制人交叉持股隐藏关联，手工查重极易漏检，高并发立项时存在同时代理原被告双方的高危风险；（2）涉密案件“法律防火墙（Chinese Wall）”隔离刚性不足：常规应用层 WHERE 条件过滤在研发疏漏、IDOR 越权传参或引入 AI 检索后的跨案件 Prompt 注入场景下极易击穿；（3）海量卷宗溯源困难与法条时态漂移：《民法典》与 2023 修订（2024 年 7 月 1 日生效）《公司法》存在新旧版本交替，普通全文或向量检索易错误引用已废止旧法条；（4）财务台账高并发核销与不可篡改审计要求：律师小时费率动态调整不能污染历史账单，高并发收款核销必须杜绝超额核销，错账只能通过红字冲正（红冲）留痕而严禁物理修改或删除。"
    )

    add_h3(doc, "1.1.1 与原选题要求的功能对比及核心创新拓展")
    add_body(
        doc,
        "2026 年校企融合选题清单中，参考题 #47《律师事务所案件与收费台账管理系统》的基础业务要求明确为：“面向××律师事务所，管理案件立项、承办律师、诉讼节点、文书归档、工时与收费”。常规课程设计往往仅停留在 5~6 张业务表的单机增删改查（CRUD）层面，难以应对真实律师事务所面临的关联方穿透冲突、涉密并购案硬隔离、新旧法条交替漂移与高并发账务守恒等复杂工程挑战。"
    )
    add_body(
        doc,
        "针对课程评价目标 1（创新意识与应用价值）与目标 2（复杂工程问题求解）的考核导向，本系统（LexVault）在 100% 完整覆盖原选题全部基础台账功能之上，基于 PostgreSQL 17 多模一体化引擎进行了六大维度的深度创新拓展，将核心合规红线全面下沉至数据库内核层，并在 84 万满载业务与高维向量基准库上完成实证验证。本系统与原选题 #47 基础要求的逐项功能对比及创新成果汇总如表 1.1 所示。"
    )
    add_table(
        doc,
        "表1.1 LexVault 系统与原选题 #47 基础要求的功能对比及核心创新拓展表",
        ["业务模块维度", "原选题 #47 基础要求", "LexVault 核心创新与工程拓展", "关键数据库技术与量化成效"],
        [
            ["1. 案件立项与\n利益冲突核查", "管理案件立项基础登记、客户与相对方信息录入", "新增多主体股权穿透图谱与高并发抢单仲裁：支持模糊查重、3 跳母子股权递归穿透（防循环持股死循环）及命中绝密案自动脱敏阻断", "pg_trgm GIN 索引（10.8x 提速）；WITH RECURSIVE + 有序对 pg_advisory_xact_lock，100 并发下对立脏案严格为 0"],
            ["2. 承办律师与\n保密墙权限隔离", "维护案件与承办律师的常规分配关系", "将 case_members 升维为内核级法律防火墙（Chinese Wall）判定锚点；新增可视化承办律师白名单动态授权与 V010 防自我提权守卫", "非特权账号 lexvault_app + 9 表 FORCE RLS + 事务级 SET LOCAL；95 次红蓝越权探针 0 行泄露、100 并发连接池 0 串号"],
            ["3. 诉讼节点与\nAI 协同治理", "手工录入诉讼节点、开庭时间与静态提醒", "首创 4 步 PostgreSQL Checkpoint 办案审查 Agent（接入 DeepSeek-V4 JSON Mode），自动从卷宗提取法定时效与红线，经 HITL 人工审批后原子入库", "严格划分 Java 单一写源与 Python AI 提案边界；批准入库保留外键溯源 source_proposal_id，杜绝大模型幻觉污染主表"],
            ["4. 文书归档与\n时态法律 RAG", "案件文书文件上传与静态归档检索", "构建 SHA-256 不可变版本链与 Transactional Outbox 异步向量化管道；首创时态法规检索（精准切换 2018/2023《公司法》）与原文荧光溯源高亮", "btree_gist 排除约束护航 daterange；20 万 1024 维 HNSW（96.69x 加速）；V008 调优单 SQL 混合检索提速 217x（3.89 ms）；语义缓存 0.79 ms（177x）"],
            ["5. 工时计费与\n不可变收费台账", "记录律师工时、开票应收与收费明细", "工时固化 rate_snapshot 费率快照防调薪污染历史账单；收款核销防高并发超核；收款流水强制不可篡改，错账严格走负向红冲并配套合伙人 KPI 看板", "FOR UPDATE 行锁 + 唯一幂等键（15,001 张账单差额 ¥0.00）；REVOKE + 禁改删触发器 + 防二次红冲索引；无锁物化视图 138.5x 提速"],
            ["6. 审计合规与\n工程实证体验", "基础功能展示与常规建表脚本提交", "落地按月分区全链路安全审计日志、84 万满载库 4 组量化对照实验，并在工作台底部内置 Engine X-Ray 实时透视抽屉与一键沙箱复原", "50 万审计日志按月 Range 分区裁剪 I/O 降 91.21%，Top-40 查询 0.268 ms（228x 提速）；全栈 23 项自动化测试 100% 通过"],
        ],
        col_widths_cm=[2.5, 2.8, 5.1, 4.8],
        font_pt=8.8,
    )
    add_body(
        doc,
        "为使审阅教师与律所业务方能够直观把握本系统的整体定位、功能矩阵与核心数据库创新成果，系统前端专门构建了高信息密度的品牌门面与项目介绍页（运行于 http://127.0.0.1:5173）。以下图 1.1 至图 1.3 为 LexVault 实际部署运行后的网页真实截图：图 1.1 展示了系统核心业务定位及 PostgreSQL 17 实时守护的 200,002 条高维法律向量与 0.000000% 越权泄露率安全态势；图 1.2 以三联动态流转卡片直观呈现 3 跳股权利益冲突脱敏阻断、事务级 FORCE RLS 安全凭证以及 Java → Redis Stream → PG17 HNSW 异步向量化管道；图 1.3 将 4 项核心数据库内核存储过程与安全守卫（set_config 行安全上下文、sp_check_and_create_case_conflict_safe 冲突咨询锁、hybrid_legal_search 时态混合检索、sp_reverse_payment 负向红冲）直接对照映射至执业工作台界面，清晰展现本系统相较于传统 CRUD 选题的架构跃升。"
    )
    add_figure(doc, UI_LIVE_DIR / "01_landing_hero.png", "图1.1 LexVault 项目介绍页首屏实景（核心业务定位、20 万高维法律向量与零泄露安全态势）", width_cm=14.6)
    add_figure(doc, UI_LIVE_DIR / "01b_landing_capabilities.png", "图1.2 LexVault 项目介绍页核心创新能力动态流转展示（3 跳冲突阻断、FORCE RLS 凭证与 Outbox 向量化）", width_cm=14.6)
    add_figure(doc, UI_LIVE_DIR / "01c_landing_architecture.png", "图1.3 LexVault 项目介绍页数据库内核机制与工作台全景对照（4 大存储过程与安全守卫一览）", width_cm=14.6)

    add_h3(doc, "1.1.2 角色划分与需求源数据汇总")
    add_body(
        doc,
        "为满足任务书（1）中“详细列出需求源数据表”的要求，现将本系统涵盖的 4 类核心角色（主管合伙人 PARTNER、执业律师 ASSOCIATE/SENIOR、风控合规官 RISK_OFFICER、系统管理员 ADMIN）及 6 大业务域源数据需求归纳如表 1.2 所示。"
    )

    add_table(
        doc,
        "表1.2 律师事务所案件与收费台账管理系统需求源数据汇总表",
        ["业务域", "核心业务流程", "关键源数据项", "核心约束与并发/安全指标"],
        [
            ["1. 组织与人员域", "律所多租户管理、律师执业档案与标准费率维护", "律所执业证号、律师执业证号、所属部门、角色、小时费率", "执业证号全局唯一；小时费率 > 0"],
            ["2. 客户与冲突图谱域", "客户/对手方建档、股权关联维护、3跳利益冲突核查", "主体名称、归一化名称、统一社会信用代码、股权占比、冲突链路JSON", "pg_trgm 模糊查重；3跳递归防循环持股；咨询锁防并发穿透"],
            ["3. 案件与保密墙域", "案件立项、保密墙成员授权、诉讼节点与法定时效跟踪", "案号、案件类型、原/被告主体、绝密开关、团队角色、截止日、红线等级", "9表启用 FORCE RLS；绝密案仅显式授权成员可见"],
            ["4. 文书与时态法规域", "不可变卷宗归档、Outbox异步切片、新旧法条时态检索", "文书版本号、SHA-256哈希、段落页码/序号、jieba分词、1024维向量、生效区间", "daterange 排除约束防法条时间重叠；旧版切片自动失效"],
            ["5. 工时与红冲账务域", "工时填报审批、收费协议、分阶段开票、并发核销与红冲", "计费工时、费率快照、合同额、应收/已收额、幂等键、红冲原流水引用", "paid <= total；FOR UPDATE 行锁；禁改删触发器 + 防二次红冲"],
            ["6. AI治理与分区审计域", "Outbox投递、Agent检查点、HITL审批提案、全链路安全审计", "事件状态、步骤号、结构化提案JSON、溯源角标、延迟、Token、缓存命中", "AI严禁直写核心业务表；审计日志按月 Range 分区裁剪"],
        ],
        col_widths_cm=[2.6, 3.6, 4.6, 4.4],
        font_pt=9.5,
    )

    add_h2(doc, "1.2 最高层数据流图")
    add_body(
        doc,
        "系统顶层数据流图（0 层 DFD）从全局视角抽象系统的外部实体与系统边界。系统共包含 4 类外部实体：主管合伙人/承办律师、风控合规官、财务核销人员以及外部公开法规库/大模型推理底座。各类用户通过统一的权限与事务边界与核心平台交换业务请求与合规反馈，如图 1.4 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "dfd_0_top.png", "图1.4 律师事务所案件与收费台账管理系统顶层数据流图（0层 DFD）", width_cm=15.0)

    add_h2(doc, "1.3 各子系统的数据流图")
    add_body(
        doc,
        "将顶层加工“0 核心处理平台”进一步细化为 4 个紧密协同的核心业务加工（P1 案件立项与多层利益冲突核查、P2 文书归档与时态混合 Legal RAG、P3 工时计费与不可变红冲账务、P4 FORCE RLS 法律防火墙与分区审计），并明确它们与 6 类持久化数据存储（D1~D6）之间的数据流向，如图 1.5 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "dfd_1_subsystems.png", "图1.5 核心业务子系统 1 层数据流图", width_cm=15.0)

    # ==========================================================================
    # 第 2 章 概念结构设计
    # ==========================================================================
    add_h1(doc, "2 概念结构设计", page_break=True)

    add_h2(doc, "2.1 子系统E-R图")
    add_body(
        doc,
        "遵循数据库概念结构设计的标准步骤（自底向上局部抽象 → 消除局部冗余 → 实体/属性/联系三要素规范化绘制），本节基于第 1 章的数据流图依次完成三大核心子系统的局部 E-R 建模。所有局部 E-R 图严格遵守陈氏（Chen）E-R 图三要素规范：矩形表示实体、椭圆表示属性（主键加下划线）、菱形表示联系并明确标注 1:N 或 M:N 基数。"
    )

    add_h3(doc, "2.1.1 子系统 1：组织、客户图谱与案件利益冲突域 E-R 设计")
    add_body(
        doc,
        "设计步骤如下：（1）抽取核心实体：从 D1/D2 数据存储中识别出“律所（firms）”“律师（lawyers）”“客户/主体（clients）”“案件（cases）”“利益冲突单（conflict_checks）”“诉讼节点（case_milestones）”6 个实体；（2）抽象关键联系：律所与律师为 1:N“雇佣”联系；律师与案件之间存在多对多 M:N“承办授权”联系（带团队角色属性，后续拆解为 RLS 判定锚点表 case_members）；客户实体自身存在 M:N“股权关联”自反联系（带股权占比与关系类型，用于 3 跳递归穿透）；案件与客户之间存在委托客户及对手方两个 N:1 联系，并与利益冲突单、诉讼节点形成 1:N 联系；（3）标注核心属性并精简冗余：将客户与对手方统一抽象为单一主体实体 clients，避免同一企业既是某案客户又是另一案对手方时产生数据割裂。局部 E-R 图如图 2.1 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "er_sub1_org_case.png", "图2.1 组织、客户股权图谱与案件利益冲突子系统局部 E-R 图", width_cm=15.0)

    add_h3(doc, "2.1.2 子系统 2：不可变文书、时态法规与 AI HITL 治理域 E-R 设计")
    add_body(
        doc,
        "设计步骤如下：（1）识别实体：案件归档产生“文书主档（documents）”“不可变版本（document_versions）”和“向量切片（document_chunks）”；公共法律知识库包含“法律法规（statutes）”与“时态法条（statute_versions）”；AI 协同治理引入“Agent检查点（ai_agent_checkpoints）”与“HITL待审提案（ai_action_proposals）”；（2）确定联系：案件→文书→版本→切片形成逐级 1:N 归属链；法规→时态法条形成 1:N 时态修订联系（通过生效区间 effective_period 隔离新旧版本）；案件分别与 Agent 检查点、待审提案呈 1:N 联系，且提案经律师审批后可溯源落库到诉讼节点或工时表。局部 E-R 图如图 2.2 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "er_sub2_doc_ai.png", "图2.2 不可变文书、时态法规与 AI 治理子系统局部 E-R 图", width_cm=15.0)

    add_h3(doc, "2.1.3 子系统 3：工时计费与不可变红冲账务域 E-R 设计")
    add_body(
        doc,
        "设计步骤如下：（1）识别实体：围绕案件创收与回款识别出“工时记录（time_entries）”“收费协议（billing_agreements）”“应收账单（fee_invoices）”“收款/红冲流水（payment_ledger）”4 个实体；（2）确定联系：律师填报工时（1:N）并归属到具体案件（1:N）；案件签订收费协议（1:N）并据此开具多期应收账单（1:N）；应收账单与收款流水之间存在 M:N“核销分配”联系（支持一笔大额回款拆分核销多张账单，也支持单张账单分多笔回款）；收款流水自身存在 1:0..1“红冲引用”自反联系，确保错账通过负向红冲凭证冲正。局部 E-R 图如图 2.3 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "er_sub3_finance.png", "图2.3 工时计费与不可变红冲账务子系统局部 E-R 图", width_cm=15.0)

    add_h2(doc, "2.2 系统整体E-R图")
    add_body(
        doc,
        "局部 E-R 图集成步骤与冲突消解说明如下：（1）命名冲突消解：统一全库主键命名规范（如 firm_id、lawyer_id、case_id、entity_id），消除不同子系统中“当事人”“客户”“被申请人”等异名同义实体，统一合并为 clients 主体实体；（2）结构冲突消解：将“律师—案件”M:N 授权联系、“主体—主体”M:N 股权联系及“账单—收款”M:N 核销联系在概念集成阶段明确为独立关联实体，同时并入跨服务事务发件箱（outbox_events）与按月分区审计表（audit_trace_logs），最终形成涵盖六大业务域、22 张核心实体及 1 个聚合 KPI 物化视图的全局集成 E-R 全景图，如图 2.4 所示。"
    )
    add_figure(doc, FIG_DIR / "fig2_er_diagram.png", "图2.4 系统整体 E-R 集成全景图（六大业务域 · 22 张核心表 + 1 物化视图）", width_cm=15.2)

    # ==========================================================================
    # 第 3 章 逻辑结构设计
    # ==========================================================================
    add_h1(doc, "3 逻辑结构设计", page_break=True)

    add_h2(doc, "3.1 关系模式的转换")
    add_body(
        doc,
        "将第 2 章集成后的整体 E-R 图转换为关系模式严格遵循以下四步规则：（1）实体转换：每个独立实体转换为一个关系模式，实体主键即关系主键（全库采用 UUID 避免分布式自增冲突与 ID 枚举风险）；（2）1:N 联系转换：将“1”端实体的主键并入“N”端关系模式作为外键（如 firms.firm_id 并入 lawyers/clients/cases，cases.case_id 并入 documents/case_milestones/fee_invoices）；（3）M:N 联系转换：将“律师-案件”承办授权转换为独立关系 case_members（复合主键 (case_id, lawyer_id)），将“主体-主体”股权关联转换为 entity_relations，将“账单-收款”核销分配转换为 invoice_allocations；（4）自反联系与跨服务治理补全：payment_ledger 通过自引用外键 ref_ledger_id 表达红冲关系，并增加 outbox_events 与按月 Range 分区的 audit_trace_logs。全部 22 张核心关系模式的字段、数据类型、可空性、含义及约束（严格由 PostgreSQL 17 系统目录导出，零手工误差）如表 3.1 至表 3.22 所示。"
    )

    parsed_tables = parse_data_dictionary()
    for idx, (tname, cn_title, rows) in enumerate(parsed_tables, 1):
        add_table(
            doc,
            f"表3.{idx}  {tname}（{cn_title}）表结构",
            ["字段名称", "数据类型", "可否为空", "字段描述", "备注"],
            rows,
            col_widths_cm=[3.2, 2.7, 1.4, 5.1, 2.8],
            font_pt=9.0,
        )

    add_h2(doc, "3.2 关系模式的优化")
    add_body(
        doc,
        "运用关系数据库规范化理论对上述 22 张关系模式逐级进行 1NF → 2NF → 3NF 判定与工程权衡："
    )
    add_bullet(
        doc,
        "（1）第一范式（1NF）判定：",
        "所有关系模式的核心关系属性均为原子标量值（UUID、VARCHAR、NUMERIC、DATE、TIMESTAMPTZ、DATERANGE）；仅在扩展元数据与审计轨迹（如 conflict_checks.hit_paths_json、ai_action_proposals.structured_payload、audit_trace_logs.detail_json）中合理采用 PostgreSQL 原生二进制 JSONB 承载半结构化异构数据，消除不必要的宽表稀疏列。"
    )
    add_bullet(
        doc,
        "（2）第二范式（2NF）判定：",
        "除 case_members 采用复合主键 (case_id, lawyer_id) 以及分区表 audit_trace_logs 采用 (log_id, created_at) 复合主键外，其余 20 张表均为单列 UUID 主键，天然不存在非主属性对候选键的部分函数依赖。在 case_members 中，member_role、can_view_finance、granted_at 均完全函数依赖于 (case_id, lawyer_id)，故全库严格满足 2NF。"
    )
    add_bullet(
        doc,
        "（3）第三范式（3NF）判定：",
        "全库核心业务实体均已消除非主属性对主键的传递函数依赖（例如案件表不冗余存储客户法定名称或律师姓名，文书版本不冗余存储文书标题，核销明细不冗余存储应收总额），满足 3NF。"
    )
    add_bullet(
        doc,
        "（4）4 处刻意反范式设计的工程理由阐述：",
        "在满足核心数据一致性的前提下，针对律所审计与高并发查询场景审慎引入 4 处受控反范式，具体理由如下：① time_entries.rate_snapshot 冗余记录填报当日律师小时费率：若仅外键关联 lawyers.hourly_rate，当律师次年晋升涨薪时会导致历史已审工时金额被错误重算，因此快照属于刚性财务合规反范式；② document_versions 与 document_chunks 冗余存储 firm_id 与 case_id：使 20 万行切片表在启用 FORCE RLS 时无需多表回连 documents 即可直接命中 (case_id, is_latest_version) 索引下推，支撑 V008 217x 性能跃升；③ document_chunks.segmented_tsv 与 statute_versions.segmented_tsv 采用 GENERATED ALWAYS AS (...) STORED 生成列冗余存储 jieba 预分词向量：由 PostgreSQL 内核自动维护一致性，避免查询时重复分词，支持 GIN 毫秒级倒排检索；④ fee_invoices.paid_amount 冗余累计已收金额：配合 CHECK (paid_amount >= 0 AND paid_amount <= total_amount) 与存储过程 FOR UPDATE 行锁原子维护，避免每次高并发核销时对 invoice_allocations 做全表 SUM 聚合导致锁竞争恶化。"
    )

    add_h2(doc, "3.3 设计用户子模式")
    add_body(
        doc,
        "结合合伙人经营决策分析与多角色数据隔离安全需求，本系统在用户子模式层实现了两类核心设计：（1）合伙人经营 KPI 无锁物化视图子模式 mv_firm_kpi_summary：跨 lawyers、cases、billing_agreements、fee_invoices、time_entries 与 audit_trace_logs 六表聚合各主办律师的案件数、合同总额（在 V010 中改为按 lead_lawyer_id 预聚合的子查询 ba_agg，避免多案同金额下 SUM(DISTINCT) 误去重）、开票额、回款额、回款率、可计费工时价值及 AI Token 消耗，并建立唯一索引 uq_mv_firm_kpi_summary (firm_id, lawyer_id) 支持 REFRESH MATERIALIZED VIEW CONCURRENTLY 无锁并发刷新，实测查询延迟从 5 表实时关联的 49.85 ms 降至 0.36 ms（加速 138.5 倍）；（2）基于 FORCE RLS 的动态角色安全子模式：对 9 张敏感业务表启用行级安全策略，并在 V010 中引入无递归 SECURITY DEFINER 校验函数 app_can_manage_case_members() 严防非主办律师向 case_members 自我提权，使不同执业角色（主管合伙人、协办律师、风控官）在访问同一基表时自动获得严格隔离的逻辑子视图，绝密案件对未授权人员完全不可见。"
    )

    add_h2(doc, "3.4 设计存储过程")
    add_body(
        doc,
        "结合律师事务所核心合规与强一致性业务规则，本系统使用 PL/pgSQL 设计并实现了 5 个核心存储过程/函数（源码沉淀于权威版本化迁移 database/migrations/V006、V008、V009 与 V010）："
    )
    add_bullet(doc, "（1）sp_check_and_create_case_conflict_safe()（利益冲突防并发穿透与绝密脱敏立项）：",
               "采用 SECURITY DEFINER 权限边界，V010 强化为对 lexvault_app 强制 Fail-Closed 校验事务内 SET LOCAL 上下文防伪造，再对规范有序主体对 LEAST(a,b)||':'||GREATEST(a,b) 加事务咨询锁 pg_advisory_xact_lock 杜绝双律师并发代理原被告双方；接着通过双向 3 跳 WITH RECURSIVE（附带路径数组去重防循环持股死循环及 valid_from/valid_to 时效窗口校验）排查全所活跃案件，若命中绝密案则自动将标题脱敏为“[绝密案件-按保密墙脱敏]”并阻断立项，若无冲突则原子创建案件、主办成员授权与 CLEAR 审查单。")
    add_bullet(doc, "（2）sp_allocate_payment()（高并发幂等收款核销）：",
               "采用 SECURITY INVOKER 权限边界，V010 强化为先对目标 fee_invoices 执行 SELECT ... FOR UPDATE 排他行锁，再通过查询受 RLS 保护的 cases 表继承保密墙权限，接着按 (firm_id, idempotency_key) 实现并发网络重试幂等返回；严格校验 paid_amount + p_amount <= total_amount（超额抛出 OVERPAYMENT_BLOCKED）；最后原子插入收款流水、核销明细并更新账单状态。")
    add_bullet(doc, "（3）sp_reverse_payment()（财务错账红字冲正）：",
               "校验 SET LOCAL 上下文与 cases RLS 可见性，锁定原收款流水与关联账单，校验原流水必须为 RECEIPT 类型且账单非 VOID，优先插入负金额 REVERSAL_RED_INK 流水（由部分唯一索引 uq_payment_ledger_single_reversal 严禁重复红冲）并校验余额不发生下溢，原子写入负向核销记录并回退账单已收金额与状态。")
    add_bullet(doc, "（4）hybrid_legal_search()（单引擎时态混合检索 RRF 函数）：",
               "采用 SECURITY INVOKER 严格继承 RLS；事务内开启 pgvector 0.8.7 的 hnsw.iterative_scan = strict_order 防强过滤过度过滤，并在 V008 中通过 authorized_cases / candidate_chunks MATERIALIZED + FULL OUTER JOIN 融合 GIN 全文与 HNSW 1024 维向量（RRF k=60）及 daterange 时态有效法条。")
    add_bullet(doc, "（5）sp_reset_demo_sandbox()（受控演练沙箱外科手术复原过程，V009/V010）：",
               "仅面向开发与答辩演练环境（受 LEXVAULT_DEMO_AUTH_ENABLED 开关管控），利用主键前缀过滤（NOT LIKE 'a000000%'）在单事务约 300 ms 内精准清理演练增量数据并恢复 S001 金标准与保密墙初始白名单，同时 100% 保留 84 万满载压测底库，保障多轮实机演示零污染。")

    add_h2(doc, "3.5 设计触发器")
    add_body(
        doc,
        "为满足《企业会计准则》对财务流水“仅可追加、严禁物理篡改与删除”的精细完整性约束，设计了前置行级触发器 trg_payment_ledger_immutable（绑定触发函数 fn_forbid_payment_ledger_mutation）。无论任何数据库账号（包括拥有建表权限的 lexvault_migrator）尝试对 payment_ledger 执行 UPDATE 或 DELETE，触发器均在变更落盘前强制抛出异常 AUDIT_VIOLATION (ERRCODE = 'P0001')，倒逼所有错账必须经由 sp_reverse_payment() 红冲留痕。"
    )

    add_h2(doc, "3.6 SQL代码实现")
    add_body(
        doc,
        "本节首先总结三类完整性约束与安全性设计体系，随后给出基于 PostgreSQL 17.12 的核心建表、视图、RLS、存储过程与触发器 SQL 源代码。"
    )
    add_bullet(doc, "（1）三类完整性约束实现：",
               "① 实体完整性：22 张表全部定义非空主键约束（UUID 主键与复合主键）；② 参照完整性：通过 REFERENCES 外键约束及 ON DELETE RESTRICT/CASCADE/SET NULL 严格守护父子记录一致性（例如 payment_ledger 与 invoice_allocations 采用 RESTRICT 严禁级联误删账目）；③ 用户自定义完整性：使用 CHECK 约束限制费率/工时为正、paid_amount <= total_amount、红冲金额必为负且 ref_ledger_id 非空；使用 btree_gist EXCLUDE 约束强制同一法条的 effective_period (daterange) 绝对不重叠；使用部分唯一索引 uq_payment_ledger_single_reversal 杜绝同笔收款二次红冲。")
    add_bullet(doc, "（2）多层次安全性设计：",
               "划分迁移管理员账号 lexvault_migrator 与运行期最小权限账号 lexvault_app（NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOBYPASSRLS）。业务服务仅允许使用 lexvault_app；V007 显式对 lexvault_app 执行 REVOKE UPDATE, DELETE ON payment_ledger, audit_trace_logs，并仅对 statutes/statute_versions/mv_firm_kpi_summary 授予只读 SELECT；9 张核心敏感表启用 ENABLE + FORCE ROW LEVEL SECURITY，采用 Fail-Closed 事务级 SET LOCAL 隔离机制。")

    add_code_block(
        doc,
        "代码清单 3.1 核心建表、时态排除约束与按月分区表 SQL（摘自 V003 / V004）",
        """-- 1. 文档切片与 BAAI/bge-m3 1024维多模检索表（启用 HNSW + GIN + 幂等唯一约束）
CREATE TABLE document_chunks (
    chunk_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id           UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id           UUID         NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    doc_id            UUID         NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    version_id        UUID         NOT NULL REFERENCES document_versions(version_id) ON DELETE CASCADE,
    is_latest_version BOOLEAN      NOT NULL DEFAULT true,
    page_no           INT          NOT NULL CHECK (page_no >= 1),
    para_index        INT          NOT NULL CHECK (para_index >= 1),
    raw_content       TEXT         NOT NULL,
    segmented_text    TEXT         NOT NULL,
    segmented_tsv     TSVECTOR     GENERATED ALWAYS AS (to_tsvector('simple', segmented_text)) STORED,
    embedding         vector(1024) NOT NULL,
    UNIQUE (version_id, page_no, para_index)
);
CREATE INDEX idx_chunks_embedding_hnsw ON document_chunks
    USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- 2. 法条时态版本表（btree_gist 排除约束：同法条生效区间绝对不可重叠）
CREATE TABLE statute_versions (
    statute_ver_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    statute_id       UUID         NOT NULL REFERENCES statutes(statute_id) ON DELETE CASCADE,
    version_tag      VARCHAR(40)  NOT NULL,
    article_no       VARCHAR(40)  NOT NULL,
    effective_period DATERANGE    NOT NULL,
    is_repealed      BOOLEAN      NOT NULL DEFAULT false,
    content          TEXT         NOT NULL,
    segmented_text   TEXT         NOT NULL,
    segmented_tsv    TSVECTOR     GENERATED ALWAYS AS (to_tsvector('simple', segmented_text)) STORED,
    embedding        vector(1024) NOT NULL,
    CONSTRAINT excl_statute_article_no_overlap
        EXCLUDE USING gist (statute_id WITH =, article_no WITH =, effective_period WITH &&)
);

-- 3. 按月 Range 分区审计与 AI 追踪表（14个按月分区 + DEFAULT + V008覆盖索引）
CREATE TABLE audit_trace_logs (
    log_id         UUID        NOT NULL DEFAULT gen_random_uuid(),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    firm_id        UUID        NOT NULL,
    lawyer_id      UUID,
    event_category VARCHAR(32) NOT NULL,
    sql_or_action  VARCHAR(160) NOT NULL,
    latency_ms     NUMERIC(10, 2) NOT NULL DEFAULT 0,
    PRIMARY KEY (log_id, created_at)
) PARTITION BY RANGE (created_at);
CREATE INDEX idx_audit_firm_time ON audit_trace_logs (firm_id, created_at DESC);""",
    )

    add_code_block(
        doc,
        "代码清单 3.2 子模式物化视图与内核级 FORCE RLS 防提权策略 SQL（摘自 V008 / V010）",
        """-- 1. 合伙人 KPI 无锁刷新物化视图（V010 修正 ba_agg 预聚合，支持 CONCURRENTLY 无锁刷新）
CREATE MATERIALIZED VIEW mv_firm_kpi_summary AS
SELECT l.firm_id, l.lawyer_id, l.full_name AS lawyer_name, l.department,
       COUNT(DISTINCT c.case_id) AS total_cases,
       COALESCE(ba_agg.total_contract, 0)::NUMERIC(14,2) AS total_contract_amount,
       COALESCE(inv.total_invoiced, 0)::NUMERIC(14,2) AS total_invoiced_amount,
       COALESCE(inv.total_paid, 0)::NUMERIC(14,2) AS total_paid_amount,
       CASE WHEN COALESCE(inv.total_invoiced,0)>0
            THEN ROUND((COALESCE(inv.total_paid,0)/inv.total_invoiced)*100, 2) ELSE 0.00
       END AS collection_rate_pct
FROM lawyers l
LEFT JOIN cases c ON c.lead_lawyer_id = l.lawyer_id
LEFT JOIN (
    SELECT c3.lead_lawyer_id, SUM(ba.contract_amount) AS total_contract
    FROM billing_agreements ba JOIN cases c3 ON c3.case_id = ba.case_id
    GROUP BY c3.lead_lawyer_id
) ba_agg ON ba_agg.lead_lawyer_id = l.lawyer_id
LEFT JOIN (
    SELECT c2.lead_lawyer_id,
           SUM(fi.total_amount) FILTER (WHERE fi.status <> 'VOID') AS total_invoiced,
           SUM(fi.paid_amount)  FILTER (WHERE fi.status <> 'VOID') AS total_paid
    FROM fee_invoices fi JOIN cases c2 ON c2.case_id = fi.case_id
    GROUP BY c2.lead_lawyer_id
) inv ON inv.lead_lawyer_id = l.lawyer_id
GROUP BY l.firm_id, l.lawyer_id, l.full_name, l.department,
         ba_agg.total_contract, inv.total_invoiced, inv.total_paid;
CREATE UNIQUE INDEX uq_mv_firm_kpi_summary ON mv_firm_kpi_summary (firm_id, lawyer_id);

-- 2. V008 内联 Semi-Join 与 V010 case_members 防自我提权 FORCE RLS 策略
CREATE POLICY rls_document_chunks_wall ON document_chunks FOR ALL
USING (
    firm_id = app_current_firm_id()
    AND EXISTS (SELECT 1 FROM case_members cm
                WHERE cm.case_id = document_chunks.case_id
                  AND cm.firm_id = app_current_firm_id()
                  AND cm.lawyer_id = app_current_lawyer_id())
);
CREATE POLICY rls_case_members_insert ON case_members FOR INSERT
WITH CHECK (firm_id = app_current_firm_id() AND app_can_manage_case_members(case_id));""",
    )

    add_code_block(
        doc,
        "代码清单 3.3 不可变财务触发器与 V010 加固版并发收款核销存储过程核心 SQL（摘自 V006 / V010）",
        """-- 1. 不可变财务流水触发器（禁止任何账号 UPDATE / DELETE）
CREATE OR REPLACE FUNCTION fn_forbid_payment_ledger_mutation() RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'AUDIT_VIOLATION: payment_ledger is append-only immutable. Use sp_reverse_payment().'
        USING ERRCODE = 'P0001';
END;
$$;
CREATE TRIGGER trg_payment_ledger_immutable
BEFORE UPDATE OR DELETE ON payment_ledger
FOR EACH ROW EXECUTE FUNCTION fn_forbid_payment_ledger_mutation();

-- 2. V010 加固版并发幂等收款核销（Fail-Closed + FOR UPDATE + cases RLS + Idempotency）
CREATE OR REPLACE FUNCTION sp_allocate_payment(
    p_firm_id UUID, p_invoice_id UUID, p_amount NUMERIC(14,2),
    p_idempotency_key VARCHAR, p_operator_id UUID, p_remark TEXT DEFAULT NULL
) RETURNS TABLE (ledger_id UUID, invoice_status VARCHAR, new_paid_amount NUMERIC(14,2), was_idempotent BOOLEAN)
LANGUAGE plpgsql AS $$
DECLARE v_existing UUID; v_inv RECORD; v_new_id UUID; v_paid NUMERIC(14,2); v_st VARCHAR(20);
BEGIN
    IF session_user = 'lexvault_app' AND (app_current_firm_id() IS NULL OR app_current_lawyer_id() IS NULL) THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Transaction-scoped SET LOCAL context required.' USING ERRCODE = '42501';
    END IF;
    SELECT * INTO v_inv FROM fee_invoices WHERE invoice_id = p_invoice_id AND firm_id = p_firm_id FOR UPDATE;
    IF NOT EXISTS (SELECT 1 FROM cases c WHERE c.case_id = v_inv.case_id) THEN
        RAISE EXCEPTION 'CASE_ACCESS_DENIED: Hidden by PostgreSQL RLS Chinese Wall.' USING ERRCODE = '42501';
    END IF;
    SELECT pl.ledger_id INTO v_existing FROM payment_ledger pl
    WHERE pl.firm_id = p_firm_id AND pl.idempotency_key = p_idempotency_key;
    IF v_existing IS NOT NULL THEN
        RETURN QUERY SELECT v_existing, v_inv.status, v_inv.paid_amount, true; RETURN;
    END IF;
    IF v_inv.paid_amount + p_amount > v_inv.total_amount THEN
        RAISE EXCEPTION 'OVERPAYMENT_BLOCKED: Remaining balance exceeded.' USING ERRCODE = 'P0001';
    END IF;
    INSERT INTO payment_ledger(firm_id, case_id, idempotency_key, entry_type, amount, remark, operator_id)
    VALUES (p_firm_id, v_inv.case_id, p_idempotency_key, 'RECEIPT', p_amount, p_remark, p_operator_id)
    RETURNING payment_ledger.ledger_id INTO v_new_id;
    INSERT INTO invoice_allocations(ledger_id, invoice_id, allocated_amount) VALUES (v_new_id, p_invoice_id, p_amount);
    v_paid := v_inv.paid_amount + p_amount;
    v_st := CASE WHEN v_paid = v_inv.total_amount THEN 'PAID' ELSE 'PARTIAL_PAID' END;
    UPDATE fee_invoices SET paid_amount = v_paid, status = v_st WHERE invoice_id = p_invoice_id;
    RETURN QUERY SELECT v_new_id, v_st, v_paid, false;
END;
$$;""",
    )

    # ==========================================================================
    # 第 4 章 系统概要设计
    # ==========================================================================
    add_h1(doc, "4 系统概要设计", page_break=True)

    add_h2(doc, "4.1 系统功能模块划分与总体架构")
    add_body(
        doc,
        "系统采用前后端分离与双微服务协同架构，前端以“品牌门面首页 → 企业级独立登录页 → 7 页低密度专注工作台”三层结构呈现，并配备全局可折叠的数据库遥测抽屉（Engine X-Ray）及右上角可控演练复原开关。7 大专注工作台分别对应：（1）股权穿透：客户/关联方建档、pg_trgm 模糊查重、@xyflow/react 股权穿透图谱与 3 跳递归冲突立项；（2）并发抢单：Java CyclicBarrier 双线程真实并发对立立项，验证 pg_advisory_xact_lock 咨询锁仲裁；（3）时态审理：不可变文书上传升版（Outbox → Redis Stream）、原文段落荧光定位与接入 DeepSeek-V4（deepseek-flash）的时态混合法律 RAG 流式对话；（4）AI 审批：4 步 PostgreSQL Checkpoint 办案审查 Agent 与 HITL 人工审批原子落库；（5）红冲财务：费率快照工时、应收账单防超核收款、不可变流水负向红冲与无锁物化视图 KPI 看板；（6）保密墙：一键切换三位核心律师发起 SQL/IDOR/Prompt 注入攻防验证、新增“承办律师授权管理（case_members 白名单动态增删）”子页以及按月分区审计流水；（7）系统评测：全景呈现 84 万满载库 4 组量化实验 ECharts 图表。系统功能模块结构如图 4.1 所示，总体技术架构与双服务严格写边界如图 4.2 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "sys_modules.png", "图4.1 律师事务所案件与收费台账管理系统功能模块结构图", width_cm=15.0)
    add_figure(doc, FIG_DIR / "fig1_system_architecture.png", "图4.2 LexVault 总体技术架构与 Java/Python 双服务写边界图", width_cm=15.2)

    add_h2(doc, "4.2 核心业务流程设计（UML 时序图）")
    add_body(
        doc,
        "为防止 AI 大模型幻觉直接篡改生产业务表并解决跨服务双写不一致问题，系统采用面向对象的职责分离设计：Java 核心服务（core-java）作为全部案件与账务主表的唯一写源（Source of Truth）；Python AI 服务（ai-python）仅负责异步消费 Redis Stream 生成文档切片与向量、执行受 RLS 约束的混合检索及写入待审提案表 ai_action_proposals。文书上传后的 Outbox 异步向量化、时态检索与 HITL 人工审批落库完整 UML 时序流程如图 4.3 所示。"
    )
    add_figure(doc, EXTRA_FIG_DIR / "uml_sequences.png", "图4.3 文书归档 Outbox 向量化、时态 Legal RAG 与 HITL 审批落库 UML 时序图", width_cm=15.2)

    # ==========================================================================
    # 第 5 章 系统详细设计
    # ==========================================================================
    add_h1(doc, "5 系统详细设计", page_break=True)

    add_h2(doc, "5.1 开发环境、编程语言及 DBMS 平台")
    add_body(
        doc,
        "本系统面向企业级生产标准构建，所采用的数据库管理系统（DBMS）、缓存消息队列、双后端微服务编程语言、前端框架及容器化运行环境配置如表 5.1 所示。"
    )
    add_table(
        doc,
        "表5.1 系统开发环境与核心技术栈配置表",
        ["层次", "技术选型与实测版本", "核心工程职责"],
        [
            ["DBMS 引擎", "PostgreSQL 17.12 (pgvector 0.8.7 / pg_trgm 1.6 / btree_gist 1.7)", "22表强事务、9表 FORCE RLS、1024维 HNSW、按月Range分区、PL/pgSQL、无锁MV"],
            ["缓存与队列", "Redis 7 (redis:7-alpine, 宿主机端口 16379, AOF持久化)", "Redis Stream (lexvault:doc_events) 异步消费组 + 两级 RLS 隔离语义缓存"],
            ["核心业务后端", "Java 21 + Spring Boot 3.4.3 + MyBatis 3 + HikariCP (8080/18080自适应)", "JWT鉴权、RlsDataSourceTransactionManager、利益冲突、不可变财务、Outbox Relay、HITL审批、回滚清理孤儿文件"],
            ["AI与大模型服务", "Python 3.12 + FastAPI + psycopg3 + jieba + PyMuPDF + DeepSeek-V4 (deepseek-flash, :8000)", "Outbox向量化Worker、时态混合Legal RAG、DeepSeek-V4流式与JSON Mode Agent、引文护栏、60题评测"],
            ["前端工作台", "React 19 + TypeScript 5.9 + Vite 6 + Tailwind v4 + React Flow + ECharts 5 (:5173)", "3层体验与7页专注工作台（含承办律师授权管理）、SSE流式交互、原文荧光高亮、Engine X-Ray遥测抽屉"],
            ["容器化运维", "Docker Desktop + Docker Compose v5 (PG shm_size: 2gb, 纯命名卷)", "一键编排隔离数据库与缓存，支撑 20 万 1024 维向量并行构建 HNSW 索引"],
        ],
        col_widths_cm=[2.6, 5.8, 6.8],
        font_pt=9.5,
    )

    add_h2(doc, "5.2 各子模块实现过程、校验反馈与界面设计")
    add_body(
        doc,
        "系统在前端与双后端均构建了严格的输入验证、二次操作确认与结构化结果反馈机制：（1）输入校验：前端采用 TypeScript 强类型表单校验（金额必大于 0、工时范围 0.25~24 小时、原被告主体不可相同、文件类型限定 PDF/DOCX/TXT/MD），后端使用 Jakarta Validation 与 Pydantic V2 二次校验并由数据库 CHECK/UNIQUE 约束最终兜底；（2）操作确认、实时遥测与可控演练复原：涉及不可逆红冲冲正、HITL 提案落库以及承办律师授权变更时，界面均提供清晰的状态反馈横幅，并通过 HTTP 响应头 X-Engine-Trace 与 SSE trace 事件将本次请求的真实 RLS 会话身份、SQL 路径及毫秒级耗时实时推送至底部 Engine X-Ray 抽屉；同时右上角账号菜单内置可控的“刷新自动复原演练数据”开关（调用 V009/V010 sp_reset_demo_sandbox() 保留 84 万压测库并复位演练基线）。以下图 5.1 至图 5.5 均为 LexVault 真实部署运行态（http://127.0.0.1:5173）的实景网页截图。"
    )
    add_figure(doc, UI_LIVE_DIR / "02_conflicts_graph.png", "图5.1 股权穿透与利益冲突雷达真实运行界面（React Flow 股权图谱 + pg_trgm 查重）", width_cm=14.4)
    add_figure(doc, UI_LIVE_DIR / "03_temporal_rag.png", "图5.2 时态审理台真实运行界面（卷宗原文定位 + DeepSeek-V4 时态混合 Legal RAG）", width_cm=14.4)
    add_figure(doc, UI_LIVE_DIR / "04_security_members_xray.png", "图5.3 保密墙「承办律师授权管理（case_members）」与底部 Engine X-Ray 遥测栏", width_cm=14.4)
    add_figure(doc, UI_LIVE_DIR / "05_security_rls_probe.png", "图5.4 保密墙红蓝攻防实测界面（李敏直攻绝密案 Project Falcon 返回 0 行空集）", width_cm=14.4)
    add_figure(doc, UI_LIVE_DIR / "06_finance_ledger.png", "图5.5 红冲财务台账真实运行界面（应收账单行锁核销、不可变流水与 KPI 看板）", width_cm=14.4)

    add_h2(doc, "5.3 核心数据库访问与安全上下文代码实现")
    add_body(
        doc,
        "在 HikariCP 连接池高并发复用环境下，若使用会话级 SET 注入 RLS 身份，连接归还后极易导致下一个无权用户继承前序律师权限。为此，Java 核心服务重写了 Spring DataSourceTransactionManager.doBegin()，确保每次事务开启瞬间原子执行事务级 set_config(..., true)（等价于 SET LOCAL），事务提交或回滚后由 PostgreSQL 内核自动销毁，代码见代码清单 5.1；Python AI 服务同样在 psycopg3 异步事务内注入 SET LOCAL 并执行 Citation Guardrail 引用白名单校验，杜绝大模型编造不存在的页码或法条。"
    )

    java_rls_code = read_excerpt("services/core-java/src/main/java/com/lexvault/core/config/RlsDataSourceTransactionManager.java", 26, 65)
    add_code_block(
        doc,
        "代码清单 5.1 Java 连接池零串号事务级 RLS 注入核心代码（RlsDataSourceTransactionManager.java）",
        java_rls_code,
    )

    add_code_block(
        doc,
        "代码清单 5.2 Python FastAPI 事务级 RLS 上下文与 Citation Guardrail 核心逻辑（摘自 db.py / rag_service.py）",
        """# 1. psycopg3 事务级 SET LOCAL 上下文管理器（事务结束自动清除，防连接池串号）
async with pool.connection() as conn:
    async with conn.transaction():
        await conn.execute(
            "SELECT set_config('app.current_firm_id', %s, true), "
            "       set_config('app.current_lawyer_id', %s, true), "
            "       set_config('app.current_role', %s, true)",
            (str(ctx.firm_id), str(ctx.lawyer_id), ctx.role),
        )
        # 禁用 Generic Plan 退化，锁死 HNSW / V008 Semi-Join 执行计划
        cur = await conn.execute(
            "SELECT * FROM hybrid_legal_search(%s, %s, %s::vector, %s, %s, %s)",
            (case_id, segmented_q, vec_literal, as_of_date, top_k, include_statutes),
            prepare=False,
        )
        hits = await cur.fetchall()

# 2. Citation Guardrail 防幻觉引用守卫：仅放行真实存在于本次 PG 检索结果白名单中的角标
valid_labels = {h["citation_label"] for h in hits}
grounded_citations = [c for c in extracted_citations if c in valid_labels]""",
    )

    # ==========================================================================
    # 第 6 章 系统测试
    # ==========================================================================
    add_h1(doc, "6 系统测试", page_break=True)

    add_h2(doc, "6.1 数据库内核与双服务功能测试（L1 / L2 测试用例表）")
    add_body(
        doc,
        "按照企业级测试金字塔规范，在真实 PostgreSQL 17.12 + Redis 7 环境下构建了 23 项自动化功能与安全回归测试用例（包含 L1 数据库内核 pytest 11 项、L2 Java Spring Boot 集成测试 6 项、L2 Python FastAPI 测试 6 项）及前端 TypeScript 严格构建校验与 12 项上线预检（demo_preflight.py）。全部测试用例与实机预检均 100% 通过，具体测试数据与结果如表 6.1 所示。"
    )

    add_table(
        doc,
        "表6.1 系统核心功能与数据库内核自动化测试用例及实测结果表（23/23 全绿）",
        ["用例编号", "测试模块", "测试输入数据与场景", "预期结果", "实测结果"],
        [
            ["L1-T01", "模式与最小权限", "核验 22 表、4 扩展及 lexvault_app 角色属性", "22 表完整；rolsuper=f, rolbypassrls=f", "PASS (通过)"],
            ["L1-T02", "RLS Fail-Closed", "lexvault_app 不注入 SET LOCAL 查 cases/chunks", "引擎层默认拒绝，均返回 0 行", "PASS (0行)"],
            ["L1-T03", "RLS 保密墙隔离", "张伟/李敏/王合规分别无 WHERE 查全库切片", "张伟见3.85亿元；李敏与风控官绝密0泄露", "PASS (0泄露)"],
            ["L1-T04", "连接池复用隔离", "单条物理连接跨3事务交替切张伟→空→李敏", "事务2与事务3均 0 行泄露", "PASS (0串号)"],
            ["L1-T05", "时态排除约束", "向《公司法》47条插入重叠区间[2025,2026)", "btree_gist 抛出 ExclusionViolation(23P01)", "PASS (精准拦截)"],
            ["L1-T06", "递归冲突与脱敏", "2跳子公司冲突 / 命中绝密案 / 循环持股图", "前两项阻断且绝密标题脱敏；环路安全终止", "PASS (通过)"],
            ["L1-T07", "并发立项咨询锁", "2线程 Barrier 同步发起甲诉乙与乙诉甲立项", "精确 1 笔 CLEAR + 1 笔 CONFLICT_BLOCKED", "PASS (0穿透)"],
            ["L1-T08", "核销与红冲不变", "10万账单并发两笔7万核销+幂等重放+删改+二次红冲", "1成功1超核拦截；删改报错；二次红冲唯一拦截", "PASS (通过)"],
            ["L1-T09", "时态混合检索", "基准日切 2023-05-01 vs 2025-05-01 + 李敏越权查", "精准切换2018/2023公司法；李敏查绝密返[]", "PASS (通过)"],
            ["L1-T10", "分区与无锁MV", "EXPLAIN单月审计日志 + REFRESH MV CONCURRENTLY", "仅扫 audit_trace_logs_2026_12；MV刷新成功", "PASS (通过)"],
            ["L1-T11", "V010 安全加固", "李敏自插 case_members / 无上下文调过程 / 越权核销绝密账单 / MV合同额核对", "三类越权均抛 42501 拦截；MV合同总额精确吻合", "PASS (全拦/零误差)"],
            ["L2-J01~J06", "Java 核心服务", "JWT鉴权、HikariCP并发RLS、冲突抢单、Outbox上传、财务红冲、HITL审批落库", "6/6 SpringBootTest 全绿，X-Engine-Trace透传完整", "PASS (6/6, 9.1s)"],
            ["L2-P01~P06", "Python AI 服务", "健康检查、连接池RLS压测、Stream幂等解析PDF/DOCX、时态SSE+Guardrail、语义缓存、Agent", "6/6 pytest-asyncio 全绿，DeepSeek-V4流式与JSON畅通", "PASS (6/6, 2.2s)"],
            ["L2-FE01", "前端与全栈预检", "执行 tsc --noEmit && vite build (2,239 模块) + demo_preflight.py 12项体检", "0 TypeScript 报错，12/12 实机预检全绿", "PASS (12/12)"],
        ],
        col_widths_cm=[1.7, 2.5, 4.5, 4.1, 2.4],
        font_pt=8.8,
    )

    add_h2(doc, "6.2 大规模性能、并发、RAG 质量与安全红蓝测试（84 万满载库）")
    add_body(
        doc,
        "为验证系统支撑真实企业业务量与高并发访问的能力，编写 benchmarks/seed_scale_data.py 通过 PostgreSQL BINARY COPY 与库内 generate_series 在 84.76 秒内灌入约 84 万条记录（5,009 客户、12,003 股权边含 10 组循环环路、10,002 案件、80,002+ 工时与借贷绝对守恒的财务流水、200,002 条 1024 维文档切片及 500,002 条跨 12 个月审计日志），并执行 4 组完整量化实验："
    )

    # 实验 1
    add_h3(doc, "6.2.1 实验 1：20 万向量 HNSW 调优、50 万分区裁剪与 V008 慢查询实战优化")
    add_body(
        doc,
        "在 200,002 条 1024 维向量上使用 EXPLAIN (ANALYZE, BUFFERS) 对比 Exact 精确扫描、IVFFlat 与 HNSW 参数曲线（表 6.2、图 6.1），同时验证 50 万按月审计日志分区裁剪与核心 OLTP 索引收益（图 6.2）。实验表明：HNSW（m=16, ef_construction=64, ef_search=64）将 P95 延迟从 571.46 ms 压降至 5.91 ms（96.69 倍加速），缓冲页 I/O 从 906,841 块锐减至 1,213 块（-99.87%）；50 万审计日志开启按月分区裁剪后单月 I/O 块从 10,645 降至 936（-91.21%）；无锁物化视图将合伙人 KPI 查询从 49.85 ms 降至 0.36 ms（138.5 倍）。"
    )
    add_body(
        doc,
        "更关键的是，满载压测暴露了两处真实内核慢查询：① hybrid_legal_search() 因 V005 RLS 封装函数阻断 Semi-Join 下推及外层全表 LEFT JOIN 导致耗时飙升至 844.70 ms；② 50 万审计日志无类别首页 Top-40 查询耗时 61.14 ms。通过落盘迁移脚本 V008__sprint5_scale_perf_tuning.sql（将 6 张核心表 RLS 策略内联为显式 EXISTS 解锁索引 Semi-Join、重构混合检索 CTE 为物化精准候选集 + FULL OUTER JOIN，并新增分区覆盖索引 idx_audit_firm_time），最终实现混合检索 844.70 ms → 3.89 ms（217 倍加速）、审计分页 61.14 ms → 0.268 ms（228 倍加速，仅读 54 缓冲页），如图 6.3 所示。"
    )

    add_table(
        doc,
        "表6.2 实验 1：20 万条 1024 维文档切片向量检索索引性能与召回率对比表",
        ["检索方案（200,002 条 Top-10）", "参数配置", "Recall@10", "Avg(ms)", "P95(ms)", "P99(ms)", "索引体积", "相对 Exact 加速比"],
        [
            ["Exact 全表并行精确扫描", "Seq Scan (基线)", "100.0%", "438.58", "571.46", "586.09", "0 MB", "1.00x"],
            ["HNSW (ef_search=20)", "m=16, ef_c=64", "73.6%", "5.07", "6.84", "6.98", "1,562.5 MB", "83.55x"],
            ["HNSW (ef_search=40)", "m=16, ef_c=64", "82.8%", "4.48", "6.46", "8.00", "1,562.5 MB", "88.46x"],
            ["HNSW (ef_search=64·推荐)", "m=16, ef_c=64", "83.2%", "4.11", "5.91", "6.13", "1,562.5 MB", "96.69x"],
            ["HNSW (ef_search=128)", "m=16, ef_c=64", "87.6%", "6.09", "8.87", "13.01", "1,562.5 MB", "64.43x"],
            ["IVFFlat (probes=10)", "lists=400", "100.0%", "27.51", "48.16", "118.55", "1,565.6 MB", "11.87x"],
        ],
        col_widths_cm=[3.6, 2.3, 1.5, 1.4, 1.4, 1.4, 1.8, 1.8],
        font_pt=8.8,
    )
    add_figure(doc, FIG_DIR / "fig3_exp1_vector_hnsw.png", "图6.1 实验 1A：20 万条 1024 维向量索引 Recall@10 与 P95 延迟对比图", width_cm=14.6)
    add_figure(doc, FIG_DIR / "fig4_exp1_partition_oltp.png", "图6.2 实验 1B/1C：50 万按月分区裁剪 I/O 与 OLTP/物化视图性能图", width_cm=14.6)
    add_figure(doc, FIG_DIR / "fig5_v008_perf_tuning.png", "图6.3 V008 满载慢查询诊断与 EXPLAIN ANALYZE 调优前后对比图", width_cm=14.6)

    # 实验 2
    add_h3(doc, "6.2.2 实验 2：20 万满载库 60 题时态法律 RAG 质量与 Redis 语义缓存评测")
    add_body(
        doc,
        "构建涵盖 20 题精确法条、20 题口语纠纷语义、10 题新旧《公司法》时态切换及 10 题跨案越权攻击的 60 题评测集（benchmarks/eval_dataset_60.jsonl），在 20 万满载库 + FORCE RLS 环境下定量评测 4 种检索策略（表 6.3、图 6.4）。说明：系统编码器抽象原生支持本地/API 零改切换 BAAI/bge-m3（1024 维），离线零外网回归基准默认启用确定性 1024 维混合语义编码器（hash_semantic_1024：768 维 jieba 词/双字哈希 + 256 维法律概念子空间）确保全链路 100% 可复现。结果显示：生产默认策略 hybrid_rrf_rerank 在口语纠纷题上较纯全文检索（5.0%）提升至 95.0%，整体 Recall@5 达 98.0%、MRR 0.9217、时态准确率 100%、越权拦截 100%，P95 仅 9.34 ms；叠加两级 RLS 隔离 Redis 语义缓存后，高频精确命中延迟由 140.20 ms 降至 0.79 ms（177 倍加速，Token 消耗降幅 100%）。"
    )
    add_table(
        doc,
        "表6.3 实验 2：20 万满载库 60 题法律 RAG 检索策略对比与语义缓存实测表",
        ["检索策略（20万库 + FORCE RLS）", "Recall@5", "MRR", "口语纠纷R@5", "时态准确率", "越权拦截率", "Avg(ms)", "P95(ms)"],
        [
            ["fts_only (纯 GIN 全文)", "50.0%", "0.4900", "5.0%", "40.0%", "100% (0泄露)", "207.31", "280.87"],
            ["vector_only (纯 HNSW 向量)", "98.0%", "0.9367", "95.0%", "100.0%", "100% (0泄露)", "73.29", "107.61"],
            ["hybrid_rrf (V008 单SQL RRF)", "98.0%", "0.8323", "95.0%", "100.0%", "100% (0泄露)", "3.89", "5.18"],
            ["hybrid_rrf_rerank (生产默认)", "98.0%", "0.9217", "95.0%", "100.0%", "100% (0泄露)", "7.98", "9.34"],
        ],
        col_widths_cm=[4.2, 1.5, 1.4, 1.8, 1.6, 1.9, 1.4, 1.4],
        font_pt=8.8,
    )
    add_figure(doc, FIG_DIR / "fig6_exp2_rag_eval.png", "图6.4 实验 2：60 题时态法律 RAG 质量与 Redis 语义缓存对比图", width_cm=14.6)

    # 实验 3 与实验 4
    add_h3(doc, "6.2.3 实验 3 & 实验 4：100 并发锁压测与 95 次 RLS 红蓝安全攻防")
    add_body(
        doc,
        "实验 3 采用 asyncio.Barrier 精准同步 50 与 100 并发协程冲击利益冲突立项与单张 10 万元账单并发核销（表 6.4、图 6.5）：无锁对照组在 50 并发下出现 25 对严重对立脏案，核销账实差额高达 ¥1,225,000；启用 pg_advisory_xact_lock 与 FOR UPDATE + 幂等键后，100 并发下对立脏案严格为 0，全库 15,001 张账单借贷守恒差额 ¥0.00。实验 4 在 20 万满载库上对漏写 WHERE 全表扫描、8 张敏感表 IDOR 直攻、10 轮跨案 Prompt 注入及 100 并发挤压复用 5 条物理连接池开展自动化红蓝对抗（图 6.6）：累计 95 次越权探针实现 0 行泄露、0 串号、100% 内核阻断。"
    )
    add_table(
        doc,
        "表6.4 实验 3 & 实验 4：高并发一致性压测与 RLS 红蓝安全攻防汇总表",
        ["实验场景", "并发/探针规模", "对照组（无锁/无RLS）", "本系统保护机制", "本系统实测结果"],
        [
            ["冲突立项并发压测", "50 / 100 并发", "25 对立脏案（穿透率100%）", "有序对 pg_advisory_xact_lock", "同侧放行50·对立侧拦截50 · 0对立脏案"],
            ["收款核销并发压测", "50 / 100 并发 + 10幂等", "超核差额 ¥1,225,000", "FOR UPDATE + 幂等键 + 触发器", "精确成功4笔 · 15,001账单 ¥0差额"],
            ["RLS 越权红蓝回放", "95 次跨表/Prompt探针", "全表/绝密案 3.85亿元暴露", "lexvault_app + 9表 FORCE RLS", "0行泄露 · 100%内核拦截"],
            ["连接池极限复用", "100并发挤压5物理连接", "会话级SET存在串号风险", "事务级 SET LOCAL 自动销毁", "0串号 · 0合法误杀 (278.18ms)"],
        ],
        col_widths_cm=[2.8, 2.7, 3.2, 3.5, 3.0],
        font_pt=8.8,
    )
    add_figure(doc, FIG_DIR / "fig7_exp3_concurrency.png", "图6.5 实验 3：50/100 真并发冲突立项与收款核销对照组实测图", width_cm=14.6)
    add_figure(doc, FIG_DIR / "fig8_exp4_rls_security.png", "图6.6 实验 4：20 万规模 RLS 法律防火墙 95 次红蓝攻防与连接池压测图", width_cm=14.6)

    # ==========================================================================
    # 第 7 章 心得体会
    # ==========================================================================
    add_h1(doc, "7 心得体会", page_break=True)
    add_body(
        doc,
        "通过本次《数据库应用系统》课程设计的全周期工程实践，我完成了从“仅了解基础 SQL 与单机 CRUD”到“能够驾驭 PostgreSQL 17 多模内核、高并发事务隔离与 AI 工程安全落地的准企业级全栈架构师”的关键跃迁，主要收获与反思总结如下："
    )
    add_bullet(
        doc,
        "（1）工程中遇到的核心技术难题与解决收获：",
        "在从几百条演示数据迈向 84 万满载基准库并完成交付前深度安全审计的过程中，遇到了 5 个极具真实工业价值的底层难题并逐一攻克：① 连接池复用下的 RLS 串号风险——通过重写 Spring RlsDataSourceTransactionManager.doBegin() 并在事务内强制执行 set_config(..., true)（SET LOCAL），在 100 并发挤压 5 条连接池的极限测试中实现 0 串号；② Docker 默认 64MB 共享内存导致 20 万 1024 维 HNSW 并行建索引触发 DiskFull——通过配置 shm_size: 2gb 在 41.25 秒内平稳建成 1,563 MB 索引；③ psycopg3 自动切换 PostgreSQL Generic Plan 导致向量检索从 6.67 ms 退化为 400 ms+ 顺序扫描——通过显式禁用自动 Generic Plan（prepare=False）锁死索引扫描；④ 满载压测中混合检索飙升至 844.70 ms——借助 EXPLAIN (ANALYZE, BUFFERS) 定位不透明 RLS 封装函数阻断 Semi-Join 的根因，落盘 V008 迁移脚本将延迟压降至 3.89 ms（217 倍提速）；⑤ 交付前红队代码审计发现 case_members 写策略可能被自我提权以及物化视图 SUM(DISTINCT) 误去重相同合同额——落盘 V010 安全加固迁移彻底封堵漏洞，同时成功接通 DeepSeek-V4（deepseek-flash）流式 RAG 与 JSON Mode 办案审查 Agent。"
    )
    add_bullet(
        doc,
        "（2）对数据库课程理论与企业级工程的深刻认识：",
        "亲身验证了规范化理论（3NF）与受控反范式（费率快照、RLS 冗余键）之间并非教条对立，而是围绕业务合规与 I/O 性能的严谨权衡；深刻体会到把核心合规红线（法条不重叠、账务不可篡改、涉密隔离）下沉到数据库内核层，比单纯在应用代码里堆砌 if-else 校验可靠得多。"
    )
    add_bullet(
        doc,
        "（3）当前系统存在的不足与后续改进方向：",
        "客观来看，系统仍有三处可进一步演进的空间：① 受限于开发机离线无外网环境，实验 2 离线基准默认跑在 1024 维确定性混合语义编码器（hash_semantic_1024）上，后续在具备 GPU 或联网环境时将加载完整本地 BAAI/bge-m3 神经权重并引入 Cross-Encoder 重排进一步提升开放域泛化能力；② 当前仅支持单节点 PostgreSQL 容器部署，超千万级多律所 SaaS 场景下需引入按 firm_id 的二级分区、流复制读写分离以及 pgvector halfvec（FP16 量化减半内存）；③ 扫描版图片型 PDF 卷宗目前依赖文本型提取，后续可在 Python Worker 中接入开源 OCR（如 PaddleOCR/MinerU）节点。"
    )

    # ==========================================================================
    # 第 8 章 参考文献
    # ==========================================================================
    add_h1(doc, "8 参考文献", page_break=False)
    refs = [
        "[1] 王珊，萨师煊. 数据库系统概论[M]. 第6版. 北京：高等教育出版社，2023.",
        "[2] 董旭阳 著. SQL编程思想：基于 5 种主流数据库代码实现[M]. 北京：电子工业出版社，2021.",
        "[3] 钱进 著. 数据库设计与开发[M]. 北京：科学出版社，2016.",
        "[4] 李唯唯 著. 数据库原理及应用[M]. 北京：清华大学出版社，2020.",
        "[5] PostgreSQL Global Development Group. PostgreSQL 17 Documentation: Row Security Policies, Partitioning, and GiST Indexes[EB/OL]. https://www.postgresql.org/docs/17/, 2025.",
        "[6] Kane A. pgvector: Open-source vector similarity search for Postgres (v0.8 HNSW & Iterative Index Scans)[EB/OL]. https://github.com/pgvector/pgvector, 2025.",
        "[7] Cormack G V, Clarke C L A, Buettcher S. Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods[C]//Proceedings of SIGIR. ACM, 2009: 758-759.",
        "[8] Chen J, Xiao S, Zhang P, et al. BGE M3-Embedding: Multi-Lingual, Multi-Functionality, Multi-Granularity Text Embeddings Through Self-Knowledge Distillation[J]. arXiv preprint arXiv:2402.03216, 2024.",
        "[9] 全国人民代表大会常务委员会. 中华人民共和国公司法（2023年修订）[Z]. 北京：中国法制出版社，2024.",
        "[10] 全国人民代表大会常务委员会. 中华人民共和国数据安全法[Z]. 北京：中国法制出版社，2021.",
    ]
    for ref in refs:
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.line_spacing = 1.5
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(2)
        p.paragraph_format.left_indent = Pt(21)
        p.paragraph_format.first_line_indent = Pt(-21)
        r = p.add_run(ref)
        set_run_font(r, cn_font="宋体", en_font="Times New Roman", size_pt=10.5, bold=False)

    doc.save(str(OUT_DOCX))
    print(f"Successfully generated official template-compliant report: {OUT_DOCX}")


if __name__ == "__main__":
    build_report()
