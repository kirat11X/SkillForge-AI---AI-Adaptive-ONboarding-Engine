from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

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
    "skills",
    "projects",
    "experience",
    "education",
    "achievements",
    "leadership_roles",
)

SECTION_PATTERNS = {
    "skills": (
        "skills",
        "technical skills",
        "core skills",
        "skill set",
    ),
    "projects": (
        "projects",
        "project experience",
        "academic projects",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "employment",
        "internship",
        "internships",
    ),
    "education": (
        "education",
        "academic background",
        "qualifications",
    ),
    "achievements": (
        "achievements",
        "achievement",
        "accomplishments",
        "awards",
    ),
    "leadership_roles": (
        "leadership roles",
        "leadership role",
        "leadership",
        "leadership experience",
        "positions of responsibility",
        "responsibilities",
    ),
    "certifications": (
        "certifications",
        "certification",
        "certificates",
        "licenses",
    ),
}

SECTION_REGEX = re.compile(
    r"^\s*[\W_]*(skills?|projects?|experience|education|achievements?|leadership(?:\s+(?:roles?|experience))?|certifications?)\b[\W_]*$",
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
        if normalized.startswith("leadership"):
            return "leadership_roles"
        token = re.sub(r"[^a-z]", "", normalized)
        for section in SECTION_PATTERNS:
            if token.startswith(section.rstrip("s")):
                return section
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
        "skills": _parse_skills(section_lines["skills"]),
        "projects": _parse_generic_entries(section_lines["projects"]),
        "experience": _parse_generic_entries(section_lines["experience"]),
        "education": _parse_generic_entries(section_lines["education"]),
        "achievements": _parse_generic_entries(section_lines["achievements"]),
        "leadership_roles": _parse_generic_entries(section_lines["leadership_roles"]),
    }


def parse_resume(file_path: str) -> Dict[str, object]:
    raw_text = extract_raw_text(file_path)
    sections = split_sections(raw_text)
    hyperlinks = extract_hyperlinks(file_path, raw_text)
    tables = extract_tables(file_path)
    return {"raw_text": raw_text, "sections": sections, "hyperlinks": hyperlinks, "tables": tables}


def write_text_output(file_path: str, text: str, output_path: Optional[str] = None) -> Path:
    target = Path(output_path) if output_path else Path(str(file_path) + ".txt")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(text.encode("utf-8"))
    return target


def _resolve_output_path(file_path: str, output_value: Optional[str]) -> Optional[str]:
    if not output_value:
        return None

    output_path = Path(output_value)
    if output_path.suffix.lower() == ".txt":
        return str(output_path)

    return str(output_path / f"{Path(file_path).stem}.txt")


def main() -> None:
    parser = argparse.ArgumentParser(description="Resume parser using PyMuPDF + pdfplumber fallback.")
    parser.add_argument("file", help="Path to resume document.")
    parser.add_argument(
        "output",
        nargs="?",
        default=None,
        help="Optional legacy positional output path. If a directory is provided, writes '<resume-stem>.txt' inside it.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print parsed resume_data JSON to stdout.",
    )
    parser.add_argument(
        "--txt-out",
        default=None,
        help="Optional output path for extracted text. Defaults to '<file>.txt'.",
    )
    args = parser.parse_args()

    resume_data = parse_resume(args.file)
    output_target = _resolve_output_path(args.file, args.txt_out or args.output)
    output_file = write_text_output(args.file, resume_data["raw_text"], output_target)

    if args.json:
        print(json.dumps(resume_data, indent=2, ensure_ascii=False))
    else:
        print(f"Text extracted to: {output_file}")


if __name__ == "__main__":
    main()



