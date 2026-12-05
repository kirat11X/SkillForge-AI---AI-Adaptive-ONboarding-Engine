#!/usr/bin/env python3
"""Build the 10-slide bright light-mode SkillForge AI PowerPoint presentation.

Outputs ``docs/SkillForge_AI_Presentation.pptx`` using native editable shapes,
verified codebase metrics, light-mode branding, and 2x retina live UI screenshots.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
DOCS_DIR = ROOT / "docs"
ASSETS_DIR = DOCS_DIR / "assets"
OUT_PPTX = DOCS_DIR / "SkillForge_AI_Presentation.pptx"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)
MARGIN = Inches(0.6)
CONTENT_W = SLIDE_W - 2 * MARGIN

# Light-mode design system (90/9/1 restraint)
C_BG_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
C_BG_ALT = RGBColor(0xF8, 0xFA, 0xFC)
C_SURFACE_TINT = RGBColor(0xF1, 0xF5, 0xF9)
C_BORDER = RGBColor(0xE2, 0xE8, 0xF0)
C_BORDER_STRONG = RGBColor(0xCB, 0xD5, 0xE1)

C_INK = RGBColor(0x0F, 0x17, 0x2A)
C_SLATE = RGBColor(0x47, 0x55, 0x69)
C_MUTED = RGBColor(0x64, 0x74, 0x8B)

C_TEAL = RGBColor(0x0F, 0x76, 0x6E)
C_TEAL_SOFT = RGBColor(0xF0, 0xFD, 0xFA)
C_TEAL_BADGE = RGBColor(0xCC, 0xFB, 0xF1)

C_GREEN = RGBColor(0x05, 0x96, 0x69)
C_AMBER = RGBColor(0xD9, 0x77, 0x06)
C_RED = RGBColor(0xDC, 0x26, 0x26)
C_RED_SOFT = RGBColor(0xFE, 0xF2, 0xF2)

FONT_SANS = "Calibri"
FONT_MONO = "Consolas"
TOTAL_SLIDES = 10


def set_slide_bg(slide, color: RGBColor) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(
    slide,
    left,
    top,
    width,
    height,
    fill_color: RGBColor | None = C_BG_WHITE,
    border_color: RGBColor | None = C_BORDER,
    border_pt: float = 1.0,
    rounded: bool = True,
):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, left, top, width, height)
    if rounded:
        try:
            shp.adjustments[0] = 0.04
        except Exception:
            pass
    if fill_color is not None:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill_color
    else:
        shp.fill.background()
    if border_color is not None:
        shp.line.color.rgb = border_color
        shp.line.width = Pt(border_pt)
    else:
        shp.line.fill.background()
    shp.shadow.inherit = False
    return shp


def add_textbox(
    slide,
    left,
    top,
    width,
    height,
    text: str = "",
    font_size: float = 13,
    bold: bool = False,
    color: RGBColor = C_INK,
    font_name: str = FONT_SANS,
    align=PP_ALIGN.LEFT,
    valign=MSO_ANCHOR.TOP,
    margin_lr: float = 0.0,
    margin_tb: float = 0.0,
):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = Inches(margin_lr)
    tf.margin_right = Inches(margin_lr)
    tf.margin_top = Inches(margin_tb)
    tf.margin_bottom = Inches(margin_tb)
    if text:
        p = tf.paragraphs[0]
        p.alignment = align
        run = p.add_run()
        run.text = text
        run.font.name = font_name
        run.font.size = Pt(font_size)
        run.font.bold = bold
        run.font.color.rgb = color
    return tb


def add_bullets(
    slide,
    left,
    top,
    width,
    height,
    items: list[tuple[str, str]],
    font_size: float = 11.5,
    space_after: float = 6,
) -> None:
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0)
    tf.margin_right = Inches(0)
    tf.margin_top = Inches(0)
    tf.margin_bottom = Inches(0)
    for idx, (lead, body) in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.15
        r_dot = p.add_run()
        r_dot.text = "▪  "
        r_dot.font.name = FONT_SANS
        r_dot.font.size = Pt(font_size)
        r_dot.font.bold = True
        r_dot.font.color.rgb = C_TEAL
        if lead:
            r_lead = p.add_run()
            r_lead.text = lead + " "
            r_lead.font.name = FONT_SANS
            r_lead.font.size = Pt(font_size)
            r_lead.font.bold = True
            r_lead.font.color.rgb = C_INK
        r_body = p.add_run()
        r_body.text = body
        r_body.font.name = FONT_SANS
        r_body.font.size = Pt(font_size)
        r_body.font.color.rgb = C_SLATE


def add_header(slide, eyebrow: str, title: str, subtitle: str = "") -> None:
    logo_max_w = Inches(1.95)
    logo_max_h = Inches(0.44)
    text_w = CONTENT_W - logo_max_w - Inches(0.25)
    add_textbox(
        slide,
        MARGIN,
        Inches(0.38),
        text_w,
        Inches(0.24),
        text=eyebrow.upper(),
        font_size=10,
        bold=True,
        color=C_TEAL,
        font_name=FONT_MONO,
    )
    add_textbox(
        slide,
        MARGIN,
        Inches(0.60),
        text_w,
        Inches(0.46),
        text=title,
        font_size=24,
        bold=True,
        color=C_INK,
    )
    logo_path = ASSETS_DIR / "skillforge_logo_light.png"
    if logo_path.exists():
        add_picture_fit(
            slide,
            logo_path,
            SLIDE_W - MARGIN - logo_max_w,
            Inches(0.44),
            logo_max_w,
            logo_max_h,
            frame=False,
        )
    if subtitle:
        add_textbox(
            slide,
            MARGIN,
            Inches(1.06),
            CONTENT_W,
            Inches(0.28),
            text=subtitle,
            font_size=12,
            color=C_SLATE,
        )
        line_y = Inches(1.40)
    else:
        line_y = Inches(1.14)
    add_rect(slide, MARGIN, line_y, CONTENT_W, Pt(1.2), fill_color=C_BORDER, border_color=None, rounded=False)


def add_footer(slide, page_num: int) -> None:
    line_y = SLIDE_H - Inches(0.48)
    add_rect(slide, MARGIN, line_y, CONTENT_W, Pt(0.8), fill_color=C_BORDER, border_color=None, rounded=False)
    add_textbox(
        slide,
        MARGIN,
        SLIDE_H - Inches(0.40),
        Inches(5.0),
        Inches(0.24),
        text="SkillForge AI  ·  AI-Powered Career Development & Adaptive Onboarding",
        font_size=9.5,
        color=C_MUTED,
    )
    add_textbox(
        slide,
        SLIDE_W - MARGIN - Inches(1.5),
        SLIDE_H - Inches(0.40),
        Inches(1.5),
        Inches(0.24),
        text=f"{page_num:02d} / {TOTAL_SLIDES:02d}",
        font_size=9.5,
        bold=True,
        color=C_MUTED,
        font_name=FONT_MONO,
        align=PP_ALIGN.RIGHT,
    )


def add_picture_fit(slide, img_path: Path, left, top, max_w, max_h, frame: bool = True) -> None:
    with Image.open(img_path) as im:
        px_w, px_h = im.size
    ratio = px_w / px_h
    box_ratio = max_w / max_h
    if ratio >= box_ratio:
        draw_w = max_w
        draw_h = int(max_w / ratio)
    else:
        draw_h = max_h
        draw_w = int(max_h * ratio)
    x = left + int((max_w - draw_w) / 2)
    y = top + int((max_h - draw_h) / 2)
    if frame:
        pad = Inches(0.06)
        add_rect(
            slide,
            x - pad,
            y - pad,
            draw_w + 2 * pad,
            draw_h + 2 * pad,
            fill_color=C_BG_WHITE,
            border_color=C_BORDER_STRONG,
            border_pt=1.2,
            rounded=True,
        )
    slide.shapes.add_picture(str(img_path), x, y, width=draw_w, height=draw_h)


def add_kpi_card(
    slide,
    left,
    top,
    width,
    height,
    value: str,
    label: str,
    detail: str,
    accent: RGBColor = C_TEAL,
) -> None:
    add_rect(slide, left, top, width, height, fill_color=C_BG_WHITE, border_color=C_BORDER, border_pt=1.0)
    add_rect(slide, left + Inches(0.18), top + Inches(0.18), Inches(0.36), Pt(3.5), fill_color=accent, border_color=None, rounded=False)
    add_textbox(
        slide,
        left + Inches(0.18),
        top + Inches(0.30),
        width - Inches(0.36),
        Inches(0.45),
        text=value,
        font_size=24,
        bold=True,
        color=accent,
        font_name=FONT_MONO,
    )
    add_textbox(
        slide,
        left + Inches(0.18),
        top + Inches(0.78),
        width - Inches(0.36),
        Inches(0.28),
        text=label,
        font_size=12,
        bold=True,
        color=C_INK,
    )
    add_textbox(
        slide,
        left + Inches(0.18),
        top + Inches(1.06),
        width - Inches(0.36),
        height - Inches(1.18),
        text=detail,
        font_size=10,
        color=C_SLATE,
    )


def build_deck() -> None:
    prs = Presentation()
    prs.slide_width = SLIDE_W
    prs.slide_height = SLIDE_H
    blank = prs.slide_layouts[6]

    logo_path = ASSETS_DIR / "skillforge_logo_light.png"
    shot_onboard = ASSETS_DIR / "01_onboarding.png"
    shot_overview = ASSETS_DIR / "02_overview_gaps.png"
    shot_dag = ASSETS_DIR / "03_dag_optimizer.png"
    shot_growth = ASSETS_DIR / "04_growth_prep.png"

    # =========================================================================
    # SLIDE 1 — Title / Cover
    # =========================================================================
    s1 = prs.slides.add_slide(blank)
    set_slide_bg(s1, C_BG_WHITE)
    add_rect(s1, Inches(0), Inches(0), SLIDE_W, Inches(0.10), fill_color=C_TEAL, border_color=None, rounded=False)

    # Top pill
    add_rect(s1, MARGIN, Inches(0.65), Inches(3.35), Inches(0.34), fill_color=C_TEAL_SOFT, border_color=C_TEAL, border_pt=1.0)
    add_textbox(
        s1,
        MARGIN + Inches(0.12),
        Inches(0.68),
        Inches(3.15),
        Inches(0.28),
        text="EXPLAINABLE CAREER INTELLIGENCE",
        font_size=10,
        bold=True,
        color=C_TEAL,
        font_name=FONT_MONO,
        valign=MSO_ANCHOR.MIDDLE,
    )

    # Official SkillForge AI Light Logo
    add_picture_fit(s1, logo_path, MARGIN, Inches(1.18), Inches(4.6), Inches(1.05), frame=False)

    add_textbox(
        s1,
        MARGIN,
        Inches(2.38),
        Inches(11.4),
        Inches(0.65),
        text="AI-Powered Career Development & Adaptive Onboarding Platform",
        font_size=28,
        bold=True,
        color=C_INK,
    )
    add_textbox(
        s1,
        MARGIN,
        Inches(3.08),
        Inches(10.8),
        Inches(0.70),
        text=(
            "Converts resumes, job descriptions, and student profiles into personalized, "
            "dependency-aware learning roadmaps using hybrid semantic extraction, deterministic "
            "gap scoring, and exact SciPy HiGHS MILP budget optimization."
        ),
        font_size=14,
        color=C_SLATE,
    )

    # 5 Verified KPI Cards
    kpis_s1 = [
        ("1,564", "Canonical Skills", "384-d all-MiniLM-L6-v2 embeddings (4,692 variants)", C_TEAL),
        ("57", "O*NET-Aligned Roles", "Profession mapping & multi-track switching", C_TEAL),
        ("55 / 157", "DAG Nodes / Edges", "NetworkX prerequisite topology & phasing", C_GREEN),
        ("36", "Portfolio Projects", "Curated deliverables matched to skill gaps", C_AMBER),
        ("44 / 44", "Pytest Passing", "API, gap engine, DAG & MILP verified", C_GREEN),
    ]
    gap = Inches(0.18)
    card_w = (CONTENT_W - 4 * gap) / 5
    for idx, (val, lbl, det, acc) in enumerate(kpis_s1):
        cx = MARGIN + idx * (card_w + gap)
        add_kpi_card(s1, cx, Inches(4.18), card_w, Inches(1.85), val, lbl, det, acc)

    # Bottom metadata bar
    add_rect(s1, MARGIN, Inches(6.35), CONTENT_W, Inches(0.56), fill_color=C_BG_ALT, border_color=C_BORDER, border_pt=1.0)
    add_textbox(
        s1,
        MARGIN + Inches(0.22),
        Inches(6.48),
        CONTENT_W - Inches(0.44),
        Inches(0.30),
        text="FastAPI  ·  React 19 + Vite  ·  @xyflow/react + ELKjs  ·  SciPy HiGHS MILP  ·  Docker & Vercel Demo Mode",
        font_size=11,
        bold=True,
        color=C_SLATE,
        font_name=FONT_MONO,
    )
    add_footer(s1, 1)

    # =========================================================================
    # SLIDE 2 — The Problem
    # =========================================================================
    s2 = prs.slides.add_slide(blank)
    set_slide_bg(s2, C_BG_ALT)
    add_header(
        s2,
        "01 · Problem Statement",
        "Why Students & Early-Career Talent Struggle to Become Industry-Ready",
        "Static curricula and black-box ATS filters leave learners guessing what to study, in what order, and why.",
    )

    problems = [
        ("Opaque Career Paths", "Students lack visibility into how their current skills map to real industry roles and adjacent career tracks.", C_RED),
        ("Generic Static Roadmaps", "One-size-fits-all syllabi waste hours on already-known skills while skipping critical foundational prerequisites.", C_AMBER),
        ("Black-Box Keyword Scanners", "Traditional parsers fail on synonyms, lack evidence snippets, and never explain why a skill gap was flagged.", C_RED),
        ("No Actionable Weekly Plan", "Lists of topics ignore real student time budgets, skill dependencies, portfolio proof, and interview prep.", C_AMBER),
    ]
    left_w = Inches(7.55)
    p_gap = Inches(0.20)
    p_card_w = (left_w - p_gap) / 2
    p_card_h = Inches(2.25)
    for idx, (title, desc, dot_c) in enumerate(problems):
        col = idx % 2
        row = idx // 2
        px = MARGIN + col * (p_card_w + p_gap)
        py = Inches(1.62) + row * (p_card_h + p_gap)
        add_rect(s2, px, py, p_card_w, p_card_h, fill_color=C_BG_WHITE, border_color=C_BORDER)
        add_rect(s2, px + Inches(0.20), py + Inches(0.24), Inches(0.12), Inches(0.12), fill_color=dot_c, border_color=None, rounded=True)
        add_textbox(s2, px + Inches(0.42), py + Inches(0.18), p_card_w - Inches(0.62), Inches(0.32), text=title, font_size=14, bold=True, color=C_INK)
        add_textbox(s2, px + Inches(0.20), py + Inches(0.62), p_card_w - Inches(0.40), p_card_h - Inches(0.80), text=desc, font_size=11.5, color=C_SLATE)

    # Right contrast panel: What's Needed
    rx = MARGIN + left_w + Inches(0.30)
    rw = CONTENT_W - left_w - Inches(0.30)
    add_rect(s2, rx, Inches(1.62), rw, Inches(4.70), fill_color=C_TEAL_SOFT, border_color=C_TEAL, border_pt=1.2)
    add_textbox(s2, rx + Inches(0.24), Inches(1.82), rw - Inches(0.48), Inches(0.24), text="WHAT'S NEEDED", font_size=10, bold=True, color=C_TEAL, font_name=FONT_MONO)
    add_textbox(s2, rx + Inches(0.24), Inches(2.08), rw - Inches(0.48), Inches(0.42), text="Explainable, Budget-Aware Guidance", font_size=17, bold=True, color=C_INK)
    add_bullets(
        s2,
        rx + Inches(0.24),
        Inches(2.65),
        rw - Inches(0.48),
        Inches(3.45),
        [
            ("No-Resume Entry:", "Onboard both resume holders and 1st/2nd-year students via Quick Student Profile."),
            ("Evidence-Gated Scoring:", "Credit implied prerequisites transparently with one-click live recalculation."),
            ("Exact Time Optimization:", "Fit the highest-value skills into a student's actual weekly study hours."),
            ("Proof & Readiness:", "Connect skill gaps directly to portfolio projects, weekly schedules, and interview prep."),
        ],
        font_size=11.5,
        space_after=10,
    )
    add_footer(s2, 2)

    # =========================================================================
    # SLIDE 3 — Solution Overview
    # =========================================================================
    s3 = prs.slides.add_slide(blank)
    set_slide_bg(s3, C_BG_WHITE)
    add_header(
        s3,
        "02 · Solution Overview",
        "End-to-End Adaptive Student Journey Across 7 Connected Stages",
        "Deterministic-first scoring and exact mathematical optimization paired with transparent AI synthesis.",
    )

    stages = [
        ("01", "Onboard", "Upload PDF/DOCX + JD, or use Quick Student Profile"),
        ("02", "Discover", "Explore 57 O*NET-aligned roles & Career Discovery"),
        ("03", "Assess", "Hybrid Keyword + MiniLM extraction & FTE experience"),
        ("04", "Diagnose", "0–10 gap scoring, prerequisites & Skill Inspector"),
        ("05", "Optimize", "SciPy HiGHS PCKP solver + layered ELKjs DAG"),
        ("06", "Build", "36 curated portfolio projects & weekly schedule"),
        ("07", "Track & Prep", "Persistent progress bar & gap-targeted interview prep"),
    ]
    st_gap = Inches(0.14)
    st_w = (CONTENT_W - 6 * st_gap) / 7
    st_y = Inches(1.75)
    st_h = Inches(2.65)
    for idx, (num, name, desc) in enumerate(stages):
        sx = MARGIN + idx * (st_w + st_gap)
        add_rect(s3, sx, st_y, st_w, st_h, fill_color=C_BG_ALT, border_color=C_BORDER, border_pt=1.0)
        add_rect(s3, sx + Inches(0.14), st_y + Inches(0.18), Inches(0.44), Inches(0.30), fill_color=C_TEAL, border_color=None)
        add_textbox(s3, sx + Inches(0.14), st_y + Inches(0.19), Inches(0.44), Inches(0.28), text=num, font_size=11, bold=True, color=C_BG_WHITE, font_name=FONT_MONO, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s3, sx + Inches(0.14), st_y + Inches(0.62), st_w - Inches(0.28), Inches(0.32), text=name, font_size=14, bold=True, color=C_INK)
        add_textbox(s3, sx + Inches(0.14), st_y + Inches(1.02), st_w - Inches(0.28), st_h - Inches(1.18), text=desc, font_size=10.5, color=C_SLATE)

    # Differentiator Strip
    diff_y = Inches(4.70)
    add_rect(s3, MARGIN, diff_y, CONTENT_W, Inches(2.00), fill_color=C_TEAL_SOFT, border_color=C_TEAL, border_pt=1.2)
    add_textbox(s3, MARGIN + Inches(0.25), diff_y + Inches(0.18), Inches(5.0), Inches(0.25), text="CORE DIFFERENTIATOR", font_size=10, bold=True, color=C_TEAL, font_name=FONT_MONO)
    add_textbox(s3, MARGIN + Inches(0.25), diff_y + Inches(0.45), CONTENT_W - Inches(0.50), Inches(0.34), text="Deterministic-First Architecture + Full Explainability (Zero Black-Box Hallucinations)", font_size=15, bold=True, color=C_INK)
    cols = [
        ("Reproducible Math", "Every proficiency score, gap delta, and roadmap phase is computed deterministically via Modules 1–8."),
        ("Interactive Control", "Students can uncheck inferred prerequisites, switch role tracks, or drag their study budget slider live."),
        ("EU AI Act Art. 50 Ready", "Local heuristic brief by default; optional Gemini 3.5 Flash Lite synthesis with strict PII isolation."),
    ]
    c_w = (CONTENT_W - Inches(0.90)) / 3
    for i, (ct, cb) in enumerate(cols):
        cx = MARGIN + Inches(0.25) + i * (c_w + Inches(0.20))
        add_textbox(s3, cx, diff_y + Inches(0.92), c_w, Inches(0.28), text=ct, font_size=12, bold=True, color=C_TEAL)
        add_textbox(s3, cx, diff_y + Inches(1.22), c_w, Inches(0.66), text=cb, font_size=10.5, color=C_SLATE)
    add_footer(s3, 3)

    # =========================================================================
    # SLIDE 4 — Multi-Modal Onboarding & Hardened Ingestion (+ 01_onboarding.png)
    # =========================================================================
    s4 = prs.slides.add_slide(blank)
    set_slide_bg(s4, C_BG_ALT)
    add_header(
        s4,
        "03 · Multi-Modal Onboarding",
        "Flexible Entry Modes & Hardened Document Ingestion",
        "Designed for both experienced applicants with resumes and early-year students exploring tech careers.",
    )

    l_w = Inches(4.75)
    add_rect(s4, MARGIN, Inches(1.62), l_w, Inches(5.12), fill_color=C_BG_WHITE, border_color=C_BORDER)
    add_textbox(s4, MARGIN + Inches(0.24), Inches(1.82), l_w - Inches(0.48), Inches(0.32), text="3 Onboarding Flows + Security Guards", font_size=15, bold=True, color=C_INK)
    add_bullets(
        s4,
        MARGIN + Inches(0.24),
        Inches(2.26),
        l_w - Inches(0.48),
        Inches(4.30),
        [
            ("Resume + JD Match:", "Upload PDF/DOCX + paste or upload a target Job Description (POST /analyze)."),
            ("Career Discovery (No JD):", "Analyze a resume directly against 57 O*NET-aligned roles when no JD is selected."),
            ("Quick Student Profile:", "No-resume onboarding (POST /analyze-profile) via degree, interests, skills & weekly hours."),
            ("Hardened Parsing:", "pypdf + pdfplumber + python-docx with DrawingML text boxes, magic-byte & Zip-Slip/ZIP-bomb guards (15 MB cap)."),
            ("Vercel Demo Mode:", "Instant pre-computed real pipeline snapshots work offline with zero backend required."),
        ],
        font_size=11,
        space_after=9,
    )

    add_picture_fit(s4, shot_onboard, MARGIN + l_w + Inches(0.28), Inches(1.62), CONTENT_W - l_w - Inches(0.28), Inches(5.12), frame=True)
    add_footer(s4, 4)

    # =========================================================================
    # SLIDE 5 — Technical Architecture (Native 8-Module Vector Diagram)
    # =========================================================================
    s5 = prs.slides.add_slide(blank)
    set_slide_bg(s5, C_BG_WHITE)
    add_header(
        s5,
        "04 · Technical Architecture",
        "Modular 8-Stage In-Process Intelligence Pipeline",
        "All 8 Python modules execute in-process inside FastAPI with pre-warmed embeddings and deterministic JSON traces.",
    )

    modules = [
        ("M1", "Document Parser", "pypdf, pdfplumber, python-docx, sectioning & hyperlink extraction"),
        ("M2", "Hybrid Extractor", "Keyword layer + MiniLM semantic matching & calendar-union FTE"),
        ("M3", "JD Engine", "Requirement extraction, importance weighting & skill normalization"),
        ("M4", "Gap Analysis", "Direct vs. growth-adjusted 0–10 gap scoring & severity tiers"),
        ("M5", "Profession Mapper", "57 O*NET-aligned roles, cosine + overlap fit & top-3 ranking"),
        ("M6", "DAG + MILP Solver", "NetworkX 55-node DAG + SciPy HiGHS PCKP budget optimizer"),
        ("M7", "Resources & Projects", "1,717+ curated URLs & 36 portfolio projects matched to gaps"),
        ("M8", "Explainability & Advisor", "Reasoning traces, local heuristic brief & optional Gemini 3.5"),
    ]
    m_gap_x = Inches(0.22)
    m_gap_y = Inches(0.24)
    m_w = (CONTENT_W - 3 * m_gap_x) / 4
    m_h = Inches(1.85)
    for idx, (code, mtitle, mdesc) in enumerate(modules):
        col = idx % 4
        row = idx // 4
        mx = MARGIN + col * (m_w + m_gap_x)
        my = Inches(1.62) + row * (m_h + m_gap_y)
        is_opt = code in ("M6", "M8")
        bg_c = C_TEAL_SOFT if is_opt else C_BG_ALT
        bd_c = C_TEAL if is_opt else C_BORDER
        add_rect(s5, mx, my, m_w, m_h, fill_color=bg_c, border_color=bd_c, border_pt=1.1 if is_opt else 1.0)
        add_rect(s5, mx + Inches(0.16), my + Inches(0.16), Inches(0.44), Inches(0.28), fill_color=C_TEAL, border_color=None)
        add_textbox(s5, mx + Inches(0.16), my + Inches(0.17), Inches(0.44), Inches(0.26), text=code, font_size=10.5, bold=True, color=C_BG_WHITE, font_name=FONT_MONO, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(s5, mx + Inches(0.68), my + Inches(0.17), m_w - Inches(0.84), Inches(0.28), text=mtitle, font_size=12.5, bold=True, color=C_INK)
        add_textbox(s5, mx + Inches(0.16), my + Inches(0.56), m_w - Inches(0.32), m_h - Inches(0.70), text=mdesc, font_size=10.5, color=C_SLATE)

    # Shared Infrastructure Bar
    infra_y = Inches(5.68)
    add_rect(s5, MARGIN, infra_y, CONTENT_W, Inches(1.06), fill_color=C_SURFACE_TINT, border_color=C_BORDER_STRONG, border_pt=1.0)
    add_textbox(s5, MARGIN + Inches(0.22), infra_y + Inches(0.12), Inches(4.5), Inches(0.24), text="SHARED INFRASTRUCTURE LAYER", font_size=10, bold=True, color=C_TEAL, font_name=FONT_MONO)
    infra_items = [
        ("Canonical Taxonomy", "1,564 skills + 46 alias groups"),
        (".npz Embedding Cache", "4,692 pre-computed 384-d vectors"),
        ("FastAPI Lifespan", "Zero cold-start per-request model reload"),
        ("React 19 + Vite", "Interactive DAG, drawer & localStorage"),
    ]
    iw = (CONTENT_W - Inches(0.44)) / 4
    for i, (it, idesc) in enumerate(infra_items):
        ix = MARGIN + Inches(0.22) + i * iw
        add_textbox(s5, ix, infra_y + Inches(0.40), iw - Inches(0.12), Inches(0.24), text=it, font_size=11, bold=True, color=C_INK)
        add_textbox(s5, ix, infra_y + Inches(0.64), iw - Inches(0.12), Inches(0.30), text=idesc, font_size=9.5, color=C_SLATE)
    add_footer(s5, 5)

    # =========================================================================
    # SLIDE 6 — Skill Assessment, Prerequisites & Explainability (+ 02_overview_gaps.png)
    # =========================================================================
    s6 = prs.slides.add_slide(blank)
    set_slide_bg(s6, C_BG_ALT)
    add_header(
        s6,
        "05 · Skill Assessment & Explainability",
        "Non-Saturating Scoring, Verified Prerequisites & Evidence Inspection",
        "Candidates see exactly why every proficiency score and gap classification was assigned.",
    )

    add_picture_fit(s6, shot_overview, MARGIN, Inches(1.62), Inches(7.15), Inches(5.12), frame=True)

    rx6 = MARGIN + Inches(7.40)
    rw6 = CONTENT_W - Inches(7.40)
    add_rect(s6, rx6, Inches(1.62), rw6, Inches(5.12), fill_color=C_BG_WHITE, border_color=C_BORDER)
    add_textbox(s6, rx6 + Inches(0.22), Inches(1.82), rw6 - Inches(0.44), Inches(0.32), text="Transparent Evaluation Engine", font_size=15, bold=True, color=C_INK)
    add_bullets(
        s6,
        rx6 + Inches(0.22),
        Inches(2.26),
        rw6 - Inches(0.44),
        Inches(4.30),
        [
            ("Non-Saturating 0–10 Scale:", "Preserves nuance between junior and senior depth instead of clamping scores at 10."),
            ("Calendar-Union FTE:", "Merges overlapping work/project intervals accurately without double-counting years."),
            ("Verified Prerequisites:", "Credits implied foundations (e.g., Scikit-learn → NumPy/Python) with live uncheck + Recalculate."),
            ("Skill Inspector Drawer:", "Click any skill or DAG node for direct vs. adjusted gap, resume snippets & resources."),
            ("EU AI Act Art. 50:", "Explicit local heuristic vs. Gemini provenance badges on every brief."),
        ],
        font_size=11,
        space_after=9,
    )
    add_footer(s6, 6)

    # =========================================================================
    # SLIDE 7 — Adaptive Path & Exact Time-Budget Optimization (+ 03_dag_optimizer.png)
    # =========================================================================
    s7 = prs.slides.add_slide(blank)
    set_slide_bg(s7, C_BG_WHITE)
    add_header(
        s7,
        "06 · Optimization & Interactive DAG",
        "Exact Precedence-Constrained Knapsack (PCKP) + Layered Graph",
        "Re-optimizes the phased learning roadmap in milliseconds whenever the student adjusts their weekly study budget.",
    )

    l_w7 = Inches(4.75)
    add_rect(s7, MARGIN, Inches(1.62), l_w7, Inches(5.12), fill_color=C_BG_ALT, border_color=C_BORDER)

    # Math formula box
    add_rect(s7, MARGIN + Inches(0.20), Inches(1.82), l_w7 - Inches(0.40), Inches(1.38), fill_color=C_TEAL_SOFT, border_color=C_TEAL, border_pt=1.0)
    add_textbox(s7, MARGIN + Inches(0.32), Inches(1.90), l_w7 - Inches(0.64), Inches(0.22), text="MILP FORMULATION (SCIPY HIGHS)", font_size=9.5, bold=True, color=C_TEAL, font_name=FONT_MONO)
    add_textbox(
        s7,
        MARGIN + Inches(0.32),
        Inches(2.16),
        l_w7 - Inches(0.64),
        Inches(0.96),
        text="max  Σ priority_i · x_i\ns.t. Σ hours_i · x_i ≤ B   (Study Budget)\n     x_v ≤ x_u  ∀ (u → v) ∈ DAG_edges\n     x_i ∈ {0, 1}",
        font_size=10.5,
        bold=True,
        color=C_INK,
        font_name=FONT_MONO,
    )

    add_bullets(
        s7,
        MARGIN + Inches(0.20),
        Inches(3.40),
        l_w7 - Inches(0.40),
        Inches(3.20),
        [
            ("Sub-50 ms Live Solver:", "POST /reoptimize solves sparse HiGHS MILP in ~2–4 ms as the budget slider moves."),
            ("Track Switcher:", "Compare Target JD roadmap vs. Top-3 O*NET-aligned role roadmaps instantly."),
            ("Layered ELKjs DAG:", "Left-to-right Phase 1 → Phase N dependency graph with zoom, pan & node inspection."),
            ("Deferred Visibility:", "Skills outside the chosen budget are surfaced clearly rather than silently dropped."),
        ],
        font_size=11,
        space_after=8,
    )

    add_picture_fit(s7, shot_dag, MARGIN + l_w7 + Inches(0.28), Inches(1.62), CONTENT_W - l_w7 - Inches(0.28), Inches(5.12), frame=True)
    add_footer(s7, 7)

    # =========================================================================
    # SLIDE 8 — Actionable Student Growth & Readiness (+ 04_growth_prep.png)
    # =========================================================================
    s8 = prs.slides.add_slide(blank)
    set_slide_bg(s8, C_BG_ALT)
    add_header(
        s8,
        "07 · Student Growth & Readiness",
        "From Roadmap Nodes to Weekly Execution, Projects & Interview Prep",
        "Closes the loop between identifying a skill gap and proving job readiness to recruiters.",
    )

    add_picture_fit(s8, shot_growth, MARGIN, Inches(1.62), Inches(7.15), Inches(5.12), frame=True)

    rx8 = MARGIN + Inches(7.40)
    rw8 = CONTENT_W - Inches(7.40)
    add_rect(s8, rx8, Inches(1.62), rw8, Inches(5.12), fill_color=C_BG_WHITE, border_color=C_BORDER)
    add_textbox(s8, rx8 + Inches(0.22), Inches(1.82), rw8 - Inches(0.44), Inches(0.32), text="Execution & Proof Layer", font_size=15, bold=True, color=C_INK)
    add_bullets(
        s8,
        rx8 + Inches(0.22),
        Inches(2.26),
        rw8 - Inches(0.44),
        Inches(4.30),
        [
            ("Week-by-Week Timeline:", "Distributes selected skills across concrete weekly milestones fitted to hours/week."),
            ("36 Portfolio Projects:", "Recommends hands-on builds with deliverables & difficulty tags matched to missing skills."),
            ("Persistent Progress Bar:", "Tracks completed skills, projects & remaining hours in browser localStorage."),
            ("Interview Prep Panel:", "Generates gap-targeted practice questions, answer tips & readiness checklist."),
            ("1,717+ Curated Resources:", "Direct links to official docs, courses & labs tagged by free/paid & level."),
        ],
        font_size=11,
        space_after=9,
    )
    add_footer(s8, 8)

    # =========================================================================
    # SLIDE 9 — Feasibility, Benchmarks & Engineering Quality
    # =========================================================================
    s9 = prs.slides.add_slide(blank)
    set_slide_bg(s9, C_BG_WHITE)
    add_header(
        s9,
        "08 · Feasibility & Engineering Quality",
        "Verified Performance Benchmarks & Production Deployment",
        "Eliminates subprocess cold-starts and runs on permissive open-source licenses with zero mandatory paid APIs.",
    )

    kpis_s9 = [
        ("< 2s", "In-Process Analysis", "Pre-warmed FastAPI lifespan vs. ~20s legacy subprocess cold-starts", C_TEAL),
        ("~2.1 ms", "PCKP MILP Re-Optimize", "Measured SciPy HiGHS sparse solver latency on /reoptimize", C_GREEN),
        ("44 / 44", "Pytest Suite Passing", "Covers /analyze, /reoptimize, /analyze-profile, gap engine & DAG", C_GREEN),
        ("100%", "Permissive OSS Stack", "MIT/BSD parsing (pypdf, pdfplumber, python-docx), zero paid lock-in", C_TEAL),
    ]
    k_gap = Inches(0.22)
    kw = (CONTENT_W - 3 * k_gap) / 4
    for idx, (val, lbl, det, acc) in enumerate(kpis_s9):
        kx = MARGIN + idx * (kw + k_gap)
        add_kpi_card(s9, kx, Inches(1.65), kw, Inches(1.85), val, lbl, det, acc)

    # Tech Stack & Deployment Architecture cards
    d_y = Inches(3.78)
    d_h = Inches(2.96)
    dw = (CONTENT_W - Inches(0.28)) / 2

    add_rect(s9, MARGIN, d_y, dw, d_h, fill_color=C_BG_ALT, border_color=C_BORDER)
    add_textbox(s9, MARGIN + Inches(0.24), d_y + Inches(0.20), dw - Inches(0.48), Inches(0.32), text="Verified Core Technology Stack", font_size=15, bold=True, color=C_INK)
    add_bullets(
        s9,
        MARGIN + Inches(0.24),
        d_y + Inches(0.64),
        dw - Inches(0.48),
        d_h - Inches(0.80),
        [
            ("ML & NLP:", "sentence-transformers/all-MiniLM-L6-v2 (PyTorch CPU) + .npz cache."),
            ("Graph & Solver:", "NetworkX DAG topological phasing + scipy.optimize.milp (HiGHS)."),
            ("Backend API:", "FastAPI + Uvicorn with /analyze, /analyze-profile, /reoptimize & /health."),
            ("Frontend UI:", "React 19, Vite, @xyflow/react, elkjs, and responsive CSS grid."),
        ],
        font_size=11,
        space_after=8,
    )

    rx9 = MARGIN + dw + Inches(0.28)
    add_rect(s9, rx9, d_y, dw, d_h, fill_color=C_TEAL_SOFT, border_color=C_TEAL, border_pt=1.1)
    add_textbox(s9, rx9 + Inches(0.24), d_y + Inches(0.20), dw - Inches(0.48), Inches(0.32), text="Deployment & Hosting Economics", font_size=15, bold=True, color=C_INK)
    add_bullets(
        s9,
        rx9 + Inches(0.24),
        d_y + Inches(0.64),
        dw - Inches(0.48),
        d_h - Inches(0.80),
        [
            ("Docker Compose:", "Single-command local full stack (docker compose up --build at :8080)."),
            ("Google Cloud Run:", "Scale-to-zero container (Dockerfile.cloudrun) with free-tier CPU-only inference."),
            ("Vercel Demo Mode:", "Static frontend with pre-computed real snapshots + client-side PCKP fallback."),
            ("Local-First AI:", "Zero external LLM cost by default; optional Gemini 3.5 Flash Lite with PII stripping."),
        ],
        font_size=11,
        space_after=8,
    )
    add_footer(s9, 9)

    # =========================================================================
    # SLIDE 10 — Impact, Future Roadmap & Closing
    # =========================================================================
    s10 = prs.slides.add_slide(blank)
    set_slide_bg(s10, C_BG_ALT)
    add_header(
        s10,
        "09 · Impact & Future Roadmap",
        "Measurable Value Across Students, Placement Cells & Hiring Teams",
        "Built for immediate deployment today, with a clear path to institutional scale.",
    )

    # Left: 3 Impact Cards
    impacts = [
        ("For Students", "Replaces guesswork with a transparent, weekly upskilling plan, portfolio projects, and interview prep."),
        ("For Placement Cells", "Standardizes readiness diagnostics across cohorts and highlights exact skill gaps before campus drives."),
        ("For Hiring & L&D Teams", "Turns onboarding into role-specific, prerequisite-aware training that cuts redundant ramp-up time."),
    ]
    iw10 = Inches(5.75)
    ih10 = Inches(1.16)
    for idx, (ititle, idesc) in enumerate(impacts):
        iy = Inches(1.62) + idx * (ih10 + Inches(0.16))
        add_rect(s10, MARGIN, iy, iw10, ih10, fill_color=C_BG_WHITE, border_color=C_BORDER)
        add_rect(s10, MARGIN, iy, Inches(0.08), ih10, fill_color=C_TEAL, border_color=None, rounded=False)
        add_textbox(s10, MARGIN + Inches(0.24), iy + Inches(0.14), iw10 - Inches(0.42), Inches(0.28), text=ititle, font_size=13.5, bold=True, color=C_INK)
        add_textbox(s10, MARGIN + Inches(0.24), iy + Inches(0.46), iw10 - Inches(0.42), Inches(0.58), text=idesc, font_size=11, color=C_SLATE)

    # Right: Next-Horizon Roadmap
    rx10 = MARGIN + iw10 + Inches(0.30)
    rw10 = CONTENT_W - iw10 - Inches(0.30)
    add_rect(s10, rx10, Inches(1.62), rw10, Inches(3.80), fill_color=C_BG_WHITE, border_color=C_BORDER)
    add_textbox(s10, rx10 + Inches(0.24), Inches(1.80), rw10 - Inches(0.48), Inches(0.24), text="NEXT-HORIZON ROADMAP", font_size=10, bold=True, color=C_TEAL, font_name=FONT_MONO)
    add_bullets(
        s10,
        rx10 + Inches(0.24),
        Inches(2.16),
        rw10 - Inches(0.48),
        Inches(3.10),
        [
            ("O*NET / ESCO Scaling:", "Expand role taxonomy beyond 57 tech roles into full cross-industry occupation graphs."),
            ("Adaptive Micro-Quizzes:", "Validate self-reported skills with 3-question diagnostic checks before crediting."),
            ("ONNX / FastEmbed Runtime:", "Cut container memory footprint & inference latency by 3x for serverless bursts."),
            ("Multi-JD Cohort Analytics:", "Aggregate campus-wide skill heatmaps for university placement offices."),
        ],
        font_size=11,
        space_after=10,
    )

    # Bottom Closing Bar with Official Logo & Links
    close_y = Inches(5.64)
    add_rect(s10, MARGIN, close_y, CONTENT_W, Inches(1.12), fill_color=C_BG_WHITE, border_color=C_TEAL, border_pt=1.2)
    add_picture_fit(s10, logo_path, MARGIN + Inches(0.22), close_y + Inches(0.18), Inches(2.90), Inches(0.76), frame=False)
    add_textbox(
        s10,
        MARGIN + Inches(3.35),
        close_y + Inches(0.20),
        CONTENT_W - Inches(3.55),
        Inches(0.74),
        text=(
            "GitHub:  github.com/kirat11X/SkillForge-AI---AI-Adaptive-ONboarding-Engine\n"
            "Demo Video:  demo/skillforgeAI.mp4   ·   Interactive Demo:  Vercel Static Demo Mode (?demo=sample-gto-intern)"
        ),
        font_size=10.5,
        bold=True,
        color=C_SLATE,
        font_name=FONT_MONO,
        valign=MSO_ANCHOR.MIDDLE,
    )
    add_footer(s10, 10)

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    prs.save(str(OUT_PPTX))
    print(f"[PPTX] Saved {OUT_PPTX} ({len(prs.slides)} slides)")


if __name__ == "__main__":
    build_deck()
