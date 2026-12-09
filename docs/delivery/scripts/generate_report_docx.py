#!/usr/bin/env python3
"""Compile the LexVault Course Design Manual Markdown + auto-exported Data Dictionary
into a publication-grade formal Word (.docx) document with embedded 300-DPI figures.
"""
from __future__ import annotations

import re
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn, nsdecls

ROOT = Path(__file__).resolve().parents[3]
DELIVERY_DIR = ROOT / "docs" / "delivery"
MD_PATH = DELIVERY_DIR / "LexVault_数据库应用系统课程设计说明书.md"
DICT_PATH = ROOT / "docs" / "05_数据库数据字典_自动导出.md"
OUT_DOCX = DELIVERY_DIR / "LexVault_数据库应用系统课程设计说明书.docx"

NAVY_HEX = "0F1D32"
STEEL_HEX = "1E3A5F"
GOLD_HEX = "B58428"
LIGHT_BG_HEX = "F8FAFC"
CODE_BG_HEX = "F1F5F9"
BORDER_HEX = "CBD5E1"

NAVY_RGB = RGBColor(0x0F, 0x1D, 0x32)
STEEL_RGB = RGBColor(0x1E, 0x3A, 0x5F)
GOLD_RGB = RGBColor(0xB5, 0x84, 0x28)
TEXT_RGB = RGBColor(0x1E, 0x29, 0x3B)
MUTED_RGB = RGBColor(0x64, 0x74, 0x8B)


def set_cell_shading(cell, fill_hex: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tc_pr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = OxmlElement("w:tcMar")
    for side, val in [("top", top), ("bottom", bottom), ("left", left), ("right", right)]:
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tc_mar.append(node)
    tc_pr.append(tc_mar)


def set_table_borders(table, border_color=BORDER_HEX):
    tbl_pr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="6" w:space="0" w:color="{NAVY_HEX}"/>'
        f'<w:bottom w:val="single" w:sz="6" w:space="0" w:color="{NAVY_HEX}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_color}"/>'
        f'<w:left w:val="none"/>'
        f'<w:right w:val="none"/>'
        f'<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        f'</w:tblBorders>'
    )
    tbl_pr.append(borders)


def set_run_font(run, font_name="Microsoft YaHei", size_pt=10.5, bold=False, color=TEXT_RGB, italic=False):
    run.font.name = font_name
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font_name)
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.italic = italic
    if color is not None:
        run.font.color.rgb = color


def add_inline_formatted_runs(p, text: str, base_size=10.0, base_color=TEXT_RGB, base_bold=False):
    """Parse lightweight inline Markdown (**bold**, `code`) into styled Word runs."""
    # Clean basic LaTeX inline symbols for readable Word prose
    text = text.replace(r"\mathcal{N}(0,\sigma^2 I)", "N(0, σ²I)")
    text = text.replace(r"\sigma\in[0.02,0.08]", "σ ∈ [0.02, 0.08]")
    text = text.replace(r"\text{RRF}(d) = \frac{1}{60 + r_{\text{fts}}(d)} + \frac{1}{60 + r_{\text{vec}}(d)}",
                        "RRF(d) = 1/(60 + r_fts(d)) + 1/(60 + r_vec(d))")
    text = text.replace(r"O(\log N)", "O(log N)")
    text = text.replace("$", "")
    text = text.replace("<br/>", "\n").replace("<br>", "\n")

    token_re = re.compile(r"(\*\*.*?\*\*|`[^`]+`)")
    pos = 0
    for m in token_re.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            set_run_font(r, "Microsoft YaHei", base_size, bold=base_bold, color=base_color)
        tok = m.group(0)
        if tok.startswith("**") and tok.endswith("**"):
            r = p.add_run(tok[2:-2])
            set_run_font(r, "Microsoft YaHei", base_size, bold=True, color=base_color)
        elif tok.startswith("`") and tok.endswith("`"):
            r = p.add_run(tok[1:-1])
            set_run_font(r, "Consolas", max(base_size - 0.8, 8.0), bold=base_bold, color=STEEL_RGB)
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        set_run_font(r, "Microsoft YaHei", base_size, bold=base_bold, color=base_color)


def add_page_number_field(paragraph):
    run = paragraph.add_run("第 ")
    set_run_font(run, "Microsoft YaHei", 8.5, color=MUTED_RGB)
    fld1 = OxmlElement("w:fldSimple")
    fld1.set(qn("w:instr"), "PAGE")
    paragraph._p.append(fld1)
    run2 = paragraph.add_run(" 页 / 共 ")
    set_run_font(run2, "Microsoft YaHei", 8.5, color=MUTED_RGB)
    fld2 = OxmlElement("w:fldSimple")
    fld2.set(qn("w:instr"), "NUMPAGES")
    paragraph._p.append(fld2)
    run3 = paragraph.add_run(" 页")
    set_run_font(run3, "Microsoft YaHei", 8.5, color=MUTED_RGB)


