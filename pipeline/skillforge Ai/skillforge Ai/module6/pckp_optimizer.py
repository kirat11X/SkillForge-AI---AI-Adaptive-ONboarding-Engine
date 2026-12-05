"""Exact Precedence-Constrained Knapsack (PCKP) time-budget optimizer using SciPy MILP."""

from __future__ import annotations

import re
import time
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

import networkx as nx
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import csc_matrix


CATEGORY_FOUNDATION_ANCHORS: Dict[str, List[str]] = {
    "programming": ["python", "algorithms"],
    "machine learning": ["python", "numpy"],
    "deep learning": ["machine learning", "pytorch"],
    "ai": ["python", "machine learning"],
    "data science": ["python", "pandas"],
    "data engineering": ["python", "sql"],
    "database": ["sql"],
    "cloud": ["linux", "docker"],
    "devops": ["linux", "docker"],
    "web development": ["html", "javascript"],
    "frontend": ["html", "javascript"],
    "backend": ["python", "rest api"],
    "security": ["networking", "linux"],
}


def _norm(value: object) -> str:
    return " ".join(str(value or "").strip().lower().split())


def _parse_duration_hours(duration_text: object) -> Optional[float]:
    text = str(duration_text or "").strip().lower()
    if not text:
        return None
    hour_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:hours?|hrs?|h)\b", text)
    if hour_match:
        return float(hour_match.group(1))
    week_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:weeks?|wks?|w)\b", text)
    if week_match:
        return float(week_match.group(1)) * 5.0
    min_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:minutes?|mins?|m)\b", text)
    if min_match:
        return round(float(min_match.group(1)) / 60.0, 2)
    return None


def estimate_skill_hours(item: Mapping[str, Any]) -> float:
    """Derive study hours from explicit estimate, resource durations, or difficulty fallback (6-15h)."""
    for key in ("estimated_hours", "estimatedHours", "hours"):
        raw = item.get(key)
        if raw is not None:
            try:
                val = float(raw)
                if val > 0:
                    return round(val, 2)
            except (TypeError, ValueError):
                pass

    total_res_hours = 0.0
    for res in item.get("resourceDetails") or item.get("resources") or []:
        if isinstance(res, Mapping):
            parsed = _parse_duration_hours(res.get("duration"))
            if parsed and parsed > 0:
                total_res_hours += parsed
    if total_res_hours > 0:
        return round(min(25.0, max(2.0, total_res_hours)), 2)

    try:
        difficulty = float(item.get("difficulty", 0.0) or 0.0)
    except (TypeError, ValueError):
        difficulty = 0.0
    if difficulty > 0:
        return round(min(15.0, max(6.0, 6.0 + difficulty * 0.9)), 2)
    return 8.0


def augment_edges_with_category_fallbacks(
    items: Sequence[Mapping[str, Any]],
    edges: Sequence[Mapping[str, Any]],
    completed_set: Set[str],
) -> List[Tuple[str, str]]:
    """Add category-level foundation anchor edges for unlisted skills when anchors exist."""
    item_skills = {_norm(it.get("skill")) for it in items if _norm(it.get("skill"))}
    available = item_skills | completed_set

    edge_pairs: List[Tuple[str, str]] = []
    seen_edges: Set[Tuple[str, str]] = set()
    for edge in edges or []:
        if not isinstance(edge, Mapping):
            continue
        u = _norm(edge.get("source") or edge.get("from"))
        v = _norm(edge.get("target") or edge.get("to"))
        if u and v and u != v and (u, v) not in seen_edges:
            seen_edges.add((u, v))
            edge_pairs.append((u, v))

    skills_with_incoming = {v for _, v in edge_pairs}
    for it in items:
        skill = _norm(it.get("skill"))
        if not skill or skill in skills_with_incoming:
            continue
        cat = _norm(it.get("taxonomy_category") or it.get("category"))
        anchors = CATEGORY_FOUNDATION_ANCHORS.get(cat, [])
        for anchor in anchors[:2]:
            if anchor != skill and anchor in available and (anchor, skill) not in seen_edges:
                seen_edges.add((anchor, skill))
                edge_pairs.append((anchor, skill))
    return edge_pairs


