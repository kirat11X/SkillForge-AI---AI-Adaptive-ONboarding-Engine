#!/usr/bin/env python3
"""
Build 6 vertical (1080x1920) Instagram Reels for SkillForge AI:
  - Reels 1-5: Surface-level product demos uploading a Mining Engineering resume
    against 5 diverse JDs (Mining Ops, Civil Infrastructure, Supply Chain,
    Operations Data Analytics, ESG & Safety Consulting).
  - Reel 6: ~2-minute deep-dive into the SkillForge AI tech stack.

Includes procedural SFX (whoosh, pop, chime, bass drop), ambient BGM bed,
Ken Burns zoom/pan VFX, xfade transitions, Edge-TTS narration, and burned-in
word-chunked Instagram-style ASS captions.
"""

from __future__ import annotations

import asyncio
import math
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Sequence, Tuple

import edge_tts
import fitz  # PyMuPDF
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright
from scipy.io import wavfile
from scipy.signal import butter, lfilter

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo"
WORK_DIR = DEMO_DIR / "_reels_work"
FRONTEND_URL = "http://127.0.0.1:5173"

FONT_BOLD = "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf"
FONT_REGULAR = "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Regular.ttf"

VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+8%"
SAMPLE_RATE = 44100


@dataclass(frozen=True)
class SceneSpec:
    scene_id: str
    badge: str
    headline: str
    subtext: str
    narration: str
    capture_key: str  # "card" | "upload" | "diagnosis" | "dag" | "projects" | "timeline" | "tech_card"
    sfx: str = "whoosh"  # "bass" | "whoosh" | "pop" | "chime"


@dataclass(frozen=True)
class ReelSpec:
    reel_id: str
    output_name: str
    title: str
    jd_filename: str | None
    jd_text: str | None
    scenes: List[SceneSpec]


MINING_RESUME_TEXT = """JORDAN PATEL
Mining Engineer | Mine Planning, Geomechanics & Operations
jordan.patel@example.com | Denver, CO | github.com/example/mining-portfolio

SUMMARY
Mining Engineer with 4+ years of experience in open-pit and underground mine planning,
drill-and-blast optimization, geomechanics, GIS terrain mapping, and safety compliance.
Skilled in coordinating cross-functional site teams, vendor budgets, and Excel/SQL KPI reporting.

CORE SKILLS
- Mine Planning & Scheduling, Drill and Blast Design, Geomechanics, Rock Mechanics
- AutoCAD, GIS Mapping, Mine Ventilation, Slope Stability Analysis
- Safety Compliance, Environmental Monitoring, Root Cause Analysis (RCA)
- SQL, Microsoft Excel, Project Coordination, Vendor Management, Technical Reporting

EXPERIENCE
Mining Operations Engineer | Summit Ridge Minerals | 2022 - Present
- Designed open-pit haulage layouts and blast patterns in AutoCAD, reducing dilution by 11%.
- Monitored slope stability and underground ventilation metrics to maintain 100% MSHA safety compliance.
- Built weekly Excel and SQL production dashboards tracking ore grade, equipment uptime, and cost per ton.

Junior Mining Engineer | Canyon Crest Resources | 2020 - 2022
- Assisted geotechnical core logging, GIS survey mapping, and environmental compliance audits.
- Coordinated contractor schedules and spare-parts inventory across 3 active excavation benches.

EDUCATION
B.S. in Mining Engineering | Colorado School of Mines | 2020
"""

JDS: Dict[str, str] = {
    "jd_01_mining_ops.txt": """Role: Senior Mining & Geotechnical Operations Engineer
About the Role:
Lead mine planning, drill-and-blast optimization, slope stability, and safety compliance across surface operations.
Required Skills:
- Mine Planning & Scheduling
- Geomechanics & Slope Stability
- AutoCAD & GIS Mapping
- Safety Compliance & Root Cause Analysis
- Primavera P6 or Production Cost Analytics
- Ventilation & Environmental Monitoring
""",
    "jd_02_civil_infra.txt": """Role: Civil & Infrastructure Project Engineer
About the Role:
Deliver structural site grading, BIM coordination, quantity surveying, and drainage infrastructure for heavy civil projects.
Required Skills:
- AutoCAD & Civil 3D
- Structural Analysis & Geotechnical Engineering
- Revit & Building Information Modeling
- Primavera P6 Project Scheduling
- Quantity Surveying & Bill of Quantities
- Stormwater & Environmental Compliance
""",
    "jd_03_supply_chain.txt": """Role: Operations & Supply Chain Manager
About the Role:
Optimize multi-site equipment logistics, demand planning, inventory control, and vendor negotiations.
Required Skills:
- Supply Chain Management
- Demand Planning & Sales and Operations Planning
- Lean Six Sigma & Kaizen
- Warehouse Management & Logistics
- P&L Management & Vendor Negotiation
- SQL & Excel Analytics
""",
    "jd_04_data_analytics.txt": """Role: Operations Data Analyst
About the Role:
Transform industrial telemetry and production logs into executive KPI dashboards, forecasts, and statistical insights.
Required Skills:
- SQL & PostgreSQL
- Python & Pandas
- Power BI or Tableau Dashboards
- Statistics & Hypothesis Testing
- ETL Data Pipelines
- Root Cause Analysis & Reporting
""",
    "jd_05_esg_consulting.txt": """Role: ESG & Environmental Compliance Consultant
About the Role:
Advise industrial and mining clients on environmental impact assessments, carbon accounting, and regulatory audits.
Required Skills:
- Environmental Impact Assessment
- Carbon Accounting & Life Cycle Assessment
- Regulatory Compliance & Internal Audit
- Management Consulting & Stakeholder Management
- Technical & Editorial Reporting
- GIS & Sustainability Metrics
""",
}


