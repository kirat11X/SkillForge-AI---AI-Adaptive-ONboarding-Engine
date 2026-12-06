#!/usr/bin/env python3
"""
Expand Module 5 profession_mapping_engine_dataset_v7.json into a universal
multi-domain role mapping dataset grounded in SkillTaxonomy and O*NET 31.0.

Usage:
  .venv/bin/python scripts/expand_profession_dataset.py \
    --base "pipeline/skillforge Ai/skillforge Ai/module5/profession_mapping_engine_dataset_v7.json" \
    --inspect

  .venv/bin/python scripts/expand_profession_dataset.py \
    --base "pipeline/skillforge Ai/skillforge Ai/module5/profession_mapping_engine_dataset_v7.json" \
    --taxonomy "pipeline/skill_taxonomy_universal.json" \
    --onet-dir "data/onet/db_31_0_csv" \
    --out "pipeline/skillforge Ai/skillforge Ai/module5/profession_mapping_engine_dataset_v7.json" \
    --max-new-roles 120
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

import networkx as nx

REPO_ROOT = Path(__file__).resolve().parents[1]
PIPELINE_SRC = REPO_ROOT / "pipeline" / "skillforge Ai" / "skillforge Ai"
if str(PIPELINE_SRC) not in sys.path:
    sys.path.insert(0, str(PIPELINE_SRC))

from shared.taxonomy import SkillTaxonomy, norm_text  # noqa: E402


TARGET_SOC_PREFIXES = ("11-", "13-", "17-", "19-", "23-", "27-")

SOC_TO_DOMAIN: Dict[str, Tuple[str, str]] = {
    "11-": ("management", "Management & Leadership"),
    "13-": ("technical", "Accountancy, Commerce & Finance"),
    "17-": ("technical", "Core Engineering & Architecture"),
    "19-": ("technical", "Economics & Applied Sciences"),
    "23-": ("technical", "Law & Legal"),
    "27-": ("technical", "Arts, Design & Media"),
}

GENERIC_ONET_FILLER: Set[str] = {
    "active listening", "reading comprehension", "english language", "speaking",
    "writing", "microsoft office", "clerical", "coordination", "instructing",
    "monitoring", "critical thinking", "judgment and decision making",
    "time management", "active learning", "complex problem solving",
    "social perceptiveness", "persuasion", "negotiation", "service orientation",
    "learning strategies", "customer and personal service",
    "personnel and human resources", "computers and electronics",
    "administration and management", "public safety and security",
    "education and training", "telecommunications", "communications and media",
    "sales and marketing", "production and processing", "engineering and technology",
    "microsoft word", "microsoft powerpoint", "microsoft outlook", "microsoft excel",
    "adobe acrobat", "web browser software", "email software", "spreadsheet software",
    "word processing software", "office suite software", "presentation software",
}

SOFT_SKILL_HINTS: Set[str] = {
    "communication", "leadership", "teamwork", "collaboration", "problem solving",
    "analytical thinking", "presentation", "stakeholder management", "negotiation",
    "mentoring", "adaptability", "time management", "conflict resolution",
    "decision making", "interpersonal skills", "planning", "reliability",
}

# Curated flagship non-tech roles & anchor skills (merged on top of O*NET matches or added directly)
CURATED_FLAGSHIP_ROLES: Dict[str, Dict[str, Any]] = {
    "Chartered Accountant": {
        "aliases": ["CA", "Statutory Auditor", "Tax & Audit Accountant"],
        "category": "technical",
        "family": "Accountancy & Tax",
        "level": "mid",
        "prior": 0.68,
        "description": "Manages statutory audits, financial reporting, direct/indirect taxation, and regulatory compliance.",
        "core_skills": ["financial accounting", "financial reporting", "statutory audit", "gst compliance", "ifrs"],
        "optional_skills": ["ind as", "us gaap", "internal audit", "tds compliance", "tally prime", "sap fico", "sox compliance", "transfer pricing", "quickbooks", "zoho books"],
        "why_this_role": ["strong accounting, audit, and tax compliance alignment", "well-suited for statutory reporting and enterprise finance"],
    },
    "Accountants and Auditors": {
        "aliases": ["Accountant", "Auditor", "Internal Auditor"],
        "category": "technical",
        "family": "Accountancy & Tax",
        "level": "mid",
        "prior": 0.70,
        "description": "Prepares financial statements, conducts internal and external audits, and ensures tax compliance.",
        "core_skills": ["financial accounting", "financial reporting", "internal audit", "general ledger", "bank reconciliation"],
        "optional_skills": ["ifrs", "us gaap", "ind as", "statutory audit", "gst compliance", "tds compliance", "tally prime", "quickbooks", "zoho books", "sap fico", "sox compliance"],
        "why_this_role": ["strong alignment with accounting standards and audit workflows", "matches ledger, reconciliation, and tax reporting skills"],
    },
    "Financial Analysts": {
        "aliases": ["Financial Analyst", "Corporate Finance Analyst", "FP&A Analyst"],
        "category": "technical",
        "family": "Commerce & Finance",
        "level": "mid",
        "prior": 0.72,
        "description": "Evaluates corporate investments, builds financial models, and supports strategic capital decisions.",
        "core_skills": ["financial modeling", "discounted cash flow", "company valuation", "financial planning and analysis", "financial reporting"],
        "optional_skills": ["mergers and acquisitions", "equity research", "bloomberg terminal", "capital iq", "econometrics", "credit risk analysis", "market risk"],
        "why_this_role": ["strong valuation, DCF, and financial modeling fit", "matches corporate finance and analytical reporting skills"],
    },
    "Investment Banking & Valuation Analyst": {
        "aliases": ["Investment Banker", "M&A Analyst", "Equity Research Analyst"],
        "category": "technical",
        "family": "Commerce & Finance",
        "level": "mid",
        "prior": 0.64,
        "description": "Executes M&A advisory, company valuation, capital raising, and institutional equity research.",
        "core_skills": ["company valuation", "discounted cash flow", "mergers and acquisitions", "financial modeling", "equity research"],
        "optional_skills": ["bloomberg terminal", "capital iq", "fixed income analysis", "financial due diligence", "p&l management"],
        "why_this_role": ["strong M&A, valuation, and capital markets alignment", "matches institutional financial analysis tools"],
    },
    "Financial Risk Specialists": {
        "aliases": ["Risk Analyst", "Credit Risk Analyst", "Market Risk Specialist"],
        "category": "technical",
        "family": "Commerce & Finance",
        "level": "mid",
        "prior": 0.65,
        "description": "Assesses credit, market, and regulatory risk exposures using quantitative and compliance frameworks.",
        "core_skills": ["credit risk analysis", "market risk", "basel iii", "financial modeling", "econometrics"],
        "optional_skills": ["anti money laundering", "portfolio optimization", "working capital management", "bloomberg terminal"],
        "why_this_role": ["strong quantitative risk and regulatory compliance alignment", "matches credit, market, and Basel III risk frameworks"],
    },
    "Management Analysts": {
        "aliases": ["Management Consultant", "Strategy Consultant", "Business Strategy Analyst"],
        "category": "management",
        "family": "Management & Strategy",
        "level": "mid",
        "prior": 0.70,
        "description": "Advises leadership on corporate strategy, operating models, P&L optimization, and organizational change.",
        "core_skills": ["management consulting", "corporate strategy", "p&l management", "financial due diligence", "market entry strategy"],
        "optional_skills": ["lean six sigma", "supply chain management", "sales and operations planning", "stakeholder management", "communication"],
        "why_this_role": ["strong strategy, consulting, and business analysis alignment", "matches structured problem-solving and P&L skills"],
    },
    "Marketing Managers": {
        "aliases": ["Brand Manager", "Performance Marketing Manager", "Growth Marketing Lead"],
        "category": "management",
        "family": "Management & Marketing",
        "level": "mid",
        "prior": 0.68,
        "description": "Leads brand positioning, performance marketing campaigns, and go-to-market execution.",
        "core_skills": ["brand management", "performance marketing", "go to market", "product marketing", "market entry strategy"],
        "optional_skills": ["b2b sales", "sales forecasting", "e-commerce operations", "merchandising", "communication"],
        "why_this_role": ["strong brand, GTM, and performance marketing fit", "matches campaign analytics and commercial growth skills"],
    },
    "Human Resources Managers": {
        "aliases": ["HR Manager", "People Operations Manager", "Talent Acquisition Lead"],
        "category": "management",
        "family": "Management & HR",
        "level": "mid",
        "prior": 0.66,
        "description": "Oversees talent acquisition, HRIS operations, compensation, and organizational development.",
        "core_skills": ["human resource management", "talent acquisition", "hris", "compensation and benefits", "employee relations"],
        "optional_skills": ["organizational development", "learning and development", "communication", "leadership"],
        "why_this_role": ["strong talent, HRIS, and people operations alignment", "matches organizational and workforce planning skills"],
    },
    "Supply Chain Manager": {
        "aliases": ["Supply Chain & Operations Manager", "Demand Planning Manager", "Logistics Manager"],
        "category": "management",
        "family": "Management & Operations",
        "level": "mid",
        "prior": 0.67,
        "description": "Optimizes end-to-end supply chains, demand planning, inventory, and lean manufacturing operations.",
        "core_skills": ["supply chain management", "demand planning", "sales and operations planning", "lean six sigma", "warehouse management"],
        "optional_skills": ["contract management", "freight forwarding", "kaizen", "value stream mapping", "p&l management"],
        "why_this_role": ["strong S&OP, demand planning, and lean operations fit", "matches end-to-end supply chain execution skills"],
    },
    "Mechanical Design Engineer": {
        "aliases": ["Thermal & CAE Engineer", "CAD & FEA Engineer"],
        "category": "technical",
        "family": "Mechanical Engineering",
        "level": "mid",
        "prior": 0.72,
        "description": "Designs mechanical systems, runs FEA/CFD simulations, and validates manufacturability and reliability.",
        "core_skills": ["solidworks", "ansys", "finite element analysis", "thermodynamics", "gd&t"],
        "optional_skills": ["computational fluid dynamics", "catia", "fmea", "failure mode and effects analysis", "autocad", "ptc creo", "siemens nx", "hvac design", "additive manufacturing"],
        "why_this_role": ["strong CAD, FEA/CFD simulation, and mechanical design alignment", "matches thermodynamics, GD&T, and reliability engineering skills"],
    },
    "Structural Design Engineer": {
        "aliases": ["Civil Structural Engineer", "BIM & Structural Engineer"],
        "category": "technical",
        "family": "Civil Engineering",
        "level": "mid",
        "prior": 0.72,
        "description": "Designs structural systems, prepares BIM models, and manages civil infrastructure and construction.",
        "core_skills": ["structural analysis", "reinforced concrete design", "revit", "etabs", "building information modeling"],
        "optional_skills": ["staad pro", "primavera p6", "quantity surveying", "autocad", "civil 3d", "sap2000", "earthquake engineering", "bill of quantities"],
        "why_this_role": ["strong structural analysis, BIM, and concrete design alignment", "matches ETABS, Revit, STAAD Pro, and construction planning skills"],
    },
    "Electrical Design Engineer": {
        "aliases": ["Protection & Controls Engineer", "Substation & Grid Engineer"],
        "category": "technical",
        "family": "Electrical Engineering",
        "level": "mid",
        "prior": 0.70,
        "description": "Designs electrical power networks, protection schemes, and industrial automation control systems.",
        "core_skills": ["power system analysis", "power system protection", "etap", "simulink", "plc programming"],
        "optional_skills": ["high voltage engineering", "scada", "matlab", "pscad", "smart grid", "solar pv design", "pid control"],
        "why_this_role": ["strong power systems, protection, and simulation alignment", "matches ETAP, Simulink, PLC, and SCADA workflows"],
    },
    "Electronics & VLSI Engineer": {
        "aliases": ["VLSI Design Engineer", "RTL Verification Engineer", "Hardware & PCB Engineer"],
        "category": "technical",
        "family": "Electronics & VLSI",
        "level": "mid",
        "prior": 0.68,
        "description": "Designs digital/analog ICs, RTL architectures, UVM verification suites, and high-speed PCBs.",
        "core_skills": ["verilog", "systemverilog", "uvm verification", "vlsi physical design", "digital signal processing"],
        "optional_skills": ["analog circuit design", "pcb layout design", "altium designer", "static timing analysis", "rtl design", "cadence virtuoso", "xilinx vivado", "ltspice"],
        "why_this_role": ["strong RTL, SystemVerilog/UVM, and VLSI design alignment", "matches hardware verification, DSP, and PCB layout skills"],
    },
    "Chemical Process Engineer": {
        "aliases": ["Process Design Engineer", "Pharma Process Engineer"],
        "category": "technical",
        "family": "Chemical & Biotech Engineering",
        "level": "mid",
        "prior": 0.66,
        "description": "Designs chemical processes, simulates unit operations, and ensures HAZOP and GMP safety compliance.",
        "core_skills": ["aspen plus", "mass transfer operations", "hazop", "process flow diagram", "gmp compliance"],
        "optional_skills": ["piping and instrumentation diagram", "chemical reaction engineering", "distillation column design", "pid control"],
        "why_this_role": ["strong process simulation, HAZOP, and unit operations alignment", "matches Aspen Plus, PFD/P&ID, and GMP compliance skills"],
    },
    "Aerospace Systems Engineer": {
        "aliases": ["Flight Mechanics & Propulsion Engineer"],
        "category": "technical",
        "family": "Aerospace Engineering",
        "level": "mid",
        "prior": 0.62,
        "description": "Develops aircraft and spacecraft aerodynamics, propulsion, flight control, and composite structures.",
        "core_skills": ["aerodynamics", "propulsion systems", "flight control systems", "computational fluid dynamics", "finite element analysis"],
        "optional_skills": ["orbital mechanics", "avionics", "composite materials", "ansys", "catia", "simulink"],
        "why_this_role": ["strong aerodynamics, propulsion, and flight control alignment", "matches aerospace simulation and structural analysis skills"],
    },
    "Architects": {
        "aliases": ["Architectural Designer", "BIM Architect"],
        "category": "technical",
        "family": "Architecture & Spatial Design",
        "level": "mid",
        "prior": 0.65,
        "description": "Creates architectural designs, 3D spatial models, and coordinated BIM construction documentation.",
        "core_skills": ["architectural design", "revit", "building information modeling", "interior design", "urban planning"],
        "optional_skills": ["autocad", "navisworks", "life cycle assessment", "sustainable design"],
        "why_this_role": ["strong architectural design and BIM coordination alignment", "matches spatial modeling and documentation workflows"],
    },
    "Graphic Designers": {
        "aliases": ["Brand & Visual Designer", "Communication Designer"],
        "category": "technical",
        "family": "Arts, Design & Media",
        "level": "mid",
        "prior": 0.68,
        "description": "Crafts visual identities, typography systems, brand guidelines, and digital/print assets.",
        "core_skills": ["graphic design", "typography", "branding", "digital illustration", "figma"],
        "optional_skills": ["ui/ux", "photography", "adobe photoshop", "adobe illustrator", "adobe indesign"],
        "why_this_role": ["strong visual identity, typography, and branding alignment", "matches creative design and illustration toolsets"],
    },
    "Film and Video Editors": {
        "aliases": ["Video Editor", "Colorist & Post-Production Editor", "Motion & VFX Editor"],
        "category": "technical",
        "family": "Arts, Design & Media",
        "level": "mid",
        "prior": 0.65,
        "description": "Edits narrative and commercial video, grades color, and integrates motion graphics and sound design.",
        "core_skills": ["video editing", "color grading", "davinci resolve", "visual effects", "sound design"],
        "optional_skills": ["3d animation", "2d animation", "cinematography", "screenwriting", "music production"],
        "why_this_role": ["strong post-production, DaVinci Resolve, and color grading fit", "matches editing, VFX, and audio-visual storytelling skills"],
    },
    "Special Effects Artists and Animators": {
        "aliases": ["3D Animator", "Motion Designer", "VFX Artist"],
        "category": "technical",
        "family": "Arts, Design & Media",
        "level": "mid",
        "prior": 0.63,
        "description": "Produces 2D/3D character animation, motion graphics, and photorealistic visual effects.",
        "core_skills": ["3d animation", "visual effects", "2d animation", "concept art", "color grading"],
        "optional_skills": ["video editing", "davinci resolve", "digital illustration", "industrial design"],
        "why_this_role": ["strong 3D animation, VFX, and motion design alignment", "matches visual storytelling and compositing pipelines"],
    },
    "Lawyers": {
        "aliases": ["Corporate Counsel", "Legal Associate", "IP & Contract Lawyer"],
        "category": "technical",
        "family": "Law & Legal",
        "level": "mid",
        "prior": 0.65,
        "description": "Drafts commercial contracts, advises on corporate governance and IP law, and manages litigation.",
        "core_skills": ["corporate law", "intellectual property law", "litigation", "contract management", "public policy"],
        "optional_skills": ["sox compliance", "anti money laundering", "mergers and acquisitions", "editorial writing"],
        "why_this_role": ["strong corporate, IP, and contract law alignment", "matches regulatory compliance and dispute resolution skills"],
    },
}

# Domain prerequisite chains (source_prereq -> [(target_skill, weight), ...])
DOMAIN_SKILL_GRAPH_EDGES: List[Tuple[str, str, float]] = [
    # Accountancy & Tax
    ("financial accounting", "financial reporting", 2.5),
    ("financial reporting", "ifrs", 2.0),
    ("financial reporting", "us gaap", 2.0),
    ("financial reporting", "ind as", 2.0),
    ("financial accounting", "general ledger", 2.0),
    ("financial accounting", "bank reconciliation", 1.8),
    ("financial accounting", "statutory audit", 2.2),
    ("financial accounting", "internal audit", 2.0),
    ("statutory audit", "sox compliance", 1.8),
    ("financial accounting", "gst compliance", 1.8),
    ("financial accounting", "tds compliance", 1.8),
    ("financial accounting", "tally prime", 1.6),
    # Commerce & Finance
    ("financial accounting", "financial modeling", 2.5),
    ("financial modeling", "discounted cash flow", 2.5),
    ("discounted cash flow", "company valuation", 2.5),
    ("company valuation", "mergers and acquisitions", 2.2),
    ("financial modeling", "financial planning and analysis", 2.0),
    ("financial modeling", "credit risk analysis", 1.8),
    ("statistics", "econometrics", 2.0),
    ("statistics", "market risk", 1.8),
    ("market risk", "basel iii", 1.8),
    # Management, Marketing, HR & Ops
    ("management consulting", "corporate strategy", 2.0),
    ("corporate strategy", "market entry strategy", 1.8),
    ("corporate strategy", "p&l management", 1.8),
    ("brand management", "product marketing", 1.8),
    ("product marketing", "go to market", 2.0),
    ("product marketing", "performance marketing", 1.8),
    ("human resource management", "talent acquisition", 1.8),
    ("human resource management", "hris", 1.6),
    ("supply chain management", "demand planning", 2.0),
    ("demand planning", "sales and operations planning", 2.2),
    ("supply chain management", "lean six sigma", 1.8),
    # Mechanical & Aerospace
    ("thermodynamics", "computational fluid dynamics", 2.2),
    ("solidworks", "finite element analysis", 2.0),
    ("finite element analysis", "ansys", 2.4),
    ("solidworks", "gd&t", 1.8),
    ("thermodynamics", "hvac design", 1.8),
    ("computational fluid dynamics", "aerodynamics", 2.2),
    ("aerodynamics", "flight control systems", 1.8),
    ("thermodynamics", "propulsion systems", 2.0),
    # Civil & Architecture
    ("structural analysis", "reinforced concrete design", 2.5),
    ("reinforced concrete design", "etabs", 2.2),
    ("reinforced concrete design", "staad pro", 2.0),
    ("building information modeling", "revit", 2.2),
    ("architectural design", "building information modeling", 2.0),
    ("structural analysis", "earthquake engineering", 2.0),
    # Electrical & ECE/VLSI
    ("power system analysis", "power system protection", 2.2),
    ("power system analysis", "etap", 2.0),
    ("matlab", "simulink", 2.0),
    ("plc programming", "scada", 2.0),
    ("verilog", "systemverilog", 2.5),
    ("systemverilog", "uvm verification", 2.5),
    ("verilog", "vlsi physical design", 2.0),
    ("analog circuit design", "pcb layout design", 1.8),
    ("pcb layout design", "altium designer", 1.8),
    # Chemical
    ("process flow diagram", "aspen plus", 2.2),
    ("process flow diagram", "piping and instrumentation diagram", 2.0),
    ("piping and instrumentation diagram", "hazop", 2.2),
    ("mass transfer operations", "distillation column design", 2.0),
    # Arts, Design & Media
    ("graphic design", "typography", 2.0),
    ("graphic design", "branding", 2.2),
    ("video editing", "color grading", 2.2),
    ("video editing", "davinci resolve", 2.0),
    ("2d animation", "3d animation", 2.0),
    ("3d animation", "visual effects", 2.2),
]


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (text or "").lower())


def find_file(directory: Path, hints: Iterable[str]) -> Optional[Path]:
    if not directory or not directory.exists():
        return None
    files = sorted(list(directory.rglob("*.csv")) + list(directory.rglob("*.txt")))
    for hint in hints:
        hint_slug = _slug(hint)
        for f in files:
            if _slug(f.stem) == hint_slug:
                return f
    for hint in hints:
        hint_slug = _slug(hint)
        for f in files:
            if hint_slug in _slug(f.stem):
                return f
    return None


def get_col(row: Dict[str, str], *names: str) -> str:
    for name in names:
        if name in row and row[name] is not None:
            return row[name]
    normalized_row = {_slug(k): v for k, v in row.items() if k}
    for name in names:
        val = normalized_row.get(_slug(name))
        if val is not None:
            return val
    return ""


def _read_csv_rows(path: Optional[Path]) -> List[Dict[str, str]]:
    if not path or not path.is_file():
        return []
    delim = "\t" if path.suffix.lower() == ".txt" else ","
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def inspect_dataset(base_path: Path) -> None:
    data = json.loads(base_path.read_text(encoding="utf-8"))
    roles = data.get("roles", {})
    families: Dict[str, int] = defaultdict(int)
    for r in roles.values():
        families[str(r.get("family") or "Uncategorized")] += 1
    print(f"Dataset: {base_path}")
    print(f"Top-level keys: {list(data.keys())}")
    print(f"Roles: {len(roles)} | skill_universe: {len(data.get('skill_universe', []))} | skill_graph: {len(data.get('skill_graph', {}))}")
    print("Families:", dict(sorted(families.items())))
    first_key = next(iter(roles))
    print("Sample role keys:", list(roles[first_key].keys()))
    print("mapping_policy keys:", len(data.get("mapping_policy", {})))


def _is_soft_skill(skill: str, taxonomy: SkillTaxonomy, skill_metadata: Dict[str, Any]) -> bool:
    if skill in SOFT_SKILL_HINTS:
        return True
    meta = taxonomy.skill_meta.get(skill)
    if meta and meta.get("category") == "soft_skill":
        return True
    ds_meta = skill_metadata.get(skill)
    if isinstance(ds_meta, dict) and norm_text(ds_meta.get("type")) == "soft":
        return True
    return False


def _ground_skill(raw: str, taxonomy: SkillTaxonomy) -> Optional[str]:
    cleaned = norm_text(raw)
    if not cleaned or cleaned in GENERIC_ONET_FILLER or len(cleaned) < 2:
        return None
    canonical = taxonomy.normalize(cleaned)
    if canonical in GENERIC_ONET_FILLER:
        return None
    if canonical in taxonomy.canonical_to_terms or canonical in taxonomy.skill_meta:
        return canonical
    # Check term_to_canonical exact
    if cleaned in taxonomy.term_to_canonical:
        mapped = taxonomy.normalize(taxonomy.term_to_canonical[cleaned])
        if mapped and mapped not in GENERIC_ONET_FILLER:
            return mapped
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Expand Module 5 profession mapping dataset across all domains.")
    parser.add_argument("--base", type=Path, required=True, help="Existing profession_mapping_engine_dataset_v7.json")
    parser.add_argument("--taxonomy", type=Path, default=REPO_ROOT / "pipeline" / "skill_taxonomy_universal.json")
    parser.add_argument("--onet-dir", type=Path, default=REPO_ROOT / "data" / "onet" / "db_31_0_csv")
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--max-new-roles", type=int, default=120)
    parser.add_argument("--inspect", action="store_true")
    args = parser.parse_args()

    if args.inspect:
        inspect_dataset(args.base)
        return

    out_path = args.out or args.base
    dataset = json.loads(args.base.read_text(encoding="utf-8"))
    taxonomy = SkillTaxonomy.from_file(args.taxonomy)

    roles: Dict[str, Dict[str, Any]] = dict(dataset.get("roles", {}))
    skill_universe_set: Set[str] = {norm_text(s) for s in dataset.get("skill_universe", []) if norm_text(s)}
    skill_graph: Dict[str, List[Dict[str, Any]]] = dict(dataset.get("skill_graph", {}))
    skill_metadata: Dict[str, Any] = dict(dataset.get("skill_metadata", {}))

    existing_titles_lower = {k.lower() for k in roles}
    for r in roles.values():
        for a in r.get("aliases") or []:
            existing_titles_lower.add(str(a).strip().lower())
    existing_singulars = {t.rstrip("s") for t in existing_titles_lower}

    def ensure_universe_and_meta(skill: str) -> None:
        sk = norm_text(skill)
        if not sk:
            return
        skill_universe_set.add(sk)
        if sk not in skill_metadata:
            is_soft = _is_soft_skill(sk, taxonomy, skill_metadata)
            skill_metadata[sk] = {"type": "soft" if is_soft else "hard"}

    # 1. Merge/upsert curated flagship non-tech roles first (never touching existing 57 tech roles unless absent)
    added_count = 0
    for role_name, spec in CURATED_FLAGSHIP_ROLES.items():
        if role_name.lower() in existing_titles_lower:
            continue
        core = [norm_text(s) for s in spec["core_skills"] if norm_text(s)]
        opt = [norm_text(s) for s in spec["optional_skills"] if norm_text(s) and norm_text(s) not in core]
        weights: Dict[str, float] = {}
        for idx, sk in enumerate(core):
            weights[sk] = round(max(0.24, 0.32 - idx * 0.015), 4)
            ensure_universe_and_meta(sk)
        for idx, sk in enumerate(opt):
            is_soft = _is_soft_skill(sk, taxonomy, skill_metadata)
            w = 0.12 if is_soft else round(max(0.16, 0.22 - idx * 0.006), 4)
            weights[sk] = w
            ensure_universe_and_meta(sk)

        roles[role_name] = {
            "aliases": spec["aliases"],
            "category": spec["category"],
            "family": spec["family"],
            "weights": weights,
            "level": spec["level"],
            "prior": spec["prior"],
            "description": spec["description"],
            "core_skills": core,
            "optional_skills": opt,
            "why_this_role": spec["why_this_role"],
        }
        existing_titles_lower.add(role_name.lower())
        for a in spec["aliases"]:
            existing_titles_lower.add(a.lower())
        added_count += 1

    # 2. Index O*NET 31.0 CSVs
    occ_rows = _read_csv_rows(find_file(args.onet_dir, ["occupation_data", "Occupation Data"]))
    soft_rows = _read_csv_rows(find_file(args.onet_dir, ["software_skills", "Software Skills", "Technology Skills"]))
    know_rows = _read_csv_rows(find_file(args.onet_dir, ["knowledge", "Knowledge"]))
    skill_rows = _read_csv_rows(find_file(args.onet_dir, ["essential_skills", "Essential Skills", "Skills"]))
    task_rows = _read_csv_rows(find_file(args.onet_dir, ["task_statements", "Task Statements"]))

    soc_to_tools: Dict[str, List[Tuple[str, bool]]] = defaultdict(list)
    for row in soft_rows:
        soc = get_col(row, "O*NET-SOC Code", "onetsoc_code").strip()
        ex = get_col(row, "Workplace Example", "Example").strip()
        hot = get_col(row, "Hot Technology").strip().upper() == "Y"
        if soc and ex:
            soc_to_tools[soc].append((ex, hot))

    soc_to_knowledge: Dict[str, List[Tuple[str, float]]] = defaultdict(list)
    for row in know_rows:
        if get_col(row, "Scale ID").strip() != "IM":
            continue
        soc = get_col(row, "O*NET-SOC Code", "onetsoc_code").strip()
        elem = get_col(row, "Element Name").strip()
        try:
            val = float(get_col(row, "Data Value") or 0)
        except ValueError:
            val = 0.0
        if soc and elem and val >= 2.8:
            soc_to_knowledge[soc].append((elem, val))

    soc_to_essential: Dict[str, List[Tuple[str, float]]] = defaultdict(list)
    for row in skill_rows:
        if get_col(row, "Scale ID").strip() != "IM":
            continue
        soc = get_col(row, "O*NET-SOC Code", "onetsoc_code").strip()
        elem = get_col(row, "Element Name").strip()
        try:
            val = float(get_col(row, "Data Value") or 0)
        except ValueError:
            val = 0.0
        if soc and elem and val >= 3.0:
            soc_to_essential[soc].append((elem, val))

    soc_to_tasks: Dict[str, str] = defaultdict(str)
    for row in task_rows:
        soc = get_col(row, "O*NET-SOC Code", "onetsoc_code").strip()
        task = get_col(row, "Task").strip()
        if soc and task:
            soc_to_tasks[soc] = f"{soc_to_tasks[soc]} {task}".strip()

    # Pre-collect multi-word canonical terms from universal taxonomy for task mining
    multi_terms = [t for t in taxonomy.canonical_skills if " " in t and len(t) >= 6 and t not in GENERIC_ONET_FILLER]

    # 3. Ingest high-signal O*NET roles across target SOC major groups
    for row in occ_rows:
        if added_count >= args.max_new_roles:
            break
        soc = get_col(row, "O*NET-SOC Code", "onetsoc_code").strip()
        title = get_col(row, "Title").strip()
        desc = get_col(row, "Description").strip()
        if not soc or not title:
            continue
        prefix = soc[:3]
        if prefix not in TARGET_SOC_PREFIXES:
            continue
        # Skip .01/.02 sub-codes unless explicitly anchored
        if not soc.endswith(".00"):
            continue
        if title.lower() in existing_titles_lower or title.lower().rstrip("s") in existing_singulars:
            continue
        if "all other" in title.lower():
            continue

        hard_scores: Dict[str, float] = {}
        soft_scores: Dict[str, float] = {}

        def add_candidate(raw_term: str, score: float) -> None:
            sk = _ground_skill(raw_term, taxonomy)
            if not sk:
                return
            if _is_soft_skill(sk, taxonomy, skill_metadata):
                soft_scores[sk] = max(soft_scores.get(sk, 0.0), min(score, 0.14))
            else:
                hard_scores[sk] = max(hard_scores.get(sk, 0.0), score)

        for elem, val in sorted(soc_to_knowledge.get(soc, []), key=lambda x: -x[1]):
            add_candidate(elem, round(0.18 + min(val, 5.0) * 0.025, 4))

        for tool, hot in soc_to_tools.get(soc, []):
            add_candidate(tool, 0.25 if hot else 0.20)

        for elem, val in sorted(soc_to_essential.get(soc, []), key=lambda x: -x[1]):
            add_candidate(elem, round(0.16 + min(val, 5.0) * 0.02, 4))

        task_blob = f"{desc} {soc_to_tasks.get(soc, '')}".lower()
        if task_blob:
            for term in multi_terms:
                if term in task_blob and len(hard_scores) < 16:
                    if re.search(rf"\b{re.escape(term)}\b", task_blob):
                        add_candidate(term, 0.22)

        # Require at least 4 grounded hard skills so every role is high-signal
        if len(hard_scores) < 4:
            continue

        top_hard = sorted(hard_scores.items(), key=lambda x: -x[1])[:12]
        top_soft = sorted(soft_scores.items(), key=lambda x: -x[1])[:4]
        weights: Dict[str, float] = {}
        for sk, w in top_hard + top_soft:
            weights[sk] = round(min(max(w, 0.10), 0.34), 4)
            ensure_universe_and_meta(sk)

        core_skills = [sk for sk, _ in top_hard[:5]]
        optional_skills = [sk for sk, _ in top_hard[5:] + top_soft]
        category, family = SOC_TO_DOMAIN[prefix]

        roles[title] = {
            "aliases": [],
            "category": category,
            "family": family,
            "weights": weights,
            "level": "mid",
            "prior": 0.62,
            "description": desc or f"Performs specialized responsibilities as {title}.",
            "core_skills": core_skills,
            "optional_skills": optional_skills,
            "why_this_role": [
                f"strong alignment with {family.lower()} core competencies",
                f"matches domain tools and knowledge for {title}",
            ],
        }
        existing_titles_lower.add(title.lower())
        added_count += 1

    # 4. Expand skill_graph with 40+ domain prerequisite chains while preserving DAG acyclicity
    graph_nx = nx.DiGraph()
    for src, neighbors in skill_graph.items():
        if not isinstance(neighbors, list):
            continue
        for edge in neighbors:
            if isinstance(edge, dict) and edge.get("skill"):
                graph_nx.add_edge(norm_text(src), norm_text(edge["skill"]))

    edges_added = 0
    for src, tgt, weight in DOMAIN_SKILL_GRAPH_EDGES:
        s_norm, t_norm = norm_text(src), norm_text(tgt)
        if not s_norm or not t_norm or s_norm == t_norm:
            continue
        if graph_nx.has_edge(s_norm, t_norm):
            continue
        # Ensure adding s_norm -> t_norm does not create a cycle
        graph_nx.add_edge(s_norm, t_norm)
        if not nx.is_directed_acyclic_graph(graph_nx):
            graph_nx.remove_edge(s_norm, t_norm)
            continue
        skill_graph.setdefault(s_norm, [])
        if not any(norm_text(e.get("skill")) == t_norm for e in skill_graph[s_norm] if isinstance(e, dict)):
            skill_graph[s_norm].append({"skill": t_norm, "weight": weight})
            ensure_universe_and_meta(s_norm)
            ensure_universe_and_meta(t_norm)
            edges_added += 1

    dataset["roles"] = roles
    dataset["skill_universe"] = sorted(skill_universe_set)
    dataset["skill_graph"] = skill_graph
    dataset["skill_metadata"] = skill_metadata
    dataset["version"] = "v8-universal"

    if out_path.resolve() == args.base.resolve():
        backup = REPO_ROOT / "data" / "onet" / "profession_mapping_engine_dataset_v7.backup.json"
        backup.parent.mkdir(parents=True, exist_ok=True)
        if not backup.exists():
            shutil.copy2(args.base, backup)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(dataset, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        f"Expanded dataset written to {out_path}: "
        f"roles={len(roles)} (+{added_count}), skill_universe={len(dataset['skill_universe'])}, "
        f"skill_graph_roots={len(skill_graph)} (+{edges_added} domain edges)"
    )


if __name__ == "__main__":
    main()
