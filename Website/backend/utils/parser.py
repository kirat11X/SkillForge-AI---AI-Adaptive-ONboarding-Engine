from typing import Any


def _safe_round(value: Any, precision: int = 2) -> float:
    try:
        return round(float(value), precision)
    except (TypeError, ValueError):
        return 0.0


def _top_gap_skills(gap_data: dict, category: str, limit: int = 8) -> list[dict]:
    skills: list[dict] = []
    for skill, details in gap_data.items():
        if skill.startswith("__") or not isinstance(details, dict):
            continue
        if details.get("category") != category:
            continue
        skills.append(
            {
                "name": skill,
                "gapScore": _safe_round(details.get("gap_score", 0)),
                "directGapScore": _safe_round(
                    details.get("direct_gap_score", details.get("raw_gap_score", details.get("gap_score", 0)))
                ),
                "adjustedGapScore": _safe_round(details.get("adjusted_gap_score", details.get("gap_score", 0))),
                "resumeScore": _safe_round(details.get("resume_score", 0)),
                "jdScore": _safe_round(details.get("jd_score", 0)),
                "level": details.get("level", "Unknown"),
                "action": details.get("action", "N/A"),
                "status": details.get("status", "unknown"),
            }
        )
    skills.sort(key=lambda item: item["gapScore"], reverse=True)
    return skills[:limit]


def _extract_evidence(details: dict, limit: int = 2) -> list[str]:
    raw = details.get("evidence")
    if not isinstance(raw, list):
        return []
    snippets: list[str] = []
    for entry in raw:
        if isinstance(entry, str):
            text = entry.strip()
        elif isinstance(entry, dict):
            text = str(entry.get("text") or entry.get("snippet") or "").strip()
        else:
            text = str(entry).strip() if entry is not None else ""
        if text:
            snippets.append(text)
        if len(snippets) >= limit:
            break
    return snippets


def _resume_skills(resume_skill_data: dict, category: str, limit: int = 12) -> list[dict]:
    skills: list[dict] = []
    for skill, details in resume_skill_data.items():
        if skill.startswith("__") or not isinstance(details, dict):
            continue
        if details.get("category") != category:
            continue
        item: dict[str, Any] = {
            "name": skill,
            "score": _safe_round(details.get("resulting_score", 0)),
            "confidence": _safe_round(details.get("confidence", 0)),
            "taxonomy": details.get("taxonomy_category", "General"),
        }
        evidence = _extract_evidence(details, limit=2)
        if evidence:
            item["evidence"] = evidence
        skills.append(item)
    skills.sort(key=lambda item: item["score"], reverse=True)
    return skills[:limit]


def _gap_comparison_summary(gap_data: dict) -> dict:
    items = [
        details
        for skill, details in gap_data.items()
        if not skill.startswith("__") and isinstance(details, dict)
    ]
    total = len(items)
    missing = sum(1 for item in items if item.get("status") == "missing")
    partial_match = sum(1 for item in items if item.get("status") == "partial_match")
    matched = sum(1 for item in items if item.get("status") == "matched")
    critical = sum(1 for item in items if item.get("level") == "Critical Gap")
    moderate = sum(1 for item in items if item.get("level") == "Moderate Gap")
    slight = sum(1 for item in items if item.get("level") == "Slight Gap")
    good_match = sum(1 for item in items if item.get("level") == "Good Match")

    return {
        "totalSkillsCompared": total,
        "missing": missing,
        "partialMatch": partial_match,
        "matched": matched,
        "criticalGap": critical,
        "moderateGap": moderate,
        "slightGap": slight,
        "goodMatch": good_match,
    }


