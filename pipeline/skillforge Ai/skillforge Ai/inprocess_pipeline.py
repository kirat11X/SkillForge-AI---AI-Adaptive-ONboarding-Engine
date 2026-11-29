from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path
from threading import Lock
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


SKILLFORGE_ROOT = Path(__file__).resolve().parent
PIPELINE_DIR = SKILLFORGE_ROOT.parents[1]
JD_REQ_DIR = SKILLFORGE_ROOT / "module_3_jd" / "jd_req"

RESUME_TAXONOMY_PATH = PIPELINE_DIR / "skill_taxonomy_500plus(1).json"
JD_TAXONOMY_PATH = RESUME_TAXONOMY_PATH
DATASET_V7_PATH = SKILLFORGE_ROOT / "module5" / "profession_mapping_engine_dataset_v7.json"
RESOURCES_JSON_PATH = SKILLFORGE_ROOT / "module7" / "resources.json"

os.environ.setdefault("SKILL_TAXONOMY_PATH", str(RESUME_TAXONOMY_PATH))

# Keep SKILLFORGE_ROOT first so `module2.*`, `module_1_Parse_extractor.*`, `shared.*` resolve cleanly,
# and add JD_REQ_DIR after so `module_3_jd.jd_req.run_jd_scoring_pipeline`'s top-level
# `module2_Keyword` / `module2_semantic` imports never collide with `module2.module2_*`.
if str(SKILLFORGE_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILLFORGE_ROOT))
if str(JD_REQ_DIR) not in sys.path:
    sys.path.append(str(JD_REQ_DIR))

from module_1_Parse_extractor.main_extraction import parse_resume  # noqa: E402
from module2 import combine as module2_combine  # noqa: E402
from module2.module2_Keyword.lay1 import LayerAExtractor as ResumeLayerAExtractor  # noqa: E402
from module2.module2_semantic.personB_pipeline import run_semantic_pipeline as run_resume_semantic_pipeline  # noqa: E402
from module_3_jd import main_extraction as jd_main_extraction  # noqa: E402
from module_3_jd.jd_req import run_jd_scoring_pipeline as jd_scoring  # noqa: E402
from module4.gapengine import build_gap_json  # noqa: E402
from module5.profession_mapper import build_profession_mapping  # noqa: E402
from module6.graph_info import GraphEngine  # noqa: E402
from module7.resource_layer import LearningResourceLayer  # noqa: E402
from module8.reasoning_engine import ReasoningEngine  # noqa: E402
from shared.aliases import normalize_skill_name  # noqa: E402
from shared.embedding_utils import get_model_device as get_resume_model_device  # noqa: E402
from shared.prerequisites import infer_implied_prerequisites  # noqa: E402
from shared.semantic_matcher import get_skill_store as get_resume_skill_store  # noqa: E402
from shared.semantic_matcher import get_skill_store as get_jd_skill_store  # noqa: E402
from shared.skills import SKILLS as RESUME_SKILLS  # noqa: E402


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

_CACHE_LOCK = Lock()
_DATASET_V7: Optional[Dict[str, Any]] = None
_RESOURCES_DATA: Optional[Dict[str, Any]] = None
_RESUME_EXTRACTOR: Optional[ResumeLayerAExtractor] = None
_RESUME_SKILL_META: Optional[Dict[str, Dict[str, str]]] = None
_RESUME_VARIANTS: Optional[Dict[str, Set[str]]] = None
_JD_TAXONOMY_MAPS: Optional[Tuple[Dict[str, Set[str]], Dict[str, str], Dict[str, str]]] = None


def _get_dataset_v7() -> Dict[str, Any]:
    global _DATASET_V7
    if _DATASET_V7 is None:
        with _CACHE_LOCK:
            if _DATASET_V7 is None:
                _DATASET_V7 = json.loads(DATASET_V7_PATH.read_text(encoding="utf-8"))
    return _DATASET_V7


def _get_resources_data() -> Dict[str, Any]:
    global _RESOURCES_DATA
    if _RESOURCES_DATA is None:
        with _CACHE_LOCK:
            if _RESOURCES_DATA is None:
                _RESOURCES_DATA = json.loads(RESOURCES_JSON_PATH.read_text(encoding="utf-8"))
    return _RESOURCES_DATA