REELS: List[ReelSpec] = [
    ReelSpec(
        reel_id="reel_01",
        output_name="reel_01_mining_to_mining_ops.mp4",
        title="Mining Resume -> Mining Operations",
        jd_filename="jd_01_mining_ops.txt",
        jd_text=JDS["jd_01_mining_ops.txt"],
        scenes=[
            SceneSpec("s1", "CAREER PIVOT?", "Got a Mining Resume?", "Watch what happens in 10 seconds.", "Got a mining engineering resume and wondering how close you are to your next senior role?", "card", "bass"),
            SceneSpec("s2", "STEP 1: UPLOAD", "Drop Resume + Target JD", "Zero guesswork. Instant scan.", "Just drop your resume and paste the Mining Operations job description into SkillForge AI.", "upload", "pop"),
            SceneSpec("s3", "STEP 2: MATCH", "Instant Role Fit Score", "See exactly what already counts.", "Within seconds, you get your match score, strengths, and the exact gaps holding you back.", "diagnosis", "chime"),
            SceneSpec("s4", "STEP 3: ROADMAP", "Step-by-Step Path", "Prioritized from Day 1 to Ready.", "And a clean visual roadmap showing what to learn first, plus practical projects and interview prep.", "dag", "whoosh"),
            SceneSpec("s5", "TRY IT FREE", "SkillForge AI", "Link in bio • Any Career Field.", "Try SkillForge AI on your own resume today.", "projects", "chime"),
        ],
    ),
    ReelSpec(
        reel_id="reel_02",
        output_name="reel_02_mining_to_civil_infra.mp4",
        title="Mining Resume -> Civil Infrastructure",
        jd_filename="jd_02_civil_infra.txt",
        jd_text=JDS["jd_02_civil_infra.txt"],
        scenes=[
            SceneSpec("s1", "SWITCHING FIELDS?", "Mining -> Civil Engineering", "You're NOT starting from zero.", "Thinking of switching from mining into civil infrastructure? You are closer than you think.", "card", "bass"),
            SceneSpec("s2", "UPLOAD ONCE", "Same Resume. New Target.", "Civil & Infrastructure JD", "We upload the exact same mining resume against a Civil Infrastructure Engineer job description.", "upload", "pop"),
            SceneSpec("s3", "TRANSFERABLE", "See What Transfers", "AutoCAD, Geotech & Compliance", "SkillForge highlights the CAD, geotechnical, and compliance skills you already have.", "diagnosis", "chime"),
            SceneSpec("s4", "BRIDGE THE GAP", "BIM, Revit & Primavera P6", "Your custom learning sequence.", "Then builds a custom bridge roadmap for Revit, BIM, and structural tools—plus a weekly schedule.", "timeline", "whoosh"),
            SceneSpec("s5", "TRY IT FREE", "Pivot With Clarity", "SkillForge AI • Link in bio", "Stop guessing your next move. Try SkillForge AI.", "dag", "chime"),
        ],
    ),
    ReelSpec(
        reel_id="reel_03",
        output_name="reel_03_mining_to_supply_chain.mp4",
        title="Mining Resume -> Supply Chain",
        jd_filename="jd_03_supply_chain.txt",
        jd_text=JDS["jd_03_supply_chain.txt"],
        scenes=[
            SceneSpec("s1", "HIDDEN SUPERPOWER", "Mine Site -> Supply Chain", "Logistics skills transfer fast.", "Did you know mining site coordination maps directly into Operations and Supply Chain roles?", "card", "bass"),
            SceneSpec("s2", "LIVE TEST", "Mining Resume x Supply Chain", "Real job description test.", "Watch as we test our mining resume against a Supply Chain Manager job posting.", "upload", "pop"),
            SceneSpec("s3", "GAP CHECK", "Crystal-Clear Breakdown", "What you know vs. what's missing", "Instead of vague advice, SkillForge scores every requirement from Lean Six Sigma to S and O P.", "diagnosis", "chime"),
            SceneSpec("s4", "PORTFOLIO", "Real Projects + Prep", "Turn gaps into proof.", "It even recommends hands-on portfolio projects and targeted interview questions so you stand out.", "projects", "whoosh"),
            SceneSpec("s5", "SKILLFORGE AI", "Any Resume. Any Role.", "Try the live demo now.", "Upload yours and see your roadmap in seconds.", "timeline", "chime"),
        ],
    ),
    ReelSpec(
        reel_id="reel_04",
        output_name="reel_04_mining_to_data_analytics.mp4",
        title="Mining Resume -> Data Analytics",
        jd_filename="jd_04_data_analytics.txt",
        jd_text=JDS["jd_04_data_analytics.txt"],
        scenes=[
            SceneSpec("s1", "CAREER UPGRADE", "Excel & SQL -> Data Analyst", "Your site data counts.", "Already using Excel and SQL on the job? See how fast you can pivot into Data Analytics.", "card", "bass"),
            SceneSpec("s2", "TEST IT LIVE", "Mining -> Data Analyst JD", "Instant skill comparison.", "We run the same mining resume against an Operations Data Analyst role.", "upload", "pop"),
            SceneSpec("s3", "YOUR BRIDGE", "Exact Missing Pieces", "Python, Power BI & Statistics", "SkillForge spots your SQL foundation and maps the exact Python and BI skills left to learn.", "diagnosis", "chime"),
            SceneSpec("s4", "TIME BUDGET", "Fits Your Weekly Hours", "Drag your study budget slider.", "Adjust your weekly study hours and watch your timeline and roadmap adapt automatically.", "timeline", "whoosh"),
            SceneSpec("s5", "GET STARTED", "SkillForge AI", "Build your bridge plan today.", "Try SkillForge AI—link in bio.", "dag", "chime"),
        ],
    ),
    ReelSpec(
        reel_id="reel_05",
        output_name="reel_05_mining_to_esg_consulting.mp4",
        title="Mining Resume -> ESG Consulting",
        jd_filename="jd_05_esg_consulting.txt",
        jd_text=JDS["jd_05_esg_consulting.txt"],
        scenes=[
            SceneSpec("s1", "HIGH-GROWTH PIVOT", "Mining -> ESG Consulting", "Sustainability needs insiders.", "Environmental and safety experience in mining is gold for ESG Consulting.", "card", "bass"),
            SceneSpec("s2", "INSTANT SCAN", "Resume vs. ESG Consultant", "Zero jargon. Pure clarity.", "Upload the mining resume, drop in an ESG Consultant JD, and hit Generate.", "upload", "pop"),
            SceneSpec("s3", "ROLE FIT", "See Your Advantage", "Compliance, Audits & GIS", "SkillForge surfaces your regulatory and GIS edge while pinpointing carbon accounting gaps.", "diagnosis", "chime"),
            SceneSpec("s4", "INTERVIEW READY", "Custom Questions & Tips", "Practice what actually gets asked.", "Plus tailored interview prep and a ready-to-follow weekly checklist.", "projects", "whoosh"),
            SceneSpec("s5", "SKILLFORGE AI", "Your Career GPS", "Every industry. One engine.", "One resume, five career paths—all mapped in seconds with SkillForge AI.", "dag", "chime"),
        ],
    ),
    ReelSpec(
        reel_id="reel_06",
        output_name="reel_06_tech_stack_deep_dive.mp4",
        title="SkillForge AI: Full Tech Stack Deep Dive (~2 Min)",
        jd_filename="jd_04_data_analytics.txt",
        jd_text=JDS["jd_04_data_analytics.txt"],
        scenes=[
            SceneSpec(
                "t01", "TECH STACK DEEP DIVE", "Inside SkillForge AI", "8-Module In-Process Engine",
                "Ever wondered what powers SkillForge AI under the hood? Here is a complete two-minute breakdown of our full-stack architecture.",
                "tech_card", "bass"
            ),
            SceneSpec(
                "t02", "ARCHITECTURE", "Zero-Subprocess Python", "8 Modules Running In-Memory",
                "Unlike brittle scripts, all eight modules run in-process inside a single FastAPI backend, orchestrated by a thread-safe SkillForgePipeline singleton.",
                "tech_card", "whoosh"
            ),
            SceneSpec(
                "t03", "MODULES 1 & 2A", "Document & Keyword Engine", "PyMuPDF + python-docx + 20,211 Skills",
                "Module 1 extracts reading-order text and tables via PyMuPDF and python-docx XML parsing. Module 2A runs n-gram matching over a 20,211-skill universal taxonomy merged from ESCO and O*NET 31.0.",
                "tech_card", "pop"
            ),
            SceneSpec(
                "t04", "MODULE 2B & 2C", "Semantic AI Embeddings", "all-MiniLM-L6-v2 + .npz Cache",
                "Module 2B encodes resume and JD phrases with SentenceTransformers all-MiniLM-L6-v2, matching against a precomputed 384-dimensional .npz skill matrix in milliseconds, before Module 2C fuses keyword and semantic confidence.",
                "tech_card", "chime"
            ),
            SceneSpec(
                "t05", "MODULES 3 & 4", "JD Scoring & Gap Engine", "Experience + Context Weighting",
                "Module 3 scores job requirements with experience-year modifiers and section weights, while Module 4 computes directional skill gaps across missing, partial, and matched tiers.",
                "diagnosis", "whoosh"
            ),
            SceneSpec(
                "t06", "MODULE 5", "177-Role IDF Mapper", "Cached Role Vectors & Cosine Sim",
                "Module 5 maps candidates across 177 multi-domain professions using IDF-weighted cosine similarity, core-skill overlap boosts, and a compiled in-memory dataset cache.",
                "tech_card", "pop"
            ),
            SceneSpec(
                "t07", "MODULE 6", "DAG + MILP Time-Budget Solver", "NetworkX + SciPy HiGHS Optimizer",
                "Module 6 builds a topological dependency DAG in NetworkX and solves the Precedence-Constrained Knapsack Problem using SciPy's HiGHS MILP solver under 100 milliseconds—so every budget slider change is mathematically optimal.",
                "dag", "chime"
            ),
            SceneSpec(
                "t08", "MODULES 7 & 8", "Resources, Projects & Reasoning", "60 Projects + Explainable Trace",
                "Module 7 curates domain-specific learning resources and 60 portfolio projects, while Module 8 emits a transparent reasoning trace, weekly timeline, and role-authentic interview prep.",
                "projects", "whoosh"
            ),
            SceneSpec(
                "t09", "FRONTEND & DEPLOY", "React 19 + ELK.js + Docker", "Vercel Demo + Capacitor APK",
                "On the frontend, React 19, Vite, @xyflow/react, and elkjs render the interactive layered DAG, backed by Docker on GHCR, an offline Vercel Demo Mode, and a Capacitor Android APK. Follow for the open-source release!",
                "timeline", "chime"
            ),
        ],
    ),
]


