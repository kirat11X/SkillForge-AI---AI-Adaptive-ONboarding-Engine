"""Response formatters, timeline builders, and interview-prep generators for the API."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

_PIPELINE_SRC = Path(__file__).resolve().parents[3] / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(_PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(_PIPELINE_SRC))

from module7.project_recommender import ProjectRecommender  # noqa: E402


def _safe_round(value: Any, precision: int = 2) -> float:
    try:
        return round(float(value), precision)
    except (TypeError, ValueError):
        return 0.0


def _top_gap_skills(gap_data: dict, category: str, limit: int | None = None) -> list[dict]:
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
    return skills[:limit] if limit is not None else skills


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


def _normalize_skill_category(value: Any) -> str:
    return "soft_skill" if "soft" in str(value or "").strip().lower() else "hard_skill"


def _resume_skills(resume_skill_data: dict, category: str, limit: int | None = None) -> list[dict]:
    skills: list[dict] = []
    target_category = _normalize_skill_category(category)
    for skill, details in resume_skill_data.items():
        if str(skill).startswith("__") or not isinstance(details, dict):
            continue
        if _normalize_skill_category(details.get("category")) != target_category:
            continue
        skills.append(
            {
                "name": skill,
                "score": _safe_round(details.get("resulting_score", details.get("score", 0))),
                "confidence": _safe_round(details.get("confidence", 0)),
                "taxonomy": details.get("taxonomy_category") or details.get("taxonomy") or "General",
                "evidence": _extract_evidence(details, limit=2),
            }
        )
    skills.sort(key=lambda item: item["score"], reverse=True)
    return skills[:limit] if limit is not None else skills


def _gap_comparison_summary(gap_data: dict) -> dict:
    items = [
        details
        for skill, details in gap_data.items()
        if not skill.startswith("__") and isinstance(details, dict)
    ]
    return {
        "totalSkillsCompared": len(items),
        "missing": sum(1 for item in items if item.get("status") == "missing"),
        "partialMatch": sum(1 for item in items if item.get("status") == "partial_match"),
        "matched": sum(1 for item in items if item.get("status") == "matched"),
        "criticalGap": sum(1 for item in items if item.get("level") == "Critical Gap"),
        "moderateGap": sum(1 for item in items if item.get("level") == "Moderate Gap"),
        "slightGap": sum(1 for item in items if item.get("level") == "Slight Gap"),
        "goodMatch": sum(1 for item in items if item.get("level") == "Good Match"),
    }


def _serialize_reasoning_entries(entries: Any, *, entity_key: str, include_phase: bool = False) -> list[dict]:
    serialized: list[dict] = []
    for item in entries or []:
        if not isinstance(item, dict):
            continue
        entry: dict[str, Any] = {
            entity_key: item.get(entity_key, ""),
            "heading": item.get("heading", ""),
            "reasoningTrace": item.get("reasoning_trace", []),
        }
        if include_phase:
            entry["phase"] = item.get("phase", "")
            entry["trackType"] = item.get("track_type", "")
        serialized.append(entry)
    return serialized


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
        "roadmapReasoning": _serialize_reasoning_entries(
            data.get("roadmap_reasoning"), entity_key="skill", include_phase=True
        ),
        "professionReasoning": _serialize_reasoning_entries(
            data.get("profession_reasoning"), entity_key="role"
        ),
        "gapReasoning": _serialize_reasoning_entries(
            data.get("gap_reasoning"), entity_key="skill"
        ),
        "contrastReasoning": _serialize_reasoning_entries(
            data.get("contrast_reasoning"), entity_key="skill"
        ),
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


_SKILL_QUESTION_BANK: dict[str, tuple[str, str]] = {
    "python": (
        "Explain how Python's GIL affects CPU-bound vs. I/O-bound concurrency, and when you would use multiprocessing vs. asyncio.",
        "Contrast thread safety with event-loop concurrency and cite a concrete workload for each.",
    ),
    "sql": (
        "How do window functions (e.g., ROW_NUMBER, RANK, LAG) differ from GROUP BY aggregations, and how would you optimize a slow JOIN query?",
        "Walk through execution plans (EXPLAIN), composite indexes, and avoiding N+1 or full-table scans.",
    ),
    "javascript": (
        "Describe how the JavaScript event loop schedules microtasks (Promises) versus macrotasks (setTimeout) and why closures matter in async callbacks.",
        "Trace a short execution order example and mention common closure/stale-state pitfalls.",
    ),
    "typescript": (
        "How do discriminated unions and generics improve API contract safety compared to using 'any' or optional fields?",
        "Show how narrowing on a 'type' or 'status' literal enables exhaustive compile-time checks.",
    ),
    "react": (
        "When does React re-render a component, and how do you diagnose and fix unnecessary re-renders without overusing useMemo?",
        "Discuss state colocation, key stability in lists, and profiling with React DevTools.",
    ),
    "node.js": (
        "How does Node.js handle thousands of concurrent I/O requests on a single thread, and what happens if a synchronous CPU task blocks the event loop?",
        "Mention libuv, non-blocking I/O, worker threads, and streaming large payloads.",
    ),
    "rest api": (
        "How do you design idempotent REST endpoints, handle pagination at scale, and choose between 400, 401, 403, 409, and 422 status codes?",
        "Include idempotency keys for writes and cursor-based pagination for large datasets.",
    ),
    "apis": (
        "What trade-offs govern API versioning, rate limiting, and backward-compatible schema evolution?",
        "Discuss additive changes, token-bucket rate limits, and clear error contracts.",
    ),
    "postgresql": (
        "Explain MVCC in PostgreSQL, when to choose a B-tree vs. GIN index, and how connection pooling prevents exhaustion.",
        "Connect MVCC vacuuming to read/write non-blocking behavior and PgBouncer pooling.",
    ),
    "docker": (
        "How do multi-stage Docker builds reduce image size and attack surface, and how does layer caching affect build speed?",
        "Explain ordering COPY package manifests before source code and running as a non-root user.",
    ),
    "kubernetes": (
        "Compare liveness, readiness, and startup probes in Kubernetes, and explain what happens during a rolling deployment.",
        "Describe how readiness gates traffic while liveness restarts stuck containers.",
    ),
    "aws": (
        "How would you design a secure, highly available three-tier web architecture on AWS using VPC subnets, IAM roles, and managed services?",
        "Emphasize private subnets for databases, least-privilege IAM roles, and multi-AZ redundancy.",
    ),
    "machine learning": (
        "How do you detect and prevent data leakage during feature engineering, and when do you prefer precision/recall/PR-AUC over accuracy?",
        "Reference strict train/test pipeline fitting and imbalanced-class evaluation.",
    ),
    "deep learning": (
        "Why do vanishing/exploding gradients occur in deep networks, and how do residual connections, normalization, and learning-rate schedules mitigate them?",
        "Connect skip connections and BatchNorm/LayerNorm to gradient flow stability.",
    ),
    "pytorch": (
        "Explain the difference between model.train() and model.eval(), and why torch.no_grad() is used during inference.",
        "Mention Dropout/BatchNorm behavior changes and autograd graph memory savings.",
    ),
    "llms": (
        "Compare RAG, prompt engineering, and fine-tuning: when is each approach the right engineering trade-off?",
        "Evaluate freshness of knowledge, latency/cost, and domain-specific style or format control.",
    ),
    "rag": (
        "How do chunking strategy, embedding model choice, and reranking affect retrieval recall and hallucination rates in a RAG pipeline?",
        "Discuss hybrid BM25 + dense retrieval and citation-grounded evaluation.",
    ),
    "nlp": (
        "Compare TF-IDF + linear models against transformer embeddings for text classification under latency and dataset-size constraints.",
        "Highlight baseline speed/interpretability vs. semantic generalization.",
    ),
    "statistics": (
        "In an A/B test, what do statistical power, p-value, and minimum detectable effect mean, and how do you avoid peeking bias?",
        "Explain pre-computing sample size and using confidence intervals for business impact.",
    ),
    "pandas": (
        "Why are vectorized Pandas operations much faster than iterrows(), and how do you prevent SettingWithCopyWarning bugs?",
        "Mention NumPy contiguous memory buffers and explicit .loc assignments.",
    ),
    "system design": (
        "How would you design a rate-limited, fault-tolerant service handling 10x traffic spikes using caching, queues, and horizontal scaling?",
        "Cover read-through caching, backpressure, and graceful degradation.",
    ),
    "microservices": (
        "How do you maintain data consistency across microservices without distributed two-phase commit?",
        "Explain the Saga / transactional outbox pattern and idempotent event consumers.",
    ),
    "redis": (
        "Compare cache-aside, write-through, and write-behind caching strategies in Redis, and how do you mitigate cache stampedes?",
        "Discuss TTL jitter, single-flight locking, and eviction policies.",
    ),
    "ci/cd": (
        "What stages belong in a fast, reliable CI/CD pipeline, and how do you implement safe zero-downtime rollbacks?",
        "Include lint/unit/integration gates, immutable artifacts, and blue-green or canary rollouts.",
    ),
    "linux": (
        "How do you diagnose high CPU, memory pressure, or disk I/O bottlenecks on a Linux host using standard CLI tools?",
        "Mention top/htop, vmstat, iostat, ss/lsof, and journalctl.",
    ),
    "network security": (
        "Explain how TLS handshake authentication works and how defense-in-depth limits lateral movement after a perimeter breach.",
        "Cover certificate verification, mutual TLS, and least-privilege network segmentation.",
    ),
    # Accountancy & Tax
    "ifrs": (
        "How does IFRS 15 (five-step revenue recognition) differ from cash-basis recognition, and how do you handle variable consideration?",
        "Walk through performance obligations, transaction price allocation, and contract asset/liability disclosures.",
    ),
    "ind as": (
        "Explain key differences between Ind AS 116 (Leases) and legacy operating lease accounting on the balance sheet and EBITDA.",
        "Highlight Right-of-Use (ROU) asset recognition, lease liability discounting, and depreciation + interest split.",
    ),
    "statutory audit": (
        "How do you determine materiality thresholds during a statutory audit, and how do you design substantive vs. control tests?",
        "Connect benchmark selection (PBT/revenue) to risk of material misstatement and sampling evidence.",
    ),
    "internal audit": (
        "How do you build a Risk and Control Matrix (RCM) for Procure-to-Pay and test control operating effectiveness?",
        "Discuss three-way match controls, segregation of duties, and exception root-cause remediation.",
    ),
    "gst compliance": (
        "How do you reconcile GSTR-2B against the purchase register to safeguard Input Tax Credit (ITC) eligibility?",
        "Explain supplier non-filing mismatches, blocked credits under Section 17(5), and monthly return adjustments.",
    ),
    "general ledger": (
        "Walk through your month-end close checklist for general ledger reconciliations, accruals, and intercompany eliminations.",
        "Emphasize cut-off testing, suspense account clearing, and variance thresholds.",
    ),
    "financial accounting": (
        "How do changes in working capital (AR, inventory, AP) flow across the Income Statement, Balance Sheet, and Cash Flow Statement?",
        "Trace a concrete transaction end-to-end and explain accrual vs. cash timing differences.",
    ),
    # Commerce & Finance
    "financial modeling": (
        "How do you structure a 3-statement financial model so the Balance Sheet always balances, and how do you model circular debt/interest?",
        "Discuss cash sweep mechanics, revolver plug logic, and sensitivity toggles.",
    ),
    "discounted cash flow": (
        "How do you calculate Unlevered Free Cash Flow (UFCF) and WACC, and when do you prefer exit multiple vs. perpetuity growth for terminal value?",
        "Show the UFCF bridge from EBIT and explain why WACC matches enterprise-level cash flows.",
    ),
    "company valuation": (
        "Compare DCF, Trading Comparables, and Precedent Transactions: why do precedent transactions typically yield the highest valuation?",
        "Explain control premiums, synergy expectations, and market-cycle timing.",
    ),
    "credit risk analysis": (
        "How do you evaluate a corporate borrower's Probability of Default (PD) and Debt Service Coverage Ratio (DSCR) under stress scenarios?",
        "Cover leverage ratios, interest coverage, cash-flow volatility, and covenant structure.",
    ),
    "financial planning and analysis": (
        "How do you build a price-volume-mix (PVM) variance bridge to explain why gross margin deviated from budget?",
        "Separate unit volume effects from pricing realization and input-cost inflation.",
    ),
    "mergers and acquisitions": (
        "Walk through an accretion/dilution analysis for an all-stock vs. cash-and-debt acquisition.",
        "Compare buyer P/E vs. target P/E, after-tax cost of debt, and synergy break-even.",
    ),
    # Management & Operations
    "management consulting": (
        "A client's profitability dropped 15% YoY despite flat revenue. How do you structure a MECE diagnostic tree to isolate the root cause?",
        "Break profit into revenue (price × volume) and cost (fixed vs. variable) before proposing hypotheses.",
    ),
    "supply chain management": (
        "How do you balance safety stock holding costs against stockout risk when supplier lead times become volatile?",
        "Reference demand variability, service-level z-scores, and dual-sourcing strategies.",
    ),
    "go to market": (
        "How do you define Ideal Customer Profile (ICP), pricing tiers, and channel attribution metrics for a new product launch?",
        "Tie CAC payback period and LTV:CAC ratio to phased launch milestones.",
    ),
    "p&l management": (
        "Which levers do you pull first when managing a business unit P&L facing rising customer acquisition costs and margin compression?",
        "Balance gross-margin mix, fixed-cost operating leverage, and retention ROI.",
    ),
    "brand management": (
        "How do you measure brand equity lift alongside short-term performance marketing ROAS without cannibalizing margin?",
        "Discuss aided/unaided recall, branded search share, and cohort LTV.",
    ),
    "human resource management": (
        "How do you diagnose high first-year attrition using HRIS cohort data and design targeted retention interventions?",
        "Connect onboarding velocity, manager span of control, and compa-ratio equity.",
    ),
    # Core Engineering
    "finite element analysis": (
        "How do you verify mesh convergence in FEA, and how do you distinguish real stress concentrations from artificial singularities?",
        "Discuss element order, boundary-condition realism, and mesh refinement near fillets vs. sharp corners.",
    ),
    "ansys": (
        "Walk through setting up a static structural or thermal-fluid simulation in ANSYS, including contact definitions and boundary conditions.",
        "Cover bonded vs. frictional contacts, mesh quality metrics (skewness/orthogonality), and experimental validation.",
    ),
    "solidworks": (
        "How do you structure parametric assemblies and ASME Y14.5 GD&T callouts in SolidWorks for Design for Manufacturability (DFM)?",
        "Mention datum reference frames, tolerance stack-up, and robust mate hierarchies.",
    ),
    "thermodynamics": (
        "Explain how irreversibility and entropy generation limit real Rankine or Brayton cycle efficiency compared to Carnot.",
        "Connect turbine/compressor isentropic efficiency and heat-exchanger pinch points to cycle output.",
    ),
    "structural analysis": (
        "How do you distribute lateral seismic or wind loads across a multi-story frame, and what checks govern story drift and P-Delta effects?",
        "Explain diaphragm rigidity, center-of-mass vs. center-of-rigidity eccentricity, and ductile detailing.",
    ),
    "etabs": (
        "In ETABS, how do you model cracked-section stiffness modifiers and verify base-shear scaling against response spectrum analysis?",
        "Reference ACI/IS code modifiers for beams/columns and modal mass participation (>90%).",
    ),
    "revit": (
        "How do you manage BIM Level of Development (LOD), shared coordinates, and clash detection across architectural and structural Revit models?",
        "Discuss worksets, linked-model origin alignment, and Navisworks/BIM 360 clash workflows.",
    ),
    "power system analysis": (
        "Compare Newton-Raphson and Fast-Decoupled load flow methods, and explain how short-circuit MVA informs switchgear sizing.",
        "Cover bus impedance matrices, symmetrical vs. asymmetrical faults, and X/R ratio impact.",
    ),
    "verilog": (
        "Explain the difference between blocking (=) and non-blocking (<=) assignments in Verilog, and how improper usage causes simulation-synthesis mismatches.",
        "Tie combinational always blocks to = and sequential edge-triggered flip-flops to <=.",
    ),
    "systemverilog": (
        "How do constrained-random stimulus, functional coverage, and UVM scoreboards work together to close RTL verification?",
        "Describe covergroups, assertions (SVA), and self-checking reference models.",
    ),
    "aspen plus": (
        "How do you select the right thermodynamic property method (e.g., Peng-Robinson vs. NRTL) when simulating distillation in Aspen Plus?",
        "Contrast non-polar hydrocarbon systems against polar/azeotropic mixtures and experimental VLE validation.",
    ),
    # Arts, Design, Media & Architecture
    "graphic design": (
        "How do you establish visual hierarchy, grid rhythm, and WCAG contrast compliance across a multi-channel brand system?",
        "Discuss typographic scale, negative space, color tokens, and print vs. digital export specs.",
    ),
    "video editing": (
        "How do you use J-cuts, L-cuts, pacing, and proxy workflows to maintain narrative flow on high-resolution multi-cam timelines?",
        "Cover assembly-to-fine-cut workflow, audio-first transitions, and frame-rate consistency.",
    ),
    "color grading": (
        "Explain the difference between color correction and creative color grading, and how you balance skin tones using waveform/vectorscope.",
        "Reference Rec.709 / Log color spaces, node order (exposure -> balance -> look), and shot matching.",
    ),
    "davinci resolve": (
        "How do you structure a serial + parallel node tree in DaVinci Resolve so exposure/LUT adjustments stay non-destructive?",
        "Discuss color-managed pipelines, qualifier isolation, and power windows.",
    ),
    "3d animation": (
        "Explain how the 12 principles of animation (especially squash/stretch, anticipation, and arcs) translate into graph-editor spline curves.",
        "Discuss blocking in stepped mode vs. polishing tangents and weight transfer.",
    ),
    "architectural design": (
        "How do you balance passive solar orientation, spatial circulation, and local zoning/FAR constraints in early-stage concept design?",
        "Connect site climate analysis, massing studies, and BIM documentation.",
    ),
}

_ROLE_FALLBACK_SKILLS: dict[str, list[str]] = {
    "ai": ["machine learning", "python", "llms", "rag"],
    "ml": ["machine learning", "python", "pytorch", "deep learning"],
    "data": ["sql", "python", "pandas", "statistics"],
    "full stack": ["javascript", "react", "node.js", "sql"],
    "frontend": ["javascript", "react", "typescript", "rest api"],
    "backend": ["python", "sql", "rest api", "system design"],
    "devops": ["docker", "kubernetes", "ci/cd", "aws"],
    "cloud": ["aws", "docker", "kubernetes", "linux"],
    "security": ["network security", "linux", "rest api", "python"],
    "accountant": ["financial accounting", "ifrs", "statutory audit", "gst compliance"],
    "auditor": ["statutory audit", "internal audit", "financial accounting", "ifrs"],
    "financial": ["financial modeling", "discounted cash flow", "company valuation", "financial accounting"],
    "investment": ["company valuation", "discounted cash flow", "mergers and acquisitions", "financial modeling"],
    "risk": ["credit risk analysis", "financial modeling", "statistics", "ifrs"],
    "management": ["management consulting", "p&l management", "supply chain management", "go to market"],
    "marketing": ["brand management", "go to market", "p&l management", "management consulting"],
    "human resources": ["human resource management", "p&l management", "management consulting", "statistics"],
    "supply chain": ["supply chain management", "p&l management", "management consulting", "statistics"],
    "mechanical": ["solidworks", "ansys", "finite element analysis", "thermodynamics"],
    "aerospace": ["ansys", "finite element analysis", "thermodynamics", "solidworks"],
    "civil": ["structural analysis", "etabs", "revit", "finite element analysis"],
    "structural": ["structural analysis", "etabs", "revit", "finite element analysis"],
    "electrical": ["power system analysis", "verilog", "systemverilog", "python"],
    "vlsi": ["verilog", "systemverilog", "power system analysis", "python"],
    "chemical": ["aspen plus", "thermodynamics", "statistics", "python"],
    "architect": ["architectural design", "revit", "structural analysis", "graphic design"],
    "graphic": ["graphic design", "video editing", "3d animation", "architectural design"],
    "video": ["video editing", "color grading", "davinci resolve", "3d animation"],
    "animator": ["3d animation", "video editing", "color grading", "graphic design"],
    "lawyer": ["management consulting", "statutory audit", "ifrs", "p&l management"],
}


class WeeklyTimelineBuilder:
    """Proportional week-by-week study schedule generator across roadmap phases."""

    def build(
        self,
        roadmap_items: list[dict] | None,
        hours_per_week: int = 10,
        target_weeks: int = 12,
    ) -> list[dict[str, Any]]:
        """Group roadmap phases into consecutive week blocks with concrete activities and milestones."""
        safe_hours = max(1, int(hours_per_week or 10))
        safe_weeks = max(1, int(target_weeks or 12))
        items = [item for item in (roadmap_items or []) if isinstance(item, dict)]

        if not items:
            week_label = f"Weeks 1-{safe_weeks}" if safe_weeks > 1 else "Week 1"
            return [
                {
                    "weekRange": week_label,
                    "phase": "Phase 1: Core Foundations & Portfolio",
                    "focusSkills": [],
                    "suggestedActivity": (
                        f"Dedicate {safe_hours} hrs/week to strengthening core engineering fundamentals "
                        "and building a documented portfolio project."
                    ),
                    "milestone": "Ship one end-to-end portfolio project with tests and a clear README.",
                    "estimatedHours": safe_weeks * safe_hours,
                }
            ]

        phase_groups: list[tuple[str, list[dict[str, Any]]]] = []
        phase_index: dict[str, int] = {}
        for item in items:
            raw_phase = str(item.get("phase") or "Phase 1").strip() or "Phase 1"
            if raw_phase not in phase_index:
                phase_index[raw_phase] = len(phase_groups)
                phase_groups.append((raw_phase, []))
            phase_groups[phase_index[raw_phase]][1].append(item)

        if len(phase_groups) > safe_weeks:
            merged = phase_groups[: safe_weeks - 1]
            tail_items = [it for _, grp in phase_groups[safe_weeks - 1 :] for it in grp]
            tail_phase = phase_groups[safe_weeks - 1][0]
            merged.append((tail_phase, tail_items))
            phase_groups = merged

        n_groups = len(phase_groups)
        allocations = [1] * n_groups
        remaining_weeks = safe_weeks - n_groups
        if remaining_weeks > 0:
            weights = [max(1, len(grp)) for _, grp in phase_groups]
            total_weight = sum(weights)
            raw_extra = [remaining_weeks * w / total_weight for w in weights]
            floors = [int(x) for x in raw_extra]
            for idx, extra in enumerate(floors):
                allocations[idx] += extra
            leftover = remaining_weeks - sum(floors)
            if leftover > 0:
                remainders = sorted(
                    range(n_groups),
                    key=lambda i: (raw_extra[i] - floors[i], weights[i]),
                    reverse=True,
                )
                for idx in remainders[:leftover]:
                    allocations[idx] += 1

        timeline: list[dict[str, Any]] = []
        current_week = 1
        for idx, ((phase_name, grp_items), num_weeks) in enumerate(zip(phase_groups, allocations)):
            start_w = current_week
            end_w = current_week + num_weeks - 1
            current_week = end_w + 1
            week_range = f"Weeks {start_w}-{end_w}" if start_w != end_w else f"Week {start_w}"

            focus_skills: list[str] = []
            seen_skills: set[str] = set()
            top_resource_title = ""
            for it in grp_items:
                sk = str(it.get("skill") or "").strip()
                if sk and sk.lower() not in seen_skills:
                    seen_skills.add(sk.lower())
                    focus_skills.append(sk)
                if not top_resource_title:
                    res_list = it.get("resources") or []
                    if isinstance(res_list, list) and res_list:
                        top_resource_title = str(res_list[0]).strip()
                    elif isinstance(it.get("resourceDetails"), list) and it["resourceDetails"]:
                        top_resource_title = str(it["resourceDetails"][0].get("title", "")).strip()

            focus_skills = focus_skills[:5]
            skills_phrase = ", ".join(focus_skills[:3]) if focus_skills else phase_name
            if top_resource_title:
                suggested_activity = (
                    f"Complete '{top_resource_title}' and build hands-on exercises covering {skills_phrase} "
                    f"at {safe_hours} hrs/week."
                )
            else:
                suggested_activity = (
                    f"Study core concepts and complete practical coding exercises in {skills_phrase} "
                    f"at {safe_hours} hrs/week."
                )

            if idx == n_groups - 1:
                milestone = (
                    f"Integrate {skills_phrase} into a portfolio-ready project, publish to GitHub, "
                    "and run targeted interview drills."
                )
            else:
                milestone = f"Build a working mini-project or test suite demonstrating proficiency in {skills_phrase}."

            timeline.append(
                {
                    "weekRange": week_range,
                    "phase": phase_name,
                    "focusSkills": focus_skills,
                    "suggestedActivity": suggested_activity,
                    "milestone": milestone,
                    "estimatedHours": num_weeks * safe_hours,
                }
            )

        return timeline


class InterviewPrepGenerator:
    """Gap-targeted practice question and preparation checklist generator."""

    def generate(
        self,
        gap_items: list[dict] | dict | None,
        target_role: str | None,
        best_fit_role: str | None = None,
    ) -> dict[str, Any]:
        """Generate 4-6 targeted interview questions and a prep checklist tied to top skill gaps."""
        normalized_gaps: list[dict[str, Any]] = []
        if isinstance(gap_items, dict):
            for skill, details in gap_items.items():
                if str(skill).startswith("__") or not isinstance(details, dict):
                    continue
                normalized_gaps.append(
                    {
                        "name": str(skill),
                        "gapScore": _safe_round(details.get("gap_score", 0)),
                        "level": str(details.get("level", "Moderate Gap")),
                        "category": str(details.get("category", "hard_skill")),
                        "status": str(details.get("status", "missing")),
                    }
                )
        elif isinstance(gap_items, list):
            for item in gap_items:
                if not isinstance(item, dict):
                    continue
                name = str(item.get("name") or item.get("skill") or "").strip()
                if not name:
                    continue
                normalized_gaps.append(
                    {
                        "name": name,
                        "gapScore": _safe_round(item.get("gapScore", item.get("gap_score", 0))),
                        "level": str(item.get("level", "Moderate Gap")),
                        "category": str(item.get("category", "hard_skill")),
                        "status": str(item.get("status", "missing")),
                    }
                )

        def priority_rank(g: dict[str, Any]) -> tuple[int, float]:
            lvl = g["level"].lower()
            if "critical" in lvl:
                tier = 0
            elif "moderate" in lvl:
                tier = 1
            elif "slight" in lvl:
                tier = 2
            else:
                tier = 3
            return (tier, -float(g["gapScore"]))

        normalized_gaps.sort(key=priority_rank)

        clean_target = (target_role or "").strip()
        if not clean_target or clean_target.lower() in {"n/a", "career discovery (resume-only)", "not sure"}:
            effective_role = (best_fit_role or "").strip() or "Software Engineering"
            if effective_role.lower() == "n/a":
                effective_role = "Software Engineering"
        else:
            effective_role = clean_target

        primary_gaps = [
            g for g in normalized_gaps if "critical" in g["level"].lower() or "moderate" in g["level"].lower()
        ]
        if len(primary_gaps) < 4:
            seen_names = {g["name"].lower() for g in primary_gaps}
            for g in normalized_gaps:
                if g["name"].lower() not in seen_names:
                    primary_gaps.append(g)
                    seen_names.add(g["name"].lower())
                if len(primary_gaps) >= 6:
                    break

        focus_areas = [
            f"{g['name']} ({g['level']})" if g.get("level") and g["level"] != "Unknown" else g["name"]
            for g in primary_gaps[:5]
        ]

        practice_questions: list[dict[str, str]] = []
        used_skills: set[str] = set()

        def question_for_skill(skill_name: str, level_label: str) -> dict[str, str]:
            sk_lower = skill_name.strip().lower()
            diff = (
                "Hard"
                if "critical" in level_label.lower()
                else ("Foundational" if "slight" in level_label.lower() else "Intermediate")
            )
            if sk_lower in _SKILL_QUESTION_BANK:
                q_text, tip_text = _SKILL_QUESTION_BANK[sk_lower]
            else:
                q_text = (
                    f"Walk through how you apply {skill_name} in a real-world {effective_role} deliverable, "
                    "including key standards or constraints and a concrete trade-off you managed."
                )
                tip_text = (
                    f"Structure your answer with Situation, Task, Action, and measurable Result: "
                    f"explain why {skill_name} mattered, how you validated quality, and the final outcome."
                )
            return {
                "question": q_text,
                "skill": skill_name,
                "difficulty": diff,
                "tip": tip_text,
            }

        for g in primary_gaps[:6]:
            sk_lower = g["name"].lower()
            if sk_lower not in used_skills:
                used_skills.add(sk_lower)
                practice_questions.append(question_for_skill(g["name"], g["level"]))

        if len(practice_questions) < 4:
            role_lower = effective_role.lower()
            fallback_list = ["python", "sql", "system design", "git"]
            for key, skills in _ROLE_FALLBACK_SKILLS.items():
                if key in role_lower:
                    fallback_list = skills
                    break
            for sk in fallback_list:
                if sk.lower() not in used_skills:
                    used_skills.add(sk.lower())
                    practice_questions.append(
                        question_for_skill(sk.title() if len(sk) > 3 else sk.upper(), "Moderate Gap")
                    )
                if len(practice_questions) >= 4:
                    break

        if not focus_areas:
            focus_areas = [q["skill"] for q in practice_questions[:4]]

        top_gap_names = [g["name"] for g in primary_gaps[:3]]
        gaps_summary = ", ".join(top_gap_names) if top_gap_names else effective_role
        preparation_checklist = [
            f"Review core concepts and trade-offs for your top priority areas: {gaps_summary}.",
            f"Prepare 2 STAR-method project stories tailored to {effective_role} responsibilities.",
            "Walk through one end-to-end architecture or debugging scenario on a whiteboard or shared doc.",
            "Write and explain clean, tested code for a 30-minute live coding / API design exercise.",
            "Verify your GitHub portfolio READMEs highlight measurable outcomes, setup steps, and design decisions.",
        ]

        return {
            "targetRole": effective_role,
            "focusAreas": focus_areas,
            "practiceQuestions": practice_questions[:6],
            "preparationChecklist": preparation_checklist,
        }


class DashboardResponseBuilder:
    """Assembles the frontend API JSON contract from pipeline artifacts and enrichers."""

    def __init__(
        self,
        timeline_builder: WeeklyTimelineBuilder | None = None,
        interview_generator: InterviewPrepGenerator | None = None,
        project_recommender: ProjectRecommender | None = None,
    ) -> None:
        self.timeline_builder = timeline_builder or WeeklyTimelineBuilder()
        self.interview_generator = interview_generator or InterviewPrepGenerator()
        self.project_recommender = project_recommender or ProjectRecommender()

    def build(
        self,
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
        hours_per_week: int = 10,
        target_weeks: int = 12,
    ) -> dict:
        top_roles = mapping_data.get("top_roles", [])[:3]
        best_fit = top_roles[0] if top_roles else {}
        jd_resources = resources_data.get("jd_requirement_resources", {})
        resource_items = jd_resources.get("items", [])
        prof_resources = resources_data.get("profession_resources", [])
        if mode == "resume_only":
            target_role = "Career Discovery (Resume-Only)"
            if not resource_items and prof_resources and isinstance(prof_resources[0], dict):
                resource_items = prof_resources[0].get("items") or []
        else:
            target_role = roadmap_data.get("target_jd_role") or "N/A"
        gap_summary = _gap_comparison_summary(gap_data)

        critical_gaps = [
            {
                "name": skill,
                "gapScore": _safe_round(details.get("gap_score", 0)),
                "category": details.get("category", "unknown"),
            }
            for skill, details in gap_data.items()
            if not skill.startswith("__") and isinstance(details, dict) and details.get("action") == "top priority"
        ]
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
                prof_res_items = prof_resources[idx].get("items") or []
            prof_graph_raw = prof_track.get("graph", {})
            profession_roadmaps_serialized.append(
                {
                    "role": prof_track.get("target_role", prof_track.get("title", "Unknown Role")),
                    "title": prof_track.get("title", "Profession Roadmap"),
                    "roadmap": _serialize_roadmap_items(prof_res_items)
                    if prof_res_items
                    else [
                        {
                            "skill": step.get("skill", "Unknown"),
                            "phase": step.get("phase", "Unassigned"),
                            "priority": _safe_round(step.get("priority", 0)),
                            "reason": step.get("reason", ""),
                            "resources": [],
                            "resourceDetails": [],
                        }
                        for step in (prof_track.get("roadmap_details") or [])
                        if isinstance(step, dict)
                    ],
                    "graph": _serialize_graph(
                        prof_graph_raw if isinstance(prof_graph_raw, dict) else {},
                        prof_track.get("title", "Profession Roadmap Graph"),
                    ),
                }
            )

        best_fit_role = best_fit.get("role", roadmap_data.get("candidate_best_fit_role", "N/A"))
        serialized_roadmap = _serialize_roadmap_items(resource_items)
        total_jd_gap_value = round(
            sum(
                max(
                    0.1,
                    float(details.get("gap_score", 0) or 0) * max(0.1, float(details.get("jd_score", 1.0) or 1.0)),
                )
                for sk, details in gap_data.items()
                if not str(sk).startswith("__")
                and isinstance(details, dict)
                and float(details.get("gap_score", 0) or 0) > 0
            ),
            4,
        )
        if total_jd_gap_value > 0:
            for roadmap_item in serialized_roadmap:
                roadmap_item["totalGapValue"] = total_jd_gap_value

        timeline_source = serialized_roadmap
        if not timeline_source and profession_roadmaps_serialized:
            timeline_source = profession_roadmaps_serialized[0].get("roadmap") or []

        all_gap_items: list[dict[str, Any]] = [
            {
                "name": skill,
                "gapScore": _safe_round(details.get("gap_score", 0)),
                "level": details.get("level", "Moderate Gap"),
                "category": details.get("category", "hard_skill"),
                "status": details.get("status", "missing"),
                "action": details.get("action", "N/A"),
            }
            for skill, details in gap_data.items()
            if not str(skill).startswith("__") and isinstance(details, dict)
        ]
        all_gap_items.sort(key=lambda item: item["gapScore"], reverse=True)

        if not all_gap_items and best_fit.get("missing_core_skills"):
            for missing_sk in best_fit.get("missing_core_skills", []):
                all_gap_items.append(
                    {
                        "name": str(missing_sk),
                        "gapScore": 0.75,
                        "level": "Moderate Gap",
                        "category": "hard_skill",
                        "status": "missing",
                        "action": "top priority",
                    }
                )

        known_skill_names = [
            skill
            for skill, _ in sorted(
                (
                    (k, v)
                    for k, v in resume_skill_data.items()
                    if not str(k).startswith("__") and isinstance(v, dict)
                ),
                key=lambda kv: float(kv[1].get("resulting_score", 0) or 0),
                reverse=True,
            )
        ]
        candidate_level = (
            (gap_data.get("__meta__") or {}).get("candidate_level_profile", {}).get("level")
            or (resume_skill_data.get("__meta__") or {}).get("candidate_level_profile", {}).get("level")
            or "intermediate"
        )
        effective_project_role = (
            best_fit_role
            if mode == "resume_only" or not target_role or target_role == "N/A"
            else target_role
        )
        project_recommendations = self.project_recommender.recommend(
            gap_skills=[item["name"] for item in all_gap_items],
            known_skills=known_skill_names,
            target_role=effective_project_role,
            candidate_level=str(candidate_level),
            limit=4,
        )
        weekly_timeline = self.timeline_builder.build(
            timeline_source,
            hours_per_week=hours_per_week,
            target_weeks=target_weeks,
        )
        interview_prep = self.interview_generator.generate(
            all_gap_items,
            target_role=target_role,
            best_fit_role=best_fit_role,
        )

        return {
            "fileName": filename,
            "overview": {
                "bestFitRole": best_fit_role,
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
                "criticalGaps": critical_gaps,
                "recommendedRoles": [
                    {
                        "role": role.get("role", "Unknown"),
                        "score": _safe_round(role.get("score", 0)),
                        "reason": role.get("reason", ""),
                        "missingCoreSkills": role.get("missing_core_skills", []),
                    }
                    for role in top_roles
                ],
                "roadmap": serialized_roadmap,
                "roadmapGraph": jd_graph_serialized,
                "jdRoadmapGraph": jd_graph_serialized,
                "professionRoadmaps": profession_roadmaps_serialized,
                "projectRecommendations": project_recommendations,
                "weeklyTimeline": weekly_timeline,
                "interviewPrep": interview_prep,
            },
            "rawReferences": {
                "roadmapTitle": jd_resources.get("title", "Roadmap"),
                "professionTrackCount": len(resources_data.get("profession_resources", [])),
            },
            "aiAdvisorSummary": gemini_summary or {},
            "verifiedPrerequisites": roadmap_data.get("verified_prerequisites", []),
            "reasoningTrace": _build_reasoning_trace(reasoning_data),
        }


_DEFAULT_TIMELINE_BUILDER = WeeklyTimelineBuilder()
_DEFAULT_INTERVIEW_GENERATOR = InterviewPrepGenerator()
_DEFAULT_RESPONSE_BUILDER = DashboardResponseBuilder(
    timeline_builder=_DEFAULT_TIMELINE_BUILDER,
    interview_generator=_DEFAULT_INTERVIEW_GENERATOR,
)


def build_weekly_timeline(
    roadmap_items: list[dict] | None,
    hours_per_week: int = 10,
    target_weeks: int = 12,
) -> list[dict[str, Any]]:
    """Group roadmap phases into consecutive week blocks with concrete activities and milestones."""
    return _DEFAULT_TIMELINE_BUILDER.build(
        roadmap_items,
        hours_per_week=hours_per_week,
        target_weeks=target_weeks,
    )


def build_interview_prep(
    gap_items: list[dict] | dict | None,
    target_role: str | None,
    best_fit_role: str | None = None,
) -> dict[str, Any]:
    """Generate 4-6 targeted interview questions and a prep checklist tied to top skill gaps."""
    return _DEFAULT_INTERVIEW_GENERATOR.generate(
        gap_items,
        target_role=target_role,
        best_fit_role=best_fit_role,
    )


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
    hours_per_week: int = 10,
    target_weeks: int = 12,
) -> dict:
    """Assemble the complete analysis payload for frontend consumption."""
    return _DEFAULT_RESPONSE_BUILDER.build(
        filename=filename,
        gap_data=gap_data,
        mapping_data=mapping_data,
        roadmap_data=roadmap_data,
        resources_data=resources_data,
        resume_skill_data=resume_skill_data,
        gemini_summary=gemini_summary,
        reasoning_data=reasoning_data,
        mode=mode,
        infer_prerequisites=infer_prerequisites,
        excluded_prerequisites=excluded_prerequisites,
        hours_per_week=hours_per_week,
        target_weeks=target_weeks,
    )
