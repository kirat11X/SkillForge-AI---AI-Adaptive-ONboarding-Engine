from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from shared.taxonomy import SkillTaxonomy, norm_text, pattern_to_phrase  # noqa: E402
from shared.utils import SOFT_SKILL_NAMES, extract_cgpa  # noqa: E402


SOFT_SKILLS = set(SOFT_SKILL_NAMES)

SHORT_SKILL_BOUNDARY_RE = re.compile(r"[\w+#.-]")
CORPORATE_ORG_PREFIX_RE = re.compile(
    r"\b(?:global|our|the|an|a|this|that|your|their|its|each|every|any|"
    r"community|student|non-?profit|large|small|entire|whole|parent|host|"
    r"partner|client|external|internal|matrix|research|financial|leading|"
    r"public|private|cross-functional|international|modern|growing)\s*$"
)
CORPORATE_ORG_SUFFIX_RE = re.compile(r"^(?:'s|’s|\s+(?:of|that|which|to|for|in|across|with)\b)")

SECTION_CONTEXT_MAP = {
    "projects": "project",
    "project": "project",
    "experience": "experience",
    "skills": "skills",
    "education": "education",
    "achievements": "other",
    "leadership_roles": "leadership",
    "leadership_experience": "leadership",
    "leadership experience": "leadership",
    "certifications": "skills",
}


def normalize_text(text: str) -> str:
    return norm_text(text)


def detect_section(text: str, start_char: int) -> str:
    text_lower = text.lower()
    section_keywords = {
        "project": ["project", "projects"],
        "experience": ["experience", "internship", "work"],
        "education": ["education", "university", "college"],
        "skills": ["skills", "technical skills"],
    }
    window = text_lower[max(0, start_char - 300):start_char]
    for section, keywords in section_keywords.items():
        for kw in keywords:
            if kw in window:
                return section
    return "general"


def load_taxonomy(path: str):
    taxonomy = SkillTaxonomy.from_file(path)
    return (
        set(taxonomy.all_terms),
        dict(taxonomy.skill_to_category),
        dict(taxonomy.skill_to_sub_category),
        dict(taxonomy.term_to_canonical),
    )


def extract_matches(text: str, skills: Set[str], term_to_canonical: Dict[str, str]):
    """Fast matcher: token n-gram search against taxonomy terms."""
    matches = []
    seen = set()

    token_spans = [
        (m.group(0), m.start(), m.end())
        for m in re.finditer(
            r"(?i:ci/cd|tcp/ip|ui/ux|pub/sub|ar/vr)|[\w]+(?:[+#]+|(?:[.-][\w]+)+)?",
            text,
        )
    ]
    if not token_spans:
        return matches

    max_len = min(max((len(term.split()) for term in skills), default=1), 8)
    norm_tokens = [normalize_text(tok) for tok, _, _ in token_spans]

    for i in range(len(token_spans)):
        for n in range(max_len, 0, -1):
            j = i + n
            if j > len(token_spans):
                continue
            phrase = " ".join(norm_tokens[i:j]).strip()
            if phrase not in skills:
                continue

            canonical = term_to_canonical.get(phrase, phrase)
            start = token_spans[i][1]
            end = token_spans[j - 1][2]

            if len(phrase) <= 2 or canonical in {"c", "r", "go"}:
                if start > 0 and SHORT_SKILL_BOUNDARY_RE.match(text[start - 1]):
                    continue
                if end < len(text) and SHORT_SKILL_BOUNDARY_RE.match(text[end]):
                    continue

            if phrase == "teams" or canonical == "teams":
                if i == 0 or norm_tokens[i - 1] not in {"microsoft", "ms"}:
                    continue

            if phrase == "organization" or canonical == "organization":
                prefix_window = text[max(0, start - 40):start].lower()
                suffix_window = text[end:min(len(text), end + 20)].lower()
                if CORPORATE_ORG_PREFIX_RE.search(prefix_window) or CORPORATE_ORG_SUFFIX_RE.search(suffix_window):
                    continue

            dedupe_key = (canonical, start, end)
            if dedupe_key in seen:
                continue
            seen.add(dedupe_key)

            matches.append(
                {
                    "skill": canonical,
                    "matched_text": text[start:end],
                    "start": start,
                    "end": end,
                }
            )

    return matches


