"""Text extraction for knowledge documents.

Supported formats: .md, .txt, .docx (Word) and .pdf. Every format is turned into markdown-style text
(`##` for numbered sections, `###` for sub-sections) so that one chunker can split all of them and every chunk
keeps a citable label such as 'KN-SUP-HB-001 §3.2'.

* .md   -> read as is.
* .docx -> heading styles are mapped to markdown headings; tables become `| a | b |` rows.
* .pdf / .txt -> no style information, so headings are recognised from their numbering
  ('4. Warranty', '4.5 Out-of-warranty claims', 'RB-2. Payment Gateway', 'Appendix A. ...').
"""
import re
from pathlib import Path

SUPPORTED = (".md", ".docx", ".pdf", ".txt")   # when one document exists in several formats, the first wins

_SECTION = re.compile(r"^(RB-\d+\.|Appendix(?: [A-Z])?\.|\d{1,2}\.)\s+\S")
_SUBSECTION = re.compile(r"^\d{1,2}\.\d{1,2}\.?\s+\S")


class ExtractionError(Exception):
    pass


def _looks_like_heading(line: str) -> bool:
    """Short, no sentence punctuation at the end, starts with a capital: distinguishes '4. Warranty' from the list item
    '4. Check the delivery date is within 10 days of the claim.'"""
    s = line.strip()
    body = re.sub(r"^(RB-\d+|Appendix(?: [A-Z])?|\d{1,2}(?:\.\d{1,2})?)\.?\s+", "", s)
    return bool(body) and len(body.split()) <= 9 and body[0].isupper() and s[-1] not in ".:;,"


def _promote_headings(text: str) -> str:
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if line and _SUBSECTION.match(line) and _looks_like_heading(line):
            out.append(f"\n### {line}")
        elif line and _SECTION.match(line) and _looks_like_heading(line):
            out.append(f"\n## {line}")
        else:
            out.append(raw)
    return "\n".join(out)


def _from_docx(path: Path) -> str:
    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as e:
        raise ExtractionError("Reading .docx needs python-docx (pip install python-docx).") from e
    doc = Document(str(path))
    lines, styled = [], False
    for child in doc.element.body.iterchildren():
        if child.tag.endswith("}p"):
            p = Paragraph(child, doc)
            text = p.text.strip()
            if not text:
                continue
            style = (p.style.name or "") if p.style is not None else ""
            m = re.match(r"Heading (\d)", style)
            if style == "Title":
                lines.append(f"# {text}")
            elif m:
                styled = True
                if _SUBSECTION.match(text):
                    level = 3
                elif _SECTION.match(text):
                    level = 2
                else:
                    level = min(int(m.group(1)) + 1, 3)
                lines.append("\n" + "#" * level + " " + text)
            else:
                lines.append(text)
        elif child.tag.endswith("}tbl"):
            for row in Table(child, doc).rows:
                cells = []
                for c in row.cells:
                    t = c.text.strip().replace("\n", " ")
                    if not cells or cells[-1] != t:      # merged cells repeat their text
                        cells.append(t)
                lines.append("| " + " | ".join(cells) + " |")
    text = "\n".join(lines)
    return text if styled else _promote_headings(text)


def _from_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader
    except ImportError as e:
        raise ExtractionError("Reading .pdf needs pypdf (pip install pypdf).") from e
    try:
        pages = [(p.extract_text() or "") for p in PdfReader(str(path)).pages]
    except Exception as e:
        raise ExtractionError(f"Could not read {path.name}: {e}") from e
    text = "\n".join(pages)
    if len(text.strip()) < 20:
        raise ExtractionError(f"{path.name} has no extractable text (a scanned PDF needs OCR first).")
    return _promote_headings(text)


def extract_text(path) -> str:
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".md":
        return path.read_text(encoding="utf-8")
    if ext == ".txt":
        return _promote_headings(path.read_text(encoding="utf-8", errors="replace"))
    if ext == ".docx":
        return _from_docx(path)
    if ext == ".pdf":
        return _from_pdf(path)
    raise ExtractionError(f"Unsupported file type '{ext}'. Supported: {', '.join(SUPPORTED)}")


def pick_documents(folder):
    """One file per document name; if the same name exists in several formats the SUPPORTED order decides."""
    chosen = {}
    for ext in reversed(SUPPORTED):
        for p in Path(folder).glob(f"*{ext}"):
            chosen[p.stem] = p
    return [chosen[k] for k in sorted(chosen)]


def list_documents(folder):
    used = {p.name for p in pick_documents(folder)}
    files = [p for ext in SUPPORTED for p in Path(folder).glob(f"*{ext}")]
    return [{"name": p.name, "format": p.suffix.lstrip(".").upper(), "kb": round(p.stat().st_size / 1024, 1),
             "indexed": p.name in used} for p in sorted(files)]