def _load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def create_mining_resume_pdf(out_path: Path) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = fitz.open()
    page = doc.new_page(width=612, height=792)
    y = 48
    for line in MINING_RESUME_TEXT.strip().splitlines():
        is_header = line.isupper() and len(line) > 2
        fontsize = 13 if y == 48 else (11 if is_header else 9.5)
        page.insert_text((48, y), line, fontsize=fontsize, fontname="helv")
        y += 16 if is_header else 13.5
    doc.set_metadata({})
    doc.save(str(out_path))
    doc.close()
    return out_path


def _butter_bandpass(lowcut: float, highcut: float, fs: int, order: int = 3):
    nyq = 0.5 * fs
    b, a = butter(order, [lowcut / nyq, highcut / nyq], btype="band")
    return b, a


def generate_sfx_and_bgm(sfx_dir: Path) -> Dict[str, Path]:
    sfx_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(42)

    # 1. Bass hit (0.45s punchy sub drop)
    t = np.linspace(0, 0.45, int(SAMPLE_RATE * 0.45), endpoint=False)
    freq = 130.0 * np.exp(-6.5 * t) + 38.0
    phase = 2 * np.pi * np.cumsum(freq) / SAMPLE_RATE
    bass = np.sin(phase) * np.exp(-5.0 * t) * 0.85
    bass_path = sfx_dir / "sfx_bass.wav"
    wavfile.write(bass_path, SAMPLE_RATE, (bass * 32767).astype(np.int16))

    # 2. Whoosh (0.35s filtered noise sweep)
    t_w = np.linspace(0, 0.35, int(SAMPLE_RATE * 0.35), endpoint=False)
    noise = rng.normal(0, 1, t_w.size)
    b, a = _butter_bandpass(350.0, 2800.0, SAMPLE_RATE, order=3)
    whoosh = lfilter(b, a, noise)
    env_w = np.sin(np.pi * t_w / 0.35) ** 1.5
    whoosh = (whoosh / (np.max(np.abs(whoosh)) + 1e-6)) * env_w * 0.55
    whoosh_path = sfx_dir / "sfx_whoosh.wav"
    wavfile.write(whoosh_path, SAMPLE_RATE, (whoosh * 32767).astype(np.int16))

    # 3. UI Pop (0.12s crisp click/pop)
    t_p = np.linspace(0, 0.12, int(SAMPLE_RATE * 0.12), endpoint=False)
    f_p = 520.0 + 480.0 * np.exp(-35.0 * t_p)
    pop = np.sin(2 * np.pi * np.cumsum(f_p) / SAMPLE_RATE) * np.exp(-28.0 * t_p) * 0.65
    pop_path = sfx_dir / "sfx_pop.wav"
    wavfile.write(pop_path, SAMPLE_RATE, (pop * 32767).astype(np.int16))

    # 4. Chime (0.65s warm major-9 chord stinger)
    t_c = np.linspace(0, 0.65, int(SAMPLE_RATE * 0.65), endpoint=False)
    chime = np.zeros_like(t_c)
    for f_hz in (523.25, 659.25, 783.99, 1174.66):
        chime += np.sin(2 * np.pi * f_hz * t_c)
    chime = (chime / 4.0) * np.exp(-4.5 * t_c) * (1.0 - np.exp(-80.0 * t_c)) * 0.65
    chime_path = sfx_dir / "sfx_chime.wav"
    wavfile.write(chime_path, SAMPLE_RATE, (chime * 32767).astype(np.int16))

    # 5. Ambient BGM loop (16s lo-fi/tech synth pad + gentle pulse)
    dur_bgm = 16.0
    t_b = np.linspace(0, dur_bgm, int(SAMPLE_RATE * dur_bgm), endpoint=False)
    chords = [
        (130.81, 196.00, 246.94, 329.63),  # Cmaj7
        (110.00, 164.81, 220.00, 261.63),  # Am7
        (174.61, 220.00, 261.63, 329.63),  # Fmaj7
        (146.83, 220.00, 261.63, 349.23),  # Dm7
    ]
    bgm = np.zeros_like(t_b)
    seg = int(SAMPLE_RATE * 4.0)
    for idx, freqs in enumerate(chords):
        s0, s1 = idx * seg, (idx + 1) * seg
        ts = t_b[s0:s1] - idx * 4.0
        pad = sum(np.sin(2 * np.pi * f * ts) for f in freqs) / len(freqs)
        env = np.minimum(ts / 0.4, 1.0) * np.minimum((4.0 - ts) / 0.4, 1.0)
        pulse = 0.7 + 0.3 * np.sin(2 * np.pi * 2.0 * ts)
        bgm[s0:s1] = pad * env * pulse * 0.25
    bgm_path = sfx_dir / "bgm_reel.wav"
    wavfile.write(bgm_path, SAMPLE_RATE, (bgm * 32767).astype(np.int16))

    return {
        "bass": bass_path,
        "whoosh": whoosh_path,
        "pop": pop_path,
        "chime": chime_path,
        "bgm": bgm_path,
    }


