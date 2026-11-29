from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Any, Set, Tuple


# -----------------------------
# CONFIG
# -----------------------------
SOFT_SKILLS = {
    "leadership", "communication", "teamwork", "strategy",
    "branding", "management", "logistics", "collaboration",
    "curiosity", "organization", "attention to detail",
    "problem solving", "adaptability",
}

SHORT_SKILL_BOUNDARY_RE = re.compile(r"[\w+#.-]")
CORPORATE_ORG_PREFIX_RE = re.compile(
    r"\b(?:global|our|the|an|a|this|that|your|their|its|each|every|any|"
    r"community|student|non-?profit|large|small|entire|whole|parent|host|"
    r"partner|client|external|internal|matrix|research|financial|leading|"
    r"public|private|cross-functional|international|modern|growing)\s*$"
)
CORPORATE_ORG_SUFFIX_RE = re.compile(r"^(?:'s|’s|\s+(?:of|that|which|to|for|in|across|with)\b)")


# -----------------------------
# HELPERS
# -----------------------------
def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.lower().strip())


def pattern_to_phrase(pattern: Any) -> str:
    if not isinstance(pattern, list) or not pattern:
        return ""

    tokens = []
    for token in pattern:
        if not isinstance(token, dict):
            return ""
        lower = token.get("LOWER")
        if not isinstance(lower, str):
            return ""
        normalized = normalize_text(lower)
        if not normalized:
            return ""
        tokens.append(normalized)

    return normalize_text(" ".join(tokens))


# -----------------------------
# SECTION DETECTION
# -----------------------------
def detect_section(text: str, start_char: int) -> str:
    text_lower = text.lower()

    section_keywords = {
        "project": ["project", "projects"],
        "experience": ["experience", "internship", "work"],
        "education": ["education", "university", "college"],
        "skills": ["skills", "technical skills"]
    }

    window = text_lower[max(0, start_char - 300):start_char]

    for section, keywords in section_keywords.items():
        for kw in keywords:
            if kw in window:
                return section

    return "general"


# -----------------------------
# CGPA EXTRACTION
# -----------------------------
def extract_cgpa(text: str):
    patterns = [
        r'(cgpa|gpa)[^\d]{0,10}(\d\.\d+)',
        r'(\d\.\d+)\s*/\s*10',
        r'(\d\.\d+)\s*/\s*4'
    ]

    for pattern in patterns:
        match = re.search(pattern, text.lower())
        if match:
            value = float(match.group(2) if len(match.groups()) > 1 else match.group(1))
            return {
                "value": value,
                "raw": match.group(0),
                "scale": "10" if "/10" in match.group(0) else "4"
            }

    return None


# -----------------------------
# TAXONOMY LOADER
# -----------------------------
def load_taxonomy(path: str):
    data = json.loads(Path(path).read_text())

    skill_to_category = {}
    skill_to_sub_category = {}
    all_terms = set()
    term_to_canonical = {}

    # Root-level aliases (e.g., nlp -> natural language processing)
    for alias, canonical in data.get("aliases", {}).items():
        alias_n = normalize_text(alias)
        canonical_n = normalize_text(canonical)
        if alias_n and canonical_n:
            term_to_canonical.setdefault(alias_n, canonical_n)
            all_terms.add(alias_n)

    for entry in data.get("skills", []):
        if not isinstance(entry, dict):
            continue
        skill_raw = entry.get("canonical_skill")
        if not skill_raw:
            continue

        skill = normalize_text(skill_raw)
        category = entry.get("category", "General")
        sub_category = entry.get("sub_category") or entry.get("subcategory") or "General"

        skill_to_category[skill] = category
        skill_to_sub_category[skill] = str(sub_category)
        all_terms.add(skill)
        term_to_canonical.setdefault(skill, skill)

        for alias in entry.get("aliases", []):
            alias_n = normalize_text(alias)
            all_terms.add(alias_n)
            term_to_canonical.setdefault(alias_n, skill)

        pattern_phrase = pattern_to_phrase(entry.get("pattern"))
        if pattern_phrase:
            all_terms.add(pattern_phrase)
            term_to_canonical.setdefault(pattern_phrase, skill)

    return all_terms, skill_to_category, skill_to_sub_category, term_to_canonical


