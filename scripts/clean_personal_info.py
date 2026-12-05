"""Repository personal-information cleaner and PII audit script.

Usage:
  .venv/bin/python scripts/clean_personal_info.py --clean   # sanitize personal info and verify
  .venv/bin/python scripts/clean_personal_info.py --check   # verify zero PII remains
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Iterable, List, Tuple


REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = {
    ".git",
    ".venv",
    "node_modules",
    "dist",
    "android",
    "__pycache__",
    ".pytest_cache",
}

TEXT_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".json",
    ".md",
    ".txt",
    ".yml",
    ".yaml",
    ".sh",
    ".ps1",
    ".bat",
    ".html",
    ".css",
}

SYNTHETIC_RESUME_LINES: Tuple[str, ...] = (
    "Alex Rivera",
    "alex.rivera@example.com | github.com/example/portfolio",
    "EDUCATION",
    "B.Tech in Computer Science and Engineering (2024 - Present)",
    "Example Institute of Technology | CGPA: 8.80/10",
    "EXPERIENCE",
    "Example Tech Corp - Software Engineering Intern (Jun 2025 - Jul 2025)",
    "- Resolved 15+ production bugs in Node.js backend services, improving internal tool uptime by 12%.",
    "- Implemented REST API schema validation across multiple backend services, reducing regressions by 25%.",
    "PROJECTS",
    "Automated Short-Form Video Pipeline | Python, Computer Vision, Multimodal Systems (2025)",
    "- Built an automated key-frame extraction pipeline to generate short clips from long-form video.",
    "- Processed 5+ hours of video per run using reproducible computer vision frame sampling.",
    "Document Intelligence Extraction System | Python, Computer Vision, Document AI (2025)",
    "- Designed layout segmentation and preprocessing pipelines to extract tables and structured insights from PDFs.",
    "RAG-Based Domain Assistant | LLMs, RAG, LangChain, NLP, FAISS (2025)",
    "- Indexed 10k+ domain documents using FAISS cosine-similarity retrieval and evaluated precision@5.",
    "Symptom-Based Disease Prediction System | Machine Learning, scikit-learn, Boosting (2025)",
    "- Trained Random Forest and Boosting classifiers over 4,000+ records with cross-validation.",
    "TECHNICAL SKILLS",
    "ML Foundations: Feature Engineering, ROC-AUC, Confusion Matrix, Cosine Similarity",
    "ML Systems: LLMs, RAG Pipelines, Vector Embeddings",
    "ML Tools: scikit-learn, FAISS, LangChain, Boosting",
    "Programming: Python, C++, JavaScript, SQL",
    "Data & Analysis: Pandas, NumPy, Matplotlib, Exploratory Data Analysis",
    "Systems & Tools: Git, Linux, REST APIs, Firebase",
    "LEADERSHIP",
    "Technical Club Coordinator - Organized workshops, branding, and logistics for 900+ attendees.",
)

PII_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
    ("personal_name", re.compile(r"\b(?:kritansh|uppal)\b", re.IGNORECASE)),
    ("personal_phone", re.compile(r"(?:\+91[\s-]?\d{10}|\b9815000709\b)")),
    (
        "personal_email",
        re.compile(r"\b[A-Za-z0-9._%+-]+@(?:gmail|yahoo|outlook|hotmail)\.[A-Za-z]{2,}\b", re.IGNORECASE),
    ),
    (
        "personal_institution_or_city",
        re.compile(
            r"\b(?:punjab engineering college|chandigarh|pecathon|pecfest|gulab chand kataria|zimo one|wopi)\b",
            re.IGNORECASE,
        ),
    ),
    ("personal_linkedin", re.compile(r"linkedin\.com/in/(?!johndoe\b)[A-Za-z0-9_-]+", re.IGNORECASE)),
    ("personal_resume_ref", re.compile(r"\bResearch\.pdf\b", re.IGNORECASE)),
)


class RepoPersonalInfoCleaner:
    """Sanitizes personal details from sample artifacts and verifies PII-free repository state."""

    def __init__(self, repo_root: Path = REPO_ROOT) -> None:
        self.repo_root = repo_root

    def write_synthetic_sample_resume(self) -> Path:
        """Replace ``pipeline/main_Resume-2.pdf`` with a synthetic anonymized sample PDF."""
        import pymupdf

        target_pdf = self.repo_root / "pipeline" / "main_Resume-2.pdf"
        doc = pymupdf.open()
        page = doc.new_page(width=612, height=792)
        y = 44.0
        for idx, line in enumerate(SYNTHETIC_RESUME_LINES):
            font_size = 14 if idx == 0 else (10.5 if line.isupper() and len(line) < 25 else 9.5)
            page.insert_text((42, y), line, fontsize=font_size, fontname="helv")
            if "github.com/example/portfolio" in line:
                page.insert_link(
                    {
                        "kind": pymupdf.LINK_URI,
                        "from": pymupdf.Rect(180, y - 10, 340, y + 3),
                        "uri": "https://github.com/example/portfolio",
                    }
                )
            y += 17.0 if idx <= 1 else 15.0
            if y > 750:
                page = doc.new_page(width=612, height=792)
                y = 44.0

        doc.set_metadata({})
        target_pdf.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(target_pdf), garbage=4, deflate=True)
        doc.close()
        return target_pdf

    def sanitize_demo_snapshots(self) -> Path:
        """Remove personal identifiers from ``Website/frontend/src/data/demoSnapshots.js``."""
        snap_path = self.repo_root / "Website" / "frontend" / "src" / "data" / "demoSnapshots.js"
        if not snap_path.is_file():
            return snap_path

        text = snap_path.read_text(encoding="utf-8")
        replacements = [
            ('"id": "kritansh-ubs-gto"', '"id": "sample-gto-intern"'),
            (
                '"label": "Kritansh Uppal \\u00d7 UBS GTO Intern 2027"',
                '"label": "Sample Candidate \\u00d7 Enterprise GTO Intern"',
            ),
            (
                '"label": "Kritansh Uppal × UBS GTO Intern 2027"',
                '"label": "Sample Candidate × Enterprise GTO Intern"',
            ),
            (
                '"subtitle": "Research.pdf vs. GTO_Summer Intern 2027.pdf (Pune / Hyderabad)"',
                '"subtitle": "Sample_Resume.pdf vs. Enterprise_Intern_JD.pdf"',
            ),
            (
                '"inputPreview": "Research.pdf vs. GTO_Summer Intern 2027.pdf"',
                '"inputPreview": "Sample_Resume.pdf vs. Enterprise_Intern_JD.pdf"',
            ),
            ('"fileName": "Research.pdf"', '"fileName": "Sample_Resume.pdf"'),
            ("Table Tennis, Chandigarh", "Varsity Athletics"),
            ("Creative Head, WOPI", "Creative Lead, Campus Tech Society"),
            ("WOPI", "Campus Tech Society"),
            ("PECFEST", "Annual Tech Fest"),
            ("PECathon 2025", "Annual Hackathon 2025"),
            ("Zimo One", "Example Tech Corp"),
            ("Punjab Engineering College", "Example Institute of Technology"),
            ("Kritansh Uppal", "Sample Candidate"),
        ]
        for old, new in replacements:
            text = text.replace(old, new)

        snap_path.write_text(text, encoding="utf-8")
        return snap_path

    def sanitize_demo_links(self) -> List[Path]:
        """Update ``?demo=kritansh-ubs-gto`` links across docs and presentation scripts."""
        updated: List[Path] = []
        candidates = [
            self.repo_root / "README.md",
            self.repo_root / "Website" / "frontend" / "README.md",
            self.repo_root / "scripts" / "build_presentation.py",
        ]
        for path in candidates:
            if not path.is_file():
                continue
            original = path.read_text(encoding="utf-8")
            cleaned = original.replace("?demo=kritansh-ubs-gto", "?demo=sample-gto-intern")
            if cleaned != original:
                path.write_text(cleaned, encoding="utf-8")
                updated.append(path)
        return updated

    def _iter_scan_files(self) -> Iterable[Path]:
        for path in sorted(self.repo_root.rglob("*")):
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if not path.is_file():
                continue
            if path.resolve() == Path(__file__).resolve():
                continue
            yield path

    def scan_for_pii(self) -> List[Tuple[str, str, str]]:
        """Scan text files and PDFs in the repository and return ``(rel_path, rule, match)`` findings."""
        import pypdf

        findings: List[Tuple[str, str, str]] = []
        for path in self._iter_scan_files():
            rel = str(path.relative_to(self.repo_root))
            suffix = path.suffix.lower()
            content = ""
            if suffix in TEXT_EXTENSIONS:
                try:
                    content = path.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
            elif suffix == ".pdf":
                try:
                    reader = pypdf.PdfReader(str(path))
                    content = "\n".join(page.extract_text() or "" for page in reader.pages)
                except Exception:
                    continue
            else:
                continue

            for rule_name, pattern in PII_PATTERNS:
                for match in pattern.finditer(content):
                    findings.append((rel, rule_name, match.group(0)))
        return findings

    def clean(self) -> List[Tuple[str, str, str]]:
        """Run all anonymization steps and then verify zero PII remains."""
        self.write_synthetic_sample_resume()
        self.sanitize_demo_snapshots()
        self.sanitize_demo_links()
        return self.scan_for_pii()


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean and audit personal information in SkillForge AI.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--clean", action="store_true", help="Remove/anonymize PII and verify clean state.")
    group.add_argument("--check", action="store_true", help="Audit repository for personal details without modifying.")
    args = parser.parse_args()

    cleaner = RepoPersonalInfoCleaner()
    findings = cleaner.clean() if args.clean else cleaner.scan_for_pii()

    if findings:
        print(f"Found {len(findings)} potential PII match(es):")
        for rel, rule, token in findings[:40]:
            print(f"  - {rel} [{rule}]: {token!r}")
        return 1

    print("Clean: zero personal information detected in repository text/PDF files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
