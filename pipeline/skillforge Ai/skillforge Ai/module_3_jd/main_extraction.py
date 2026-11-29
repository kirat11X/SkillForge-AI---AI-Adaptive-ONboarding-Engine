from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from shared.doc_parser import (  # noqa: E402
    FORM_FEED,
    _clean_line,
    _normalize_heading,
    _parse_generic_entries,
    _parse_skills,
    _quality_score,
    extract_hyperlinks,
    extract_raw_text,
    extract_tables,
)

TARGET_SECTIONS = (
    "job_summary",
    "responsibilities",
    "required_skills",
    "preferred_skills",
    "qualifications",
    "education",
    "experience",
    "benefits",
    "location",
    "employment_type",
)

SECTION_PATTERNS = {
    "job_summary": (
        "job summary",
        "summary",
        "about the role",
        "role overview",
        "about this role",
    ),
    "responsibilities": (
        "responsibilities",
        "key responsibilities",
        "what you will do",
        "your responsibilities",
        "duties",
    ),
    "required_skills": (
        "required skills",
        "must have",
        "requirements",
        "minimum qualifications",
        "required qualifications",
    ),
    "preferred_skills": (
        "preferred skills",
        "good to have",
        "preferred qualifications",
        "nice to have",
    ),
    "qualifications": (
        "qualifications",
        "eligibility",
        "who you are",
    ),
    "experience": (
        "experience",
        "work experience",
        "years of experience",
    ),
    "education": (
        "education",
        "academic background",
        "degree",
        "degrees",
    ),
    "benefits": (
        "benefits",
        "what we offer",
        "perks",
        "compensation and benefits",
    ),
    "location": (
        "location",
        "job location",
        "work location",
    ),
    "employment_type": (
        "employment type",
        "job type",
        "contract type",
        "full time",
        "part time",
    ),
}

SECTION_REGEX = re.compile(
    r"^\s*[\W_]*(job\s+summary|summary|responsibilities|requirements?|qualifications?|preferred\s+skills?|required\s+skills?|experience|education|benefits|location|employment\s+type|job\s+type)\b[\W_]*$",
    flags=re.IGNORECASE,
)


def _match_heading(line: str) -> Optional[str]:
    if not line or len(line.split()) > 4:
        return None

    normalized = _normalize_heading(line)
    for section, aliases in SECTION_PATTERNS.items():
        if normalized in aliases:
            return section

    if SECTION_REGEX.match(line.strip()):
        key = normalized
        if "responsibil" in key or "duties" in key:
            return "responsibilities"
        if "required" in key or "minimum" in key or key == "requirements":
            return "required_skills"
        if "preferred" in key or "nice to have" in key or "good to have" in key:
            return "preferred_skills"
        if "qualification" in key:
            return "qualifications"
        if "benefit" in key or "offer" in key or "perk" in key:
            return "benefits"
        if "location" in key:
            return "location"
        if "employment type" in key or "job type" in key:
            return "employment_type"
        if key == "education":
            return "education"
        if "experience" in key:
            return "experience"
        if "summary" in key or "about the role" in key:
            return "job_summary"
    return None


def split_sections(raw_text: str) -> Dict[str, List[str]]:
    section_lines: Dict[str, List[str]] = {name: [] for name in TARGET_SECTIONS}
    current_section: Optional[str] = None

    for line in raw_text.replace(FORM_FEED, "\n").splitlines():
        heading = _match_heading(line)
        if heading:
            current_section = heading
            continue
        if current_section in section_lines:
            section_lines[current_section].append(line.rstrip())

    return {
        "job_summary": _parse_generic_entries(section_lines["job_summary"]),
        "responsibilities": _parse_generic_entries(section_lines["responsibilities"]),
        "required_skills": _parse_skills(section_lines["required_skills"]),
        "preferred_skills": _parse_skills(section_lines["preferred_skills"]),
        "qualifications": _parse_generic_entries(section_lines["qualifications"]),
        "education": _parse_generic_entries(section_lines["education"]),
        "experience": _parse_generic_entries(section_lines["experience"]),
        "benefits": _parse_generic_entries(section_lines["benefits"]),
        "location": _parse_generic_entries(section_lines["location"]),
        "employment_type": _parse_generic_entries(section_lines["employment_type"]),
    }


def _render_table_lines(tables: List[Dict[str, Any]]) -> List[str]:
    lines: List[str] = []
    for table in tables:
        page = table.get("page")
        idx = table.get("table_index")
        headers = table.get("headers") or []
        rows = table.get("rows") or []

        if not rows:
            continue

        lines.append(f"Table {idx} (Page {page}):")
        if headers:
            lines.append("Headers: " + " | ".join(str(h) for h in headers if str(h).strip()))

        for row in rows:
            if isinstance(row, dict):
                parts = [f"{k}: {v}" for k, v in row.items() if str(v).strip()]
                if parts:
                    lines.append("- " + "; ".join(parts))
            elif isinstance(row, list):
                vals = [str(v) for v in row if str(v).strip()]
                if vals:
                    lines.append("- " + " | ".join(vals))

    return lines


def build_resulting_text(raw_text: str, sections: Dict[str, List[str]], tables: List[Dict[str, Any]]) -> str:
    chunks: List[str] = [raw_text.strip()]

    jd_structured: List[str] = []
    section_order = [
        "job_summary",
        "responsibilities",
        "required_skills",
        "preferred_skills",
        "qualifications",
        "experience",
        "education",
        "benefits",
        "location",
        "employment_type",
    ]

    for key in section_order:
        values = sections.get(key) or []
        if not values:
            continue
        jd_structured.append(key.replace("_", " ").title() + ":")
        for item in values:
            jd_structured.append(f"- {item}")

    table_lines = _render_table_lines(tables)
    if table_lines:
        jd_structured.append("Tables:")
        jd_structured.extend(table_lines)

    if jd_structured:
        chunks.append("\n".join(jd_structured))

    return "\n\n".join(chunk for chunk in chunks if chunk).strip() + "\n"


def parse_job_description(file_path: str) -> Dict[str, object]:
    raw_text = extract_raw_text(file_path)
    sections = split_sections(raw_text)
    hyperlinks = extract_hyperlinks(file_path, raw_text)
    tables = extract_tables(file_path)
    resulting_text = build_resulting_text(raw_text, sections, tables)
    return {
        "raw_text": raw_text,
        "resulting_text": resulting_text,
        "sections": sections,
        "hyperlinks": hyperlinks,
        "tables": tables,
    }


# Backward compatibility for any older callers.
def parse_resume(file_path: str) -> Dict[str, object]:
    return parse_job_description(file_path)


def write_text_output(file_path: str, text: str, output_path: Optional[str] = None) -> Path:
    target = Path(output_path) if output_path else Path(str(file_path) + ".txt")
    target.write_bytes(text.encode("utf-8"))
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="JD parser using PyMuPDF + pdfplumber fallback.")
    parser.add_argument("file", help="Path to JD document.")
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print parsed JD JSON to stdout.",
    )
    parser.add_argument(
        "--txt-out",
        default=None,
        help="Optional output path for extracted text. Defaults to '<file>.txt'.",
    )
    args = parser.parse_args()

    jd_data = parse_job_description(args.file)
    output_file = write_text_output(args.file, jd_data["resulting_text"], args.txt_out)

    if args.json:
        print(json.dumps(jd_data, indent=2, ensure_ascii=False))
    else:
        print(f"Text extracted to: {output_file}")


if __name__ == "__main__":
    main()



