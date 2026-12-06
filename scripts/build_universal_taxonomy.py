#!/usr/bin/env python3
"""
Build a universal 5-10 MB multi-domain SkillForge AI taxonomy JSON matching
the exact schema of pipeline/skill_taxonomy_500plus(1).json.

Usage:
  1) Download ESCO v1.2.1 English CSV ZIP -> extract to data/esco/
     (needs skills_en.csv) or fetch via --fetch-esco
  2) Download O*NET 31.0 Tabular CSV ZIP -> extract to data/onet/
     (uses software_skills.csv / essential_skills.csv / knowledge.csv / work_activities.csv)
  3) Run:
     .venv/bin/python scripts/build_universal_taxonomy.py \
       --base "pipeline/skill_taxonomy_500plus(1).json" \
       --esco-dir data/esco \
       --onet-dir data/onet \
       --out "pipeline/skill_taxonomy_universal.json" \
       --target-mb 8.0
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

# Tokens preserved intact in spaCy-style LOWER patterns
PRESERVE_SPECIAL = {
    "c++", "c#", "f#", "ci/cd", "tcp/ip", "pub/sub", "r&d", "m&a", "p&l",
    "gd&t", "b2b", "b2c", "d2c", "ui/ux", "ar/vr", "f&b", "q&a", "s&op",
    "asp.net", "vb.net", ".net", "node.js", "next.js", "vue.js", "nuxt.js",
    "express.js", "d3.js", "three.js", "chart.js", "plotly.js", "alpine.js",
    "ember.js", "backbone.js", "socket.io", "passport.js", "vert.x",
    "monday.com", "scikit-learn", "scikit-image",
}

# High-false-positive generic single words to block as standalone skills
STOPWORD_SKILLS: Set[str] = {
    "a", "an", "the", "and", "or", "for", "of", "to", "in", "on", "at", "by",
    "act", "age", "aid", "aim", "air", "all", "art", "ask", "bar", "bed", "big",
    "bit", "box", "buy", "call", "can", "car", "case", "cast", "cat", "code",
    "cost", "cut", "data", "day", "deal", "do", "draw", "edit", "end", "eye",
    "face", "fact", "fast", "feed", "feel", "file", "fill", "film", "find",
    "fine", "fire", "firm", "fit", "fix", "flow", "food", "form", "free", "full",
    "fund", "game", "gas", "get", "give", "goal", "good", "grow", "hand", "hard",
    "head", "hear", "heat", "help", "high", "hire", "hold", "home", "host", "hour",
    "idea", "info", "item", "job", "join", "keep", "key", "kind", "know", "land",
    "last", "late", "law", "lead", "lean", "left", "less", "life", "line", "link",
    "list", "live", "load", "loan", "lock", "log", "long", "look", "loss", "low",
    "mail", "main", "make", "man", "map", "mark", "mass", "math", "mean", "meet",
    "mind", "mode", "move", "name", "near", "need", "net", "new", "news", "next",
    "note", "open", "order", "page", "paid", "pair", "part", "pass", "past", "path",
    "pay", "peak", "peer", "plan", "play", "plot", "plus", "poll", "pool", "port",
    "post", "push", "put", "rate", "raw", "read", "real", "rent", "rest", "rich",
    "ride", "ring", "rise", "risk", "road", "role", "room", "root", "rule", "run",
    "safe", "sale", "same", "save", "scan", "seat", "seed", "seek", "self", "sell",
    "send", "set", "ship", "shop", "show", "side", "sign", "site", "size", "skin",
    "slip", "slow", "snap", "soft", "soil", "sold", "solo", "sort", "spot", "star",
    "stay", "step", "stop", "sync", "tag", "take", "talk", "tape", "task", "team",
    "tech", "tell", "term", "test", "text", "time", "tone", "tool", "top", "tour",
    "tree", "trim", "trip", "true", "tube", "tune", "turn", "type", "unit", "use",
    "user", "view", "void", "vote", "wait", "walk", "wall", "want", "ward", "warm",
    "warn", "wash", "wave", "way", "wear", "web", "week", "well", "west", "wide",
    "wife", "wild", "will", "win", "wind", "wire", "wise", "wish", "wood", "word",
    "work", "wrap", "year", "zero", "zone",
}

# Built-in curated multi-domain seed pack:
# (canonical_skill, category, subcategory, priority, aliases)
CURATED_MULTI_DOMAIN_SEEDS: List[Tuple[str, str, str, int, List[str]]] = [
    # --- Modern AI / ML / Data (2025-2026) ---
    ("langchain", "Machine Learning", "LLM Frameworks", 1, []),
    ("langgraph", "Machine Learning", "LLM Frameworks", 1, []),
    ("llamaindex", "Machine Learning", "LLM Frameworks", 1, ["llama index"]),
    ("model context protocol", "Machine Learning", "Agentic AI", 1, ["mcp"]),
    ("vllm", "Machine Learning", "LLM Serving", 1, []),
    ("lora fine tuning", "Machine Learning", "LLM Fine-Tuning", 1, ["lora", "qlora"]),
    ("dpo", "Machine Learning", "LLM Alignment", 1, ["direct preference optimization"]),
    ("onnx runtime", "Machine Learning", "Inference Optimization", 1, ["onnxruntime"]),
    ("weights and biases", "Machine Learning", "MLOps", 1, ["wandb"]),
    ("dvc", "Machine Learning", "MLOps", 1, ["data version control"]),
    ("ray", "Machine Learning", "Distributed ML", 1, ["ray serve", "ray train"]),
    ("qdrant", "Machine Learning", "Vector Databases", 1, []),
    ("pinecone", "Machine Learning", "Vector Databases", 1, []),
    ("milvus", "Machine Learning", "Vector Databases", 1, []),
    ("weaviate", "Machine Learning", "Vector Databases", 1, []),
    ("chromadb", "Machine Learning", "Vector Databases", 1, ["chroma"]),
    ("pgvector", "Machine Learning", "Vector Databases", 1, []),

    # --- Mechanical, Automotive & Aerospace Engineering ---
    ("ansys", "Mechanical Engineering", "CAE & Simulation", 1, ["ansys fluent", "ansys mechanical"]),
    ("abaqus", "Mechanical Engineering", "CAE & Simulation", 1, []),
    ("catia", "Mechanical Engineering", "CAD", 1, ["catia v5"]),
    ("siemens nx", "Mechanical Engineering", "CAD", 1, ["unigraphics"]),
    ("ptc creo", "Mechanical Engineering", "CAD", 1, ["creo parametric", "pro/engineer"]),
    ("autodesk inventor", "Mechanical Engineering", "CAD", 1, []),
    ("fusion 360", "Mechanical Engineering", "CAD", 1, ["autodesk fusion"]),
    ("hvac design", "Mechanical Engineering", "Thermal Systems", 1, ["hvac"]),
    ("internal combustion engines", "Mechanical Engineering", "Automotive", 1, ["ic engines"]),
    ("vehicle dynamics", "Mechanical Engineering", "Automotive", 1, []),
    ("electric vehicle powertrain", "Mechanical Engineering", "Automotive", 1, ["ev powertrain"]),
    ("additive manufacturing", "Mechanical Engineering", "Manufacturing", 1, []),
    ("injection molding", "Mechanical Engineering", "Manufacturing", 1, []),
    ("sheet metal design", "Mechanical Engineering", "Manufacturing", 1, []),
    ("root cause analysis", "Mechanical Engineering", "Quality & Reliability", 1, ["rca"]),
    ("failure mode and effects analysis", "Mechanical Engineering", "Quality & Reliability", 1, ["fmea", "dfmea", "pfmea"]),
    ("statistical process control", "Mechanical Engineering", "Quality & Reliability", 1, ["spc"]),
    ("aerodynamics", "Aerospace Engineering", "Flight Mechanics", 1, []),
    ("orbital mechanics", "Aerospace Engineering", "Space Systems", 1, ["astrodynamics"]),
    ("propulsion systems", "Aerospace Engineering", "Propulsion", 1, []),
    ("avionics", "Aerospace Engineering", "Avionics", 1, []),
    ("flight control systems", "Aerospace Engineering", "Flight Mechanics", 1, []),
    ("composite materials", "Aerospace Engineering", "Structures", 1, []),

    # --- Civil, Structural & Environmental Engineering ---
    ("revit", "Civil Engineering", "BIM & CAD", 1, ["autodesk revit"]),
    ("civil 3d", "Civil Engineering", "BIM & CAD", 1, ["autodesk civil 3d"]),
    ("etabs", "Civil Engineering", "Structural Analysis", 1, []),
    ("sap2000", "Civil Engineering", "Structural Analysis", 1, []),
    ("navisworks", "Civil Engineering", "BIM & CAD", 1, []),
    ("quantity surveying", "Civil Engineering", "Construction Management", 1, ["qs"]),
    ("bill of quantities", "Civil Engineering", "Construction Management", 1, ["boq"]),
    ("earthquake engineering", "Civil Engineering", "Structural Engineering", 1, ["seismic design"]),
    ("transportation engineering", "Civil Engineering", "Infrastructure", 1, ["highway engineering"]),
    ("pavement design", "Civil Engineering", "Infrastructure", 1, []),
    ("wastewater treatment", "Environmental Engineering", "Water & Sanitation", 1, []),
    ("environmental impact assessment", "Environmental Engineering", "Compliance", 1, ["eia"]),
    ("life cycle assessment", "Environmental Engineering", "Sustainability", 1, ["lca"]),
    ("carbon accounting", "Environmental Engineering", "Sustainability", 1, ["ghg accounting"]),

    # --- Electrical, Electronics, VLSI & Instrumentation ---
    ("simulink", "Electrical Engineering", "Simulation", 1, ["matlab simulink"]),
    ("pscad", "Electrical Engineering", "Power Systems", 1, []),
    ("digsilent powerfactory", "Electrical Engineering", "Power Systems", 1, ["powerfactory"]),
    ("smart grid", "Electrical Engineering", "Power Systems", 1, []),
    ("solar pv design", "Electrical Engineering", "Renewable Energy", 1, ["pvsyst", "photovoltaic design"]),
    ("systemverilog", "Electronics and Communication Engineering", "VLSI & ASIC", 1, ["system verilog"]),
    ("uvm verification", "Electronics and Communication Engineering", "VLSI & ASIC", 1, ["uvm"]),
    ("static timing analysis", "Electronics and Communication Engineering", "VLSI & ASIC", 1, ["sta"]),
    ("rtl design", "Electronics and Communication Engineering", "VLSI & ASIC", 1, []),
    ("cadence virtuoso", "Electronics and Communication Engineering", "EDA Tools", 1, ["cadence"]),
    ("synopsys design compiler", "Electronics and Communication Engineering", "EDA Tools", 1, ["synopsys"]),
    ("xilinx vivado", "Electronics and Communication Engineering", "FPGA", 1, ["vivado"]),
    ("ltspice", "Electronics and Communication Engineering", "Circuit Simulation", 1, []),
    ("5g nr", "Electronics and Communication Engineering", "Telecom", 1, ["5g"]),
    ("optical fiber communication", "Electronics and Communication Engineering", "Telecom", 1, []),
    ("dcs systems", "Instrumentation Engineering", "Process Control", 1, ["distributed control systems"]),
    ("pid control", "Instrumentation Engineering", "Process Control", 1, ["pid controller"]),

    # --- Chemical, Biotech, Metallurgy & Industrial Engineering ---
    ("aspen plus", "Chemical Engineering", "Process Simulation", 1, ["aspen hysys", "hysys"]),
    ("process flow diagram", "Chemical Engineering", "Process Design", 1, ["pfd"]),
    ("piping and instrumentation diagram", "Chemical Engineering", "Process Design", 1, ["p&id"]),
    ("hazop", "Chemical Engineering", "Process Safety", 1, ["hazard and operability study"]),
    ("chemical reaction engineering", "Chemical Engineering", "Core Theory", 1, []),
    ("distillation column design", "Chemical Engineering", "Separation Processes", 1, []),
    ("gmp compliance", "Chemical Engineering", "Pharmaceuticals", 1, ["cgmp", "good manufacturing practice"]),
    ("bioinformatics", "Biotechnology", "Computational Biology", 1, []),
    ("pcr", "Biotechnology", "Molecular Biology", 1, ["qpcr", "rt-pcr"]),
    ("crispr", "Biotechnology", "Gene Editing", 1, ["crispr-cas9"]),
    ("hplc", "Biotechnology", "Analytical Chemistry", 1, ["high performance liquid chromatography"]),
    ("bioprocess engineering", "Biotechnology", "Biomanufacturing", 1, []),
    ("clinical trials", "Biotechnology", "Regulatory & Clinical", 1, ["gcp"]),
    ("metallography", "Metallurgical Engineering", "Materials Science", 1, []),
    ("heat treatment", "Metallurgical Engineering", "Materials Science", 1, []),
    ("x-ray diffraction", "Metallurgical Engineering", "Materials Characterization", 1, ["xrd"]),
    ("scanning electron microscopy", "Metallurgical Engineering", "Materials Characterization", 1, ["sem microscopy"]),
    ("kaizen", "Industrial Engineering", "Lean Manufacturing", 1, []),
    ("5s methodology", "Industrial Engineering", "Lean Manufacturing", 1, []),
    ("value stream mapping", "Industrial Engineering", "Lean Manufacturing", 1, ["vsm"]),
    ("ergonomics", "Industrial Engineering", "Human Factors", 1, []),
    ("time and motion study", "Industrial Engineering", "Work Study", 1, []),

    # --- Accountancy, Auditing & Taxation ---
    ("financial accounting", "Accountancy", "Core Accounting", 1, []),
    ("management accounting", "Accountancy", "Core Accounting", 1, []),
    ("cost accounting", "Accountancy", "Core Accounting", 1, []),
    ("general ledger", "Accountancy", "Core Accounting", 1, ["gl accounting"]),
    ("accounts payable", "Accountancy", "Core Accounting", 1, ["ap"]),
    ("accounts receivable", "Accountancy", "Core Accounting", 1, ["ar"]),
    ("bank reconciliation", "Accountancy", "Core Accounting", 1, []),
    ("month end close", "Accountancy", "Core Accounting", 1, ["month-end closing"]),
    ("financial reporting", "Accountancy", "Reporting & Standards", 1, []),
    ("ifrs", "Accountancy", "Reporting & Standards", 1, ["international financial reporting standards"]),
    ("us gaap", "Accountancy", "Reporting & Standards", 1, ["gaap"]),
    ("ind as", "Accountancy", "Reporting & Standards", 1, ["indian accounting standards"]),
    ("statutory audit", "Accountancy", "Auditing", 1, []),
    ("internal audit", "Accountancy", "Auditing", 1, []),
    ("forensic accounting", "Accountancy", "Auditing", 1, []),
    ("sox compliance", "Accountancy", "Auditing", 1, ["sarbanes oxley"]),
    ("gst compliance", "Accountancy", "Taxation", 1, ["gst filing", "gst return"]),
    ("tds compliance", "Accountancy", "Taxation", 1, ["tds return"]),
    ("direct taxation", "Accountancy", "Taxation", 1, ["income tax filing"]),
    ("indirect taxation", "Accountancy", "Taxation", 1, []),
    ("transfer pricing", "Accountancy", "Taxation", 1, []),
    ("corporate taxation", "Accountancy", "Taxation", 1, []),
    ("tally prime", "Accountancy", "Accounting Software", 1, ["tally", "tally erp 9"]),
    ("quickbooks", "Accountancy", "Accounting Software", 1, []),
    ("zoho books", "Accountancy", "Accounting Software", 1, []),
    ("xero", "Accountancy", "Accounting Software", 1, []),
    ("netsuite", "Accountancy", "Accounting Software", 1, ["oracle netsuite"]),

    # --- Commerce, Banking & Corporate Finance ---
    ("financial modeling", "Commerce & Finance", "Corporate Finance", 1, ["financial modelling"]),
    ("discounted cash flow", "Commerce & Finance", "Valuation", 1, ["dcf", "dcf valuation"]),
    ("company valuation", "Commerce & Finance", "Valuation", 1, ["comparable company analysis", "lbo modeling"]),
    ("mergers and acquisitions", "Commerce & Finance", "Investment Banking", 1, ["m&a"]),
    ("equity research", "Commerce & Finance", "Capital Markets", 1, []),
    ("fixed income analysis", "Commerce & Finance", "Capital Markets", 1, []),
    ("derivatives trading", "Commerce & Finance", "Capital Markets", 1, ["options pricing"]),
    ("portfolio optimization", "Commerce & Finance", "Asset Management", 1, []),
    ("financial planning and analysis", "Commerce & Finance", "Corporate Finance", 1, ["fp&a"]),
    ("working capital management", "Commerce & Finance", "Treasury", 1, []),
    ("credit risk analysis", "Commerce & Finance", "Banking & Risk", 1, ["credit underwriting"]),
    ("market risk", "Commerce & Finance", "Banking & Risk", 1, ["value at risk"]),
    ("anti money laundering", "Commerce & Finance", "Banking Compliance", 1, ["aml", "kyc"]),
    ("basel iii", "Commerce & Finance", "Banking Compliance", 1, []),
    ("bloomberg terminal", "Commerce & Finance", "Financial Tools", 1, ["bloomberg"]),
    ("capital iq", "Commerce & Finance", "Financial Tools", 1, ["s&p capital iq"]),
    ("factset", "Commerce & Finance", "Financial Tools", 1, []),
    ("microeconomics", "Commerce & Finance", "Economics", 1, []),
    ("macroeconomics", "Commerce & Finance", "Economics", 1, []),
    ("econometrics", "Commerce & Finance", "Economics", 1, []),
    ("international trade", "Commerce & Finance", "Trade & Commerce", 1, ["export import documentation", "incoterms"]),
    ("e-commerce operations", "Commerce & Finance", "Retail & E-Commerce", 1, ["ecommerce management"]),
    ("merchandising", "Commerce & Finance", "Retail & E-Commerce", 1, ["category management"]),

    # --- Management, Strategy, Marketing & HR ---
    ("management consulting", "Management", "Strategy", 1, ["case structuring"]),
    ("corporate strategy", "Management", "Strategy", 1, ["business strategy"]),
    ("market entry strategy", "Management", "Strategy", 1, []),
    ("financial due diligence", "Management", "Strategy", 1, ["commercial due diligence"]),
    ("p&l management", "Management", "General Management", 1, ["profit and loss management"]),
    ("brand management", "Management", "Marketing", 1, []),
    ("performance marketing", "Management", "Marketing", 1, []),
    ("product marketing", "Management", "Marketing", 1, []),
    ("b2b sales", "Management", "Sales", 1, ["enterprise sales"]),
    ("key account management", "Management", "Sales", 1, ["kam"]),
    ("sales forecasting", "Management", "Sales", 1, []),
    ("human resource management", "Management", "Human Resources", 1, ["hrm"]),
    ("compensation and benefits", "Management", "Human Resources", 1, ["c&b"]),
    ("employee relations", "Management", "Human Resources", 1, []),
    ("organizational development", "Management", "Human Resources", 1, ["org design"]),
    ("learning and development", "Management", "Human Resources", 1, ["l&d"]),
    ("hris", "Management", "Human Resources", 1, ["bamboohr", "darwinbox", "keka"]),
    ("sales and operations planning", "Management", "Operations", 1, ["s&op"]),
    ("warehouse management", "Management", "Operations", 1, ["wms"]),
    ("freight forwarding", "Management", "Operations", 1, []),
    ("contract management", "Management", "Procurement", 1, ["vendor negotiation"]),
    ("hospitality management", "Management", "Hospitality & Events", 1, ["hotel operations"]),
    ("event management", "Management", "Hospitality & Events", 1, []),

    # --- Arts, Media, Architecture, Law & Humanities ---
    ("fine arts", "Arts & Humanities", "Visual Arts", 1, []),
    ("digital illustration", "Arts & Humanities", "Visual Arts", 1, ["procreate"]),
    ("concept art", "Arts & Humanities", "Visual Arts", 1, []),
    ("2d animation", "Arts & Humanities", "Animation & VFX", 1, ["toon boom"]),
    ("3d animation", "Arts & Humanities", "Animation & VFX", 1, []),
    ("visual effects", "Arts & Humanities", "Animation & VFX", 1, ["vfx", "nuke", "houdini"]),
    ("video editing", "Arts & Humanities", "Film & Video", 1, ["davinci resolve", "final cut pro"]),
    ("color grading", "Arts & Humanities", "Film & Video", 1, []),
    ("cinematography", "Arts & Humanities", "Film & Video", 1, ["camera operation"]),
    ("screenwriting", "Arts & Humanities", "Film & Video", 1, ["scriptwriting"]),
    ("film direction", "Arts & Humanities", "Film & Video", 1, []),
    ("sound design", "Arts & Humanities", "Audio & Music", 1, ["audio engineering"]),
    ("music production", "Arts & Humanities", "Audio & Music", 1, ["ableton live", "logic pro", "fl studio"]),
    ("photography", "Arts & Humanities", "Photography", 1, ["adobe lightroom", "photojournalism"]),
    ("fashion design", "Arts & Humanities", "Fashion & Textile", 1, ["clo 3d", "pattern making"]),
    ("textile design", "Arts & Humanities", "Fashion & Textile", 1, []),
    ("interior design", "Arts & Humanities", "Architecture & Spatial", 1, ["sketchup", "v-ray"]),
    ("architectural design", "Arts & Humanities", "Architecture & Spatial", 1, ["archicad", "rhino 3d", "grasshopper"]),
    ("urban planning", "Arts & Humanities", "Architecture & Spatial", 1, []),
    ("industrial design", "Arts & Humanities", "Product & Craft", 1, ["keyshot"]),
    ("journalism", "Arts & Humanities", "Media & Publishing", 1, ["investigative reporting"]),
    ("editorial writing", "Arts & Humanities", "Media & Publishing", 1, ["content writing", "technical writing"]),
    ("creative writing", "Arts & Humanities", "Literature & Writing", 1, []),
    ("translation and localization", "Arts & Humanities", "Languages", 1, ["interpretation"]),
    ("art history", "Arts & Humanities", "Humanities", 1, ["museum curation"]),
    ("psychology", "Arts & Humanities", "Social Sciences", 1, ["behavioral research", "counseling"]),
    ("sociology", "Arts & Humanities", "Social Sciences", 1, ["qualitative research"]),
    ("public policy", "Arts & Humanities", "Policy & Governance", 1, ["policy analysis"]),
    ("curriculum design", "Education", "Teaching & Pedagogy", 1, ["instructional design"]),
    ("corporate law", "Law & Legal", "Legal Practice", 1, ["contract drafting", "legal research"]),
    ("intellectual property law", "Law & Legal", "Legal Practice", 1, ["ip law", "patent filing"]),
    ("litigation", "Law & Legal", "Legal Practice", 1, ["arbitration", "dispute resolution"]),
]

# Heuristic category mapping for ESCO / O*NET rows when hierarchy is coarse
DOMAIN_RULES: List[Tuple[str, str, re.Pattern]] = [
    ("Accountancy", "Accounting & Tax", re.compile(r"\b(account|audit|tax|ledger|payroll|bookkeep|ifrs|gaap|invoic|gst|fiscal|billing|reconcil)\b", re.I)),
    ("Commerce & Finance", "Finance & Markets", re.compile(r"\b(financ|bank|invest|credit|equity|derivativ|insur|trading|treasury|loan|mortgage|underwrit|econom|broker|actuar|commerce|retail|merchandis)\b", re.I)),
    ("Management", "Business & Management", re.compile(r"\b(manag|strateg|market|sales|recruit|human resource|hr|supply chain|logistic|procure|vendor|stakeholder|operat|consult|hospitalit|event|brand|crm|erp)\b", re.I)),
    ("Machine Learning", "AI & Data Science", re.compile(r"\b(machine learning|deep learning|neural|nlp|llm|ai|computer vision|data scien|predictiv|statistic|analytics|bi\b|tableau|power bi)\b", re.I)),
    ("Mechanical Engineering", "Mechanical & Manufacturing", re.compile(r"\b(mechan|thermo|fluid|cad|cam|cnc|hvac|weld|machin|manufactur|turbine|engine|automotive|aerospace|aircraft|hydraul|pneumat|material|metallurg)\b", re.I)),
    ("Civil Engineering", "Civil & Construction", re.compile(r"\b(civil|structur|concret|geotech|survey|bim|revit|construct|bridge|highway|pavem|stormwater|wastewater|plumb|excavat|urban plan|architect)\b", re.I)),
    ("Electrical Engineering", "Electrical & Electronics", re.compile(r"\b(electric|electron|circuit|pcb|vlsi|fpga|verilog|vhdl|power grid|substation|voltage|antenna|rf\b|telecom|semiconductor|microcontroller|plc|scada|robot|sensor|signal)\b", re.I)),
    ("Chemical Engineering", "Chemical & Biotech", re.compile(r"\b(chemic|biotech|biolog|pharma|polymer|petro|distill|reactor|ferment|microbiolog|genetic|chromatograph|spectrom|laboratory|clinical|food science)\b", re.I)),
    ("Arts & Humanities", "Arts, Media & Design", re.compile(r"\b(art|music|film|cinema|photo|paint|sculpt|theat|dance|animat|illustr|graphic|fashion|textile|interior|journalis|edit|publish|writ|literat|histor|museum|curat|audio|video|sound|design|color|typograph)\b", re.I)),
    ("Law & Legal", "Legal & Compliance", re.compile(r"\b(legal|law|litigat|contract|patent|trademark|copyright|compliance|regulat|court|arbitrat|notar|paralegal|policy|governance)\b", re.I)),
    ("Healthcare", "Medical & Clinical", re.compile(r"\b(medic|clinic|nurs|patient|surg|dent|therap|diagnos|radiolog|anatom|pharmac|health|hospital|psychiatr|rehab|pediatr|cardiol)\b", re.I)),
    ("Education", "Teaching & Training", re.compile(r"\b(teach|educat|curricul|pedagog|tutor|instruct|classroom|academ|e-learning|training)\b", re.I)),
    ("Software Engineering", "Software & IT", re.compile(r"\b(software|program|web|cloud|database|sql|server|network|cyber|secur|devops|api|linux|windows|javascript|python|java|mobile|testing|it\b)\b", re.I)),
]


def normalize_skill(text: str) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip().lower())
    text = re.sub(r"^[,.;:/\-–—()\[\]]+|[,.;:/\-–—()\[\]]+$", "", text)
    return text.strip()


def build_pattern(skill: str) -> List[Dict[str, str]]:
    if skill in PRESERVE_SPECIAL:
        return [{"LOWER": skill}]
    tokens: List[str] = []
    for raw in skill.split():
        if raw in PRESERVE_SPECIAL:
            tokens.append(raw)
        elif "/" in raw and len(raw) <= 10:
            parts = [p for p in raw.split("/") if p]
            for i, p in enumerate(parts):
                tokens.append(p)
                if i < len(parts) - 1:
                    tokens.append("/")
        else:
            for part in re.split(r"[-–—]", raw):
                cleaned = part.strip(".,;:()[]{}")
                if cleaned:
                    tokens.append(cleaned)
    return [{"LOWER": t} for t in tokens] if tokens else [{"LOWER": skill}]


def is_valid_skill_name(name: str, max_words: int = 6) -> bool:
    if not name or len(name) < 2 or len(name) > 80:
        return False
    if name in STOPWORD_SKILLS:
        return False
    words = name.split()
    if len(words) > max_words:
        return False
    if len(words) == 1 and len(name) <= 2 and name not in {
        "c", "r", "go", "ai", "ml", "ui", "ux", "qa", "bi", "hr", "ir", "rf", "pr", "ca", "cs"
    }:
        return False
    if re.fullmatch(r"[\d\W_]+", name):
        return False
    return True


def classify_domain(
    skill: str,
    fallback_cat: str = "General Professional",
    fallback_sub: str = "Cross-Disciplinary",
) -> Tuple[str, str]:
    for cat, sub, regex in DOMAIN_RULES:
        if regex.search(skill):
            return cat, sub
    return fallback_cat, fallback_sub


def find_csv_file(directory: Path, name_hints: Iterable[str]) -> Optional[Path]:
    if not directory or not directory.exists():
        return None
    all_files = sorted(list(directory.rglob("*.csv")) + list(directory.rglob("*.txt")))
    for hint in name_hints:
        hint_norm = hint.lower().replace("_", " ")
        for f in all_files:
            fname_norm = f.name.lower().replace("_", " ")
            if hint.lower() in f.name.lower() or hint_norm in fname_norm:
                return f
    return None


def fetch_esco_via_api(esco_dir: Path, max_records: int = 15000) -> Optional[Path]:
    """Fetch English ESCO skills via the official European Commission ESCO REST API."""
    from concurrent.futures import ThreadPoolExecutor

    esco_dir.mkdir(parents=True, exist_ok=True)
    out_csv = esco_dir / "skills_en.csv"
    page_size = 100

    def fetch_page(offset: int) -> Tuple[int, List[Dict[str, str]]]:
        import time

        params = urllib.parse.urlencode(
            {
                "type": "skill",
                "language": "en",
                "limit": page_size,
                "offset": offset,
                "full": "true",
            }
        )
        url = f"https://ec.europa.eu/esco/api/search?{params}"
        payload = None
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "SkillForge-AI-TaxonomyBuilder/1.0"})
                with urllib.request.urlopen(req, timeout=30) as resp:
                    payload = json.loads(resp.read().decode("utf-8"))
                break
            except Exception as exc:
                if attempt == 3:
                    print(f"[warn] ESCO page offset={offset} failed after retries: {exc}")
                    return 0, []
                time.sleep(0.5 * (2 ** attempt))
        if payload is None:
            return 0, []

        total = int(payload.get("total") or 0)
        results = (payload.get("_embedded") or {}).get("results") or []
        page_rows: List[Dict[str, str]] = []
        for item in results:
            pref_map = item.get("preferredLabel") or {}
            pref = pref_map.get("en") or pref_map.get("en-us") or item.get("title") or ""
            alt_map = item.get("alternativeLabel") or {}
            alts = alt_map.get("en") or alt_map.get("en-us") or []
            if isinstance(alts, str):
                alts = [alts]
            skill_type_uri = str(item.get("skillType") or "")
            if not skill_type_uri and isinstance(item.get("_links"), dict):
                has_type = item["_links"].get("hasSkillType")
                if isinstance(has_type, list) and has_type:
                    skill_type_uri = str(has_type[0].get("title") or has_type[0].get("href") or "")
                elif isinstance(has_type, dict):
                    skill_type_uri = str(has_type.get("title") or has_type.get("href") or "")
            page_rows.append(
                {
                    "preferredLabel": str(pref),
                    "altLabels": " | ".join(str(a) for a in alts if a),
                    "skillType": skill_type_uri,
                    "reuseLevel": str(item.get("reuseLevel") or ""),
                }
            )
        return total, page_rows

    total, first_rows = fetch_page(0)
    rows: List[Dict[str, str]] = list(first_rows)
    target_total = min(total, max_records)
    num_pages = (target_total + page_size - 1) // page_size
    offsets = list(range(1, num_pages))

    if offsets:
        with ThreadPoolExecutor(max_workers=3) as pool:
            for _, page_rows in pool.map(fetch_page, offsets):
                rows.extend(page_rows)

    if not rows:
        return None

    with out_csv.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["preferredLabel", "altLabels", "skillType", "reuseLevel"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"[esco-api] Downloaded {len(rows)} ESCO skills to {out_csv}")
    return out_csv


def iter_esco_skills(esco_dir: Path) -> Iterable[Tuple[str, str, str, int, List[str]]]:
    skills_csv = find_csv_file(esco_dir, ["skills_en.csv", "skills.csv"])
    if not skills_csv:
        print(f"[warn] No ESCO skills_en.csv found in {esco_dir}")
        return

    with skills_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pref = normalize_skill(row.get("preferredLabel", ""))
            if not is_valid_skill_name(pref, max_words=6):
                continue

            skill_type = (row.get("skillType") or "").lower()
            reuse = (row.get("reuseLevel") or "").lower()
            raw_alts = row.get("altLabels", "") or ""
            aliases = []
            for a in re.split(r"[\n|;]", raw_alts):
                na = normalize_skill(a)
                if na and na != pref and is_valid_skill_name(na, max_words=6):
                    aliases.append(na)
            aliases = list(dict.fromkeys(aliases))[:6]

            fallback_cat = "Soft Skills" if "transversal" in reuse else "Domain Knowledge"
            fallback_sub = "Knowledge" if "knowledge" in skill_type else "Applied Skills"
            cat, sub = classify_domain(pref, fallback_cat, fallback_sub)
            priority = 1 if "knowledge" in skill_type else 2
            yield pref, cat, sub, priority, aliases


def iter_onet_skills(onet_dir: Path) -> Iterable[Tuple[str, str, str, int, List[str]]]:
    if not onet_dir or not onet_dir.exists():
        return

    # 1) Software Skills / Technology Skills (O*NET 31.0 uses software_skills.csv)
    tech_file = find_csv_file(onet_dir, ["software_skills", "Software Skills", "Technology Skills"])
    if tech_file:
        delim = "\t" if tech_file.suffix.lower() == ".txt" else ","
        with tech_file.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=delim)
            for row in reader:
                example = normalize_skill(row.get("Workplace Example") or row.get("Example") or "")
                commodity = (row.get("Commodity Title") or row.get("Element Name") or "").strip()
                hot = (row.get("Hot Technology") or "").strip().upper() == "Y"
                if not is_valid_skill_name(example, max_words=6):
                    continue
                cat, sub = classify_domain(
                    f"{example} {commodity}",
                    "Industry Software & Tools",
                    commodity[:48] or "Specialized Tools",
                )
                if commodity:
                    sub = commodity[:48]
                yield example, cat, sub, (1 if hot else 2), []

    # 2) Essential Skills / Knowledge / Transferable Skills / Work Activities
    for hint, default_cat in [
        ("essential_skills", "Core Competencies"),
        ("knowledge", "Domain Knowledge"),
        ("transferable_skills", "Core Competencies"),
        ("work_activities", "Operational Skills"),
    ]:
        f_path = find_csv_file(onet_dir, [hint])
        if not f_path or f_path == tech_file:
            continue
        delim = "\t" if f_path.suffix.lower() == ".txt" else ","
        with f_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f, delimiter=delim)
            for row in reader:
                elem = normalize_skill(row.get("Element Name") or "")
                if not is_valid_skill_name(elem, max_words=6):
                    continue
                cat, sub = classify_domain(elem, default_cat, hint.replace("_", " ").title())
                yield elem, cat, sub, 2, []


def main() -> None:
    parser = argparse.ArgumentParser(description="Build universal SkillForge AI taxonomy JSON.")
    parser.add_argument("--base", type=Path, required=True, help="Existing skill_taxonomy_500plus(1).json")
    parser.add_argument("--esco-dir", type=Path, default=None, help="Extracted ESCO CSV folder")
    parser.add_argument("--onet-dir", type=Path, default=None, help="Extracted O*NET 31.0 CSV/TXT folder")
    parser.add_argument("--fetch-esco", action="store_true", help="Fetch ESCO English skills via official EC ESCO API if skills_en.csv is missing")
    parser.add_argument("--out", type=Path, required=True, help="Output JSON path")
    parser.add_argument("--target-mb", type=float, default=8.0, help="Soft cap in MB (e.g., 5.0 to 10.0)")
    args = parser.parse_args()

    if args.fetch_esco and args.esco_dir:
        if not find_csv_file(args.esco_dir, ["skills_en.csv", "skills.csv"]):
            fetch_esco_via_api(args.esco_dir)

    base_data = json.loads(args.base.read_text(encoding="utf-8"))
    root_aliases: Dict[str, str] = dict(base_data.get("aliases", {}))

    # Fix known CI/CD alias shadowing bug from existing taxonomy
    root_aliases["ci/cd"] = "ci/cd"
    root_aliases["cicd"] = "ci/cd"
    root_aliases["ca"] = "financial accounting"
    root_aliases["gst"] = "gst compliance"
    root_aliases["tds"] = "tds compliance"
    root_aliases["dcf"] = "discounted cash flow"
    root_aliases["fp&a"] = "financial planning and analysis"
    root_aliases["fmea"] = "failure mode and effects analysis"
    root_aliases["bim"] = "building information modeling"
    root_aliases["vfx"] = "visual effects"
    root_aliases["mcp"] = "model context protocol"

    skills_by_key: Dict[str, Dict] = {}

    def upsert(canonical: str, category: str, subcategory: str, priority: int, aliases: List[str], pattern=None) -> None:
        key = normalize_skill(canonical)
        if not key:
            return
        clean_aliases = [
            a for a in dict.fromkeys(normalize_skill(x) for x in aliases)
            if a and a != key and a not in STOPWORD_SKILLS
        ]
        if key in skills_by_key:
            existing = skills_by_key[key]
            existing["aliases"] = list(dict.fromkeys(existing["aliases"] + clean_aliases))[:8]
            existing["priority"] = min(existing["priority"], priority)
            return
        skills_by_key[key] = {
            "canonical_skill": key,
            "category": category,
            "subcategory": subcategory,
            "priority": priority,
            "pattern": pattern if pattern else build_pattern(key),
            "aliases": clean_aliases,
        }

    # 1. Load existing base skills untouched (highest priority)
    for entry in base_data.get("skills", []):
        upsert(
            entry["canonical_skill"],
            entry.get("category", "General"),
            entry.get("subcategory", "Core"),
            int(entry.get("priority", 1)),
            entry.get("aliases", []),
            pattern=entry.get("pattern"),
        )
    base_count = len(skills_by_key)

    # 2. Merge built-in cross-domain seed pack
    for canonical, cat, sub, prio, aliases in CURATED_MULTI_DOMAIN_SEEDS:
        upsert(canonical, cat, sub, prio, aliases)
    seed_count = len(skills_by_key)

    # 3. Merge ESCO
    esco_count = seed_count
    if args.esco_dir:
        for canonical, cat, sub, prio, aliases in iter_esco_skills(args.esco_dir):
            upsert(canonical, cat, sub, prio, aliases)
        esco_count = len(skills_by_key)

    # 4. Merge O*NET 31.0
    if args.onet_dir:
        for canonical, cat, sub, prio, aliases in iter_onet_skills(args.onet_dir):
            upsert(canonical, cat, sub, prio, aliases)

    # Enforce canonical-over-alias precedence in root_aliases
    for canonical in skills_by_key:
        if canonical in root_aliases and root_aliases[canonical] != canonical:
            root_aliases[canonical] = canonical

    # Sort priority 1 first, then apply target_mb soft cap cleanly
    ordered_skills = sorted(
        skills_by_key.values(),
        key=lambda x: (x["priority"], x["category"], x["canonical_skill"]),
    )
    max_bytes = int(args.target_mb * 1024 * 1024)
    final_skills: List[Dict] = []
    running_bytes = len(json.dumps({"aliases": root_aliases}, indent=2).encode("utf-8")) + 512

    for item in ordered_skills:
        item_bytes = len(json.dumps(item, indent=2).encode("utf-8")) + 4
        if running_bytes + item_bytes > max_bytes and len(final_skills) >= base_count:
            break
        final_skills.append(item)
        running_bytes += item_bytes

    payload = {
        "dataset_name": "skill_taxonomy_universal_v2",
        "description": (
            "Universal multi-domain skills taxonomy covering all engineering disciplines, "
            "AI/ML, accountancy, commerce, finance, management, arts, humanities, law, "
            "and healthcare with spaCy-style patterns and alias normalization."
        ),
        "source_basis": "Merged from skill_taxonomy_500plus(1), ESCO, O*NET 31.0, and curated multi-domain packs.",
        "aliases": root_aliases,
        "skills": final_skills,
    }

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    actual_mb = args.out.stat().st_size / (1024 * 1024)
    print(f"Base skills: {base_count} | +Seeds: {seed_count} | +ESCO: {esco_count} | Final written: {len(final_skills)}")
    print(f"Output: {args.out} ({actual_mb:.2f} MB)")


if __name__ == "__main__":
    main()
