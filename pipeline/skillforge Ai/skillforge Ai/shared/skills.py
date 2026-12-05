"""Shared canonical skill inventory backed by shared.taxonomy.SkillTaxonomy."""

from __future__ import annotations

from typing import List

from .taxonomy import get_taxonomy


def _load_skills() -> List[str]:
    return list(get_taxonomy().canonical_skills)


SKILLS = _load_skills()
