"""Unified semantic skill extraction pipeline and payload builder."""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Sequence, Set

from shared.aliases import normalize_skill_name
from shared.embedding_utils import get_model_device
from shared.fusion import SkillSignalFusion, fuse_skill_outputs
from shared.semantic_matcher import (
    TECH_KEYWORDS,
    TextUnit,
    get_skill_store,
    is_informative_text,
    match_semantic_skills,
)
from shared.skills import SKILLS
from shared.taxonomy import SkillTaxonomy, get_taxonomy
from shared.utils import compile_phrase_pattern, extract_cgpa


SECTION_LABELS = {
    "achievements": "other",
    "certifications": "skills",
    "education": "other",
    "experience": "experience",
    "professional experience": "experience",
    "employment": "experience",
    "projects": "projects",
    "project experience": "projects",
    "skills": "skills",
    "technical skills": "skills",
    "summary": "other",
}

SECTION_ALIASES = {
    "skills": "skills",
    "projects": "project",
    "project": "project",
    "experience": "experience",
    "education": "education",
    "achievements": "other",
    "leadership_roles": "other",
    "certifications": "skills",
}

SECTION_KEYWORD_BONUS = {
    "skills": 0.05,
    "project": 0.15,
    "experience": 0.20,
    "education": 0.02,
    "other": 0.03,
    "general": 0.00,
}

PHRASE_SPLIT_PATTERN = re.compile(r"[,:;|/]+|\b(?:and|with|using|via|including|through)\b", re.IGNORECASE)
SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+")


def _clean_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u2022", " ").replace("•", " ")).strip()


def _normalize_context(context: str | None) -> str:
    if not context:
        return "unknown"
    normalized = re.sub(r"[^a-z\s]", " ", context.lower())
    normalized = " ".join(normalized.split())
    return SECTION_LABELS.get(normalized, "unknown")


def _is_section_heading(line: str) -> str | None:
    candidate = re.sub(r"[^a-zA-Z\s]", " ", line).lower()
    candidate = " ".join(candidate.split())
    return candidate if candidate in SECTION_LABELS else None


def _normalize_input_text(text: str) -> str:
    return text if isinstance(text, str) else ""


def _split_sentences_by_section(text: str) -> List[TextUnit]:
    current_context = "unknown"
    sentence_units: List[TextUnit] = []

    for raw_line in text.splitlines():
        line = _clean_text(raw_line)
        if not line:
            continue

        heading = _is_section_heading(line)
        if heading:
            current_context = _normalize_context(heading)
            continue

        for sentence in SENTENCE_SPLIT_PATTERN.split(line):
            cleaned_sentence = _clean_text(sentence)
            if not cleaned_sentence:
                continue
            sentence_units.append(TextUnit(text=cleaned_sentence, context=current_context, origin="sentence"))

    if sentence_units:
        return sentence_units

    fallback_sentences = SENTENCE_SPLIT_PATTERN.split(_clean_text(text))
    return [
        TextUnit(text=_clean_text(sentence), context="unknown", origin="sentence")
        for sentence in fallback_sentences
        if _clean_text(sentence)
    ]


def _extract_phrases(sentences: Sequence[TextUnit]) -> List[TextUnit]:
    phrase_units: List[TextUnit] = []
    for sentence in sentences:
        segments = [segment.strip() for segment in PHRASE_SPLIT_PATTERN.split(sentence.text)]
        for segment in segments:
            phrase = _clean_text(segment)
            word_count = len(phrase.split())
            if 2 <= word_count <= 12:
                phrase_units.append(TextUnit(text=phrase, context=sentence.context, origin="phrase"))
    return phrase_units


def _dedupe_units(units: Iterable[TextUnit]) -> List[TextUnit]:
    deduped: List[TextUnit] = []
    seen = set()
    for unit in units:
        normalized_text = " ".join(unit.text.lower().split())
        if normalized_text in seen:
            continue
        seen.add(normalized_text)
        deduped.append(TextUnit(text=normalized_text, context=_normalize_context(unit.context), origin=unit.origin))
    return deduped


def _contains_known_skill_token(text: str) -> bool:
    lowered_text = text.lower()
    for skill in SKILLS:
        canonical_skill = normalize_skill_name(skill)
        tokens = canonical_skill.replace(".", " ").replace("-", " ").split()
        if len(canonical_skill) > 2 and canonical_skill in lowered_text:
            return True
        if len(canonical_skill) <= 2 and re.search(rf"\b{re.escape(canonical_skill)}\b", lowered_text):
            return True
        if any(token in lowered_text for token in tokens if len(token) > 2):
            return True
    return any(keyword in lowered_text for keyword in TECH_KEYWORDS)


def _filter_text_units(units: Sequence[TextUnit]) -> List[TextUnit]:
    filtered: List[TextUnit] = []
    for unit in units:
        minimum_words = 2 if unit.origin == "phrase" else 3
        if len(unit.text.split()) < minimum_words:
            continue
        if is_informative_text(unit.text) or _contains_known_skill_token(unit.text):
            filtered.append(unit)
    return _dedupe_units(filtered)


def _normalize_keyword_output(keyword_output: dict | None) -> dict:
    if not isinstance(keyword_output, dict):
        return {}
    normalized_output: Dict[str, dict] = {}
    valid_skills = {normalize_skill_name(skill) for skill in SKILLS}

    for skill, payload in keyword_output.items():
        canonical_skill = normalize_skill_name(skill)
        if canonical_skill not in valid_skills or not isinstance(payload, dict):
            continue
        normalized_output[canonical_skill] = payload
    return normalized_output


