"""Shared learning-resource normalization, placeholder filtering, and curation."""

from __future__ import annotations

import re
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple


GENERIC_RESOURCE_TITLES: frozenset[str] = frozenset(
    {
        "official documentation",
        "official tool documentation",
        "freecodecamp / youtube beginner tutorials",
        "hands-on labs",
    }
)

SYNTHETIC_PLACEHOLDER_TITLE_RE = re.compile(
    r"^.+\s+(?:guide|essentials|documentation|learning path|hands-on practice|practical exercises)$",
    re.IGNORECASE,
)

FALLBACK_METADATA_ENRICHMENTS: Dict[str, Dict[str, str]] = {
    "kaggle learn": {"platform": "Kaggle", "url": "https://www.kaggle.com/learn"},
    "mdn web docs": {"platform": "MDN", "url": "https://developer.mozilla.org/"},
    "freecodecamp": {"platform": "freeCodeCamp", "url": "https://www.freecodecamp.org/"},
    "freecodecamp / youtube beginner tutorials": {
        "platform": "freeCodeCamp",
        "url": "https://www.freecodecamp.org/",
    },
    "postman learning center": {"platform": "Postman", "url": "https://learning.postman.com/"},
    "owasp resources": {"platform": "OWASP", "url": "https://owasp.org/"},
    "nist guidance": {"platform": "NIST", "url": "https://csrc.nist.gov/"},
    "google re:work": {"platform": "Google", "url": "https://rework.withgoogle.com/"},
    "pmi resources": {"platform": "PMI", "url": "https://www.pmi.org/"},
    "cloud skill builder": {"platform": "AWS Skill Builder", "url": "https://skillbuilder.aws/"},
    "official documentation": {"platform": "Official Docs"},
    "official library documentation": {"platform": "Official Docs"},
    "official framework documentation": {"platform": "Official Docs"},
    "official tool documentation": {"platform": "Official Docs"},
}

FALLBACK_BUCKET_RULES: Dict[str, Set[str]] = {
    "cloud": {"aws", "azure", "gcp", "cloud", "terraform"},
    "devops": {"docker", "kubernetes", "ci/cd", "devops", "airflow", "monitoring", "mlops"},
    "data": {
        "sql",
        "excel",
        "pandas",
        "numpy",
        "statistics",
        "analytics",
        "analysis",
        "tableau",
        "power bi",
        "dashboard",
        "reporting",
    },
    "backend": {"api", "backend", "django", "flask", "fastapi", "database"},
    "frontend": {"html", "css", "javascript", "react", "frontend", "ui"},
    "security": {"security", "owasp", "siem", "threat"},
    "management": {"agile", "stakeholder", "communication", "documentation", "planning", "roadmap"},
}