def render_vertical_card(
    out_path: Path,
    *,
    badge: str,
    headline: str,
    subtext: str,
    accent: Tuple[int, int, int] = (56, 189, 248),
) -> Path:
    W, H = 1080, 1920
    img = Image.new("RGB", (W, H), (10, 15, 30))
    draw = ImageDraw.Draw(img)

    # Subtle radial-like gradient bands
    for y in range(0, H, 4):
        ratio = y / H
        r = int(10 + 18 * math.sin(ratio * math.pi))
        g = int(15 + 24 * math.sin(ratio * math.pi))
        b = int(32 + 48 * math.sin(ratio * math.pi))
        draw.rectangle([0, y, W, y + 4], fill=(r, g, b))

    # Glowing card frame
    card_box = [70, 520, W - 70, 1280]
    draw.rounded_rectangle(card_box, radius=42, fill=(18, 26, 48), outline=accent, width=4)

    f_badge = _load_font(FONT_BOLD, 34)
    f_head = _load_font(FONT_BOLD, 74)
    f_sub = _load_font(FONT_REGULAR, 44)
    f_brand = _load_font(FONT_BOLD, 36)

    # Pill badge
    bx0, by0 = 130, 600
    bbox = draw.textbbox((0, 0), badge, font=f_badge)
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    draw.rounded_rectangle([bx0, by0, bx0 + bw + 56, by0 + bh + 30], radius=24, fill=accent)
    draw.text((bx0 + 28, by0 + 14), badge, font=f_badge, fill=(8, 12, 24))

    # Headline (word wrap)
    y_cursor = 730
    words = headline.split()
    lines: List[str] = []
    curr = ""
    for w in words:
        test = f"{curr} {w}".strip()
        if draw.textbbox((0, 0), test, font=f_head)[2] <= W - 260:
            curr = test
        else:
            if curr:
                lines.append(curr)
            curr = w
    if curr:
        lines.append(curr)

    for ln in lines[:3]:
        draw.text((130, y_cursor), ln, font=f_head, fill=(244, 247, 255))
        y_cursor += 96

    # Subtext
    y_cursor += 30
    sub_words = subtext.split()
    sub_lines: List[str] = []
    curr = ""
    for w in sub_words:
        test = f"{curr} {w}".strip()
        if draw.textbbox((0, 0), test, font=f_sub)[2] <= W - 260:
            curr = test
        else:
            if curr:
                sub_lines.append(curr)
            curr = w
    if curr:
        sub_lines.append(curr)

    for ln in sub_lines[:4]:
        draw.text((130, y_cursor), ln, font=f_sub, fill=(178, 194, 224))
        y_cursor += 60

    draw.text((130, 1185), "SKILLFORGE AI", font=f_brand, fill=accent)
    img.save(out_path)
    return out_path


