# SkillForge AI — AI-Powered Career Development & Adaptive Onboarding Engine
SkillForge AI is an explainable career development and onboarding engine that converts resumes, job descriptions, and student profiles into personalized, role-specific learning paths. Using hybrid skill extraction, gap analysis, dependency-aware graphs, and an exact Precedence-Constrained Knapsack (PCKP) time-budget solver, it delivers adaptive roadmaps with full transparency and structured outputs.

> From resume parsing or quick student onboarding to career pathway generation, weekly schedules, portfolio projects, and interview prep — fully explainable, modular, and adaptive.

## Submission Links (UnsaidTalks Hackathon)
- **Live Interactive Demo (Vercel):** [https://skill-forge-ai-ai-adaptive-o-nboard.vercel.app/?demo=kritansh-ubs-gto](https://skill-forge-ai-ai-adaptive-o-nboard.vercel.app/?demo=kritansh-ubs-gto)
- **Working Demo Video:** https://youtu.be/0GO4L-vKT48
- **Presentation (PPTX):** [SkillForge_AI_Presentation.pptx](https://github.com/kirat11X/SkillForge-AI---AI-Adaptive-ONboarding-Engine/blob/main/docs/SkillForge_AI_Presentation.pptx) (`docs/SkillForge_AI_Presentation.pptx`)

## Problem Statement Coverage Matrix

| Deliverable | Implementation in SkillForge AI |
| --- | --- |
| **1. User Onboarding** | Resume upload (`.pdf`/`.docx`) + JD paste/upload (`POST /analyze`) **and** **Quick Student Profile** tab (`POST /analyze-profile` for students without a resume) |
| **2. Career Exploration** | 57+ O*NET-aligned roles (`profession_mapping_engine_dataset_v7.json`), Top 3 role cards, and interactive **Track Switcher** |
| **3. Skill Assessment** | Hybrid Keyword + Semantic extraction, calendar-union FTE experience estimation, and **Skill Inspector Drawer** verification |
| **4. AI Skill Gap Analysis** | Deterministic Module 4 (`direct_gap_score` & `adjusted_gap_score`) + Module 8 explainability traces |
| **5. Personalised Roadmap & Weekly Timeline** | Interactive `@xyflow/react` + `elkjs` layered DAG, exact **PCKP MILP** time-budget solver (`POST /reoptimize`), and **Week-by-Week Schedule Table** |
| **6. Practical Project Recommendations** | Curated 36-project **Portfolio Project Recommender** (`module7/projects.json`, `module7/project_recommender.py`) matched to gap skills and target role |
| **7. Persistent Progress Tracking** | `localStorage`-backed **Progress Tracker Bar** (% complete, completed skills & projects, hours remaining, checklist state) |
| **8. Interview & Opportunity Prep** | **Gap-Targeted Interview Prep Panel** (practice questions, difficulty tags, answer tips, and prep checklist) |

## AI Models, Algorithms & Third-Party Tools Disclosure

| Component | Model / Algorithm / Library | Role & Transparency |
| --- | --- | --- |
| **Semantic Skill Matching** | `sentence-transformers/all-MiniLM-L6-v2` (PyTorch CPU) + `.npz` cache | Local 384-d embeddings over canonical 1,575-skill taxonomy |
| **Dependency Graph & Scheduling** | `NetworkX` DAG + `scipy.optimize.milp` (HiGHS PCKP solver) | Deterministic topological phasing and exact study-budget optimization |
| **Executive Advisor (Local-First)** | Deterministic Heuristic Engine (default `AI_ADVISOR_PROVIDER=local`) | Zero external calls by default; optional `google-genai` (`gemini-3.5-flash-lite`) with **EU AI Act Art. 50** provenance & strict PII isolation |
| **Document Parsing** | `pypdf` + `pdfplumber` + `python-docx` | MIT/BSD parsing with `iter_inner_content()`, DrawingML text boxes, and Zip-Slip/ZIP-bomb guards |
| **Web Stack** | `FastAPI`, `React 19`, `Vite`, `@xyflow/react`, `elkjs` | Interactive layered DAG, offline Vercel Demo Mode, and REST API |

## Quick Setup (Local, Docker, GHCR & Vercel Demo)

- **Pre-built Container (GitHub Container Registry):**
  ```bash
  docker pull ghcr.io/kirat11x/skillforge-ai---ai-adaptive-onboarding-engine:latest
  docker run -p 8080:8080 -e PORT=8080 ghcr.io/kirat11x/skillforge-ai---ai-adaptive-onboarding-engine:latest
  ```
- **Local Dev:**
  ```bash
  .venv/bin/python run_system.py   # Backend http://127.0.0.1:8000 | Frontend http://127.0.0.1:5173
  ```
- **Docker Compose:**
  ```bash
  docker compose up --build        # Full stack at http://localhost:8080
  ```
- **Vercel Static Demo Deploy:**
  Import `Website/frontend` in Vercel (`npm run build` → `dist/`). Pre-computed real pipeline snapshots (`src/data/demoSnapshots.js`) + client-side PCKP fallback work with zero backend required, or set `VITE_API_URL` to a Cloud Run (`Dockerfile.cloudrun`) backend.

## Problem
Traditional onboarding is static: the same learning track is assigned to everyone, which wastes time for strong candidates and overwhelms beginners.

The system implements a multi-stage, capability-aware intelligence pipeline:

```mermaid
flowchart TD
	A([Resume]) --> B[Skill Extraction]
	B --> C[Strength Scoring]
	JD([Job Description]) --> D[Requirement Extraction]
	D --> E[Requirement Weighting]

    %% Core Processing
    C --> F[Aligned Profiles List Generator]
    C --> G{Gap Analysis}
    E --> G

    %% Output Stages
    G --> H[Upskilling Roadmap]
    H --> I[Reasoning & Logic Layer]
    I --> J([Output Display])
```
## Why This Matters

- Eliminates redundant training for experienced hires
- Prevents skill gaps for beginners through structured progression
- Enables explainable decision-making in AI-driven onboarding
- Bridges the gap between hiring signals and real competency development

## Core Capabilities Implemented

1. Resume parse extraction (robust PDF parsing + sectioning)
2. Resume skill extraction via keyword + semantic layers
3. JD parse extraction
4. JD skill extraction and requirement weighting (keyword + semantic)
5. Gap extraction between candidate and role requirements
6. Profession mapping based on skillset extracted from resume
7. Roadmap generation via dependency-aware inference over skill mastery graphs and current capability state
8. Curated and attached relevant learning resources for each identified skill gap

`Each stage produces deterministic, structured JSON outputs enabling traceability and explainable decision-making.`

## Key Innovation

Unlike traditional resume parsers, this system:
- Understands skill relationships via dependency graphs
- Adapts learning paths dynamically based on current capability
- Provides full explainability for every recommendation
- Separates skill understanding (profession mapping) from gap evaluation to ensure context-aware recommendations

## End-to-End Pipeline
```text
Resume PDF + JD PDF
	-> Module 1: Resume Parse Extraction
	-> Module 2: Resume Keyword + Semantic Skill Engine
	-> Module 3: JD Parse + JD Keyword/Semantic + Requirement Scoring
	-> Module 4: Gap Extraction (Resume vs JD)
	-> Module 5: Profession Mapping Engine (O*NET Alignment)
	-> Module 6: Adaptive Path Engine (NetworkX Dependency Graph)
	-> Module 7: Learning Resource Layer (Curated Roadmap)
	-> Module 8: Final Learning Roadmap (Provide explanable results in text format)
	-> JSON outputs for explainable decisioning and UI
	-> Output on User Terminal
```
## Architecture
```mermaid
flowchart LR
    %% Inputs
    A[Resume PDF] --> B[Module 1 Resume Parser]
    J[Job Description PDF/Text] --> K[Module 3 JD Parser]

    %% Resume Branch
    B --> C[Module 2A Resume Keyword Extractor]
    B --> D[Module 2B Resume Semantic Extractor]
    C --> E[Module 2 Resume Combine + Strength Score]
    D --> E

    %% JD Branch
    K --> L[Module 3 Keyword Extractor]
    K --> M[Module 3 Semantic Extractor]
    L --> N[Module 3 JD Combine + Requirement Weight]
    M --> N

    %% Core Processing & Mapping
    E --> O[Module 4 Gap Engine]
    N --> O
    E --> P[Module 5 Profession Mapping Engine]

    %% Learning Path & Resources
    O --> Q[Module 6 Adaptive Path Engine]
    P --> Q
    Q --> R[Module 7 Learning Resource Layer]
    R --> S([Module 8 Final Learning Roadmap])
```

## Module Breakdown (Detailed)

### Module 1: Document Intake + Parse Extraction
Path: `module_1_Parse_extractor/main_extraction.py`

Input:
- Resume PDF

Core approach:
- Uses `pypdf` + `pdfplumber` (and `python-docx` with `iter_inner_content()` + DrawingML text box extraction)
- Heading-aware section splitting (`skills`, `projects`, `experience`, `education`, etc.)
- Hyperlink extraction and table extraction

Output JSON shape (conceptual):
```json
{
	"raw_text": "...",
	"sections": {
		"skills": ["..."],
		"projects": ["..."],
		"experience": ["..."],
		"education": ["..."]
	},
	"hyperlinks": ["https://..."],
	"tables": []
}
```

Pipeline output location:
- `output/resume/module_1/<resume_name>.txt`

### Module 2: Resume Skill Engine (Keyword + Semantic)

#### Module 2A: Keyword Extraction
Path: `module2/module2_Keyword/lay1.py`

Core approach:
- Taxonomy-driven exact/alias skill matching
- Section-aware context tracking
- Mention counting and confidence score

Output file:
- `output/resume/module_2/A/layer_a_keywords.json`

Output JSON shape (conceptual):
```json
{
	"python": {
		"confidence": 1.0,
		"source": ["keyword"],
		"mentions": 3,
		"contexts": ["skills", "project"],
		"category": "hard_skill",
		"taxonomy_category": "Programming",
		"sub_category": "Language"
	},
	"__meta__": {
		"skills_count": 120
	}
}
```

#### Module 2B: Semantic Extraction
Path: `module2/module2_semantic/generate_resume_skill_json.py`

Core approach:
- Embeddings with `SentenceTransformer(all-MiniLM-L6-v2)`
- Detects semantic equivalence where exact keywords are missing
- Fuses keyword evidence + semantic signals

Output file:
- `output/resume/module_2/B/layer_a_semantic_resume.json`

Why this matters:
- Example: "built image recognition pipeline" can map toward "computer vision" even if exact phrase is absent.

#### Module 2C : Fusion & Experience Strength Engine
Path: `module2/combine.py`

Formula implemented:
- `SkillScore = SectionWeight + FrequencyWeight + ContextWeight (+ EducationScore)`
- Confidence fusion: `0.6 * keyword_confidence + 0.4 * semantic_confidence`

Output file:
- `output/resume/module_2/Module_2_combined.json`

Output JSON includes:
- `resulting_score` (0-10)
- `strength_breakdown`
- confidence + source trace

### Module 3: JD Requirement Intelligence

#### JD Parse Extraction
Paths:
- `module_3_jd/main_extraction.py`
- `module_3_jd/run_jd_parser.py`

Extracts structured JD sections such as:
- `required_skills`, `preferred_skills`, `qualifications`, `experience`, `education`, etc.

Outputs:
- `output/jd/module_3/jd_resulting_text.txt`
- `output/jd/module_3/jd_parsed_output.json`

#### JD Keyword + Semantic + Weighted Scoring
Path: `module_3_jd/jd_req/run_jd_scoring_pipeline.py`

Core approach:
- Runs keyword layer + semantic layer on JD text
- Detects priority language like: `mandatory`, `must have`, `required`, `preferred`, `good to have`
- Produces requirement weights with phrase and context signals

Outputs:
- `output/jd/module_3/module2_Keyword/layer_a_keywords.json`
- `output/jd/module_3/module2_semantic/layer_a_semantic_resume.json`
- `output/jd/module_3/COMBINED/layer_a_combined_scored.json`

### Module 4: Gap Extraction Engine
Path: `module4/gapengine.py`

Inputs:
- Resume combined skill JSON
- JD combined weighted JSON

Core logic:
- Compares normalized resume score vs JD score per skill
- We incorporate candidate seniority and JD expectations using dynamic level normalization.
- Produces gap score + classification + action priority

Gap output file:
- `output/module_4/gapengine_output.json`

`Gap score is computed as (JD Requirement − Resume Strength), where higher positive values indicate stronger skill gaps and higher priority for upskilling.`

Output JSON shape (conceptual):
```json
{
	"sql": {
		"resume_score": 3.2,
		"jd_score": 8.4,
		"gap_score": -5.2,
		"status": "exceeds",
		"level": "Moderate Gap",
		"action": "important",
		"category": "hard_skill",
		"taxonomy_category": "Data"
	}
}
```

### Module 5: Profession Mapping Engine
Path: `module5/profession_mapper.py`

Inputs:
- Resume combined skill scores

Core approach:
- Uses O*NET-inspired profession dataset
- Matches resume skill vector against profession role vectors
- Uses cosine similarity to predict best-fit roles

Output file:
- `output/module_5/profession_mapping_output.json`

Output JSON includes top-matching professions with similarity scores and skill matches/gaps.

### Module 6: Adaptive Path Engine
Path: `module6/graph_info.py`

Inputs:
- Gap JSON (Module 4 output)
- Profession mapping (Module 5 output)
- Skill dependency graph and dataset

Core approach:
- Constructs a directed skill dependency graph and performs prerequisite-aware scheduling using topological ordering to generate optimized learning sequences
- Computes priority formula: `Priority = Gap × JD Importance × Dependency Weight`
- Generates temporally structured (week-wise) learning roadmaps using dependency-aware topological scheduling
- Ensures prerequisites are taught before dependent skills

Output file:
- `output/module_6/adaptive_path_output.json`
- `output/module_6/Graphs`
Key features:
- Skill dependency graph ensures prerequisites are taught first
- Difficulty scoring per skill
- Resource attachment from dataset

### Module 7: Learning Resource Layer
Path: `module7/resource_layer.py`

Inputs:
- Adaptive path output (Module 6)
- Static resource mapping JSON
- Dataset resources

Core approach:
- Attaches curated learning resources to each skill in the learning path
- Priority order: module7 static JSON → module5 dataset → module6 embedded
- Ensures 2-3 named resources per skill (configurable)
- Falls back to categorical buckets (cloud, devops, data, etc.) if unavailable

Output file:
- `output/module_7/learning_resources_output.json`

### Module 8: Final Learning Roadmap
Path: `module8/reasoning_engine.py`

Inputs:
- Module 4 gap output (`output/module_4/gapengine_output.json`)
- Module 5 profession mapping output (`output/module_5/profession_mapping_output.json`)
- Module 6 adaptive roadmap output (`output/module_6/adaptive_path_output.json`)

Core approach:
- Synthesizes signals from gap severity, JD importance, profession-fit, and dependency-aware roadmap priority
- Produces an explainable reasoning trace for:
	- JD qualification judgement (`matched`, `qualified`, `not_qualified`)
	- Why specific roadmap skills were prioritized first
	- Why certain professions were selected as best-fit
	- Why critical/moderate gaps were marked
	- Why some skills were deferred in the current roadmap
- Builds both machine-readable JSON reasoning and human-readable text report

Output files:
- `output/module_8/reasoning_trace_output.json`
- `output/module_8/reasoning_trace.txt`

Key output sections (JSON):
- `jd_qualification_assessment`
- `decision_perspective`
- `all_jd_gaps_with_priority`
- `roadmap_reasoning`
- `profession_reasoning`
- `gap_reasoning`
- `contrast_reasoning`
- `report_text`

Output JSON shape (conceptual):
```json
{
	"summary_line": "Every recommendation ... explainable",
	"jd_qualification_assessment": {
		"verdict": "qualified",
		"coverage_ratio": 0.67,
		"summary": "Overall JD judgement: Qualified ...",
		"reasoning_trace": ["..."]
	},
	"decision_perspective": {
		"best_fit_role": "Backend Engineer",
		"target_jd_role": "System Software Engineer",
		"roadmap_policy": "JD alignment first, role support second."
	},
	"all_jd_gaps_with_priority": [
		{
			"rank": 1,
			"skill": "sql",
			"gap_level": "Critical Gap",
			"gap_score": 4.8
		}
	],
	"roadmap_reasoning": [
		{
			"skill": "sql",
			"heading": "SQL selected first because:",
			"reasoning_trace": ["..."]
		}
	],
	"report_text": "Reasoning Trace ..."
}
```

CLI options (optional):
- `--top-k` controls how many top items are included per reasoning section (default: 3)
- `--text-out` controls the rendered text report output path


## Run The Full Pipeline
From the repo root (this directory):

```bash
python run_pipeline.py
```

Default pipeline inputs in `run_pipeline.py`:
- Resume: `main_Resume-2.pdf`
- JD: `System Software Engineer.pdf`

Main generated outputs:
- `output/resume/module_1/*.txt`
- `output/resume/module_2/A/layer_a_keywords.json`
- `output/resume/module_2/B/layer_a_semantic_resume.json`
- `output/resume/module_2/Module_2_combined.json`
- `output/jd/module_3/jd_parsed_output.json`
- `output/jd/module_3/COMBINED/layer_a_combined_scored.json`
- `output/module_4/gapengine_output.json`
- `output/module_5/profession_mapping_output.json`
- `output/module_6/adaptive_path_output.json`
- `output/module_6/Graphs`
- `output/module_7/learning_resources_output.json`
- `output/module_8/reasoning_trace_output.json`
- `output/module_8/reasoning_trace.txt`


## Suggested Local Setup
Python 3.10+ is recommended.

Install dependencies:
```bash
pip install -r requirements.txt
```

Notes:
- Semantic modules auto-select CPU/CUDA.
- If `sentence-transformers` is missing, semantic extraction will fail until installed.

## Website & Web Interface

The SkillForge project includes a full-stack web application that provides a user-friendly interface to the AI pipeline. Users can upload resumes and job descriptions through the browser, and the system returns interactive visualizations and detailed roadmaps.

### Architecture Overview

```
Website/
├── backend/          → FastAPI REST API server
│   ├── main.py       → Application entry point
│   ├── routes/       → API endpoint definitions
│   ├── services/     → Business logic (pipeline integration)
│   ├── utils/        → Helper utilities
│   ├── uploads/      → Temporary file storage
│   └── requirements.txt
└── frontend/         → React + Vite SPA
    ├── src/          → React components and pages
    ├── public/       → Static assets
    ├── package.json  → Dependencies
    └── vite.config.js → Build configuration
```

### Backend Setup (FastAPI API Server)

The backend is a FastAPI application that orchestrates the SkillForge pipeline and exposes RESTful endpoints.

Path: `Website/backend/`

**Install dependencies:**
```bash
pip install -r Website/backend/requirements.txt
```

**Main dependencies:**
- `fastapi` - Web framework
- `uvicorn[standard]` - ASGI server with optimized features
- `python-multipart` - File upload handling

**Key features:**
- CORS middleware enabled for cross-origin requests
- Health check endpoint (`/health`)
- Resume analysis endpoint (`POST /analyze`)

**API Endpoints:**

| Endpoint | Method | Purpose | Parameters |
|----------|--------|---------|------------|
| `/health` | GET | Check API server status | None |
| `/analyze` | POST | Analyze resume and optionally compare with JD | `file` (resume PDF/DOCX), `job_description` (optional JD PDF/DOCX) |

**Running the backend:**
```bash
cd Website/backend
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

The API will be available at `http://localhost:8000` with interactive docs at `http://localhost:8000/docs`.

### Frontend Setup (React + Vite)

The frontend is a modern React SPA using Vite for fast development and optimized production builds.

Path: `Website/frontend/`

**Main dependencies:**
- `react` - UI framework
- `react-dom` - React DOM rendering

**Install dependencies:**
```bash
cd Website/frontend
npm install
```

**Available scripts:**
- `npm run dev` - Start development server with hot reload
- `npm run build` - Build optimized production bundle
- `npm run lint` - Run ESLint code quality checks
- `npm run preview` - Preview production build locally

**Running the frontend (development):**
```bash
cd Website/frontend
npm run dev
```

The development server typically runs at `http://localhost:5173` (Vite default).

### Running the Full Web Application

To run both backend and frontend together:

**Terminal 1 (Backend):**
```bash
cd Website/backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 (Frontend):**
```bash
cd Website/frontend
npm install
npm run dev
```

Then open your browser to the frontend URL (typically `http://localhost:5173`).

### Workflow

1. User uploads a resume (PDF or DOCX) through the web interface
2. Optionally uploads a job description (PDF or DOCX) for targeted gap analysis
3. Frontend sends files to backend `/analyze` endpoint
4. Backend triggers the full SkillForge pipeline:
   - Module 1-8 execute sequentially
   - Outputs are processed into visualization data
5. Results returned to frontend as JSON
6. Frontend renders interactive visualizations:
   - Skill radar charts (resume vs JD)
   - Learning roadmap timeline
   - Gap priorities
   - Reasoning explanations

### Production Build

To build for production:

```bash
# Build frontend
cd Website/frontend
npm run build

# Output goes to dist/ for static hosting
```

The backend can be deployed with standard ASGI/WSGI servers (Gunicorn, Waitress, etc.).

## Evaluation:
- Validated skill extraction consistency across varied resume formats (structured vs unstructured PDFs)
- Verified semantic mapping correctness for indirect skill mentions (e.g., project descriptions → domain skills)
- Tested gap prioritization against manually curated role requirements for alignment

## Characteristics of this Project:
This project presents an AI-driven, adaptive onboarding engine that transforms static, one-size-fits-all training into personalized, role-specific learning pathways through structured skill analysis and explainable reasoning:

1. **Technical depth**: dual-layer extraction (keyword + semantic), weighted scoring, NetworkX graph reasoning, cosine similarity matching
2. **Product clarity**: deterministic JSON contracts at each stage, modular outputs from Resume→Gap→Profession→Path→Resources
3. **Explainability**: confidence scores, skill dependencies, reasoning per recommendation, priority formulas visible in output
4. **Reliability**: robust parser, fallback extraction, static resource catalogs (no hallucination)
5. **Originality**: skill dependency graph, adaptive priority weighting, profession mapping before role-specific gaps

## Design Principles:
- **Deterministic over generative**: avoids hallucination by relying on structured pipelines instead of free-form LLM outputs
- **Modular architecture**: each stage operates independently via strict JSON contracts
- **Explainability-first**: every recommendation is traceable to underlying scores and dependencies
- **Resource efficiency**: designed to run on CPU-only environments without requiring large-scale infrastructure

## Current Implementation Status

- In-process 8-module pipeline (`inprocess_pipeline.py`) with singleton `all-MiniLM-L6-v2` + `.npz` canonical 1,575-skill taxonomy cache (~1.4s per request)
- Module 1: Resume parser (`pypdf` + `pdfplumber` + `python-docx` with Zip-Slip/ZIP-bomb upload hardening)
- Module 2: Resume skill extraction (keyword Layer A + semantic Layer B + calendar-union FTE experience estimation)
- Module 3: JD parser + non-saturating requirement weighting (mandatory/required/preferred + local years)
- Module 4: Gap extraction (`direct_gap_score` & `adjusted_gap_score`, resume vs JD comparison)
- Module 5: Profession mapping (O*NET-inspired cosine similarity across 57+ roles)
- Module 6: Adaptive path with skill dependency graph (`NetworkX`) + exact PCKP time-budget MILP solver (`scipy.optimize.milp` via `POST /reoptimize`)
- Module 7: Learning resource layer (1,717+ curated resources with platform, duration, free/paid, and verified `https://` URLs)
- Module 8: Reasoning trace generator + local-first AI Career Advisor (`AI_ADVISOR_PROVIDER=local` default, optional `google-genai` `gemini-3.5-flash-lite` with EU AI Act Art. 50 provenance)
- Frontend: React 19 + Vite interactive layered DAG (`@xyflow/react` + `elkjs`), Skill Inspector Drawer, Track Switcher, and Study Budget slider
- Deployment & Tests: `Dockerfile.cloudrun` (Google Cloud Run), `Dockerfile.space` (HF Spaces), `HOSTING.md`, and 38-test `pytest` suite + CI workflow

## Known Limitations:

- Semantic extraction quality depends on embedding model generalization
- Domain-specific or niche skills may not be fully captured in taxonomy
- JD parsing accuracy varies with highly unstructured or vague job descriptions

## Possible Extensions

- Can extend skill analysis from just Resume to analyzing the provided Proof-of-Work Docs and Pages
- Job Profile details can be enhanced by inferring patterns from previous hires
- These details can be further coupled with candidates' performance across various profiles for their better insights
