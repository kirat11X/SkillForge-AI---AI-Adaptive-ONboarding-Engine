"""Canonical skill taxonomy loader, normalizer, and metadata registry."""

from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, FrozenSet, List, Optional, Set, Tuple


BASE_ALIASES: Dict[str, str] = {
    "js": "javascript",
    "tf": "tensorflow",
    "cv": "computer vision",
    "postgres": "postgresql",
    "node": "nodejs",
    "node.js": "nodejs",
}

CANONICAL_TAXONOMY_PATH = Path(__file__).resolve().parents[3] / "skill_taxonomy_universal.json"


def norm_text(value: object) -> str:
    cleaned = str(value or "").strip().lower()
    return re.sub(r"\s+", " ", cleaned)


def pattern_to_phrase(pattern: Any) -> str:
    if not isinstance(pattern, list) or not pattern:
        return ""
    tokens: List[str] = []
    for token in pattern:
        if not isinstance(token, dict):
            return ""
        lower = token.get("LOWER")
        if not isinstance(lower, str):
            return ""
        normalized = norm_text(lower)
        if not normalized:
            return ""
        tokens.append(normalized)
    return norm_text(" ".join(tokens))


class SkillTaxonomy:
    """Single source of truth for skill canonicalization, aliases, patterns, and metadata."""

    def __init__(self, payload: Dict[str, Any], source_path: Optional[Path] = None) -> None:
        self.payload = payload
        self.source_path = source_path

        alias_map: Dict[str, str] = {}
        root_aliases = payload.get("aliases", {})
        if isinstance(root_aliases, dict):
            for alias, canonical in root_aliases.items():
                alias_norm = norm_text(alias)
                canonical_norm = norm_text(canonical)
                if alias_norm and canonical_norm:
                    alias_map[alias_norm] = canonical_norm

        for entry in payload.get("skills", []):
            if not isinstance(entry, dict):
                continue
            canonical = norm_text(entry.get("canonical_skill", ""))
            if not canonical:
                continue
            for alias in entry.get("aliases", []) or []:
                alias_norm = norm_text(alias)
                if alias_norm:
                    alias_map[alias_norm] = canonical
            pattern_phrase = pattern_to_phrase(entry.get("pattern"))
            if pattern_phrase and pattern_phrase != canonical:
                alias_map[pattern_phrase] = canonical

        for alias, canonical in BASE_ALIASES.items():
            alias_map[norm_text(alias)] = norm_text(canonical)

        self.alias_map: Dict[str, str] = alias_map

        # Build matcher terms & metadata indexes
        all_terms: Set[str] = set()
        term_to_canonical: Dict[str, str] = {}
        skill_to_category: Dict[str, str] = {}
        skill_to_sub_category: Dict[str, str] = {}
        skill_meta: Dict[str, Dict[str, str]] = {}
        canonical_to_terms: Dict[str, Set[str]] = {}
        canonical_skills_set: Set[str] = set()

        if isinstance(root_aliases, dict):
            for alias, target in root_aliases.items():
                alias_n = norm_text(alias)
                canonical_raw = norm_text(target)
                canonical_n = self.normalize(canonical_raw)
                if alias_n and canonical_raw:
                    term_to_canonical.setdefault(alias_n, canonical_raw)
                    all_terms.add(alias_n)
                if canonical_n:
                    canonical_to_terms.setdefault(canonical_n, {canonical_n})
                    if alias_n:
                        canonical_to_terms[canonical_n].add(alias_n)

        for entry in payload.get("skills", []):
            if not isinstance(entry, dict):
                continue
            raw_canonical = norm_text(entry.get("canonical_skill", ""))
            if not raw_canonical:
                continue

            canonical = self.normalize(raw_canonical)
            canonical_skills_set.add(canonical)

            raw_cat = entry.get("category")
            cat_for_keyword = raw_cat if raw_cat is not None else "General"
            cat_label = str(raw_cat or "").strip() or "uncategorized"
            sub_cat_label = str(entry.get("sub_category") or entry.get("subcategory") or "General")

            skill_to_category[raw_canonical] = cat_for_keyword
            skill_to_sub_category[raw_canonical] = sub_cat_label
            skill_meta[canonical] = {
                "category": "soft_skill" if "soft" in cat_label.lower() else "hard_skill",
                "taxonomy_category": cat_label,
                "sub_category": sub_cat_label.strip() or "General",
            }

            all_terms.add(raw_canonical)
            term_to_canonical[raw_canonical] = raw_canonical
            canonical_to_terms.setdefault(canonical, {canonical})

            for alias in entry.get("aliases", []) or []:
                alias_n = norm_text(alias)
                if not alias_n:
                    continue
                all_terms.add(alias_n)
                term_to_canonical.setdefault(alias_n, raw_canonical)
                canonical_to_terms[canonical].add(alias_n)

            pattern_phrase = pattern_to_phrase(entry.get("pattern"))
            if pattern_phrase:
                all_terms.add(pattern_phrase)
                term_to_canonical.setdefault(pattern_phrase, raw_canonical)
                canonical_to_terms[canonical].add(pattern_phrase)

        self.canonical_skills: Tuple[str, ...] = tuple(sorted(canonical_skills_set))
        self.all_terms: FrozenSet[str] = frozenset(all_terms)
        self.term_to_canonical: Dict[str, str] = term_to_canonical
        self.skill_to_category: Dict[str, str] = skill_to_category
        self.skill_to_sub_category: Dict[str, str] = skill_to_sub_category
        self.skill_meta: Dict[str, Dict[str, str]] = skill_meta
        self.canonical_to_terms: Dict[str, Set[str]] = canonical_to_terms

    def build_term_index(
        self,
        *,
        override_existing: bool = False,
        include_patterns: bool = True,
    ) -> Tuple[FrozenSet[str], Dict[str, str]]:
        """Build `(all_terms, term_to_canonical)` lookup maps with configurable precedence."""
        if not override_existing and include_patterns:
            return self.all_terms, self.term_to_canonical

        terms: Set[str] = set()
        mapping: Dict[str, str] = {}

        def assign(term: str, target: str) -> None:
            terms.add(term)
            if override_existing:
                mapping[term] = target
            else:
                mapping.setdefault(term, target)

        root_aliases = self.payload.get("aliases", {})
        if isinstance(root_aliases, dict):
            for alias, target in root_aliases.items():
                alias_n = norm_text(alias)
                canonical_raw = norm_text(target)
                if alias_n and canonical_raw:
                    assign(alias_n, canonical_raw)

        for entry in self.payload.get("skills", []):
            if not isinstance(entry, dict):
                continue
            raw_canonical = norm_text(entry.get("canonical_skill", ""))
            if not raw_canonical:
                continue
            assign(raw_canonical, raw_canonical)
            for alias in entry.get("aliases", []) or []:
                alias_n = norm_text(alias)
                if alias_n:
                    assign(alias_n, raw_canonical)
            if include_patterns:
                pattern_phrase = pattern_to_phrase(entry.get("pattern"))
                if pattern_phrase:
                    assign(pattern_phrase, raw_canonical)

        return frozenset(terms), mapping

    def normalize(self, skill: object) -> str:
        normalized = norm_text(skill)
        return self.alias_map.get(normalized, normalized)

    @classmethod
    def resolve_path(cls, path: Path | str | None = None) -> Optional[Path]:
        if path is not None:
            candidate = Path(path)
            return candidate if candidate.exists() else None
        root = Path(__file__).resolve().parents[1]
        repo_root = root.parents[1]
        env_path = os.getenv("SKILL_TAXONOMY_PATH", "").strip()
        candidates: List[Path] = []
        if env_path:
            candidates.append(Path(env_path))
        candidates.extend(
            [
                CANONICAL_TAXONOMY_PATH,
                repo_root / "skill_taxonomy_universal.json",
                repo_root / "skill_taxonomy_500plus(1).json",
                root / "module2" / "skill_taxonomy_500plus(1).json",
            ]
        )
        for candidate in candidates:
            if candidate.exists():
                return candidate
        return None

    @classmethod
    def from_file(cls, path: Path | str | None = None) -> "SkillTaxonomy":
        resolved = cls.resolve_path(path)
        if resolved is None:
            return cls({"aliases": {}, "skills": []}, source_path=None)
        payload = json.loads(resolved.read_text(encoding="utf-8"))
        return cls(payload, source_path=resolved)


@lru_cache(maxsize=4)
def get_taxonomy(path: Optional[str] = None) -> SkillTaxonomy:
    return SkillTaxonomy.from_file(path)