def capture_live_app_screens(
    reel_id: str,
    resume_pdf: Path,
    jd_text: str,
    out_dir: Path,
) -> Dict[str, Path]:
    """Drive the real running SkillForge AI web app in 9:16 mobile viewport."""
    out_dir.mkdir(parents=True, exist_ok=True)
    captures: Dict[str, Path] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 540, "height": 960}, device_scale_factor=2)
        page = context.new_page()
        page.goto(FRONTEND_URL, wait_until="networkidle", timeout=30000)

        # Upload resume & fill JD (Paste JD Text is default active mode)
        page.locator("input[type='file']").first.set_input_files(str(resume_pdf))
        jd_box = page.locator("textarea.jd-textarea")
        jd_box.wait_for(state="visible", timeout=15000)
        jd_box.fill(jd_text)
        page.wait_for_timeout(400)
        upload_png = out_dir / f"{reel_id}_upload.png"
        page.screenshot(path=str(upload_png), full_page=False)
        captures["upload"] = upload_png

        # Generate dashboard
        page.locator("button.primary-btn").first.click()
        page.locator("section.results").first.wait_for(state="visible", timeout=90000)
        page.wait_for_timeout(1200)

        diag_png = out_dir / f"{reel_id}_diagnosis.png"
        page.screenshot(path=str(diag_png), full_page=False)
        captures["diagnosis"] = diag_png

        # Scroll to DAG
        dag_el = page.locator(".react-flow").first
        if dag_el.count() > 0:
            dag_el.scroll_into_view_if_needed()
            page.wait_for_timeout(1000)
        dag_png = out_dir / f"{reel_id}_dag.png"
        page.screenshot(path=str(dag_png), full_page=False)
        captures["dag"] = dag_png

        # Scroll to Weekly Timeline
        tl_el = page.locator(".timeline-panel").first
        if tl_el.count() > 0:
            tl_el.scroll_into_view_if_needed()
            page.wait_for_timeout(600)
        tl_png = out_dir / f"{reel_id}_timeline.png"
        page.screenshot(path=str(tl_png), full_page=False)
        captures["timeline"] = tl_png

        # Scroll to Projects / Interview Prep
        proj_el = page.locator(".projects-panel").first
        if proj_el.count() > 0:
            proj_el.scroll_into_view_if_needed()
            page.wait_for_timeout(600)
        proj_png = out_dir / f"{reel_id}_projects.png"
        page.screenshot(path=str(proj_png), full_page=False)
        captures["projects"] = proj_png

        browser.close()

    return captures