def _get_resume_extractor() -> ResumeLayerAExtractor:
    global _RESUME_EXTRACTOR
    if _RESUME_EXTRACTOR is None:
        with _CACHE_LOCK:
            if _RESUME_EXTRACTOR is None:
                _RESUME_EXTRACTOR = ResumeLayerAExtractor(str(RESUME_TAXONOMY_PATH))
    return _RESUME_EXTRACTOR


def _pattern_to_phrase(pattern: Any) -> str:
    if not isinstance(pattern, list) or not pattern:
        return ""
    tokens: List[str] = []
    for token in pattern:
        if not isinstance(token, dict):
            return ""
        lower = token.get("LOWER")
        if not isinstance(lower, str):
            return ""
        normalized = normalize_skill_name(lower)
        if not normalized:
            return ""
        tokens.append(normalized)
    return normalize_skill_name(" ".join(tokens))


def _get_resume_taxonomy_artifacts() -> Tuple[Dict[str, Dict[str, str]], Dict[str, Set[str]]]:
    global _RESUME_SKILL_META, _RESUME_VARIANTS
    if _RESUME_SKILL_META is None or _RESUME_VARIANTS is None:
        with _CACHE_LOCK:
            if _RESUME_SKILL_META is None or _RESUME_VARIANTS is None:
                payload = json.loads(RESUME_TAXONOMY_PATH.read_text(encoding="utf-8"))
                meta: Dict[str, Dict[str, str]] = {}
                variants: Dict[str, Set[str]] = {}
                for entry in payload.get("skills", []):
                    if not isinstance(entry, dict):
                        continue
                    canonical = normalize_skill_name(entry.get("canonical_skill", ""))
                    if not canonical:
                        continue
                    category_label = str(entry.get("category", "") or "").strip()
                    sub_category_label = str(entry.get("sub_category") or entry.get("subcategory") or "").strip()
                    is_soft = "soft" in category_label.lower()
                    meta[canonical] = {
                        "category": "soft_skill" if is_soft else "hard_skill",
                        "taxonomy_category": category_label or "uncategorized",
                        "sub_category": sub_category_label or "General",
                    }
                    variants.setdefault(canonical, {canonical})
                    for alias in entry.get("aliases", []) or []:
                        alias_norm = normalize_skill_name(alias)
                        if alias_norm:
                            variants[canonical].add(alias_norm)
                    pattern_phrase = _pattern_to_phrase(entry.get("pattern"))
                    if pattern_phrase:
                        variants[canonical].add(pattern_phrase)

                for alias, target in payload.get("aliases", {}).items():
                    canonical = normalize_skill_name(target)
                    alias_norm = normalize_skill_name(alias)
                    if not canonical:
                        continue
                    variants.setdefault(canonical, {canonical})
                    if alias_norm:
                        variants[canonical].add(alias_norm)

                _RESUME_SKILL_META = meta
                _RESUME_VARIANTS = variants
    return _RESUME_SKILL_META, _RESUME_VARIANTS


def _get_jd_taxonomy_maps() -> Tuple[Dict[str, Set[str]], Dict[str, str], Dict[str, str]]:
    global _JD_TAXONOMY_MAPS
    if _JD_TAXONOMY_MAPS is None:
        with _CACHE_LOCK:
            if _JD_TAXONOMY_MAPS is None:
                _JD_TAXONOMY_MAPS = jd_scoring._load_taxonomy_maps(JD_TAXONOMY_PATH)
    return _JD_TAXONOMY_MAPS


def warm_up_resources() -> Dict[str, Any]:
    """Preload datasets, taxonomies, and SkillStore embeddings into memory."""
    dataset = _get_dataset_v7()
    resources = _get_resources_data()
    _get_resume_extractor()
    _get_resume_taxonomy_artifacts()
    canonical_to_terms, _, _ = _get_jd_taxonomy_maps()

    semantic_warmed = False
    try:
        import importlib.util

        if importlib.util.find_spec("sentence_transformers") is not None:
            get_resume_skill_store(RESUME_SKILLS)
            get_jd_skill_store(sorted(canonical_to_terms.keys()) or RESUME_SKILLS)
            semantic_warmed = True
    except Exception:
        semantic_warmed = False

    return {
        "dataset_roles": len(dataset.get("roles", {})) if isinstance(dataset, dict) else 0,
        "resource_overrides": len(resources) if isinstance(resources, dict) else 0,
        "semantic_warmed": semantic_warmed,
    }


