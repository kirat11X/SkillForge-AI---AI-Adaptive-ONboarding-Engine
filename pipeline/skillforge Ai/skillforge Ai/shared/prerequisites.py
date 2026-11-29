from __future__ import annotations

from typing import Any, Dict, Iterable, List, Mapping, Set, Tuple

try:
    import networkx as nx
except Exception:  # pragma: no cover
    nx = None


# Domain-level implied prerequisite map: knowing a higher-order skill implies
# baseline working proficiency in its foundational prerequisites.
DOMAIN_IMPLIED_PREREQUISITES: Dict[str, List[str]] = {
    "pytorch": [
        "python",
        "numpy",
        "pandas",
        "deep learning",
        "machine learning",
    ],
    "tensorflow": [
        "python",
        "numpy",
        "pandas",
        "deep learning",
        "machine learning",
    ],
    "scikit-learn": [
        "python",
        "numpy",
        "pandas",
        "machine learning",
    ],
    "machine learning": [
        "python",
        "numpy",
        "pandas",
        "scikit-learn",
        "statistics",
        "probability",
        "feature engineering",
        "model evaluation",
        "data analysis",
        "data cleaning",
        "algorithms",
    ],
    "deep learning": [
        "machine learning",
        "python",
        "numpy",
        "pandas",
        "neural networks",
        "scikit-learn",
        "statistics",
        "feature engineering",
    ],
    "ai": [
        "machine learning",
        "python",
        "numpy",
        "pandas",
        "statistics",
        "algorithms",
        "data analysis",
    ],
    "artificial intelligence": [
        "machine learning",
        "python",
        "numpy",
        "pandas",
        "statistics",
        "algorithms",
    ],
    "data science": [
        "python",
        "pandas",
        "numpy",
        "data analysis",
        "statistics",
        "sql",
        "data visualization",
        "machine learning",
    ],
    "computer vision": [
        "deep learning",
        "machine learning",
        "python",
        "numpy",
        "opencv",
    ],
    "nlp": [
        "machine learning",
        "deep learning",
        "python",
        "pandas",
        "numpy",
    ],
    "natural language processing": [
        "machine learning",
        "deep learning",
        "python",
        "pandas",
        "numpy",
    ],
    "llms": [
        "python",
        "nlp",
        "deep learning",
        "machine learning",
    ],
    "large language models": [
        "python",
        "nlp",
        "deep learning",
        "machine learning",
    ],
    "kubernetes": [
        "docker",
        "linux",
        "networking",
    ],
    "next.js": [
        "react",
        "javascript",
        "html",
        "css",
    ],
    "react": [
        "javascript",
        "html",
        "css",
    ],
    "fastapi": [
        "python",
        "rest api",
        "apis",
    ],
    "django": [
        "python",
        "sql",
        "rest api",
    ],
    "spring boot": [
        "java",
    ],
    "gin": [
        "go",
    ],
}

LANGUAGE_AGNOSTIC_SOURCES = {
    "apis",
    "rest api",
    "http",
    "sql",
    "docker",
    "kubernetes",
    "linux",
    "git",
    "ci/cd",
    "microservices",
    "graphql",
}

PROGRAMMING_LANGUAGES = {
    "java",
    "python",
    "go",
    "javascript",
    "typescript",
    "c",
    "c++",
    "c#",
    "ruby",
    "rust",
    "php",
    "scala",
    "kotlin",
    "swift",
}


def _norm(value: object) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _display_label(value: object) -> str:
    normalized = _norm(value)
    if not normalized:
        return ""
    overrides = {
        "ai": "AI",
        "ml": "ML",
        "nlp": "NLP",
        "sql": "SQL",
        "numpy": "NumPy",
        "pandas": "Pandas",
        "pytorch": "PyTorch",
        "tensorflow": "TensorFlow",
        "scikit-learn": "Scikit-learn",
        "fastapi": "FastAPI",
        "next.js": "Next.js",
        "html": "HTML",
        "css": "CSS",
        "apis": "APIs",
        "rest api": "REST API",
    }
    if normalized in overrides:
        return overrides[normalized]
    return " ".join(tok.capitalize() for tok in normalized.split())