def build_cover_page(doc: Document):
    # Top accent bar via single-cell shaded table
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = banner.cell(0, 0)
    cell.width = Inches(6.5)
    set_cell_shading(cell, NAVY_HEX)
    set_cell_margins(cell, top=180, bottom=180, left=220, right=220)
    bp = cell.paragraphs[0]
    bp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = bp.add_run("《数据库应用系统课程设计》正式交付报告")
    set_run_font(r, "Microsoft YaHei", 13, bold=True, color=RGBColor(0xFD, 0xE6, 0x8A))

    for _ in range(3):
        doc.add_paragraph()

    t1 = doc.add_paragraph()
    t1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r1 = t1.add_run("课程设计说明书")
    set_run_font(r1, "Microsoft YaHei", 28, bold=True, color=NAVY_RGB)

    t2 = doc.add_paragraph()
    t2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t2.paragraph_format.space_before = Pt(14)
    r2 = t2.add_run("面向星辰律师事务所的智能案件协作、\n合规台账与法律 RAG 审理系统（LexVault）")
    set_run_font(r2, "Microsoft YaHei", 16, bold=True, color=STEEL_RGB)

    t3 = doc.add_paragraph()
    t3.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t3.paragraph_format.space_before = Pt(10)
    r3 = t3.add_run("PostgreSQL 17 多模一体化引擎 · 内核级 FORCE RLS 法律防火墙 · 时态混合检索 · HITL Agent")
    set_run_font(r3, "Microsoft YaHei", 10.5, bold=False, color=GOLD_RGB)

    for _ in range(3):
        doc.add_paragraph()

    meta_rows = [
        ("课程名称", "数据库应用系统课程设计"),
        ("依托校企选题", "#47 律师事务所案件与收费台账管理系统（AI-Native 深度升维重构版）"),
        ("项目代号 / 基线", "LexVault  |  v1.0-defense（Sprint 1 ~ Sprint 6 全周期验收版）"),
        ("核心数据库引擎", "PostgreSQL 17.12（pgvector 0.8.7 / RLS / btree_gist / pg_trgm / 分区 / 物化视图）"),
        ("全栈技术栈", "Spring Boot 3.4 + MyBatis / FastAPI + psycopg3 / Redis 7 / React 19 + TS"),
        ("量化压测规模", "10,002 案件 · 80,002+ 财务工时 · 200,002 向量切片 · 500,002 分区审计日志"),
        ("交付日期", "2026 年 12 月 9 日"),
    ]
    tbl = doc.add_table(rows=len(meta_rows), cols=2)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)
    for idx, (k, v) in enumerate(meta_rows):
        row = tbl.rows[idx]
        c0, c1 = row.cells[0], row.cells[1]
        c0.width = Inches(1.8)
        c1.width = Inches(4.6)
        set_cell_shading(c0, "EEF2F6")
        set_cell_shading(c1, "FFFFFF" if idx % 2 == 0 else LIGHT_BG_HEX)
        set_cell_margins(c0, 90, 90, 120, 120)
        set_cell_margins(c1, 90, 90, 120, 120)
        p0 = c0.paragraphs[0]
        p0.alignment = WD_ALIGN_PARAGRAPH.LEFT
        rk = p0.add_run(k)
        set_run_font(rk, "Microsoft YaHei", 10, bold=True, color=NAVY_RGB)
        p1 = c1.paragraphs[0]
        rv = p1.add_run(v)
        set_run_font(rv, "Microsoft YaHei", 9.8, bold=False, color=TEXT_RGB)

    doc.add_page_break()