def _flatten_sections(section_payload: Dict[str, Any]) -> Dict[str, str]:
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


def _normalize_section(section: str) -> str:
    key = re.sub(r"[^a-z_]", "", str(section or "").lower())
    return SECTION_ALIASES.get(key, "general")


def _compile_phrase_pattern(phrase: str) -> re.Pattern:
    escaped = re.escape(phrase)
    if re.fullmatch(r"[a-z0-9]+", phrase):
        pattern = rf"\b{escaped}\b"
    else:
        pattern = rf"(?<!\w){escaped}(?!\w)"
    return re.compile(pattern, re.IGNORECASE)


def _extract_semantic_keyword_seed(
    raw_text: str,
    sections: Dict[str, str],
    variants: Dict[str, Set[str]],
) -> Dict[str, dict]:
    keyword_data: Dict[str, dict] = defaultdict(lambda: {"mentions": 0, "contexts": set()})
    search_spaces = {"general": raw_text}
    for section, text in sections.items():
        if text.strip():
            search_spaces[_normalize_section(section)] = text

    compiled_patterns: Dict[str, List[re.Pattern]] = {}
    for skill, terms in variants.items():
        patterns = [_compile_phrase_pattern(term) for term in sorted(terms) if len(term) >= 2]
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


def _extract_cgpa(text: str) -> Optional[dict]:
    patterns = [
        re.compile(r"(?i)\b(?:cgpa|gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)\s*/\s*(10|4(?:\.0)?)"),
        re.compile(r"(?i)\b(?:cgpa|gpa)\s*[:\-]?\s*(\d{1,2}(?:\.\d{1,2})?)"),
    ]
    for pattern in patterns:
        match = pattern.search(text or "")
        if not match:
            continue
        value = match.group(1)
        scale = match.group(2) if len(match.groups()) >= 2 else None
        out = {"value": float(value), "raw": match.group(0).strip()}
        if scale:
            out["scale"] = scale
        return out
    return None