async def synthesize_scene_audio(
    text: str,
    mp3_path: Path,
) -> Tuple[float, List[Tuple[float, float, str]]]:
    """Generate Edge-TTS MP3 and extract word-level timing offsets (in seconds)."""
    mp3_path.parent.mkdir(parents=True, exist_ok=True)
    communicate = edge_tts.Communicate(text, VOICE, rate=VOICE_RATE, boundary="WordBoundary")
    word_events: List[Tuple[float, float, str]] = []
    audio_chunks = bytearray()

    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio_chunks.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            start = chunk["offset"] / 10_000_000.0
            dur = chunk["duration"] / 10_000_000.0
            word_events.append((start, start + max(dur, 0.12), chunk["text"]))

    mp3_path.write_bytes(bytes(audio_chunks))
    # Measure exact duration via ffprobe
    res = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(mp3_path),
        ],
        capture_output=True, text=True, check=True,
    )
    duration = float(res.stdout.strip())
    return duration, word_events


def _ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = sec % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def write_reels_ass(
    ass_path: Path,
    chunks: List[Tuple[float, float, str]],
) -> Path:
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: ReelCap,Liberation Sans,64,&H00FFFFFF,&H0000FFFF,&H000A0F1E,&H80000000,-1,0,0,0,100,100,0,0,1,5,2,2,60,60,290,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for start, end, txt in chunks:
        clean = txt.replace("{", "").replace("}", "").replace("\n", " ").strip()
        if clean:
            lines.append(f"Dialogue: 0,{_ass_time(start)},{_ass_time(end)},ReelCap,,0,0,0,,{clean.upper()}")
    ass_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return ass_path