def add_styled_table(doc: Document, headers: list[str], rows: list[list[str]], compact=False):
    if not headers:
        return
    cols = len(headers)
    tbl = doc.add_table(rows=len(rows) + 1, cols=cols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Repeat header row on page breaks
    tr_pr = tbl.rows[0]._tr.get_or_add_trPr()
    tr_pr.append(OxmlElement("w:tblHeader"))

    fsize = 8.2 if (compact or cols >= 6) else 8.8
    pad_v = 50 if compact else 70
    pad_h = 70 if compact else 90

    for j, htext in enumerate(headers):
        cell = tbl.rows[0].cells[j]
        set_cell_shading(cell, NAVY_HEX)
        set_cell_margins(cell, pad_v, pad_v, pad_h, pad_h)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        add_inline_formatted_runs(p, htext, base_size=fsize, base_color=RGBColor(0xFF, 0xFF, 0xFF), base_bold=True)

    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        bg = "FFFFFF" if i % 2 == 0 else LIGHT_BG_HEX
        for j in range(cols):
            val = rdata[j] if j < len(rdata) else ""
            cell = row.cells[j]
            set_cell_shading(cell, bg)
            set_cell_margins(cell, pad_v, pad_v, pad_h, pad_h)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_before = Pt(1)
            p.paragraph_format.space_after = Pt(1)
            add_inline_formatted_runs(p, val, base_size=fsize, base_color=TEXT_RGB)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(4)


def add_code_block(doc: Document, code_lines: list[str], lang: str = ""):
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    cell.width = Inches(6.4)
    set_cell_shading(cell, CODE_BG_HEX)
    set_cell_margins(cell, 90, 90, 140, 120)
    tc_pr = cell._tc.get_or_add_tcPr()
    borders = parse_xml(
        f'<w:tcBorders {nsdecls("w")}>'
        f'<w:left w:val="single" w:sz="18" w:space="0" w:color="{STEEL_HEX}"/>'
        f'<w:top w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>'
        f'<w:right w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>'
        f'<w:bottom w:val="single" w:sz="4" w:space="0" w:color="{BORDER_HEX}"/>'
        f'</w:tcBorders>'
    )
    tc_pr.append(borders)
    p = cell.paragraphs[0]
    p.paragraph_format.line_spacing = 1.12
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    if lang:
        rl = p.add_run(f"[{lang.upper()}]\n")
        set_run_font(rl, "Consolas", 7.5, bold=True, color=GOLD_RGB)
    r = p.add_run("\n".join(code_lines))
    set_run_font(r, "Consolas", 8.2, bold=False, color=NAVY_RGB)

    sp = doc.add_paragraph()
    sp.paragraph_format.space_before = Pt(0)
    sp.paragraph_format.space_after = Pt(4)


def add_heading_custom(doc: Document, text: str, level: int):
    p = doc.add_paragraph()
    if level == 1:
        p.paragraph_format.space_before = Pt(14)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.keep_with_next = True
        # Add bottom border accent on H1
        pPr = p._p.get_or_add_pPr()
        pbdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{NAVY_HEX}"/></w:pBdr>')
        pPr.append(pbdr)
        r = p.add_run(text)
        set_run_font(r, "Microsoft YaHei", 15, bold=True, color=NAVY_RGB)
    elif level == 2:
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        set_run_font(r, "Microsoft YaHei", 12.2, bold=True, color=STEEL_RGB)
    else:
        p.paragraph_format.space_before = Pt(7)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(text)
        set_run_font(r, "Microsoft YaHei", 10.8, bold=True, color=NAVY_RGB)


def render_markdown_to_doc(doc: Document, md_text: str, base_dir: Path, compact_tables=False, skip_title_block=True):
    lines = md_text.splitlines()
    i = 0
    n = len(lines)

    if skip_title_block:
        # Skip until first "## 摘要"
        while i < n and not lines[i].startswith("## 摘要"):
            i += 1

    in_code = False
    code_lang = ""
    code_buf: list[str] = []

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Code block fence
        if stripped.startswith("```"):
            if not in_code:
                in_code = True
                code_lang = stripped[3:].strip()
                code_buf = []
            else:
                in_code = False
                if code_lang.lower() != "mermaid":
                    add_code_block(doc, code_buf, code_lang)
                code_buf = []
                code_lang = ""
            i += 1
            continue

        if in_code:
            code_buf.append(line)
            i += 1
            continue

        # Skip horizontal rules and blank lines
        if not stripped or stripped == "---":
            i += 1
            continue

        # Image syntax: ![caption](relative_path)
        img_m = re.match(r"^!\[(.*?)\]\((.*?)\)$", stripped)
        if img_m:
            caption, rel_path = img_m.group(1), img_m.group(2)
            img_path = (base_dir / rel_path).resolve()
            if img_path.exists():
                p_img = doc.add_paragraph()
                p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_img.paragraph_format.space_before = Pt(6)
                p_img.paragraph_format.space_after = Pt(2)
                p_img.paragraph_format.keep_with_next = True
                run_img = p_img.add_run()
                run_img.add_picture(str(img_path), width=Inches(6.25))

                p_cap = doc.add_paragraph()
                p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p_cap.paragraph_format.space_before = Pt(2)
                p_cap.paragraph_format.space_after = Pt(8)
                rc = p_cap.add_run(caption)
                set_run_font(rc, "Microsoft YaHei", 8.8, bold=True, color=MUTED_RGB)
            i += 1
            continue

        # Headings
        if stripped.startswith("## "):
            title = stripped[3:].strip()
            if title.startswith("第 ") or title.startswith("附录 "):
                doc.add_page_break()
            add_heading_custom(doc, title, 1)
            i += 1
            continue
        if stripped.startswith("### "):
            add_heading_custom(doc, stripped[4:].strip(), 2)
            i += 1
            continue
        if stripped.startswith("#### "):
            add_heading_custom(doc, stripped[5:].strip(), 3)
            i += 1
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-\|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                row_cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows.append(row_cells)
                i += 1
            add_styled_table(doc, headers, rows, compact=compact_tables)
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_text = stripped.lstrip(">").strip()
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.space_before = Pt(2)
            p.paragraph_format.space_after = Pt(4)
            add_inline_formatted_runs(p, quote_text, base_size=9.2, base_color=STEEL_RGB)
            i += 1
            continue

        # Bullet or numbered list
        list_m = re.match(r"^(\s*)(-|\d+\.)\s+(.*)$", line)
        if list_m:
            indent_spaces = len(list_m.group(1))
            marker = "• " if list_m.group(2) == "-" else f"{list_m.group(2)} "
            body = list_m.group(3).strip()
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25 + (0.2 if indent_spaces >= 2 else 0))
            p.paragraph_format.first_line_indent = Inches(-0.15)
            p.paragraph_format.line_spacing = 1.22
            p.paragraph_format.space_before = Pt(1.5)
            p.paragraph_format.space_after = Pt(2.5)
            rm = p.add_run(marker)
            set_run_font(rm, "Microsoft YaHei", 9.8, bold=True, color=STEEL_RGB)
            add_inline_formatted_runs(p, body, base_size=9.8, base_color=TEXT_RGB)
            i += 1
            continue

        # Regular paragraph
        p = doc.add_paragraph()
        p.paragraph_format.line_spacing = 1.28
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(4.5)
        p.paragraph_format.first_line_indent = Inches(0.28)
        add_inline_formatted_runs(p, stripped, base_size=10.0, base_color=TEXT_RGB)
        i += 1


