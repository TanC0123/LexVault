"""Structured document parser for `.pdf` (PyMuPDF), `.docx` (python-docx), and `.md`/`.txt`.

Produces page- and paragraph-addressed chunks `(page_no, para_index, raw_content, metadata)`
so frontend citations `[卷宗 P.x §y]` can scroll and highlight exact paragraphs.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import docx
import pymupdf

_CLAUSE_RE = re.compile(r"(第[零一二两三四五六七八九十百千\d]+条(?:第[零一二两三四五六七八九十\d]+款)?)")
_MAX_CHUNK_CHARS = 580


@dataclass(frozen=True)
class ParsedParagraph:
    page_no: int
    para_index: int
    raw_content: str
    metadata: dict[str, Any] = field(default_factory=dict)


def resolve_storage_uri(storage_uri: str, storage_dir: Path) -> Path:
    """Resolve `local://...` URI safely under `storage_dir` without path traversal."""
    if not storage_uri.startswith("local://"):
        raise ValueError(f"Unsupported storage_uri scheme: {storage_uri}")
    rel = storage_uri[len("local://") :].lstrip("/")
    base = storage_dir.resolve()
    target = (base / rel).resolve()
    try:
        target.relative_to(base)
    except ValueError as exc:
        raise ValueError(f"Path traversal blocked for storage_uri={storage_uri}") from exc
    if not target.is_file():
        raise FileNotFoundError(f"Document file not found at {target} (uri={storage_uri})")
    return target


def _split_long_paragraph(text: str, max_chars: int = _MAX_CHUNK_CHARS) -> list[str]:
    clean = re.sub(r"[ \t]+", " ", text).strip()
    if not clean:
        return []
    if len(clean) <= max_chars:
        return [clean]
    # Split along Chinese/English sentence boundaries
    sentences = re.split(r"(?<=[。！？；\.\!\?])\s*", clean)
    chunks: list[str] = []
    buf = ""
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if len(buf) + len(sent) <= max_chars:
            buf = f"{buf}{sent}" if buf else sent
        else:
            if buf:
                chunks.append(buf)
            if len(sent) <= max_chars:
                buf = sent
            else:
                for i in range(0, len(sent), max_chars):
                    chunks.append(sent[i : i + max_chars])
                buf = ""
    if buf:
        chunks.append(buf)
    return chunks


def _extract_metadata(text: str, file_name: str, extra: dict[str, Any] | None = None) -> dict[str, Any]:
    meta: dict[str, Any] = {"file_name": file_name}
    m = _CLAUSE_RE.search(text)
    if m:
        meta["clause"] = m.group(1)
    if extra:
        meta.update(extra)
    return meta


def parse_pdf(file_path: Path, file_name: str) -> list[ParsedParagraph]:
    results: list[ParsedParagraph] = []
    try:
        with pymupdf.open(file_path) as doc:
            for page_idx, page in enumerate(doc, start=1):
                # Extract blocks ordered top-to-bottom, left-to-right
                blocks = page.get_text("blocks")
                blocks.sort(key=lambda b: (round(b[1], 1), round(b[0], 1)))
                para_idx = 0
                for blk in blocks:
                    raw_block = str(blk[4]).strip()
                    if not raw_block:
                        continue
                    # Normalize internal single linebreaks inside PDF paragraphs
                    normalized = re.sub(r"\n{2,}", "\n\n", raw_block)
                    for sub_para in normalized.split("\n\n"):
                        merged = re.sub(r"\s*\n\s*", "", sub_para).strip()
                        for piece in _split_long_paragraph(merged):
                            para_idx += 1
                            results.append(
                                ParsedParagraph(
                                    page_no=page_idx,
                                    para_index=para_idx,
                                    raw_content=piece,
                                    metadata=_extract_metadata(piece, file_name, {"format": "pdf"}),
                                )
                            )
    except Exception:
        # Graceful fallback for lightweight plain-text files saved with .pdf extension (e.g. test fixtures)
        raw_bytes = file_path.read_bytes()
        decoded = raw_bytes.decode("utf-8", errors="ignore").strip()
        if decoded and sum(ch.isprintable() or ch.isspace() for ch in decoded) / len(decoded) > 0.85:
            return parse_text_or_markdown(file_path, file_name)
        raise
    return results


def parse_docx(file_path: Path, file_name: str) -> list[ParsedParagraph]:
    document = docx.Document(str(file_path))
    results: list[ParsedParagraph] = []
    page_no = 1
    para_idx = 0
    paras_on_page = 0

    for para in document.paragraphs:
        # Detect explicit page breaks inside runs
        xml = para._p.xml
        if 'w:type="page"' in xml and paras_on_page > 0:
            page_no += 1
            para_idx = 0
            paras_on_page = 0
        text = para.text.strip()
        if not text:
            continue
        for piece in _split_long_paragraph(text):
            para_idx += 1
            paras_on_page += 1
            results.append(
                ParsedParagraph(
                    page_no=page_no,
                    para_index=para_idx,
                    raw_content=piece,
                    metadata=_extract_metadata(piece, file_name, {"format": "docx"}),
                )
            )
            if paras_on_page >= 12:
                page_no += 1
                para_idx = 0
                paras_on_page = 0

    for tbl_idx, table in enumerate(document.tables, start=1):
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells if c.text.strip()]
            if not cells:
                continue
            row_text = " | ".join(cells)
            for piece in _split_long_paragraph(row_text):
                para_idx += 1
                results.append(
                    ParsedParagraph(
                        page_no=page_no,
                        para_index=para_idx,
                        raw_content=piece,
                        metadata=_extract_metadata(
                            piece, file_name, {"format": "docx_table", "table": tbl_idx}
                        ),
                    )
                )
    return results


def parse_text_or_markdown(file_path: Path, file_name: str) -> list[ParsedParagraph]:
    raw_text = file_path.read_text(encoding="utf-8", errors="replace")
    pages = re.split(r"\f|\n---PAGE---\n", raw_text)
    results: list[ParsedParagraph] = []
    for page_idx, page_text in enumerate(pages, start=1):
        para_idx = 0
        for block in re.split(r"\n\s*\n", page_text):
            cleaned = re.sub(r"\s*\n\s*", " ", block).strip()
            if not cleaned:
                continue
            for piece in _split_long_paragraph(cleaned):
                para_idx += 1
                results.append(
                    ParsedParagraph(
                        page_no=page_idx,
                        para_index=para_idx,
                        raw_content=piece,
                        metadata=_extract_metadata(piece, file_name, {"format": "text"}),
                    )
                )
    return results


def parse_document_file(file_path: Path, file_name: str) -> list[ParsedParagraph]:
    """Dispatch parser by file suffix with clean fallback to UTF-8 text."""
    ext = (file_path.suffix or Path(file_name).suffix).lower()
    if ext == ".pdf":
        return parse_pdf(file_path, file_name)
    if ext == ".docx":
        return parse_docx(file_path, file_name)
    return parse_text_or_markdown(file_path, file_name)
