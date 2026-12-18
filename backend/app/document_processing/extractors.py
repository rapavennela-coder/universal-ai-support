"""Text extraction for supported document types.

Returns page-aware text so chunk metadata can keep (document, page) references.
Treats all extracted content as untrusted data downstream.
"""
from __future__ import annotations

import csv
import io
from dataclasses import dataclass, field


@dataclass
class ExtractedDocument:
    text: str = ""
    pages: list[dict] = field(default_factory=list)   # [{page: int, text: str}]
    meta: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return bool(self.text.strip())


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md", ".csv", ".html", ".htm", ".xlsx"}


def detect_doc_type(filename: str) -> str:
    name = filename.lower()
    for ext in (".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx"):
        if name.endswith(ext):
            return ext[1:]
    if name.endswith((".html", ".htm")):
        return "html"
    return "txt"


def extract(filename: str, content: bytes) -> ExtractedDocument:
    doc_type = detect_doc_type(filename)
    if doc_type == "pdf":
        return _extract_pdf(content)
    if doc_type == "docx":
        return _extract_docx(content)
    if doc_type == "xlsx":
        return _extract_xlsx(content)
    if doc_type == "csv":
        return _extract_csv(content)
    if doc_type in ("html", "htm"):
        return _extract_html(content)
    return _extract_text(content)


def _extract_text(content: bytes) -> ExtractedDocument:
    text = content.decode("utf-8", errors="replace")
    return ExtractedDocument(text=text, pages=[{"page": 1, "text": text}], meta={"parser": "plain"})


def _extract_pdf(content: bytes) -> ExtractedDocument:
    import fitz  # PyMuPDF

    pages: list[dict] = []
    with fitz.open(stream=content, filetype="pdf") as pdf:
        for i, page in enumerate(pdf, start=1):
            pages.append({"page": i, "text": page.get_text("text")})
        meta = {"parser": "pymupdf", "page_count": pdf.page_count}
        # If the PDF has (almost) no text, it is likely scanned: surface that so
        # the caller can decide to run OCR instead of silently indexing nothing.
        total_chars = sum(len(p["text"].strip()) for p in pages)
        return ExtractedDocument(
            text="\n\n".join(p["text"] for p in pages),
            pages=pages,
            meta={**meta, "needs_ocr": total_chars < 50 * max(1, pdf.page_count)},
        )


def _extract_docx(content: bytes) -> ExtractedDocument:
    import docx  # python-docx

    document = docx.Document(io.BytesIO(content))
    parts = [p.text for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    text = "\n".join(parts)
    return ExtractedDocument(text=text, pages=[{"page": 1, "text": text}], meta={"parser": "python-docx"})


def _extract_xlsx(content: bytes) -> ExtractedDocument:
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
    parts: list[str] = []
    for sheet in wb.worksheets:
        parts.append(f"# Sheet: {sheet.title}")
        for row in sheet.iter_rows(values_only=True):
            cells = [str(c) for c in row if c is not None]
            if cells:
                parts.append(" | ".join(cells))
    text = "\n".join(parts)
    return ExtractedDocument(text=text, pages=[{"page": 1, "text": text}], meta={"parser": "openpyxl"})


def _extract_csv(content: bytes) -> ExtractedDocument:
    text = content.decode("utf-8", errors="replace")
    rows: list[str] = []
    reader = csv.reader(io.StringIO(text))
    for row in reader:
        if any(cell.strip() for cell in row):
            rows.append(" | ".join(cell.strip() for cell in row))
    out = "\n".join(rows)
    return ExtractedDocument(text=out, pages=[{"page": 1, "text": out}], meta={"parser": "csv"})


def _extract_html(content: bytes) -> ExtractedDocument:
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(content.decode("utf-8", errors="replace"), "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    text = "\n".join(line for line in lines if line)
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    return ExtractedDocument(
        text=text, pages=[{"page": 1, "text": text}],
        meta={"parser": "beautifulsoup", "title": title},
    )