def main():
    doc = Document()

    # Page setup: A4, clean academic margins
    for section in doc.sections:
        section.page_width = Cm(21.0)
        section.page_height = Cm(29.7)
        section.top_margin = Cm(2.2)
        section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.2)
        section.right_margin = Cm(2.2)
        section.different_first_page_header_footer = True

        # Header
        hp = section.header.paragraphs[0]
        hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        hr = hp.add_run("LexVault · 《数据库应用系统课程设计》课程设计说明书（v1.0-defense）")
        set_run_font(hr, "Microsoft YaHei", 8.5, color=MUTED_RGB)

        # Footer with page numbers
        fp = section.footer.paragraphs[0]
        fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_page_number_field(fp)

    build_cover_page(doc)

    # Render Main Manual
    main_md = MD_PATH.read_text(encoding="utf-8")
    render_markdown_to_doc(doc, main_md, DELIVERY_DIR, compact_tables=False, skip_title_block=True)

    # Append Appendix B: Auto-exported Zero-Error Full Data Dictionary
    doc.add_page_break()
    add_heading_custom(doc, "附录 B：PostgreSQL 17 实时导出零误差完整数据字典（22 张表全明细）", 1)
    p_note = doc.add_paragraph()
    p_note.paragraph_format.space_after = Pt(6)
    add_inline_formatted_runs(
        p_note,
        "本附录内容由 `database/scripts/export_data_dictionary.py` 直接读取运行态 PostgreSQL 17.12 系统目录（`information_schema` / `pg_catalog`）实时自动生成（源文件：`docs/05_数据库数据字典_自动导出.md`），与 `V001`~`V008` 生产库保持 100% 零误差同步。",
        base_size=9.2,
        base_color=MUTED_RGB,
    )
    dict_md = DICT_PATH.read_text(encoding="utf-8")
    # Strip the top H1 heading from dictionary so it nests cleanly under Appendix B
    dict_lines = [ln for ln in dict_md.splitlines() if not ln.startswith("# ")]
    render_markdown_to_doc(doc, "\n".join(dict_lines), DICT_PATH.parent, compact_tables=True, skip_title_block=False)

    doc.save(OUT_DOCX)
    print(f"Saved Word manual: {OUT_DOCX} ({OUT_DOCX.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