def _extract_evidence_snippet(text: str, start: int, end: int, radius: int = 45) -> str:
    snip_start = max(0, start - radius)
    snip_end = min(len(text), end + radius)
    snippet = re.sub(r"\s+", " ", text[snip_start:snip_end]).strip()
    if snip_start > 0:
        snippet = "..." + snippet
    if snip_end < len(text):
        snippet = snippet + "..."
    return snippet


def _record_skill_match(
    skill_data: Dict[str, Any],
    skill: str,
    section: str,
    snippet: str,
    skill_to_category: Dict[str, str],
    skill_to_sub_category: Dict[str, str],
) -> None:
    if skill not in skill_data:
        category = skill_to_category.get(skill, "General")
        sub_category = skill_to_sub_category.get(skill, "General")
        is_soft = skill in SOFT_SKILLS or str(category).strip().lower() == "soft skills"
        skill_data[skill] = {
            "confidence": 1.0,
            "source": ["keyword"],
            "mentions": 0,
            "contexts": set(),
            "category": "soft_skill" if is_soft else "hard_skill",
            "taxonomy_category": category,
            "sub_category": sub_category,
            "sections": set(),
            "evidence": [],
        }

    skill_data[skill]["mentions"] += 1
    skill_data[skill]["contexts"].add(section)
    skill_data[skill]["sections"].add(section)

    evidence_list = skill_data[skill]["evidence"]
    if len(evidence_list) < 3 and snippet and snippet not in evidence_list:
        evidence_list.append(snippet)


def _finalize_skill_data(skill_data: Dict[str, Any], text: str) -> Dict[str, Any]:
    for skill in skill_data:
        skill_data[skill]["contexts"] = list(skill_data[skill]["contexts"])
        skill_data[skill]["sections"] = list(skill_data[skill]["sections"])

    cgpa = extract_cgpa(text)
    if cgpa:
        skill_data["__cgpa__"] = cgpa

    skill_data["__meta__"] = {
        "skills_count": len(skill_data) - (1 if "__cgpa__" in skill_data else 0),
        "semantic_device": "cpu",
    }
    return skill_data


def _linearize_table_rows(tables: List[Dict[str, Any]]) -> List[Tuple[str, str]]:
    """Return (row_text, context) pairs from Module 1 extracted tables."""
    linearized: List[Tuple[str, str]] = []
    for table in tables:
        if not isinstance(table, dict):
            continue
        headers = [str(h).strip() for h in (table.get("headers") or []) if str(h).strip()]
        table_ctx = "skills" if any("skill" in h.lower() for h in headers) else "general"
        for row in table.get("rows") or []:
            if isinstance(row, dict):
                parts = [f"{k}: {v}" for k, v in row.items() if str(v).strip()]
                row_text = "; ".join(parts)
            elif isinstance(row, list):
                row_text = " | ".join(str(cell).strip() for cell in row if str(cell).strip())
            elif isinstance(row, str):
                row_text = row.strip()
            else:
                row_text = ""
            if row_text:
                linearized.append((row_text, table_ctx))
    return linearized


def build_output(text: str, matches: List[Dict], skill_to_category: Dict, skill_to_sub_category: Dict):
    skill_data: Dict[str, Any] = {}
    for m in matches:
        section = detect_section(text, m["start"])
        snippet = _extract_evidence_snippet(text, m["start"], m["end"])
        _record_skill_match(skill_data, m["skill"], section, snippet, skill_to_category, skill_to_sub_category)
    return _finalize_skill_data(skill_data, text)