# -----------------------------
# MATCHER
# -----------------------------
def extract_matches(text: str, skills: Set[str], term_to_canonical: Dict[str, str]):
    """
    Fast matcher: token n-gram search against taxonomy terms.
    Avoids O(num_skills * text_len) regex scans.
    """
    matches = []
    seen = set()

    token_spans = [
        (m.group(0), m.start(), m.end())
        for m in re.finditer(r"[\w]+(?:[+#]+|(?:[.-][\w]+)+)?", text)
    ]
    if not token_spans:
        return matches

    # Max words in a taxonomy term controls n-gram size.
    max_len = max((len(term.split()) for term in skills), default=1)
    max_len = min(max_len, 8)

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


# -----------------------------
# MAIN BUILDER (IMPORTANT)
# -----------------------------
def build_output(text: str, matches: List[Dict], skill_to_category: Dict, skill_to_sub_category: Dict):
    skill_data = {}

    for m in matches:
        skill = m["skill"]
        section = detect_section(text, m["start"])
        category = skill_to_category.get(skill, "General")
        sub_category = skill_to_sub_category.get(skill, "General")

        if skill not in skill_data:
            skill_data[skill] = {
                "confidence": 1.0,
                "source": ["keyword"],
                "mentions": 0,
                "contexts": set(),
                "category": "soft_skill" if (skill in SOFT_SKILLS or str(category).strip().lower() == "soft skills") else "hard_skill",
                "taxonomy_category": category,
                "sub_category": sub_category,
                "sections": set(),
                "evidence": [],
            }

        skill_data[skill]["mentions"] += 1
        skill_data[skill]["contexts"].add(section)
        skill_data[skill]["sections"].add(section)

        evidence_list = skill_data[skill]["evidence"]
        if len(evidence_list) < 3:
            snippet = _extract_evidence_snippet(text, m["start"], m["end"])
            if snippet and snippet not in evidence_list:
                evidence_list.append(snippet)

    # Convert sets → lists
    for skill in skill_data:
        skill_data[skill]["contexts"] = list(skill_data[skill]["contexts"])
        skill_data[skill]["sections"] = list(skill_data[skill]["sections"])

    # CGPA
    cgpa = extract_cgpa(text)
    if cgpa:
        skill_data["__cgpa__"] = cgpa

    # META
    skill_data["__meta__"] = {
        "skills_count": len(skill_data) - (1 if "__cgpa__" in skill_data else 0),
        "semantic_device": "cpu"
    }

    return skill_data


# -----------------------------
# PIPELINE CLASS
# -----------------------------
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


class LayerAExtractor:
    def __init__(self, taxonomy_path: str):
        self.skills, self.skill_to_category, self.skill_to_sub_category, self.term_to_canonical = load_taxonomy(taxonomy_path)

    def _add_match(
        self,
        skill_data: Dict[str, Any],
        skill: str,
        section: str,
        snippet: str,
    ) -> None:
        if skill not in skill_data:
            category = self.skill_to_category.get(skill, "General")
            sub_category = self.skill_to_sub_category.get(skill, "General")
            skill_data[skill] = {
                "confidence": 1.0,
                "source": ["keyword"],
                "mentions": 0,
                "contexts": set(),
                "category": "soft_skill" if (skill in SOFT_SKILLS or str(category).strip().lower() == "soft skills") else "hard_skill",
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

        # Fallback: capture any skills in unsectioned parts of raw_text
        for m in extract_matches(text, self.skills, self.term_to_canonical):
            skill = m["skill"]
            if skill in seen_structured_skills:
                continue
            section = detect_section(text, m["start"])
            snippet = _extract_evidence_snippet(text, m["start"], m["end"])
            self._add_match(skill_data, skill, section, snippet)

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


# -----------------------------
# CLI
# -----------------------------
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
