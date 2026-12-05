"""Backward-compatible alias exports backed by shared.taxonomy.SkillTaxonomy."""

from __future__ import annotations

from typing import Dict

from .taxonomy import (
    BASE_ALIASES,
    CANONICAL_TAXONOMY_PATH,
    get_taxonomy,
    norm_text as _norm,
    pattern_to_phrase as _pattern_to_phrase,
)


def _load_taxonomy() -> Dict[str, object]:
    return get_taxonomy().payload


def _build_aliases() -> Dict[str, str]:
    return dict(get_taxonomy().alias_map)


SKILL_ALIASES = get_taxonomy().alias_map


def normalize_skill_name(skill: str) -> str:
    return get_taxonomy().normalize(skill)