def _build_reasoning_trace(reasoning_data: dict | None) -> dict:
    data = reasoning_data or {}
    jd_qual = data.get("jd_qualification_assessment") or {}
    perspective = data.get("decision_perspective") or {}

    return {
        "summaryLine": data.get("summary_line", ""),
        "jdQualification": {
            "verdict": jd_qual.get("verdict", ""),
            "verdictLabel": jd_qual.get("verdict_label", ""),
            "coverageRatio": _safe_round(jd_qual.get("coverage_ratio", 0), 4),
            "totalSkills": jd_qual.get("total_skills", 0),
            "criticalGapCount": jd_qual.get("critical_gap_count", 0),
            "moderateGapCount": jd_qual.get("moderate_gap_count", 0),
            "missingSkillCount": jd_qual.get("missing_skill_count", 0),
            "partialMatchCount": jd_qual.get("partial_match_count", 0),
            "matchedSkillCount": jd_qual.get("matched_skill_count", 0),
            "summary": jd_qual.get("summary", ""),
            "reasoningTrace": jd_qual.get("reasoning_trace", []),
        },
        "decisionPerspective": {
            "bestFitRole": perspective.get("best_fit_role", ""),
            "targetJdRole": perspective.get("target_jd_role", ""),
            "roadmapPolicy": perspective.get("roadmap_policy", ""),
            "selectionReason": perspective.get("selection_reason", ""),
        },
        "roadmapReasoning": [
            {
                "skill": item.get("skill", ""),
                "heading": item.get("heading", ""),
                "phase": item.get("phase", ""),
                "trackType": item.get("track_type", ""),
                "reasoningTrace": item.get("reasoning_trace", []),
            }
            for item in (data.get("roadmap_reasoning") or [])
            if isinstance(item, dict)
        ],
        "professionReasoning": [
            {
                "role": item.get("role", ""),
                "heading": item.get("heading", ""),
                "reasoningTrace": item.get("reasoning_trace", []),
            }
            for item in (data.get("profession_reasoning") or [])
            if isinstance(item, dict)
        ],
        "gapReasoning": [
            {
                "skill": item.get("skill", ""),
                "heading": item.get("heading", ""),
                "reasoningTrace": item.get("reasoning_trace", []),
            }
            for item in (data.get("gap_reasoning") or [])
            if isinstance(item, dict)
        ],
        "contrastReasoning": [
            {
                "skill": item.get("skill", ""),
                "heading": item.get("heading", ""),
                "reasoningTrace": item.get("reasoning_trace", []),
            }
            for item in (data.get("contrast_reasoning") or [])
            if isinstance(item, dict)
        ],
    }


def _serialize_graph(graph_obj: dict, title: str) -> dict:
    return {
        "nodes": [
            {
                "id": node.get("id", ""),
                "label": node.get("data", {}).get("label", node.get("id", "")),
                "status": node.get("data", {}).get("status", "unknown"),
                "color": node.get("data", {}).get("color", "gray"),
                "size": _safe_round(node.get("data", {}).get("size", 0)),
                "difficulty": _safe_round(node.get("data", {}).get("difficulty", 0)),
                "priority": _safe_round(node.get("data", {}).get("priority", 0)),
            }
            for node in (graph_obj.get("nodes") or [])
            if isinstance(node, dict)
        ],
        "edges": [
            {
                "source": edge.get("source", ""),
                "target": edge.get("target", ""),
                "weight": _safe_round(edge.get("weight", 1)),
            }
            for edge in (graph_obj.get("edges") or [])
            if isinstance(edge, dict)
        ],
        "meta": graph_obj.get("meta", {}),
        "title": title,
    }


def _serialize_roadmap_items(resource_items: list[dict]) -> list[dict]:
    return [
        {
            "skill": item.get("skill", "Unknown"),
            "phase": item.get("phase", "Unassigned"),
            "priority": _safe_round(item.get("priority", 0)),
            "reason": item.get("reason", ""),
            "resources": [resource.get("title", "") for resource in item.get("resources", []) if isinstance(resource, dict)],
            "resourceDetails": [
                {
                    "title": resource.get("title", ""),
                    "type": resource.get("type", ""),
                    "level": resource.get("level", ""),
                    "platform": resource.get("platform", ""),
                    "url": resource.get("url", ""),
                    "duration": resource.get("duration", ""),
                    "free": resource.get("free"),
                }
                for resource in item.get("resources", [])
                if isinstance(resource, dict) and resource.get("title")
            ],
        }
        for item in resource_items
        if isinstance(item, dict)
    ]


