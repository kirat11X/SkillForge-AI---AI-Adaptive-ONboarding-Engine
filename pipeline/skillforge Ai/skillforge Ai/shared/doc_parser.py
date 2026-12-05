from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

try:
    import pdfplumber
except ImportError:
    pdfplumber = None  # type: ignore[assignment]

try:
    import pypdf
except ImportError:
    pypdf = None  # type: ignore[assignment]

try:
    from docx import Document
    from docx.table import Table
    from docx.text.paragraph import Paragraph
except ImportError:
    Document = None  # type: ignore[assignment]
    Table = None  # type: ignore[assignment]
    Paragraph = None  # type: ignore[assignment]


FORM_FEED = chr(12)
URL_REGEX = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>\"\]\[(){}]+")


def _normalize_heading(line: str) -> str:
    normalized = re.sub(r"[\s:|._-]+", " ", line.strip().lower())
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized


def _clean_line(line: str) -> str:
    line = line.strip()
    line = re.sub(r"^[\-\*\u2022\u25cf\u00b7\u25e6]+\s*", "", line)
    line = re.sub(r"\s+", " ", line)
    return line.strip()


def _quality_score(text: str) -> float:
    if not text:
        return 0.0

    heading_hits = len(
        re.findall(
            r"(?im)^\s*(skills?|projects?|experience|education|achievements?|leadership(?:\s+(?:roles?|experience))?|certifications?)\s*:?\s*$",
            text,
        )
    )
    bullet_hits = len(re.findall(r"(?m)^\s*[\-\*\u2022\u25cf\u00b7]\s+", text))
    line_hits = text.count("\n")
    length_score = min(len(text), 30000) / 1200.0
    return (heading_hits * 3.0) + (bullet_hits * 0.4) + (line_hits * 0.03) + length_score


def _extract_text_pypdf(file_path: str) -> str:
    if pypdf is None:
        raise RuntimeError("pypdf is not installed.")
    pages: List[str] = []
    reader = pypdf.PdfReader(file_path)
    for page in reader.pages:
        text = (page.extract_text() or "").strip()
        pages.append(text)
    return FORM_FEED.join(pages).strip()


def _extract_text_pdfplumber(file_path: str) -> str:
    if pdfplumber is None:
        raise RuntimeError("pdfplumber is not installed.")
    pages: List[str] = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text(layout=True) or page.extract_text() or ""
            pages.append(text.strip())
    return FORM_FEED.join(pages).strip()


def _extract_docx_textbox_lines(doc: Any) -> List[str]:
    """Extract text from DrawingML/VML text boxes while skipping duplicate mc:Fallback nodes."""
    body = getattr(getattr(doc, "element", None), "body", None)
    if body is None:
        return []
    lines: List[str] = []
    seen = set()
    # Select w:txbxContent nodes, skipping any inside mc:Fallback when a sibling mc:Choice exists.
    txbx_nodes = body.xpath(
        ".//*[local-name()='txbxContent']"
        "[not(ancestor::*[local-name()='Fallback'][../*[local-name()='Choice']])]"
    )
    for txbx in txbx_nodes:
        for p_node in txbx.xpath(".//*[local-name()='p']"):
            text_parts = p_node.xpath(".//*[local-name()='t']/text()")
            line = re.sub(r"\s+", " ", "".join(text_parts)).strip()
            if line and line not in seen:
                seen.add(line)
                lines.append(line)
    return lines


def _extract_text_docx(file_path: str) -> str:
    if Document is None:
        raise RuntimeError("python-docx is not installed.")
    doc = Document(file_path)
    chunks: List[str] = []

    for block in doc.iter_inner_content():
        if Paragraph is not None and isinstance(block, Paragraph):
            text = block.text.strip()
            if text:
                chunks.append(text)
        elif Table is not None and isinstance(block, Table):
            for row in block.rows:
                cell_texts = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
                non_empty = [cell for cell in cell_texts if cell]
                if non_empty:
                    chunks.append(" | ".join(non_empty))

    for txbx_line in _extract_docx_textbox_lines(doc):
        if txbx_line not in chunks:
            chunks.append(txbx_line)

    return "\n".join(chunks).strip()


def _extract_text_txt(file_path: str) -> str:
    path = Path(file_path)
    try:
        return path.read_text(encoding="utf-8").strip()
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace").strip()


