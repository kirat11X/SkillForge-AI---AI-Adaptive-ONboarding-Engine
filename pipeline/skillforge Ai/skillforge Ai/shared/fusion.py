"""Adaptive fusion logic for keyword and semantic skill signals."""

from __future__ import annotations

from typing import Dict, Iterable, List, Set

from shared.aliases import normalize_skill_name


DEFAULT_KEYWORD_WEIGHT = 0.6
DEFAULT_SEMANTIC_WEIGHT = 0.4
HIGH_CONFIDENCE_KEYWORD_THRESHOLD = 0.9
HIGH_CONFIDENCE_KEYWORD_WEIGHTS = (0.8, 0.2)
SEMANTIC_ONLY_BOOST_THRESHOLD = 0.8
SEMANTIC_ONLY_BOOST_AMOUNT = 0.05
MATCH_COUNT_BOOST_PER_EXTRA = 0.03
MATCH_COUNT_BOOST_CAP = 0.12


def _canonical_skills(skills: Iterable[str]) -> Set[str]:
    return {normalize_skill_name(skill) for skill in skills}


def _clip_score(score: float) -> float:
    return max(0.0, min(1.0, score))


def _match_count_boost(match_count: int) -> float:
    if match_count <= 1:
        return 0.0
    return min((match_count - 1) * MATCH_COUNT_BOOST_PER_EXTRA, MATCH_COUNT_BOOST_CAP)


class SkillSignalFusion:
    """Fuses keyword and semantic skill signals into normalized confidence scores."""

    def __init__(
        self,
        keyword_weight: float = DEFAULT_KEYWORD_WEIGHT,
        semantic_weight: float = DEFAULT_SEMANTIC_WEIGHT,
        high_conf_keyword_threshold: float = HIGH_CONFIDENCE_KEYWORD_THRESHOLD,
        high_conf_weights: tuple[float, float] = HIGH_CONFIDENCE_KEYWORD_WEIGHTS,
        semantic_only_boost_threshold: float = SEMANTIC_ONLY_BOOST_THRESHOLD,
        semantic_only_boost_amount: float = SEMANTIC_ONLY_BOOST_AMOUNT,
    ) -> None:
        self.keyword_weight = keyword_weight
        self.semantic_weight = semantic_weight
        self.high_conf_keyword_threshold = high_conf_keyword_threshold
        self.high_conf_weights = high_conf_weights
        self.semantic_only_boost_threshold = semantic_only_boost_threshold
        self.semantic_only_boost_amount = semantic_only_boost_amount

    def fuse(
        self,
        keyword_output: Dict[str, dict] | None,
        semantic_output: Dict[str, Dict[str, float]] | None,
        valid_skills: Iterable[str],
    ) -> Dict[str, Dict[str, object]]:
        """Merge keyword and semantic outputs into the strict final schema."""
        allowed_skills = _canonical_skills(valid_skills)
        keyword_output = keyword_output or {}
        semantic_output = semantic_output or {}

        keyword_scores: Dict[str, float] = {}
        for skill, payload in keyword_output.items():
            canonical_skill = normalize_skill_name(skill)
            if canonical_skill not in allowed_skills or not isinstance(payload, dict):
                continue
            try:
                keyword_scores[canonical_skill] = _clip_score(float(payload.get("keyword_score", 0.0)))
            except (TypeError, ValueError):
                continue

        semantic_scores: Dict[str, float] = {}
        semantic_match_counts: Dict[str, int] = {}
        for skill, payload in semantic_output.items():
            canonical_skill = normalize_skill_name(skill)
            if canonical_skill not in allowed_skills or not isinstance(payload, dict):
                continue
            try:
                semantic_scores[canonical_skill] = _clip_score(float(payload.get("semantic_score", 0.0)))
                semantic_match_counts[canonical_skill] = int(payload.get("match_count", 1))
            except (TypeError, ValueError):
                continue

        merged_skills = sorted(set(keyword_scores) | set(semantic_scores))
        final_output: Dict[str, Dict[str, object]] = {}

        for skill in merged_skills:
            keyword_score = keyword_scores.get(skill)
            semantic_score = semantic_scores.get(skill)
            match_count = semantic_match_counts.get(skill, 1)
            sources: List[str] = []

            if keyword_score is not None:
                sources.append("keyword")
            if semantic_score is not None:
                sources.append("semantic")

            if keyword_score is not None and semantic_score is not None:
                if keyword_score > self.high_conf_keyword_threshold:
                    kw_weight, sem_weight = self.high_conf_weights
                else:
                    kw_weight, sem_weight = self.keyword_weight, self.semantic_weight
                confidence = (kw_weight * keyword_score) + (sem_weight * semantic_score)
                confidence += _match_count_boost(match_count)
            elif keyword_score is not None:
                confidence = keyword_score
            else:
                confidence = semantic_score if semantic_score is not None else 0.0
                if confidence > self.semantic_only_boost_threshold:
                    confidence += self.semantic_only_boost_amount
                confidence += _match_count_boost(match_count)

            final_output[skill] = {
                "confidence": round(_clip_score(confidence), 4),
                "source": sources,
            }

        return final_output


_DEFAULT_FUSION = SkillSignalFusion()


def fuse_skill_outputs(
    keyword_output: Dict[str, dict] | None,
    semantic_output: Dict[str, Dict[str, float]] | None,
    valid_skills: Iterable[str],
) -> Dict[str, Dict[str, object]]:
    """Merge keyword and semantic outputs into the strict final schema."""
    return _DEFAULT_FUSION.fuse(keyword_output, semantic_output, valid_skills)