class ResourceCatalog:
    """Shared helper for skill canonicalization, fallback buckets, and resource curation."""

    def __init__(
        self,
        alias_map: Optional[Mapping[str, Any]] = None,
        resource_fallbacks: Optional[Mapping[str, Any]] = None,
        minimum_named_resources: int = 2,
        maximum_named_resources: int = 3,
    ) -> None:
        self.alias_map = alias_map if isinstance(alias_map, Mapping) else {}
        self.resource_fallbacks = resource_fallbacks if isinstance(resource_fallbacks, Mapping) else {}
        self.minimum_named_resources = max(int(minimum_named_resources), 1)
        self.maximum_named_resources = max(int(maximum_named_resources), self.minimum_named_resources)

    @staticmethod
    def normalize_key(value: object) -> str:
        """Normalize a skill or title string for map lookup and deduplication."""
        return str(value or "").strip().lower()

    @staticmethod
    def resource_title(payload: object) -> str:
        """Extract stripped title string from a resource dictionary."""
        if isinstance(payload, Mapping):
            return str(payload.get("title") or "").strip()
        return ""

    def canonical_skill(self, value: object) -> str:
        """Follow alias chains in ``alias_map`` to the canonical skill key."""
        current = self.normalize_key(value)
        if not current:
            return ""

        visited: Set[str] = set()
        while current and current not in visited:
            visited.add(current)
            mapped = self.normalize_key(self.alias_map.get(current))
            if not mapped or mapped == current:
                break
            current = mapped
        return current

    def fallback_bucket_for_skill(self, skill: str) -> str:
        """Map a skill string to a domain fallback bucket name."""
        normalized = self.normalize_key(skill)
        for bucket, keywords in FALLBACK_BUCKET_RULES.items():
            if any(keyword in normalized for keyword in keywords):
                return bucket
        return "technical"

    def fallback_resources_with_bucket(self, skill: str) -> Tuple[str, List[Dict[str, Any]]]:
        """Return ``(bucket_name, fallback_resource_list)`` for a skill."""
        bucket = self.fallback_bucket_for_skill(skill)
        resources = self.resource_fallbacks.get(bucket, [])
        if not isinstance(resources, list) or not resources:
            bucket = "technical"
            resources = self.resource_fallbacks.get("technical", [])
        return bucket, resources if isinstance(resources, list) else []

    def fallback_resources(self, skill: str) -> List[Dict[str, Any]]:
        """Return fallback resource dictionaries for a skill."""
        _, resources = self.fallback_resources_with_bucket(skill)
        return resources

    def is_synthetic_placeholder(self, item: Mapping[str, Any]) -> bool:
        """Return True if a resource entry is a generic synthetic placeholder without URL."""
        title = self.resource_title(item)
        if not title:
            return True
        if item.get("url"):
            return False
        if self.normalize_key(title) in GENERIC_RESOURCE_TITLES:
            return True
        return bool(SYNTHETIC_PLACEHOLDER_TITLE_RE.match(title))

    def is_generic_placeholder_group(self, resources: List[Dict[str, Any]]) -> bool:
        """Return True when every titled item in ``resources`` is a synthetic placeholder."""
        titled = [item for item in resources if self.resource_title(item)]
        if not titled:
            return False
        return all(self.is_synthetic_placeholder(item) for item in titled)

    def enrich_fallback_item(self, item: Mapping[str, Any]) -> Dict[str, Any]:
        """Attach platform/url metadata to generic fallback entries when known."""
        enriched = dict(item)
        key = self.normalize_key(self.resource_title(enriched))
        meta = FALLBACK_METADATA_ENRICHMENTS.get(key)
        if meta:
            if not enriched.get("platform") and meta.get("platform"):
                enriched["platform"] = meta["platform"]
            if not enriched.get("url") and meta.get("url"):
                enriched["url"] = meta["url"]
        return enriched

    def merge_resources(
        self,
        *resource_groups: object,
        filter_placeholders: bool = False,
        allow_generic_fallbacks: bool = False,
    ) -> List[Dict[str, Any]]:
        """Deduplicate and merge multiple resource lists by normalized title."""
        merged: List[Dict[str, Any]] = []
        seen: Set[str] = set()

        for group in resource_groups:
            if not isinstance(group, list):
                continue
            for item in group:
                if not isinstance(item, dict):
                    continue
                title = self.resource_title(item)
                if not title:
                    continue
                if filter_placeholders and not allow_generic_fallbacks and self.is_synthetic_placeholder(item):
                    continue
                key = self.normalize_key(title)
                if key in seen:
                    continue
                seen.add(key)
                merged.append(
                    self.enrich_fallback_item(item)
                    if (filter_placeholders and allow_generic_fallbacks)
                    else item
                )
        return merged

    def curate_resources(self, resources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Select up to ``maximum_named_resources`` covering beginner/intermediate/advanced."""
        if len(resources) <= self.maximum_named_resources:
            return resources

        level_order = ("beginner", "intermediate", "advanced")
        selected: List[Dict[str, Any]] = []
        selected_titles: Set[str] = set()

        for level in level_order:
            for item in resources:
                title = self.resource_title(item)
                if not title:
                    continue
                key = self.normalize_key(title)
                if key in selected_titles or self.normalize_key(item.get("level")) != level:
                    continue
                selected.append(item)
                selected_titles.add(key)
                break
            if len(selected) >= self.maximum_named_resources:
                return selected[: self.maximum_named_resources]

        for item in resources:
            title = self.resource_title(item)
            if not title:
                continue
            key = self.normalize_key(title)
            if key in selected_titles:
                continue
            selected.append(item)
            selected_titles.add(key)
            if len(selected) >= self.maximum_named_resources:
                break

        return selected[: self.maximum_named_resources]

    def select_for_skill(
        self,
        skill: str,
        named_sources: Sequence[Tuple[str, object]],
        *,
        skip_embedded_placeholders: bool = False,
        embedded_source_name: str = "module6_embedded_resources",
        filter_placeholders: bool = False,
    ) -> Dict[str, Any]:
        """Select and annotate curated learning resources across prioritized bundles."""
        canonical = self.canonical_skill(skill)
        resource_sources: List[str] = []
        merged_resources: List[Dict[str, Any]] = []

        for source_name, resource_group in named_sources:
            curated_group = self.curate_resources(
                self.merge_resources(resource_group, filter_placeholders=filter_placeholders)
            )
            if (
                skip_embedded_placeholders
                and source_name == embedded_source_name
                and self.is_generic_placeholder_group(curated_group)
            ):
                curated_group = []
            if not curated_group:
                continue
            if not merged_resources:
                merged_resources = curated_group
                resource_sources.append(source_name)
                if len(merged_resources) >= self.minimum_named_resources:
                    break
                continue
            if len(merged_resources) >= self.minimum_named_resources:
                break
            merged_resources = self.curate_resources(
                self.merge_resources(merged_resources, curated_group, filter_placeholders=filter_placeholders)
            )
            resource_sources.append(source_name)
            if len(merged_resources) >= self.minimum_named_resources:
                break

        fallback_bucket, fallback_list = self.fallback_resources_with_bucket(canonical)
        fallback_used = False
        if len(merged_resources) < self.minimum_named_resources and fallback_list:
            merged_resources = self.merge_resources(
                merged_resources,
                fallback_list,
                filter_placeholders=filter_placeholders,
                allow_generic_fallbacks=True,
            )
            resource_sources.append(f"dataset_fallback_resources:{fallback_bucket}")
            fallback_used = True

        if not resource_sources:
            resource_sources.append(f"dataset_fallback_resources:{fallback_bucket}")
            fallback_used = True

        return {
            "resources": self.curate_resources(merged_resources),
            "resource_source": " + ".join(resource_sources),
            "resource_sources": resource_sources,
            "fallback_used": fallback_used,
        }