def extract_raw_text(file_path: str) -> str:
    suffix = Path(file_path).suffix.lower()

    if suffix == ".txt":
        text = _extract_text_txt(file_path)
        if text:
            return text
        raise RuntimeError(f"Empty text file: {file_path}")

    if suffix == ".docx":
        text = _extract_text_docx(file_path)
        if text:
            return text
        raise RuntimeError(f"Unable to extract text from DOCX: {file_path}")

    pypdf_text = ""
    pdfplumber_text = ""

    try:
        pypdf_text = _extract_text_pypdf(file_path)
    except Exception:
        pypdf_text = ""

    if suffix == ".pdf" and pdfplumber is not None:
        try:
            pdfplumber_text = _extract_text_pdfplumber(file_path)
        except Exception:
            pdfplumber_text = ""

    if pypdf_text and not pdfplumber_text:
        return pypdf_text
    if pdfplumber_text and not pypdf_text:
        return pdfplumber_text
    if pypdf_text and pdfplumber_text:
        pypdf_score = _quality_score(pypdf_text)
        pdfplumber_score = _quality_score(pdfplumber_text)
        return pdfplumber_text if pdfplumber_score > (pypdf_score * 1.05) else pypdf_text

    raise RuntimeError("Unable to extract text with both pypdf and pdfplumber.")


def _normalize_url(url: str) -> str:
    cleaned = url.strip().rstrip(".,;:)")
    if cleaned.lower().startswith("www."):
        cleaned = f"https://{cleaned}"
    return cleaned


def _extract_urls_from_text(text: str) -> List[str]:
    urls: List[str] = []
    seen = set()
    for match in URL_REGEX.finditer(text or ""):
        normalized = _normalize_url(match.group(0))
        key = normalized.lower()
        if normalized and key not in seen:
            seen.add(key)
            urls.append(normalized)
    return urls


def _extract_pdf_embedded_links(file_path: str) -> List[str]:
    if pypdf is None:
        return []
    links: List[str] = []
    seen = set()
    reader = pypdf.PdfReader(file_path)
    for page in reader.pages:
        annots = page.get("/Annots") or []
        if hasattr(annots, "get_object"):
            annots = annots.get_object()
        for annot in annots:
            try:
                obj = annot.get_object() if hasattr(annot, "get_object") else annot
                if not isinstance(obj, dict):
                    continue
                action = obj.get("/A")
                if hasattr(action, "get_object"):
                    action = action.get_object()
                if not isinstance(action, dict):
                    continue
                uri = str(action.get("/URI") or "").strip()
            except Exception:
                continue
            if not uri:
                continue
            normalized = _normalize_url(uri)
            key = normalized.lower()
            if normalized and key not in seen:
                seen.add(key)
                links.append(normalized)
    return links


def extract_hyperlinks(file_path: str, raw_text: str) -> List[str]:
    urls = _extract_urls_from_text(raw_text)
    seen = {url.lower() for url in urls}
    if Path(file_path).suffix.lower() == ".pdf":
        try:
            for url in _extract_pdf_embedded_links(file_path):
                key = url.lower()
                if key not in seen:
                    seen.add(key)
                    urls.append(url)
        except Exception:
            pass
    return urls


