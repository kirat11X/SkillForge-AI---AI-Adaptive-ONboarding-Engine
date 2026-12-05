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

from shared.doc_parser import SectionedDocumentParser  # noqa: E402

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


class ResumeParser(SectionedDocumentParser):
    """Resume parser built on :class:`SectionedDocumentParser`."""

    def __init__(self) -> None:
        super().__init__(
            target_sections=TARGET_SECTIONS,
            section_patterns=SECTION_PATTERNS,
            skill_sections=("skills",),
        )

    def _match_heading_fallback(self, raw_line: str, normalized: str) -> Optional[str]:
        if SECTION_REGEX.match(raw_line.strip()):
            if normalized.startswith("leadership"):
                return "leadership_roles"
            token = re.sub(r"[^a-z]", "", normalized)
            for section in self.section_patterns:
                if token.startswith(section.rstrip("s")):
                    return section
        return None


_DEFAULT_PARSER = ResumeParser()


def split_sections(raw_text: str) -> Dict[str, List[str]]:
    """Split extracted resume text into canonical resume sections."""
    return _DEFAULT_PARSER.split_sections(raw_text)


def parse_resume(file_path: str) -> Dict[str, object]:
    """Parse a resume document into text, sections, hyperlinks, and tables."""
    return _DEFAULT_PARSER.parse(file_path)


def write_text_output(file_path: str, text: str, output_path: Optional[str] = None) -> Path:
    """Write extracted resume text to disk."""
    return SectionedDocumentParser.write_text_output(file_path, text, output_path)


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