def optimize_roadmap_pckp(
    items: Sequence[Mapping[str, Any]],
    edges: Sequence[Mapping[str, Any]],
    budget_hours: float,
    excluded_skills: Optional[Iterable[str]] = None,
    completed_skills: Optional[Iterable[str]] = None,
    total_gap_value: Optional[float] = None,
    gap_data: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """Solve exact Precedence-Constrained Knapsack (PCKP) via HiGHS MILP."""
    t0 = time.perf_counter()
    budget = max(0.0, float(budget_hours or 0.0))
    excluded_set = {_norm(s) for s in (excluded_skills or []) if _norm(s)}
    completed_set = {_norm(s) for s in (completed_skills or []) if _norm(s)}

    active_items: List[Dict[str, Any]] = []
    seen_skills: Set[str] = set()
    for raw in items or []:
        if not isinstance(raw, Mapping):
            continue
        sk = _norm(raw.get("skill"))
        if not sk or sk in seen_skills or sk in completed_set or sk in excluded_set:
            continue
        seen_skills.add(sk)
        hours = estimate_skill_hours(raw)
        if raw.get("value") is not None:
            val = float(raw.get("value") or 0.0)
        else:
            gap = float(raw.get("gap_score", raw.get("gapScore", raw.get("priority", 1.0))) or 0.0)
            imp = float(raw.get("importance", raw.get("jd_score", raw.get("jdScore", 1.0))) or 1.0)
            val = max(0.1, gap * max(0.1, imp))
        entry = dict(raw)
        entry["_norm_skill"] = sk
        entry["estimated_hours"] = hours
        entry["value"] = round(val, 4)
        active_items.append(entry)

    n = len(active_items)
    if n == 0 or budget <= 0.0:
        elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "selected_items": [],
            "deferred_skills": [
                {"skill": it.get("skill", it["_norm_skill"]), "estimated_hours": it["estimated_hours"], "value": it["value"]}
                for it in active_items
            ],
            "used_hours": 0.0,
            "budget_hours": round(budget, 2),
            "projected_coverage_gain": 0.0,
            "solver_ms": elapsed_ms,
        }

    skill_to_idx = {it["_norm_skill"]: idx for idx, it in enumerate(active_items)}
    all_edges = augment_edges_with_category_fallbacks(active_items, edges, completed_set)

    hours_arr = np.array([it["estimated_hours"] for it in active_items], dtype=np.float64)
    values_arr = np.array([it["value"] for it in active_items], dtype=np.float64)
    ub = np.ones(n, dtype=np.float64)

    rows: List[int] = list(range(0, 0))
    cols: List[int] = []
    data: List[float] = []
    # Row 0: budget constraint sum(h_i * x_i) <= budget
    rows.extend([0] * n)
    cols.extend(range(n))
    data.extend(hours_arr.tolist())
    constraint_ubs: List[float] = [budget]
    row_idx = 1

    active_edges: List[Tuple[str, str]] = []
    for u, v in all_edges:
        if v not in skill_to_idx:
            continue
        if u in completed_set:
            # Prerequisite already completed -> no restriction on v
            continue
        if u in excluded_set:
            # Prerequisite explicitly excluded -> v cannot be selected
            ub[skill_to_idx[v]] = 0.0
            continue
        if u not in skill_to_idx:
            # Unknown/unlisted uncompleted prerequisite -> skip external orphan
            continue
        rows.extend([row_idx, row_idx])
        cols.extend([skill_to_idx[v], skill_to_idx[u]])
        data.extend([1.0, -1.0])
        constraint_ubs.append(0.0)
        row_idx += 1
        active_edges.append((u, v))

    a_mat = csc_matrix((data, (rows, cols)), shape=(row_idx, n), dtype=np.float64)
    lbs = np.full(row_idx, -np.inf, dtype=np.float64)
    ubs = np.array(constraint_ubs, dtype=np.float64)

    result = milp(
        c=-values_arr,
        integrality=np.ones(n, dtype=np.int32),
        bounds=Bounds(np.zeros(n, dtype=np.float64), ub),
        constraints=LinearConstraint(a_mat, lbs, ubs),
    )

    selected_indices: Set[int] = set()
    if result.success and result.x is not None:
        selected_indices = {idx for idx, val in enumerate(result.x) if val >= 0.5}

    selected_skills = {active_items[idx]["_norm_skill"] for idx in selected_indices}

    # Topological Phase 1..N ordering for selected items
    dag = nx.DiGraph()
    for idx in selected_indices:
        dag.add_node(active_items[idx]["_norm_skill"])
    for u, v in active_edges:
        if u in selected_skills and v in selected_skills:
            dag.add_edge(u, v)
            if not nx.is_directed_acyclic_graph(dag):
                dag.remove_edge(u, v)

    phase_map: Dict[str, int] = {}
    for phase_num, generation in enumerate(nx.topological_generations(dag), start=1):
        for sk in generation:
            phase_map[sk] = phase_num

    selected_items_out: List[Dict[str, Any]] = []
    for idx in selected_indices:
        it = dict(active_items[idx])
        sk = it.pop("_norm_skill")
        phase_num = phase_map.get(sk, 1)
        it["phase"] = f"Phase {phase_num}"
        it["phase_num"] = phase_num
        selected_items_out.append(it)

    selected_items_out.sort(key=lambda item: (item["phase_num"], -item["value"], str(item.get("skill", ""))))

    deferred_out: List[Dict[str, Any]] = []
    for idx, it in enumerate(active_items):
        if idx not in selected_indices:
            deferred_out.append(
                {
                    "skill": it.get("skill", it["_norm_skill"]),
                    "estimated_hours": it["estimated_hours"],
                    "value": it["value"],
                }
            )
    deferred_out.sort(key=lambda item: (-item["value"], str(item["skill"])))

    used_hours = round(float(sum(hours_arr[idx] for idx in selected_indices)), 2)
    total_val = float(np.sum(np.maximum(0.0, values_arr)))
    item_total_gap_val = max(
        (float(it.get("total_gap_value") or it.get("totalGapValue") or 0.0) for it in active_items),
        default=0.0,
    )
    jd_gap_total_val = 0.0
    if isinstance(gap_data, Mapping):
        for sk, details in gap_data.items():
            if str(sk).startswith("__") or not isinstance(details, Mapping):
                continue
            gap_s = float(details.get("gap_score", 0.0) or 0.0)
            if gap_s <= 0.0:
                continue
            jd_s = float(details.get("jd_score", 1.0) or 1.0)
            jd_gap_total_val += max(0.1, gap_s * max(0.1, jd_s))
    denominator = max(total_val, float(total_gap_value or 0.0), item_total_gap_val, jd_gap_total_val)
    selected_val = float(sum(max(0.0, values_arr[idx]) for idx in selected_indices))
    coverage_gain = round(min(1.0, selected_val / denominator), 4) if denominator > 0 else 0.0
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    return {
        "selected_items": selected_items_out,
        "deferred_skills": deferred_out,
        "used_hours": used_hours,
        "budget_hours": round(budget, 2),
        "projected_coverage_gain": coverage_gain,
        "solver_ms": elapsed_ms,
    }