class LayerAExtractor:
    """Taxonomy-driven keyword skill extractor with section and table awareness."""

    def __init__(
        self,
        taxonomy_path: str,
        *,
        override_aliases: bool = False,
        include_patterns: bool = True,
    ):
        self.taxonomy = SkillTaxonomy.from_file(taxonomy_path)
        all_terms, term_map = self.taxonomy.build_term_index(
            override_existing=override_aliases,
            include_patterns=include_patterns,
        )
        self.skills = set(all_terms)
        self.skill_to_category = dict(self.taxonomy.skill_to_category)
        self.skill_to_sub_category = dict(self.taxonomy.skill_to_sub_category)
        self.term_to_canonical = dict(term_map)

    def _add_match(self, skill_data: Dict[str, Any], skill: str, section: str, snippet: str) -> None:
        _record_skill_match(
            skill_data,
            skill,
            section,
            snippet,
            self.skill_to_category,
            self.skill_to_sub_category,
        )

    def run(
        self,
        text: str,
        sections: Dict[str, Any] | None = None,
        tables: List[Dict[str, Any]] | None = None,
    ):
        if sections is None and tables is None:
            matches = extract_matches(text, self.skills, self.term_to_canonical)
            return build_output(text, matches, self.skill_to_category, self.skill_to_sub_category)

        skill_data: Dict[str, Any] = {}
        seen_structured_skills: Set[str] = set()

        for section_name, content in (sections or {}).items():
            if isinstance(content, list):
                sec_text = "\n".join(str(item).strip() for item in content if str(item).strip())
            elif isinstance(content, str):
                sec_text = content.strip()
            else:
                sec_text = ""
            if not sec_text:
                continue

            context = SECTION_CONTEXT_MAP.get(str(section_name).strip().lower(), "general")
            for m in extract_matches(sec_text, self.skills, self.term_to_canonical):
                skill = m["skill"]
                seen_structured_skills.add(skill)
                snippet = _extract_evidence_snippet(sec_text, m["start"], m["end"])
                self._add_match(skill_data, skill, context, snippet)

        for row_text, table_ctx in _linearize_table_rows(tables or []):
            for m in extract_matches(row_text, self.skills, self.term_to_canonical):
                skill = m["skill"]
                seen_structured_skills.add(skill)
                snippet = _extract_evidence_snippet(row_text, m["start"], m["end"])
                self._add_match(skill_data, skill, table_ctx, snippet)

        for m in extract_matches(text, self.skills, self.term_to_canonical):
            skill = m["skill"]
            if skill in seen_structured_skills:
                continue
            section = detect_section(text, m["start"])
            snippet = _extract_evidence_snippet(text, m["start"], m["end"])
            self._add_match(skill_data, skill, section, snippet)

        return _finalize_skill_data(skill_data, text)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("input_file", nargs="?", default=None)
    parser.add_argument("taxonomy_file", nargs="?", default=None)
    parser.add_argument("output_file", nargs="?", default=None)
    parser.add_argument("--input", dest="input_opt", default=None)
    parser.add_argument("--taxonomy", dest="taxonomy_opt", default=None)
    parser.add_argument("--output", default=None)

    args = parser.parse_args()
    input_path = args.input_opt or args.input_file
    taxonomy_path = args.taxonomy_opt or args.taxonomy_file
    output_path = args.output or args.output_file

    if not input_path or not taxonomy_path:
        parser.error("Input and taxonomy are required. Provide positional args or --input/--taxonomy.")

    text = Path(input_path).read_text(encoding="utf-8")
    extractor = LayerAExtractor(taxonomy_path)
    result = extractor.run(text)
    output_json = json.dumps(result, indent=2)

    if output_path:
        output_target = Path(output_path)
        output_target.parent.mkdir(parents=True, exist_ok=True)
        output_target.write_text(output_json, encoding="utf-8")

    print(output_json)