def _run_module2_semantic(
    raw_text: str,
    sections: Dict[str, Any],
    input_path: str,
) -> Dict[str, Any]:
    skill_meta, variants = _get_resume_taxonomy_artifacts()
    section_texts = _flatten_sections(sections)
    keyword_seed = _extract_semantic_keyword_seed(raw_text, section_texts, variants)
    semantic_output = run_resume_semantic_pipeline(raw_text, keyword_seed)

    final_output: Dict[str, Any] = {}
    all_skills = sorted(set(keyword_seed.keys()) | set(semantic_output.keys()))
    for skill in all_skills:
        canonical = normalize_skill_name(skill)
        fused = semantic_output.get(canonical, semantic_output.get(skill, {}))
        keyword = keyword_seed.get(canonical, keyword_seed.get(skill, {}))
        contexts = keyword.get("contexts", [])
        mentions = int(keyword.get("mentions", 0))
        if not contexts and fused:
            contexts = ["general"]
        if mentions == 0 and fused:
            mentions = 1

        meta = skill_meta.get(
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

    final_output["__cgpa__"] = _extract_cgpa(raw_text)
    final_output["__meta__"] = {
        "input_path": input_path,
        "semantic_device": get_resume_model_device(),
        "skills_count": len(all_skills),
    }
    return final_output


def _run_module2_combine(
    keyword_data: Dict[str, Any],
    semantic_data: Dict[str, Any],
    raw_text: str,
) -> Dict[str, Any]:
    merged = module2_combine._merge_skill_payloads(keyword_data, semantic_data)
    cgpa_payload = semantic_data.get("__cgpa__") or keyword_data.get("__cgpa__")
    candidate_level_profile = module2_combine._infer_candidate_level_profile(
        cgpa_payload,
        semantic_data,
        raw_text=raw_text,
    )
    combined_scores = module2_combine._build_final_scores(
        merged,
        cgpa_payload=cgpa_payload,
        experience_months=float(candidate_level_profile.get("estimated_experience_months", 0.0) or 0.0),
    )

    combined_scores["__cgpa__"] = cgpa_payload
    combined_scores["__meta__"] = {
        "keyword_json": "in-memory",
        "semantic_json": "in-memory",
        "skills_count": len([k for k in combined_scores.keys() if not k.startswith("__")]),
        "candidate_level_profile": candidate_level_profile,
        "scoring_formula": {
            "confidence_fusion": "0.6*keyword_confidence + 0.4*semantic_confidence",
            "strength_engine": "SkillScore = SectionWeight + FrequencyWeight + ContextWeight",
            "education_engine": "EducationScore = min(5, CGPA_on_10_scale * 0.5) for hard skills when context includes education",
            "normalized_strength": "min(10, raw_strength/2), with a soft-skill normalized-strength cap applied afterward",
            "both_sources_multiplier": 1.15,
            "single_source_multiplier": 0.75,
            "hard_skill_multiplier": module2_combine.HARD_SKILL_MULTIPLIER,
            "soft_skill_multiplier": module2_combine.SOFT_SKILL_MULTIPLIER,
            "section_weights": module2_combine.HARD_CONTEXT_WEIGHTS,
            "soft_skill_section_weights": module2_combine.SOFT_CONTEXT_WEIGHTS,
            "hard_context_bonus": module2_combine.HARD_CONTEXT_BONUS,
            "soft_skill_context_bonus": module2_combine.SOFT_CONTEXT_BONUS,
            "soft_skill_normalized_strength_cap": module2_combine.SOFT_SKILL_NORMALIZED_STRENGTH_CAP,
            "cgpa_application_policy": "CGPA boost applies only to hard skills that appear in education context.",
        },
    }
    return combined_scores


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def _write_outputs(
    output_dir: Path,
    resume_path: Path,
    results: Dict[str, Any],
    jd_keyword_json: Dict[str, Any],
    jd_semantic_json: Dict[str, Any],
) -> None:
    out_m1 = output_dir / "resume" / "module_1"
    out_m2 = output_dir / "resume" / "module_2"
    out_m2_a = out_m2 / "A"
    out_m2_b = out_m2 / "B"
    out_m3 = output_dir / "jd" / "module_3"
    out_m3_combined = out_m3 / "COMBINED"
    out_m3_kw = out_m3 / "module2_Keyword"
    out_m3_sem = out_m3 / "module2_semantic"
    out_m4 = output_dir / "module_4"
    out_m5 = output_dir / "module_5"
    out_m6 = output_dir / "module_6"
    out_m6_graphs = out_m6 / "Graphs"
    out_m7 = output_dir / "module_7"
    out_m8 = output_dir / "module_8"

    for directory in (
        output_dir,
        out_m1,
        out_m2,
        out_m2_a,
        out_m2_b,
        out_m3,
        out_m3_combined,
        out_m3_kw,
        out_m3_sem,
        out_m4,
        out_m5,
        out_m6,
        out_m6_graphs,
        out_m7,
        out_m8,
    ):
        directory.mkdir(parents=True, exist_ok=True)

    (out_m1 / f"{resume_path.stem}.txt").write_text(
        str(results["resume_parsed"].get("raw_text", "")),
        encoding="utf-8",
    )
    _write_json(out_m2_a / "layer_a_keywords.json", results["resume_keywords"])
    _write_json(out_m2_b / "layer_a_semantic_resume.json", results["resume_semantic"])
    _write_json(out_m2 / "Module_2_combined.json", results["resume_combined"])

    if results["mode"] == "jd_comparison":
        (out_m3 / "jd_resulting_text.txt").write_text(
            str(results["jd_parsed"].get("resulting_text", "")),
            encoding="utf-8",
        )
        _write_json(out_m3 / "jd_parsed_output.json", results["jd_parsed"])
        _write_json(out_m3_kw / "layer_a_keywords.json", jd_keyword_json)
        _write_json(out_m3_sem / "layer_a_semantic_resume.json", jd_semantic_json)
        _write_json(out_m3_combined / "layer_a_combined_scored.json", results["jd_combined"])

    _write_json(out_m4 / "gapengine_output.json", results["gap_data"])
    _write_json(out_m5 / "profession_mapping_output.json", results["mapping_data"])
    _write_json(out_m6 / "adaptive_path_output.json", results["roadmap_data"])
    _write_json(out_m6 / "roadmap_jd.json", results["roadmap_data"].get("jd_requirement_roadmap", {}))

    profession_tracks = results["roadmap_data"].get("profession_roadmaps", [])
    first_prof_track = profession_tracks[0] if isinstance(profession_tracks, list) and profession_tracks else {}
    _write_json(out_m6 / "roadmap_profession.json", first_prof_track)

    try:
        from module6 import graph_browser

        roadmap_data = results["roadmap_data"]
        primary_track = {
            "graph": roadmap_data.get("graph", {}),
            "title": roadmap_data.get("__meta__", {}).get("primary_track_type", "primary_roadmap"),
        }
        if isinstance(primary_track.get("graph"), dict) and primary_track.get("graph"):
            graph_browser._write_graph(primary_track, out_m6_graphs / "roadmap.html")
        jd_track = roadmap_data.get("jd_requirement_roadmap", {})
        if isinstance(jd_track, dict) and jd_track:
            graph_browser._write_graph(jd_track, out_m6_graphs / "roadmap_jd.html")
        if isinstance(profession_tracks, list):
            if profession_tracks and isinstance(profession_tracks[0], dict):
                graph_browser._write_graph(profession_tracks[0], out_m6_graphs / "roadmap_profession.html")
            for idx, track in enumerate(profession_tracks, start=1):
                if not isinstance(track, dict):
                    continue
                top_role = track.get("top_role", {})
                role_name = top_role.get("role") if isinstance(top_role, dict) else None
                suffix = graph_browser._slugify(role_name or f"profession_{idx}")
                graph_browser._write_graph(track, out_m6_graphs / f"roadmap_profession_{idx}_{suffix}.html")
    except Exception:
        pass

    _write_json(out_m7 / "learning_resources_output.json", results["resources_data"])
    _write_json(out_m8 / "reasoning_trace_output.json", results["reasoning_data"])
    (out_m8 / "reasoning_trace.txt").write_text(
        str(results["reasoning_data"].get("report_text") or ""),
        encoding="utf-8",
    )


def run_pipeline_inprocess(
    resume_path: Path | str,
    jd_path: Path | str | None = None,
    jd_text: str | None = None,
    output_dir: Path | str | None = None,
    infer_prerequisites: bool = True,
    excluded_prerequisites: Iterable[str] | None = None,
) -> Dict[str, Any]:
    """Run the full SkillForge AI pipeline in memory without subprocesses or chdir."""
    resolved_resume = Path(resume_path).resolve()
    if not resolved_resume.is_file():
        raise FileNotFoundError(f"Resume input not found: {resolved_resume}")

    # Module 1: Parse resume
    resume_parsed = parse_resume(str(resolved_resume))
    raw_text = str(resume_parsed.get("raw_text", ""))
    sections = resume_parsed.get("sections", {})
    tables = resume_parsed.get("tables", [])

    # Module 2A: Keyword extraction with structured sections & tables
    resume_extractor = _get_resume_extractor()
    resume_keywords = resume_extractor.run(raw_text, sections=sections, tables=tables)

    # Module 2B: Semantic extraction
    resume_semantic = _run_module2_semantic(raw_text, sections, str(resolved_resume))

    # Module 2C: Combine & score
    resume_combined = _run_module2_combine(resume_keywords, resume_semantic, raw_text)
    dataset_v7 = _get_dataset_v7()
    if infer_prerequisites:
        resume_for_downstream, inferred_prereqs = infer_implied_prerequisites(
            resume_combined,
            skill_graph=dataset_v7.get("skill_graph"),
            excluded_prerequisites=excluded_prerequisites,
        )
    else:
        resume_for_downstream, inferred_prereqs = resume_combined, []
    candidate_level_profile = resume_for_downstream.get("__meta__", {}).get("candidate_level_profile", {})

    # Module 3 & 4: JD comparison vs resume-only discovery
    jd_keyword_json: Dict[str, Any] = {}
    jd_semantic_json: Dict[str, Any] = {}
    has_jd_text = jd_text is not None and bool(str(jd_text).strip())

    if jd_path is not None or has_jd_text:
        mode = "jd_comparison"
        if jd_path is not None:
            resolved_jd = Path(jd_path).resolve()
            if not resolved_jd.is_file():
                raise FileNotFoundError(f"Job description input not found: {resolved_jd}")
            jd_parsed = jd_main_extraction.parse_job_description(str(resolved_jd))
            jd_input_ref = resolved_jd
        else:
            jd_raw = str(jd_text or "")
            jd_sections = jd_main_extraction.split_sections(jd_raw)
            jd_resulting_text = jd_main_extraction.build_resulting_text(jd_raw, jd_sections, [])
            jd_parsed = {
                "raw_text": jd_raw,
                "resulting_text": jd_resulting_text,
                "sections": jd_sections,
                "hyperlinks": [],
                "tables": [],
            }
            jd_input_ref = Path("jd_text_input.txt")

        jd_scoring_text = str(jd_parsed.get("resulting_text") or jd_parsed.get("raw_text") or "")
        canonical_to_terms, category_map, sub_category_map = _get_jd_taxonomy_maps()
        jd_keyword_json = jd_scoring._extract_keyword_json(jd_scoring_text, JD_TAXONOMY_PATH)
        jd_semantic_json = jd_scoring._extract_semantic_json(
            jd_scoring_text,
            jd_keyword_json,
            category_map,
            sub_category_map,
            jd_input_ref,
        )
        jd_combined = jd_scoring._combine_keyword_semantic_for_jd(
            jd_text=jd_scoring_text,
            keyword_json=jd_keyword_json,
            semantic_json=jd_semantic_json,
            canonical_to_terms=canonical_to_terms,
            category_map=category_map,
            sub_category_map=sub_category_map,
            input_text_path=jd_input_ref,
        )
        gap_data = build_gap_json(resume_for_downstream, jd_combined)
    else:
        mode = "resume_only"
        jd_parsed = {}
        jd_combined = {}
        gap_data = {
            "__meta__": {
                "mode": "resume_only",
                "candidate_level_profile": candidate_level_profile,
                "jd_level_profile": {},
            }
        }

    # Module 5: Profession mapping
    mapping_data = build_profession_mapping(resume_for_downstream, dataset_v7)

    # Module 6: Adaptive roadmap graph
    roadmap_data = GraphEngine(
        dataset=dataset_v7,
        gap_data=gap_data,
        profession_data=mapping_data,
        jd_data=jd_parsed,
        infer_prerequisites=infer_prerequisites,
        precomputed_prerequisites=inferred_prereqs if infer_prerequisites else [],
    ).run()

    # Module 7: Learning resources
    resources_cfg = _get_resources_data()
    resources_data = LearningResourceLayer(
        adaptive_data=roadmap_data,
        dataset_data=dataset_v7,
        resource_data=resources_cfg,
    ).run()

    # Module 8: Reasoning trace
    reasoning_data = ReasoningEngine(
        gap_data=gap_data,
        profession_data=mapping_data,
        roadmap_data=roadmap_data,
        top_k=3,
    ).build_payload()

    results: Dict[str, Any] = {
        "mode": mode,
        "resume_parsed": resume_parsed,
        "resume_keywords": resume_keywords,
        "resume_semantic": resume_semantic,
        "resume_combined": resume_combined,
        "jd_parsed": jd_parsed,
        "jd_combined": jd_combined,
        "gap_data": gap_data,
        "mapping_data": mapping_data,
        "roadmap_data": roadmap_data,
        "resources_data": resources_data,
        "reasoning_data": reasoning_data,
    }

    if output_dir is not None:
        _write_outputs(
            Path(output_dir).resolve(),
            resolved_resume,
            results,
            jd_keyword_json,
            jd_semantic_json,
        )

    return results