def flatten_sections(section_payload: Dict[str, Any] | None) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for section_name, value in (section_payload or {}).items():
        if isinstance(value, list):
            merged = "\n".join(str(item).strip() for item in value if str(item).strip())
        elif isinstance(value, str):
            merged = value.strip()
        else:
            merged = ""
        if merged:
            out[section_name] = merged
    return out


def normalize_section_key(section: str) -> str:
    key = re.sub(r"[^a-z_]", "", str(section or "").lower())
    return SECTION_ALIASES.get(key, "general")


def extract_semantic_keyword_seed(
    raw_text: str,
    sections: Dict[str, str],
    variants: Dict[str, Set[str]],
) -> Dict[str, dict]:
    keyword_data: Dict[str, dict] = defaultdict(lambda: {"mentions": 0, "contexts": set()})
    search_spaces = {"general": raw_text}
    for section, text in sections.items():
        if text.strip():
            search_spaces[normalize_section_key(section)] = text

    compiled_patterns: Dict[str, List[re.Pattern[str]]] = {}
    for skill, terms in variants.items():
        patterns = [compile_phrase_pattern(term) for term in sorted(terms) if len(term) >= 2]
        if patterns:
            compiled_patterns[skill] = patterns

    for section, text in search_spaces.items():
        if not text:
            continue
        normalized_text = text.lower()
        for skill, patterns in compiled_patterns.items():
            section_hits = sum(len(pattern.findall(normalized_text)) for pattern in patterns)
            if section_hits <= 0:
                continue
            keyword_data[skill]["mentions"] += section_hits
            keyword_data[skill]["contexts"].add(section)

    keyword_output: Dict[str, dict] = {}
    for skill, data in keyword_data.items():
        mentions = int(data["mentions"])
        contexts = sorted(set(data["contexts"]))
        section_bonus = max((SECTION_KEYWORD_BONUS.get(ctx, 0.0) for ctx in contexts), default=0.0)
        keyword_score = min(1.0, 0.55 + (0.10 * mentions) + section_bonus)
        keyword_output[skill] = {
            "keyword_score": round(keyword_score, 4),
            "mentions": mentions,
            "contexts": contexts,
        }
    return keyword_output


class SemanticPipeline:
    """Object-oriented coordinator for semantic skill matching and payload synthesis."""

    def __init__(
        self,
        fusion: SkillSignalFusion | None = None,
        taxonomy: SkillTaxonomy | None = None,
    ) -> None:
        self.fusion = fusion or SkillSignalFusion()
        self.taxonomy = taxonomy or get_taxonomy()

    def run(self, text: str, keyword_output: dict) -> dict:
        normalized_text = _normalize_input_text(text)
        normalized_keyword_output = _normalize_keyword_output(keyword_output)

        if not normalized_text.strip():
            return self.fusion.fuse(normalized_keyword_output, {}, SKILLS)

        sentence_units = _split_sentences_by_section(normalized_text)
        phrase_units = _extract_phrases(sentence_units)
        text_units = _filter_text_units([*sentence_units, *phrase_units])

        if not text_units:
            return self.fusion.fuse(normalized_keyword_output, {}, SKILLS)

        try:
            skill_store = get_skill_store(SKILLS)
            semantic_output = match_semantic_skills(text_units, skill_store)
        except Exception:
            semantic_output = {}
        return self.fusion.fuse(normalized_keyword_output, semantic_output, SKILLS)

    def build_semantic_payload(
        self,
        raw_text: str,
        sections: Dict[str, Any],
        input_path: str,
        taxonomy: SkillTaxonomy | None = None,
    ) -> Dict[str, Any]:
        active_taxonomy = taxonomy or self.taxonomy
        section_texts = flatten_sections(sections)
        keyword_seed = extract_semantic_keyword_seed(
            raw_text,
            section_texts,
            active_taxonomy.canonical_to_terms,
        )
        semantic_output = self.run(raw_text, keyword_seed)

        final_output: Dict[str, Any] = {}
        all_skills = sorted(set(keyword_seed.keys()) | set(semantic_output.keys()))
        for skill in all_skills:
            canonical = active_taxonomy.normalize(skill)
            fused = semantic_output.get(canonical, semantic_output.get(skill, {}))
            keyword = keyword_seed.get(canonical, keyword_seed.get(skill, {}))
            contexts = keyword.get("contexts", [])
            mentions = int(keyword.get("mentions", 0))
            if not contexts and fused:
                contexts = ["general"]
            if mentions == 0 and fused:
                mentions = 1

            meta = active_taxonomy.skill_meta.get(
                canonical,
                {"category": "hard_skill", "taxonomy_category": "uncategorized", "sub_category": "General"},
            )
            final_output[canonical] = {
                "confidence": float(fused.get("confidence", keyword.get("keyword_score", 0.0))),
                "source": list(fused.get("source", ["keyword"] if keyword else [])),
                "mentions": mentions,
                "contexts": contexts,
                "category": meta["category"],
                "taxonomy_category": meta["taxonomy_category"],
                "sub_category": meta["sub_category"],
                "sections": contexts,
            }

        final_output["__cgpa__"] = extract_cgpa(raw_text)
        final_output["__meta__"] = {
            "input_path": input_path,
            "semantic_device": get_model_device(),
            "skills_count": len(all_skills),
        }
        return final_output


_DEFAULT_SEMANTIC_PIPELINE = SemanticPipeline()


def run_semantic_pipeline(text: str, keyword_output: dict) -> dict:
    """Run the semantic pipeline and return confidence + source per skill."""
    return _DEFAULT_SEMANTIC_PIPELINE.run(text, keyword_output)


def run_semantic_pipeline_batch(items: Sequence[tuple[str, dict]]) -> List[dict]:
    """Optional batch helper for bulk resume processing."""
    return [run_semantic_pipeline(text, keyword_output) for text, keyword_output in items]
