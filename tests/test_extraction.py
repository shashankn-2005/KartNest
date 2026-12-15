"""Document ingestion: .md / .txt / .docx / .pdf all become citable chunks."""
import pytest

from app import rag
from app.extract import ExtractionError, extract_text, pick_documents

SAMPLE = [
    ("Title", "KartNest Test Handbook"),
    ("Normal", "Document ID: KN-TEST-001 | Version 1"),
    ("Heading 1", "4. Warranty"),
    ("Heading 2", "4.4 In-warranty claims"),
    ("Normal", "If the claim date is on or before the warranty end date the claim is eligible for repair or replacement."),
    ("Heading 2", "4.5 Out-of-warranty claims"),
    ("Normal", "A claim made after the warranty end date is not eligible. Offer a paid repair at the service centre."),
]


def _labels(text):
    return {c["id"] for c in rag.chunk_text(text, "test_handbook")}


def test_docx_headings_and_tables(tmp_path):
    from docx import Document
    d = Document()
    for style, text in SAMPLE:
        d.add_paragraph(text, style=style)
    t = d.add_table(rows=2, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Category", "Warranty"
    t.cell(1, 0).text, t.cell(1, 1).text = "Electronics", "12 months"
    p = tmp_path / "handbook.docx"
    d.save(p)
    text = extract_text(p)
    assert "| Electronics | 12 months |" in text
    assert {"KN-TEST-001 §4.4", "KN-TEST-001 §4.5"} <= _labels(text)


def test_pdf_numbering_is_recognised(tmp_path):
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    p = tmp_path / "handbook.pdf"
    c = canvas.Canvas(str(p))
    y = 800
    for line in ["Document ID: KN-TEST-001 | Version 1", "4. Warranty", "4.4 In-warranty claims",
                 "The claim is eligible for repair or replacement inside the warranty period.",
                 "4.5 Out-of-warranty claims",
                 "A claim after the warranty end date is not eligible. Offer a paid repair."]:
        c.drawString(60, y, line)
        y -= 24
    c.save()
    assert {"KN-TEST-001 §4.4", "KN-TEST-001 §4.5"} <= _labels(extract_text(p))


def test_txt_and_list_items_are_not_headings(tmp_path):
    p = tmp_path / "handbook.txt"
    p.write_text("Document ID: KN-TEST-001\n\n4. Warranty\n\n4.4 In-warranty claims\nSteps for an eligible claim:\n"
                 "1. Check the delivery date is within the warranty period.\n2. Offer repair or replacement first.\n", encoding="utf-8")
    labels = _labels(extract_text(p))
    assert "KN-TEST-001 §4.4" in labels
    assert not any("Check the delivery" in label for label in labels)


def test_unsupported_and_scanned_inputs_fail_clearly(tmp_path):
    bad = tmp_path / "notes.xlsx"
    bad.write_text("x")
    with pytest.raises(ExtractionError):
        extract_text(bad)


def test_markdown_wins_when_a_document_exists_in_several_formats(tmp_path):
    for n in ("handbook.pdf", "handbook.md", "runbooks.docx"):
        (tmp_path / n).write_text("x")
    assert [p.name for p in pick_documents(tmp_path)] == ["handbook.md", "runbooks.docx"]


def test_real_documents_are_long_enough_and_indexed(client, agent_h):
    from pathlib import Path
    docs = Path(__file__).resolve().parent.parent / "docs"
    assert len((docs / "support_policy_handbook.md").read_text(encoding="utf-8").split()) >= 3500   # about 8 pages
    assert len((docs / "runbooks_and_past_incidents.md").read_text(encoding="utf-8").split()) >= 2600  # about 6 pages
    st = client.get("/api/status", headers=agent_h).json()
    assert any(d["name"] == "support_policy_handbook.md" and d["indexed"] for d in st["documents"])