class PCKPOptimizer:
    """Object-oriented facade over the Precedence-Constrained Knapsack MILP solver."""

    @staticmethod
    def estimate_hours(item: Mapping[str, Any]) -> float:
        """Estimate study hours for a single roadmap skill node."""
        return estimate_skill_hours(item)

    @staticmethod
    def augment_edges(
        items: Sequence[Mapping[str, Any]],
        edges: Sequence[Mapping[str, Any]],
        completed_set: Set[str],
    ) -> List[Tuple[str, str]]:
        """Augment prerequisite DAG edges with category foundation anchors."""
        return augment_edges_with_category_fallbacks(items, edges, completed_set)

    def optimize(
        self,
        items: Sequence[Mapping[str, Any]],
        edges: Sequence[Mapping[str, Any]],
        budget_hours: float,
        excluded_skills: Optional[Iterable[str]] = None,
        completed_skills: Optional[Iterable[str]] = None,
        total_gap_value: Optional[float] = None,
        gap_data: Optional[Mapping[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Solve exact precedence-constrained study-budget optimization."""
        return optimize_roadmap_pckp(
            items=items,
            edges=edges,
            budget_hours=budget_hours,
            excluded_skills=excluded_skills,
            completed_skills=completed_skills,
            total_gap_value=total_gap_value,
            gap_data=gap_data,
        )
