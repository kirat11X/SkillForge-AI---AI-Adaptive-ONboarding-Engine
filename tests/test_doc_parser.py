from __future__ import annotations

import importlib.util
import io
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient
from lxml import etree

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


resume_extractor = _load_module(
    "module1_main_extraction",
    PIPELINE_SRC / "module_1_Parse_extractor" / "main_extraction.py",
)
jd_extractor = _load_module(
    "module3_main_extraction",
    PIPELINE_SRC / "module_3_jd" / "main_extraction.py",
)


def test_docx_resume_parsing(tmp_path: Path) -> None:
    docx_path = tmp_path / "sample_resume.docx"
    document = docx.Document()
    document.add_paragraph("Skills")
    document.add_paragraph("Python, FastAPI, Docker, SQL")
    document.add_paragraph("Projects")
    document.add_paragraph("- Built ML inference API with FastAPI and Docker.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Skill"
    table.cell(0, 1).text = "Level"
    table.cell(1, 0).text = "PostgreSQL"
    table.cell(1, 1).text = "Advanced"
    document.save(str(docx_path))

    parsed = resume_extractor.parse_resume(str(docx_path))
    assert "Python" in parsed["raw_text"]
    assert "Python" in parsed["sections"]["skills"]
    assert len(parsed["sections"]["projects"]) >= 1
    assert len(parsed["tables"]) == 1
    assert parsed["tables"][0]["rows"][0]["Skill"] == "PostgreSQL"


def test_docx_jd_parsing(tmp_path: Path) -> None:
    docx_path = tmp_path / "sample_jd.docx"
    document = docx.Document()
    document.add_paragraph("Required Skills")
    document.add_paragraph("Python, Kubernetes, Linux")
    document.add_paragraph("Responsibilities")
    document.add_paragraph("- Design distributed backend services.")
    document.save(str(docx_path))

    parsed = jd_extractor.parse_job_description(str(docx_path))
    assert "Kubernetes" in parsed["resulting_text"]
    assert "Python" in parsed["sections"]["required_skills"]
    assert len(parsed["sections"]["responsibilities"]) >= 1


def _build_minimal_pdf_bytes(lines: list[str]) -> bytes:
    """Create a minimal single-page PDF with Helvetica text lines without PyMuPDF."""
    escaped = [
        line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        for line in lines
    ]
    ops = ["BT", "/F1 12 Tf", "72 720 Td", "14 TL"]
    for idx, text in enumerate(escaped):
        if idx == 0:
            ops.append(f"({text}) Tj")
        else:
            ops.append(f"T* ({text}) Tj")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")

    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        (
            b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>\nendobj\n"
        ),
        b"4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
        (
            f"5 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("latin-1")
            + stream
            + b"\nendstream\nendobj\n"
        ),
    ]

    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("latin-1")
    )
    return buf.getvalue()


def test_pdf_resume_parsing(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample_resume.pdf"
    pdf_path.write_bytes(
        _build_minimal_pdf_bytes(
            [
                "Skills",
                "Python, PyTorch, Git",
                "",
                "Experience",
                "- ML Intern at Acme Corp",
            ]
        )
    )

    parsed = resume_extractor.parse_resume(str(pdf_path))
    assert "PyTorch" in parsed["raw_text"]
    assert "Python" in parsed["sections"]["skills"]
    assert len(parsed["sections"]["experience"]) >= 1


def test_corrupt_pdf_raises(tmp_path: Path) -> None:
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"not a real pdf file at all")
    with pytest.raises(RuntimeError):
        resume_extractor.parse_resume(str(bad_pdf))


def test_parallel_pdf_extraction_6_threads() -> None:
    from shared import doc_parser

    sample_pdf = REPO_ROOT / "pipeline" / "main_Resume-2.pdf"
    assert sample_pdf.exists()

    def _run_once(_idx: int) -> tuple[str, list[str]]:
        text = doc_parser.extract_raw_text(str(sample_pdf))
        links = doc_parser.extract_hyperlinks(str(sample_pdf), text)
        return text, links

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(_run_once, range(6)))

    first_text, first_links = results[0]
    assert len(first_text) > 100
    for text, links in results:
        assert text == first_text
        assert links == first_links


def test_docx_interleaved_reading_order(tmp_path: Path) -> None:
    from shared import doc_parser

    docx_path = tmp_path / "interleaved.docx"
    document = docx.Document()
    document.add_paragraph("First Paragraph Alpha")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Middle Table Skill"
    table.cell(0, 1).text = "Rust"
    document.add_paragraph("Trailing Paragraph Omega")
    document.save(str(docx_path))

    raw_text = doc_parser.extract_raw_text(str(docx_path))
    idx_first = raw_text.index("First Paragraph Alpha")
    idx_table = raw_text.index("Middle Table Skill | Rust")
    idx_last = raw_text.index("Trailing Paragraph Omega")
    assert idx_first < idx_table < idx_last


def test_docx_textbox_extraction_skips_mc_fallback(tmp_path: Path) -> None:
    from shared import doc_parser

    docx_path = tmp_path / "textbox.docx"
    document = docx.Document()
    document.add_paragraph("Main Body Experience")

    # Inject a DrawingML mc:AlternateContent block with both mc:Choice and mc:Fallback w:txbxContent
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    mc_ns = "http://schemas.openxmlformats.org/markup-compatibility/2006"
    alt_xml = f"""
    <w:p xmlns:w="{w_ns}" xmlns:mc="{mc_ns}">
      <w:r>
        <mc:AlternateContent>
          <mc:Choice Requires="wps">
            <w:txbxContent>
              <w:p><w:r><w:t>Sidebar Skill: Kubernetes</w:t></w:r></w:p>
            </w:txbxContent>
          </mc:Choice>
          <mc:Fallback>
            <w:txbxContent>
              <w:p><w:r><w:t>Sidebar Skill: Kubernetes</w:t></w:r></w:p>
            </w:txbxContent>
          </mc:Fallback>
        </mc:AlternateContent>
      </w:r>
    </w:p>
    """
    document.element.body.append(etree.fromstring(alt_xml))
    document.save(str(docx_path))

    raw_text = doc_parser.extract_raw_text(str(docx_path))
    assert "Main Body Experience" in raw_text
    assert raw_text.count("Sidebar Skill: Kubernetes") == 1


def test_docx_zip_bomb_and_zip_slip_rejected() -> None:
    website_dir = REPO_ROOT / "Website"
    if str(website_dir) not in sys.path:
        sys.path.insert(0, str(website_dir))
    from backend.main import app

    client = TestClient(app)

    # 1. Zip-Slip archive containing '../evil.xml'
    slip_buf = io.BytesIO()
    with zipfile.ZipFile(slip_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("../evil.xml", "pwn")
    resp_slip = client.post(
        "/analyze",
        files={"file": ("slip.docx", slip_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert resp_slip.status_code == 400

    # 2. Zip-Bomb archive (>100:1 compression ratio)
    bomb_buf = io.BytesIO()
    with zipfile.ZipFile(bomb_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", "<w:document/>")
        zf.writestr("word/padding.txt", b"A" * (5 * 1024 * 1024))
    resp_bomb = client.post(
        "/analyze",
        files={"file": ("bomb.docx", bomb_buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert resp_bomb.status_code == 400