def _overlay_banner_on_capture(
    capture_png: Path,
    out_png: Path,
    badge: str,
    headline: str,
    accent: Tuple[int, int, int] = (56, 189, 248),
) -> Path:
    img = Image.open(capture_png).convert("RGB").resize((1080, 1920), Image.Resampling.LANCZOS)
    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Top sleek header bar for Reels hook
    draw.rectangle([0, 0, 1080, 210], fill=(10, 15, 30, 215))
    draw.line([(0, 210), (1080, 210)], fill=(*accent, 220), width=4)

    f_badge = _load_font(FONT_BOLD, 28)
    f_head = _load_font(FONT_BOLD, 44)
    draw.rounded_rectangle([48, 38, 340, 88], radius=16, fill=(*accent, 255))
    draw.text((68, 48), badge[:22], font=f_badge, fill=(8, 12, 24))
    draw.text((48, 108), headline[:38], font=f_head, fill=(248, 250, 252))

    # Bottom gradient vignette for readable captions
    for y in range(1450, 1920, 4):
        alpha = int(220 * ((y - 1450) / 470))
        draw.rectangle([0, y, 1080, y + 4], fill=(8, 12, 24, alpha))

    combined = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    combined.save(out_png)
    return out_png


def build_reel(
    reel: ReelSpec,
    resume_pdf: Path,
    sfx_map: Dict[str, Path],
) -> Path:
    reel_work = WORK_DIR / reel.reel_id
    reel_work.mkdir(parents=True, exist_ok=True)
    captures_dir = reel_work / "captures"

    # Reuse live captures for same JD if needed or capture fresh
    captures = capture_live_app_screens(
        reel.reel_id,
        resume_pdf,
        reel.jd_text or JDS["jd_04_data_analytics.txt"],
        captures_dir,
    )

    accent_palette = [
        (56, 189, 248),
        (168, 85, 247),
        (34, 211, 238),
        (52, 211, 153),
        (244, 114, 182),
    ]

    scene_clips: List[Path] = []
    scene_audio_wavs: List[Path] = []
    caption_chunks: List[Tuple[float, float, str]] = []
    sfx_events: List[Tuple[float, Path]] = []
    timeline_cursor = 0.0

    for idx, scene in enumerate(reel.scenes):
        accent = accent_palette[idx % len(accent_palette)]
        mp3_path = reel_work / f"{scene.scene_id}.mp3"
        dur, word_events = asyncio.run(synthesize_scene_audio(scene.narration, mp3_path))
        clip_dur = dur + 0.45

        # Build 3-word caption chunks
        if word_events:
            group: List[Tuple[float, float, str]] = []
            for w_start, w_end, w_txt in word_events:
                group.append((w_start, w_end, w_txt))
                if len(group) == 3:
                    caption_chunks.append(
                        (
                            timeline_cursor + group[0][0],
                            timeline_cursor + group[-1][1],
                            " ".join(x[2] for x in group),
                        )
                    )
                    group = []
            if group:
                caption_chunks.append(
                    (
                        timeline_cursor + group[0][0],
                        timeline_cursor + group[-1][1],
                        " ".join(x[2] for x in group),
                    )
                )

        # Scene image
        frame_png = reel_work / f"{scene.scene_id}_frame.png"
        if scene.capture_key in ("card", "tech_card"):
            render_vertical_card(
                frame_png,
                badge=scene.badge,
                headline=scene.headline,
                subtext=scene.subtext,
                accent=accent,
            )
        else:
            raw_cap = captures.get(scene.capture_key) or captures["diagnosis"]
            _overlay_banner_on_capture(
                raw_cap,
                frame_png,
                badge=scene.badge,
                headline=scene.headline,
                accent=accent,
            )

        # Render Ken Burns animated video clip (1080x1920, 30fps)
        n_frames = max(int(round(clip_dur * 30)), 30)
        clip_mp4 = reel_work / f"{scene.scene_id}.mp4"
        zoom_expr = "min(zoom+0.0012,1.12)" if idx % 2 == 0 else "if(eq(on,1),1.10,max(zoom-0.0010,1.0))"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(frame_png),
                "-vf",
                f"zoompan=z='{zoom_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n_frames}:s=1080x1920:fps=30,format=yuv420p",
                "-t", f"{clip_dur:.3f}",
                "-c:v", "libopenh264", "-b:v", "6M",
                str(clip_mp4),
            ],
            check=True, capture_output=True,
        )
        scene_clips.append(clip_mp4)

        # Pad audio to clip_dur
        wav_path = reel_work / f"{scene.scene_id}.wav"
        subprocess.run(
            [
                "ffmpeg", "-y", "-i", str(mp3_path),
                "-af", f"apad=whole_dur={clip_dur:.3f}",
                "-ar", str(SAMPLE_RATE), "-ac", "1",
                str(wav_path),
            ],
            check=True, capture_output=True,
        )
        scene_audio_wavs.append(wav_path)

        # Schedule SFX at scene start
        if scene.sfx in sfx_map:
            sfx_events.append((timeline_cursor, sfx_map[scene.sfx]))

        timeline_cursor += clip_dur

    # Concat video + voiceover
    concat_vid_list = reel_work / "vid_list.txt"
    concat_vid_list.write_text("\n".join(f"file '{p.resolve()}'" for p in scene_clips), encoding="utf-8")
    raw_video = reel_work / "raw_concat.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_vid_list), "-c", "copy", str(raw_video)],
        check=True, capture_output=True,
    )

    concat_aud_list = reel_work / "aud_list.txt"
    concat_aud_list.write_text("\n".join(f"file '{p.resolve()}'" for p in scene_audio_wavs), encoding="utf-8")
    voice_wav = reel_work / "voice_full.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_aud_list), "-c", "copy", str(voice_wav)],
        check=True, capture_output=True,
    )

    # Mix voice + SFX + looped ducked BGM in Python (exact sample-accurate mix!)
    _, voice_data = wavfile.read(voice_wav)
    voice_f = voice_data.astype(np.float32) / 32768.0
    total_len = voice_f.size

    _, bgm_data = wavfile.read(sfx_map["bgm"])
    bgm_f = bgm_data.astype(np.float32) / 32768.0
    reps = (total_len // bgm_f.size) + 1
    bgm_tiled = np.tile(bgm_f, reps)[:total_len] * 0.22

    sfx_track = np.zeros(total_len, dtype=np.float32)
    for ts, sfx_path in sfx_events:
        _, sfx_data = wavfile.read(sfx_path)
        sfx_f = sfx_data.astype(np.float32) / 32768.0
        pos = int(ts * SAMPLE_RATE)
        end = min(total_len, pos + sfx_f.size)
        if end > pos:
            sfx_track[pos:end] += sfx_f[: end - pos] * 0.45

    mixed = voice_f * 0.95 + bgm_tiled + sfx_track
    peak = np.max(np.abs(mixed))
    if peak > 0.95:
        mixed = mixed * (0.95 / peak)
    mixed_wav = reel_work / "mixed_audio.wav"
    wavfile.write(mixed_wav, SAMPLE_RATE, (mixed * 32767).astype(np.int16))

    # Burn captions + loudnorm -> final MP4 in demo/
    ass_path = write_reels_ass(reel_work / f"{reel.reel_id}.ass", caption_chunks)
    out_mp4 = DEMO_DIR / reel.output_name
    ass_escaped = str(ass_path).replace(":", "\\:")
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(raw_video),
            "-i", str(mixed_wav),
            "-vf", f"ass='{ass_escaped}',eq=contrast=1.04:saturation=1.10",
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            "-c:v", "libopenh264", "-b:v", "6M",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(out_mp4),
        ],
        check=True, capture_output=True,
    )
    return out_mp4