def _clean_table_cell(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def _has_any_content(row: List[str]) -> bool:
    return any(cell for cell in row)


def _format_table_json(page_index: int, table_index: int, cleaned_rows: List[List[str]]) -> Dict[str, Any]:
    headers = cleaned_rows[0]
    body_rows = cleaned_rows[1:]
    has_headers = len(headers) > 0 and _has_any_content(headers)

    table_json: Dict[str, Any] = {
        "page": page_index,
        "table_index": table_index,
        "headers": headers if has_headers else [],
        "rows": [],
    }

    if has_headers and body_rows:
        rows_as_objects: List[Dict[str, str]] = []
        for body in body_rows:
            width = max(len(headers), len(body))
            padded_headers = headers + [f"column_{i}" for i in range(len(headers) + 1, width + 1)]
            padded_body = body + [""] * (width - len(body))

            row_obj: Dict[str, str] = {}
            for idx, value in enumerate(padded_body):
                key = padded_headers[idx].strip() or f"column_{idx + 1}"
                row_obj[key] = value
            rows_as_objects.append(row_obj)
        table_json["rows"] = rows_as_objects
    else:
        table_json["rows"] = cleaned_rows

    return table_json


def extract_tables(file_path: str) -> List[Dict[str, Any]]:
    """Extract tables as structured JSON from PDF or DOCX files."""
    suffix = Path(file_path).suffix.lower()
    extracted: List[Dict[str, Any]] = []

    if suffix == ".pdf":
        if pdfplumber is None:
            return []
        try:
            with pdfplumber.open(file_path) as pdf:
                for page_index, page in enumerate(pdf.pages, start=1):
                    page_tables = page.extract_tables() or []
                    for table_index, table in enumerate(page_tables, start=1):
                        cleaned_rows: List[List[str]] = []
                        for row in table or []:
                            clean_row = [_clean_table_cell(cell) for cell in (row or [])]
                            if _has_any_content(clean_row):
                                cleaned_rows.append(clean_row)
                        if cleaned_rows:
                            extracted.append(_format_table_json(page_index, table_index, cleaned_rows))
        except Exception:
            return []
        return extracted

    if suffix == ".docx":
        if Document is None:
            return []
        try:
            doc = Document(file_path)
            for table_index, table in enumerate(doc.tables, start=1):
                cleaned_rows = []
                for row in table.rows:
                    clean_row = [_clean_table_cell(cell.text) for cell in row.cells]
                    if _has_any_content(clean_row):
                        cleaned_rows.append(clean_row)
                if cleaned_rows:
                    extracted.append(_format_table_json(1, table_index, cleaned_rows))
        except Exception:
            return []
        return extracted

    return []


def _parse_skills(lines: List[str]) -> List[str]:
    merged = "\n".join(lines)
    raw_items = re.split(r"[\n,;|/]+", merged)
    skills: List[str] = []
    seen = set()
    for item in raw_items:
        cleaned = _clean_line(item)
        if not cleaned:
            continue
        key = cleaned.lower()
        if key not in seen:
            seen.add(key)
            skills.append(cleaned)
    return skills


def _parse_generic_entries(lines: List[str]) -> List[str]:
    entries: List[str] = []
    current: List[str] = []
    for raw_line in lines:
        stripped = raw_line.strip()
        if not stripped:
            if current:
                entries.append(" ".join(current).strip())
                current = []
            continue

        cleaned = _clean_line(raw_line)
        is_bullet = bool(re.match(r"^\s*[\-\*\u2022\u25cf\u00b7]", raw_line))
        if is_bullet and current:
            entries.append(" ".join(current).strip())
            current = [cleaned]
        else:
            current.append(cleaned)

    if current:
        entries.append(" ".join(current).strip())

    deduped: List[str] = []
    seen = set()
    for entry in entries:
        key = entry.lower()
        if entry and key not in seen:
            seen.add(key)
            deduped.append(entry)
    return deduped


class SectionedDocumentParser:
    """Base OOD parser for extracting headings, sections, links, and tables."""

    def __init__(
        self,
        target_sections: Tuple[str, ...],
        section_patterns: Dict[str, Tuple[str, ...]],
        skill_sections: Iterable[str] = (),
    ) -> None:
        """Configure section targets, alias headings, and comma-split skill sections."""
        self.target_sections = tuple(target_sections)
        self.section_patterns = dict(section_patterns)
        self.skill_sections = frozenset(skill_sections)

    def _match_heading_fallback(self, raw_line: str, normalized: str) -> Optional[str]:
        return None

    def match_heading(self, line: str) -> Optional[str]:
        """Match a short line against known section aliases or subclass regex fallbacks."""
        if not line or len(line.split()) > 4:
            return None

        normalized = _normalize_heading(line)
        for section, aliases in self.section_patterns.items():
            if normalized in aliases:
                return section

        return self._match_heading_fallback(line, normalized)

    def split_sections(self, raw_text: str) -> Dict[str, List[str]]:
        """Group document text lines into configured sections."""
        section_lines: Dict[str, List[str]] = {name: [] for name in self.target_sections}
        current_section: Optional[str] = None

        for line in raw_text.replace(FORM_FEED, "\n").splitlines():
            heading = self.match_heading(line)
            if heading:
                current_section = heading
                continue
            if current_section in section_lines:
                section_lines[current_section].append(line.rstrip())

        return {
            name: (
                _parse_skills(lines)
                if name in self.skill_sections
                else _parse_generic_entries(lines)
            )
            for name, lines in section_lines.items()
        }

    def parse(self, file_path: str) -> Dict[str, object]:
        """Extract raw text, sections, hyperlinks, and tables from a PDF/DOCX file."""
        raw_text = extract_raw_text(file_path)
        sections = self.split_sections(raw_text)
        hyperlinks = extract_hyperlinks(file_path, raw_text)
        tables = extract_tables(file_path)
        return {
            "raw_text": raw_text,
            "sections": sections,
            "hyperlinks": hyperlinks,
            "tables": tables,
        }

    @staticmethod
    def write_text_output(
        file_path: str,
        text: str,
        output_path: Optional[str] = None,
    ) -> Path:
        """Write extracted document text to UTF-8 file."""
        target = Path(output_path) if output_path else Path(str(file_path) + ".txt")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(text.encode("utf-8"))
        return target