def infer_implied_prerequisites(
    resume_combined: Mapping[str, Any],
    skill_graph: Mapping[str, Any] | None = None,
    min_source_score: float = 2.5,
    excluded_prerequisites: Iterable[str] | None = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Infer unwritten prerequisite skills from demonstrated advanced skills.

    Inferred scores are capped at <= 4.5 (0.45 normalized) so they never override
    explicitly demonstrated proficiency and do not distort role mapping.
    Returns (enriched_resume_combined, verified_prerequisites).
    """
    excluded_set = {_norm(item) for item in (excluded_prerequisites or []) if _norm(item)}
    enriched: Dict[str, Any] = {
        k: (dict(v) if isinstance(v, dict) else v)
        for k, v in resume_combined.items()
    }

    graph = None
    if nx is not None and isinstance(skill_graph, Mapping) and skill_graph:
        graph = nx.DiGraph()
        for src, neighbors in skill_graph.items():
            s = _norm(src)
            if not s:
                continue
            graph.add_node(s)
            if isinstance(neighbors, list):
                for item in neighbors:
                    if isinstance(item, dict):
                        t = _norm(item.get("skill"))
                        if t:
                            graph.add_edge(s, t)

    strong_sources: List[Tuple[str, float, float]] = []
    for skill_name, payload in resume_combined.items():
        if str(skill_name).startswith("__") or not isinstance(payload, dict):
            continue
        contexts = {_norm(c) for c in (payload.get("contexts") or []) if _norm(c)}
        if not (contexts & {"experience", "project"}):
            continue
        score = float(payload.get("resulting_score", 0.0) or 0.0)
        conf = float(payload.get("confidence", 0.0) or 0.0)
        if score >= min_source_score or conf >= 0.7:
            strong_sources.append((_norm(skill_name), score, conf))

    # Highest-scoring advanced skills take precedence as the `implied_by` source
    strong_sources.sort(key=lambda item: (-item[1], -item[2], item[0]))

    verified_map: Dict[str, Dict[str, Any]] = {}
    for source_skill, source_score, source_conf in strong_sources:
        prereq_hops: Dict[str, int] = {}
        for p in DOMAIN_IMPLIED_PREREQUISITES.get(source_skill, []):
            np_skill = _norm(p)
            if np_skill and np_skill != source_skill:
                prereq_hops[np_skill] = 1
        if graph is not None and source_skill in graph:
            lengths = nx.single_source_shortest_path_length(graph.reverse(copy=False), source_skill)
            for anc, dist in lengths.items():
                if dist >= 1 and anc != source_skill:
                    if source_skill in LANGUAGE_AGNOSTIC_SOURCES and anc in PROGRAMMING_LANGUAGES:
                        continue
                    prev = prereq_hops.get(anc)
                    if prev is None or dist < prev:
                        prereq_hops[anc] = int(dist)

        for prereq in sorted(prereq_hops.keys()):
            if prereq in excluded_set:
                continue
            hop_dist = prereq_hops[prereq]
            raw_credit = source_score * (0.75 ** hop_dist)
            if hop_dist == 1:
                inferred_score_10 = round(min(4.5, max(3.0, raw_credit)), 4)
            else:
                inferred_score_10 = round(min(4.5, raw_credit), 4)
            inferred_conf = round(min(0.85, max(0.55, source_conf * (0.85 ** hop_dist))), 4)

            existing = enriched.get(prereq)
            existing_score = float(existing.get("resulting_score", 0.0) or 0.0) if isinstance(existing, dict) else 0.0
            if existing_score >= inferred_score_10:
                continue

            if isinstance(existing, dict):
                existing["resulting_score"] = inferred_score_10
                existing["confidence"] = max(float(existing.get("confidence", 0.0) or 0.0), inferred_conf)
                sources = list(existing.get("source", []))
                if "prerequisite_inference" not in sources:
                    sources.append("prerequisite_inference")
                existing["source"] = sources
                existing["inferred_from_prerequisite"] = True
                existing["implied_by"] = source_skill
            else:
                enriched[prereq] = {
                    "resulting_score": inferred_score_10,
                    "confidence": inferred_conf,
                    "keyword_confidence": 0.0,
                    "semantic_confidence": inferred_conf,
                    "source": ["prerequisite_inference"],
                    "mentions": 1,
                    "contexts": ["project"],
                    "category": "hard_skill",
                    "taxonomy_category": "Programming",
                    "sub_category": "General",
                    "inferred_from_prerequisite": True,
                    "implied_by": source_skill,
                }

            if prereq not in verified_map:
                verified_map[prereq] = {
                    "skill": _display_label(prereq),
                    "raw_skill": prereq,
                    "implied_by": _display_label(source_skill),
                    "implied_score": round(inferred_score_10 / 10.0, 4),
                    "resume_score": inferred_score_10,
                    "status": "fulfilled",
                    "reason": (
                        f"Prerequisite recognized as fulfilled through demonstrated proficiency in "
                        f"{_display_label(source_skill)}"
                    ),
                }

    meta = enriched.get("__meta__")
    if isinstance(meta, dict):
        meta["skills_count"] = len([k for k in enriched if not str(k).startswith("__")])
        meta["inferred_prerequisites_count"] = len(verified_map)

    return enriched, list(verified_map.values())