def build_structured_response(
    filename: str,
    gap_data: dict,
    mapping_data: dict,
    roadmap_data: dict,
    resources_data: dict,
    resume_skill_data: dict,
    gemini_summary: dict | None = None,
    reasoning_data: dict | None = None,
    mode: str = "jd_comparison",
    infer_prerequisites: bool = True,
    excluded_prerequisites: list[str] | None = None,
) -> dict:
    top_roles = mapping_data.get("top_roles", [])[:3]
    best_fit = top_roles[0] if top_roles else {}
    jd_resources = resources_data.get("jd_requirement_resources", {})
    resource_items = jd_resources.get("items", [])[:8]
    prof_resources = resources_data.get("profession_resources", [])
    if mode == "resume_only":
        target_role = "Career Discovery (Resume-Only)"
        if not resource_items and prof_resources and isinstance(prof_resources[0], dict):
            resource_items = (prof_resources[0].get("items") or [])[:8]
    else:
        target_role = roadmap_data.get("target_jd_role", "N/A")
    gap_summary = _gap_comparison_summary(gap_data)

    critical_gaps = []
    for skill, details in gap_data.items():
        if skill.startswith("__") or not isinstance(details, dict):
            continue
        if details.get("action") == "top priority":
            critical_gaps.append(
                {
                    "name": skill,
                    "gapScore": _safe_round(details.get("gap_score", 0)),
                    "category": details.get("category", "unknown"),
                }
            )
    critical_gaps.sort(key=lambda item: item["gapScore"], reverse=True)
    jd_roadmap = roadmap_data.get("jd_requirement_roadmap", {})
    jd_graph = jd_roadmap.get("graph", roadmap_data.get("graph", {}))
    jd_graph_serialized = _serialize_graph(
        jd_graph if isinstance(jd_graph, dict) else {},
        jd_roadmap.get("title", roadmap_data.get("target_jd_role", "JD Roadmap Graph")),
    )
    primary_track_type = (
        (roadmap_data.get("__meta__") or {}).get("primary_track_type")
        or roadmap_data.get("recommended_track_type")
        or ("profession_mapping" if mode == "resume_only" else "jd_requirement")
    )

    profession_roadmaps_raw = roadmap_data.get("profession_roadmaps", []) or []
    profession_roadmaps_serialized = []
    for idx, prof_track in enumerate(profession_roadmaps_raw):
        if not isinstance(prof_track, dict):
            continue
        prof_res_items = []
        if idx < len(prof_resources) and isinstance(prof_resources[idx], dict):
            prof_res_items = (prof_resources[idx].get("items") or [])[:8]
        prof_graph_raw = prof_track.get("graph", {})
        profession_roadmaps_serialized.append(
            {
                "role": prof_track.get("target_role", prof_track.get("title", "Unknown Role")),
                "title": prof_track.get("title", "Profession Roadmap"),
                "roadmap": _serialize_roadmap_items(prof_res_items) if prof_res_items else [
                    {
                        "skill": step.get("skill", "Unknown"),
                        "phase": step.get("phase", "Unassigned"),
                        "priority": _safe_round(step.get("priority", 0)),
                        "reason": step.get("reason", ""),
                        "resources": [],
                        "resourceDetails": [],
                    }
                    for step in (prof_track.get("roadmap_details") or [])[:8]
                    if isinstance(step, dict)
                ],
                "graph": _serialize_graph(
                    prof_graph_raw if isinstance(prof_graph_raw, dict) else {},
                    prof_track.get("title", "Profession Roadmap Graph"),
                ),
            }
        )

    return {
        "fileName": filename,
        "overview": {
            "bestFitRole": best_fit.get("role", roadmap_data.get("candidate_best_fit_role", "N/A")),
            "bestFitScore": _safe_round(best_fit.get("score", 0)),
            "targetRole": target_role,
            "analysisMode": mode,
            "primaryTrackType": primary_track_type,
            "inferPrerequisites": infer_prerequisites,
            "excludedPrerequisites": excluded_prerequisites or [],
            "nextSteps": jd_resources.get("next_steps", roadmap_data.get("next_steps", [])),
            "gapComparison": gap_summary,
        },
        "skills": {
            "hard": _top_gap_skills(gap_data, category="hard_skill"),
            "soft": _top_gap_skills(gap_data, category="soft_skill"),
            "resumeHard": _resume_skills(resume_skill_data, category="hard_skill"),
            "resumeSoft": _resume_skills(resume_skill_data, category="soft_skill"),
        },
        "insights": {
            "criticalGaps": critical_gaps[:8],
            "recommendedRoles": [
                {
                    "role": role.get("role", "Unknown"),
                    "score": _safe_round(role.get("score", 0)),
                    "reason": role.get("reason", ""),
                    "missingCoreSkills": role.get("missing_core_skills", []),
                }
                for role in top_roles
            ],
            "roadmap": _serialize_roadmap_items(resource_items),
            "roadmapGraph": jd_graph_serialized,
            "jdRoadmapGraph": jd_graph_serialized,
            "professionRoadmaps": profession_roadmaps_serialized,
        },
        "rawReferences": {
            "roadmapTitle": jd_resources.get("title", "Roadmap"),
            "professionTrackCount": len(resources_data.get("profession_resources", [])),
        },
        "aiAdvisorSummary": gemini_summary or {},
        "verifiedPrerequisites": roadmap_data.get("verified_prerequisites", []),
        "reasoningTrace": _build_reasoning_trace(reasoning_data),
    }