def main() -> None:
    t0 = time.perf_counter()
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)

    resume_pdf = create_mining_resume_pdf(WORK_DIR / "mining_resume.pdf")
    sfx_map = generate_sfx_and_bgm(WORK_DIR / "sfx")

    built: List[Tuple[str, float, float]] = []
    for reel in REELS:
        print(f"Building {reel.output_name} ({reel.title})...", flush=True)
        out_mp4 = build_reel(reel, resume_pdf, sfx_map)
        res = subprocess.run(
            [
                "ffprobe", "-v", "error", "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1", str(out_mp4),
            ],
            capture_output=True, text=True, check=True,
        )
        dur = float(res.stdout.strip())
        size_mb = out_mp4.stat().st_size / (1024 * 1024)
        built.append((reel.output_name, dur, size_mb))
        print(f"  -> {out_mp4.name}: {dur:.1f}s, {size_mb:.2f} MB", flush=True)

    # Clean temporary work directory after successful build
    shutil.rmtree(WORK_DIR, ignore_errors=True)
    print(f"\nAll 6 Reels built in {time.perf_counter() - t0:.1f}s:")
    for name, dur, mb in built:
        print(f"  - demo/{name} ({dur:.1f}s, {mb:.2f} MB)")


if __name__ == "__main__":
    main()
