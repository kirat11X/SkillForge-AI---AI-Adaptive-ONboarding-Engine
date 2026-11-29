#!/usr/bin/env python3
"""Automated 1080p hackathon submission video builder for SkillForge AI.

Generates synchronized Edge-TTS voiceovers, SRT subtitles, dark-theme intro/outro
cards, live 1080p Playwright captures of the running SkillForge AI web app, and
a polished, loudnorm-mixed MP4 at ``demo/skillforge_submission.mp4``.
"""

from __future__ import annotations

import asyncio
import json
import math
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import edge_tts
from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
DEMO_DIR = ROOT / "demo"
AUDIO_DIR = DEMO_DIR / "audio"
CARDS_DIR = DEMO_DIR / "cards"
RAW_VIDEO_DIR = DEMO_DIR / "raw_video"
CLIPS_DIR = DEMO_DIR / "clips"

FRONTEND_URL = "http://127.0.0.1:5173"
BACKEND_URL = "http://127.0.0.1:8000"
RESUME_PATH = ROOT / "pipeline" / "main_Resume-2.pdf"
JD_PATH = ROOT / "tests" / "corpus" / "jds" / "ml_engineer_jd.txt"
BGM_PATH = DEMO_DIR / "bgm.mp3"

VOICE = "en-US-AndrewNeural"
VOICE_RATE = "+5%"
SCENE_PAD_SEC = 0.5

FINAL_MP4 = DEMO_DIR / "skillforge_submission.mp4"
FINAL_SRT = DEMO_DIR / "skillforge_submission.srt"


@dataclass(frozen=True)
class SceneSpec:
    scene_id: str
    title: str
    narration: str


SCENES: list[SceneSpec] = [
    SceneSpec(
        scene_id="scene_01",
        title="Intro Card",
        narration=(
            "Meet SkillForge AI — an explainable career development and adaptive onboarding engine "
            "built for the UnsaidTalks challenge, turning career confusion into a structured, transparent upskilling path."
        ),
    ),
    SceneSpec(
        scene_id="scene_02",
        title="Onboarding & Input",
        narration=(
            "SkillForge AI supports both resume-based analysis and a Quick Student Profile tab for learners without a resume. "
            "Here, we upload a candidate resume, paste a Machine Learning Engineer job description, and run the eight-module pipeline in under two seconds."
        ),
    ),
    SceneSpec(
        scene_id="scene_03",
        title="Diagnosis, Prerequisites & Roles",
        narration=(
            "The dashboard immediately surfaces an executive career diagnosis, top O*NET-aligned role matches, and verified implied prerequisites. "
            "Candidates can even uncheck an inferred prerequisite and click Recalculate for live deterministic re-scoring."
        ),
    ),
    SceneSpec(
        scene_id="scene_04",
        title="Skill Gaps & Inspector Drawer",
        narration=(
            "Scrolling to the editorial skill tables, clicking any skill opens the Skill Inspector Drawer, "
            "revealing direct versus adjusted gap scores, exact resume evidence snippets, and curated learning resources."
        ),
    ),
    SceneSpec(
        scene_id="scene_05",
        title="PCKP Budget Optimizer & Interactive DAG",
        narration=(
            "Users can switch between Target JD and Top Role tracks, then drag the Study Budget slider from forty to eighty hours "
            "to trigger a live SciPy HiGHS MILP re-optimization in milliseconds, paired with an interactive layered prerequisite DAG."
        ),
    ),
    SceneSpec(
        scene_id="scene_06",
        title="Timeline, Projects, Progress & Prep",
        narration=(
            "Below the graph, SkillForge generates a week-by-week schedule, practical portfolio projects that update the persistent progress tracker, "
            "gap-targeted interview prep questions, and a full How We Scored This explainability trace."
        ),
    ),
    SceneSpec(
        scene_id="scene_07",
        title="Outro Card",
        narration=(
            "Powered by dual keyword and MiniLM embeddings, NetworkX DAGs, SciPy MILP, FastAPI, and React 19, "
            "SkillForge AI is ready locally, in Docker, and on Vercel Demo Mode."
        ),
    ),
]


def run_cmd(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def detect_h264_encoder_args(crf: str = "20", bitrate: str = "4500k") -> list[str]:
    proc = run_cmd(["ffmpeg", "-hide_banner", "-encoders"])
    if "libx264" in proc.stdout:
        return ["-c:v", "libx264", "-crf", crf, "-preset", "medium"]
    return ["-c:v", "libopenh264", "-b:v", bitrate]


def probe_duration(media_path: Path) -> float:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(media_path),
        ]
    )
    return float(proc.stdout.strip())


def format_srt_ts(seconds: float) -> str:
    ms_total = max(0, int(round(seconds * 1000)))
    hours = ms_total // 3_600_000
    rem = ms_total % 3_600_000
    minutes = rem // 60_000
    rem %= 60_000
    secs = rem // 1000
    ms = rem % 1000
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"


def split_caption_chunks(text: str, max_chars: int = 78) -> list[str]:
    words = text.split()
    chunks: list[str] = []
    cur: list[str] = []
    for word in words:
        candidate = " ".join(cur + [word])
        if cur and len(candidate) > max_chars:
            chunks.append(" ".join(cur))
            cur = [word]
        else:
            cur.append(word)
    if cur:
        chunks.append(" ".join(cur))
    return chunks


async def generate_tts_audio() -> dict[str, float]:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    durations: dict[str, float] = {}
    for scene in SCENES:
        out_mp3 = AUDIO_DIR / f"{scene.scene_id}.mp3"
        if not out_mp3.exists():
            communicate = edge_tts.Communicate(scene.narration, VOICE, rate=VOICE_RATE)
            await communicate.save(str(out_mp3))
        dur = probe_duration(out_mp3)
        durations[scene.scene_id] = dur
        print(f"[TTS] {scene.scene_id} ({scene.title}): {dur:.2f}s -> {out_mp3.name}")
    return durations


def write_srt(durations: dict[str, float]) -> None:
    lines: list[str] = []
    idx = 1
    cursor = 0.0
    for scene in SCENES:
        audio_dur = durations[scene.scene_id]
        slot_dur = audio_dur + SCENE_PAD_SEC
        chunks = split_caption_chunks(scene.narration, max_chars=74)
        total_chars = sum(len(c) for c in chunks) or 1
        t_cur = cursor
        for c_i, chunk in enumerate(chunks):
            frac = len(chunk) / total_chars
            c_dur = audio_dur * frac if c_i < len(chunks) - 1 else (cursor + audio_dur - t_cur)
            start_ts = format_srt_ts(t_cur)
            end_ts = format_srt_ts(t_cur + max(0.4, c_dur))
            lines.extend([str(idx), f"{start_ts} --> {end_ts}", chunk, ""])
            idx += 1
            t_cur += c_dur
        cursor += slot_dur
    FINAL_SRT.write_text("\n".join(lines), encoding="utf-8")
    print(f"[SRT] Wrote {FINAL_SRT} ({idx - 1} cues, total {cursor:.2f}s)")


def render_title_card_png(html: str, out_png: Path) -> None:
    CARDS_DIR.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1920, "height": 1080})
        page.set_content(html, wait_until="load")
        page.screenshot(path=str(out_png))
        browser.close()


def build_intro_outro_clips(durations: dict[str, float]) -> tuple[Path, Path]:
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    intro_html = """<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1920px; height: 1080px; overflow: hidden;
    background: radial-gradient(circle at 20% 20%, rgba(15, 118, 110, 0.28), transparent 45%),
                radial-gradient(circle at 80% 75%, rgba(77, 203, 255, 0.16), transparent 50%),
                #0A0A0B;
    color: #F4F4F5;
    font-family: Inter, "DejaVu Sans", system-ui, sans-serif;
    display: flex; align-items: center; justify-content: center; padding-bottom: 90px;
  }
  .card {
    width: 1460px; padding: 84px 96px;
    border-radius: 32px;
    border: 1px solid rgba(15, 118, 110, 0.55);
    background: rgba(16, 18, 24, 0.88);
    box-shadow: 0 32px 90px rgba(0, 0, 0, 0.65);
  }
  .pill {
    display: inline-block; padding: 10px 22px; border-radius: 999px;
    border: 1px solid rgba(15, 118, 110, 0.8);
    background: rgba(15, 118, 110, 0.18);
    color: #5EEAD4; font-size: 22px; font-weight: 700; letter-spacing: 0.08em;
    text-transform: uppercase; margin-bottom: 34px;
  }
  h1 {
    font-size: 86px; font-weight: 800; letter-spacing: -0.03em; line-height: 1.05;
    margin-bottom: 28px;
    background: linear-gradient(120deg, #F4F4F5 30%, #5EEAD4 70%, #38BDF8);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  }
  p {
    font-size: 34px; line-height: 1.45; color: #D4D4D8; max-width: 1180px; margin-bottom: 48px;
  }
  .grid {
    display: grid; grid-template-columns: repeat(3, 1fr); gap: 24px;
  }
  .feat {
    padding: 24px 28px; border-radius: 18px;
    background: rgba(255, 255, 255, 0.035);
    border: 1px solid rgba(255, 255, 255, 0.09);
  }
  .feat strong { display: block; font-size: 24px; color: #5EEAD4; margin-bottom: 8px; }
  .feat span { font-size: 20px; color: #A1A1AA; line-height: 1.4; }
</style>
</head>
<body>
  <div class="card">
    <div class="pill">UnsaidTalks Hackathon Submission</div>
    <h1>SkillForge AI</h1>
    <p>AI-Powered Career Development &amp; Adaptive Onboarding Engine — turning resumes, job descriptions, and student profiles into explainable, budget-optimized learning paths.</p>
    <div class="grid">
      <div class="feat"><strong>Hybrid Skill Intelligence</strong><span>Keyword + MiniLM semantic matching with implied prerequisite verification</span></div>
      <div class="feat"><strong>Exact PCKP MILP Solver</strong><span>Sub-50 ms SciPy HiGHS optimization over NetworkX dependency DAGs</span></div>
      <div class="feat"><strong>End-to-End Career Prep</strong><span>Weekly schedules, 36 portfolio projects, progress tracking &amp; interview prep</span></div>
    </div>
  </div>
</body>
</html>"""

    outro_html = """<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    width: 1920px; height: 1080px; overflow: hidden;
    background: radial-gradient(circle at 75% 25%, rgba(15, 118, 110, 0.30), transparent 48%),
                radial-gradient(circle at 25% 80%, rgba(56, 189, 248, 0.16), transparent 48%),
                #0A0A0B;
    color: #F4F4F5;
    font-family: Inter, "DejaVu Sans", system-ui, sans-serif;
    display: flex; align-items: center; justify-content: center; padding-bottom: 90px;
  }
  .card {
    width: 1460px; padding: 80px 96px;
    border-radius: 32px;
    border: 1px solid rgba(15, 118, 110, 0.55);
    background: rgba(16, 18, 24, 0.90);
    box-shadow: 0 32px 90px rgba(0, 0, 0, 0.65);
  }
  .pill {
    display: inline-block; padding: 10px 22px; border-radius: 999px;
    border: 1px solid rgba(15, 118, 110, 0.8);
    background: rgba(15, 118, 110, 0.18);
    color: #5EEAD4; font-size: 22px; font-weight: 700; letter-spacing: 0.08em;
    text-transform: uppercase; margin-bottom: 30px;
  }
  h1 { font-size: 68px; font-weight: 800; letter-spacing: -0.02em; margin-bottom: 24px; }
  .stack {
    display: flex; flex-wrap: wrap; gap: 16px; margin-bottom: 44px;
  }
  .tag {
    padding: 14px 24px; border-radius: 14px; font-size: 24px; font-weight: 600;
    background: rgba(255, 255, 255, 0.05); border: 1px solid rgba(255, 255, 255, 0.12);
    color: #E4E4E7;
  }
  .links {
    display: grid; grid-template-columns: 1fr 1fr; gap: 24px;
  }
  .link-box {
    padding: 28px 32px; border-radius: 18px;
    background: rgba(15, 118, 110, 0.12);
    border: 1px solid rgba(15, 118, 110, 0.45);
  }
  .link-box span { display: block; font-size: 20px; color: #5EEAD4; text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 8px; }
  .link-box strong { font-size: 26px; color: #F4F4F5; word-break: break-all; }
</style>
</head>
<body>
  <div class="card">
    <div class="pill">Built for Explainable Career Intelligence</div>
    <h1>SkillForge AI — Tech Stack &amp; Deployment</h1>
    <div class="stack">
      <div class="tag">all-MiniLM-L6-v2 Embeddings</div>
      <div class="tag">NetworkX DAG</div>
      <div class="tag">SciPy HiGHS MILP (PCKP)</div>
      <div class="tag">FastAPI + Python</div>
      <div class="tag">React 19 + Vite</div>
      <div class="tag">React Flow + ELKjs</div>
      <div class="tag">Docker + Vercel Demo Mode</div>
    </div>
    <div class="links">
      <div class="link-box">
        <span>GitHub Repository</span>
        <strong>github.com/kirat11X/SkillForge-AI---AI-Adaptive-ONboarding-Engine</strong>
      </div>
      <div class="link-box">
        <span>Deployment</span>
        <strong>Docker Compose · Cloud Run · Vercel Static Demo</strong>
      </div>
    </div>
  </div>
</body>
</html>"""

    intro_png = CARDS_DIR / "intro.png"
    outro_png = CARDS_DIR / "outro.png"
    render_title_card_png(intro_html, intro_png)
    render_title_card_png(outro_html, outro_png)

    intro_mp4 = CLIPS_DIR / "scene_01.mp4"
    outro_mp4 = CLIPS_DIR / "scene_07.mp4"
    for png, mp4, sid in [(intro_png, intro_mp4, "scene_01"), (outro_png, outro_mp4, "scene_07")]:
        dur = durations[sid] + SCENE_PAD_SEC
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-loop",
                "1",
                "-i",
                str(png),
                "-t",
                f"{dur:.3f}",
                "-vf",
                "scale=1920:1080,fps=30,format=yuv420p",
                *detect_h264_encoder_args(crf="18", bitrate="6000k"),
                str(mp4),
            ]
        )
    return intro_mp4, outro_mp4


def smooth_scroll_to(page: Page, selector: str, pause: float = 0.8) -> None:
    loc = page.locator(selector).first
    loc.wait_for(state="visible", timeout=15000)
    page.evaluate(
        """(el) => {
            el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }""",
        loc.element_handle(),
    )
    time.sleep(pause)


def pace_until(start_t: float, target_dur: float) -> None:
    remaining = target_dur - (time.monotonic() - start_t)
    if remaining > 0:
        time.sleep(remaining)


def record_live_scenes(durations: dict[str, float]) -> dict[str, tuple[float, float]]:
    if RAW_VIDEO_DIR.exists():
        shutil.rmtree(RAW_VIDEO_DIR)
    RAW_VIDEO_DIR.mkdir(parents=True, exist_ok=True)

    jd_text = JD_PATH.read_text(encoding="utf-8").strip()
    timestamps: dict[str, tuple[float, float]] = {}

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1920, "height": 1080},
            record_video_dir=str(RAW_VIDEO_DIR),
            record_video_size={"width": 1920, "height": 1080},
        )
        page = context.new_page()
        video_t0 = time.monotonic()

        page.goto(FRONTEND_URL, wait_until="networkidle")
        time.sleep(0.6)

        # --- Scene 2: Onboarding & Input ---
        s2_start = time.monotonic() - video_t0
        s2_target = durations["scene_02"] + SCENE_PAD_SEC
        s2_t = time.monotonic()

        # Briefly show Quick Student Profile tab, then switch back to Upload Resume
        profile_tab = page.get_by_role("tab", name="Quick Student Profile")
        if profile_tab.count() > 0:
            profile_tab.click()
            time.sleep(1.5)
            page.get_by_role("tab", name="Upload Resume").click()
            time.sleep(0.8)

        # Upload resume PDF
        file_inputs = page.locator('input[type="file"]')
        file_inputs.nth(0).set_input_files(str(RESUME_PATH))
        time.sleep(0.8)

        # Paste JD text
        jd_area = page.get_by_label("Job description text")
        jd_area.fill(jd_text)
        time.sleep(0.8)

        # Click Analyze
        analyze_btn = page.get_by_role("button", name="Generate insight dashboard from uploaded resume")
        analyze_btn.click()

        # Wait for dashboard results to appear
        page.locator("section.results").wait_for(state="visible", timeout=60000)
        time.sleep(0.6)
        pace_until(s2_t, s2_target)
        s2_end = time.monotonic() - video_t0
        timestamps["scene_02"] = (s2_start, s2_end)
        print(f"[REC] scene_02: {s2_start:.2f}s -> {s2_end:.2f}s (target {s2_target:.2f}s)")

        # --- Scene 3: Diagnosis, Verified Prerequisites & Roles ---
        s3_start = time.monotonic() - video_t0
        s3_target = durations["scene_03"] + SCENE_PAD_SEC
        s3_t = time.monotonic()

        smooth_scroll_to(page, "section.results", pause=1.0)
        time.sleep(2.0)

        # Scroll to Verified Prerequisites if present, uncheck one and click Recalculate
        recalc_btn = page.get_by_role("button", name="Recalculate")
        if recalc_btn.count() > 0:
            smooth_scroll_to(page, 'button:has-text("Recalculate")', pause=0.8)
            prereq_checkbox = page.locator('.prereq-pill input[type="checkbox"]').first
            if prereq_checkbox.count() > 0:
                prereq_checkbox.click()
                time.sleep(0.8)
                recalc_btn.click()
                page.wait_for_timeout(1500)
        # Scroll to Recommended Roles
        if page.locator(".role-card").count() > 0:
            smooth_scroll_to(page, ".role-card", pause=1.0)

        pace_until(s3_t, s3_target)
        s3_end = time.monotonic() - video_t0
        timestamps["scene_03"] = (s3_start, s3_end)
        print(f"[REC] scene_03: {s3_start:.2f}s -> {s3_end:.2f}s (target {s3_target:.2f}s)")

        # --- Scene 4: Skill Gaps & Inspector Drawer ---
        s4_start = time.monotonic() - video_t0
        s4_target = durations["scene_04"] + SCENE_PAD_SEC
        s4_t = time.monotonic()

        smooth_scroll_to(page, ".skill-row", pause=1.0)
        time.sleep(1.5)
        first_skill = page.locator(".skill-row").first
        first_skill.click()
        drawer = page.locator('[role="dialog"]')
        drawer.wait_for(state="visible", timeout=10000)
        time.sleep(5.5)

        # Scroll inside drawer if needed, then close it
        page.keyboard.press("Escape")
        time.sleep(0.6)
        if drawer.is_visible():
            close_btn = drawer.locator("button").first
            close_btn.click()
            time.sleep(0.6)

        pace_until(s4_t, s4_target)
        s4_end = time.monotonic() - video_t0
        timestamps["scene_04"] = (s4_start, s4_end)
        print(f"[REC] scene_04: {s4_start:.2f}s -> {s4_end:.2f}s (target {s4_target:.2f}s)")

        # --- Scene 5: PCKP Study-Budget Optimizer & Interactive DAG ---
        s5_start = time.monotonic() - video_t0
        s5_target = durations["scene_05"] + SCENE_PAD_SEC
        s5_t = time.monotonic()

        smooth_scroll_to(page, "#study-budget-slider", pause=0.8)
        track_tabs = page.locator(".track-tab")
        if track_tabs.count() > 1:
            track_tabs.nth(1).click()
            time.sleep(1.5)
            track_tabs.nth(0).click()
            time.sleep(1.2)

        # Adjust Study Budget slider: 40 -> 80
        slider = page.locator("#study-budget-slider")
        for val in ["40", "60", "80"]:
            slider.fill(val)
            slider.dispatch_event("change")
            time.sleep(1.3)

        # Scroll to Interactive Layered DAG
        dag_panel = page.locator(".react-flow")
        if dag_panel.count() > 0:
            smooth_scroll_to(page, ".react-flow", pause=1.2)
            nodes = page.locator(".react-flow__node")
            if nodes.count() > 0:
                nodes.first.click()
                time.sleep(2.5)
                page.keyboard.press("Escape")
                time.sleep(0.5)
                if page.locator('[role="dialog"]').is_visible():
                    page.locator('[role="dialog"] button').first.click()

        pace_until(s5_t, s5_target)
        s5_end = time.monotonic() - video_t0
        timestamps["scene_05"] = (s5_start, s5_end)
        print(f"[REC] scene_05: {s5_start:.2f}s -> {s5_end:.2f}s (target {s5_target:.2f}s)")

        # --- Scene 6: Weekly Timeline, Portfolio Projects, Progress & Interview Prep ---
        s6_start = time.monotonic() - video_t0
        s6_target = durations["scene_06"] + SCENE_PAD_SEC
        s6_t = time.monotonic()

        if page.locator(".weekly-timeline-panel, table").count() > 0:
            smooth_scroll_to(page, ".weekly-timeline-panel, table", pause=1.2)
            time.sleep(2.0)

        if page.locator(".projects-panel").count() > 0:
            smooth_scroll_to(page, ".projects-panel", pause=1.0)
            proj_cb = page.locator('.projects-panel input[type="checkbox"]').first
            if proj_cb.count() > 0:
                proj_cb.click()
                time.sleep(1.5)

        if page.locator(".interview-prep-panel").count() > 0:
            smooth_scroll_to(page, ".interview-prep-panel", pause=1.0)
            time.sleep(2.2)

        reasoning = page.locator('summary:has-text("How We Scored This"), .reasoning-panel')
        if reasoning.count() > 0:
            smooth_scroll_to(page, 'summary:has-text("How We Scored This"), .reasoning-panel', pause=1.0)
            summary_btn = page.locator('summary:has-text("How We Scored This")').first
            if summary_btn.count() > 0:
                summary_btn.click()
                time.sleep(1.5)

        pace_until(s6_t, s6_target)
        s6_end = time.monotonic() - video_t0
        timestamps["scene_06"] = (s6_start, s6_end)
        print(f"[REC] scene_06: {s6_start:.2f}s -> {s6_end:.2f}s (target {s6_target:.2f}s)")

        video_path = Path(page.video.path())
        context.close()
        browser.close()

    # Slice and time-match scenes 2..6 from the recorded webm
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)
    for sid, (t_start, t_end) in timestamps.items():
        actual_dur = max(0.5, t_end - t_start)
        target_dur = durations[sid] + SCENE_PAD_SEC
        pts_factor = target_dur / actual_dur
        out_clip = CLIPS_DIR / f"{sid}.mp4"
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{t_start:.3f}",
                "-t",
                f"{actual_dur:.3f}",
                "-i",
                str(video_path),
                "-vf",
                f"setpts={pts_factor:.6f}*PTS,scale=1920:1080,fps=30,format=yuv420p",
                "-an",
                *detect_h264_encoder_args(crf="18", bitrate="6000k"),
                str(out_clip),
            ]
        )
    return timestamps


def mix_audio_and_assemble(durations: dict[str, float]) -> None:
    # 1. Pad each narration clip to audio_dur + SCENE_PAD_SEC with 25ms fade-in/out
    padded_wavs: list[Path] = []
    for scene in SCENES:
        src_mp3 = AUDIO_DIR / f"{scene.scene_id}.mp3"
        aud_dur = durations[scene.scene_id]
        target_dur = aud_dur + SCENE_PAD_SEC
        out_wav = AUDIO_DIR / f"{scene.scene_id}_padded.wav"
        fade_out_start = max(0.0, aud_dur - 0.025)
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(src_mp3),
                "-af",
                (
                    f"afade=t=in:st=0:d=0.025,"
                    f"afade=t=out:st={fade_out_start:.3f}:d=0.025,"
                    f"apad=whole_dur={target_dur:.3f}"
                ),
                "-ar",
                "48000",
                "-ac",
                "2",
                str(out_wav),
            ]
        )
        padded_wavs.append(out_wav)

    # 2. Concat narration wavs
    concat_audio_list = AUDIO_DIR / "concat_audio.txt"
    concat_audio_list.write_text(
        "\n".join(f"file '{w.resolve()}'" for w in padded_wavs),
        encoding="utf-8",
    )
    narration_raw = AUDIO_DIR / "narration_full.wav"
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_audio_list),
            "-c",
            "copy",
            str(narration_raw),
        ]
    )

    narration_norm = AUDIO_DIR / "narration_norm.wav"
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(narration_raw),
            "-af",
            "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-ar",
            "48000",
            "-ac",
            "2",
            str(narration_norm),
        ]
    )

    total_dur = probe_duration(narration_norm)

    # 3. Prepare subtle ambient BGM (user-provided demo/bgm.mp3 or synthesized warm pad)
    mixed_audio = AUDIO_DIR / "final_audio.m4a"
    if BGM_PATH.exists():
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(narration_norm),
                "-stream_loop",
                "-1",
                "-i",
                str(BGM_PATH),
                "-t",
                f"{total_dur:.3f}",
                "-filter_complex",
                "[1:a]volume=0.06,afade=t=in:st=0:d=1.5,afade=t=out:st="
                f"{max(0.0, total_dur - 2.0):.3f}:d=2.0[bgm];"
                "[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=2[out]",
                "-map",
                "[out]",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(mixed_audio),
            ]
        )
    else:
        # Synthesize a gentle, low-volume warm ambient pad (D2 + A2 + F#3 + E4)
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(narration_norm),
                "-f",
                "lavfi",
                "-t",
                f"{total_dur:.3f}",
                "-i",
                "aevalsrc=0.18*sin(2*PI*73.42*t)+0.14*sin(2*PI*110.0*t)+0.10*sin(2*PI*185.0*t)+0.06*sin(2*PI*329.63*t):s=48000",
                "-filter_complex",
                "[1:a]lowpass=f=360,volume=0.055,afade=t=in:st=0:d=1.5,afade=t=out:st="
                f"{max(0.0, total_dur - 2.0):.3f}:d=2.0[pad];"
                "[0:a][pad]amix=inputs=2:duration=first:dropout_transition=2[out]",
                "-map",
                "[out]",
                "-c:a",
                "aac",
                "-b:a",
                "192k",
                str(mixed_audio),
            ]
        )

    # 4. Concat video clips
    concat_video_list = CLIPS_DIR / "concat_video.txt"
    concat_video_list.write_text(
        "\n".join(f"file '{(CLIPS_DIR / f'{s.scene_id}.mp4').resolve()}'" for s in SCENES),
        encoding="utf-8",
    )
    video_raw = CLIPS_DIR / "video_concat.mp4"
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_video_list),
            "-c",
            "copy",
            str(video_raw),
        ]
    )

    # 5. Burn subtitles + mux audio -> demo/skillforge_submission.mp4
    srt_escaped = str(FINAL_SRT.resolve()).replace("\\", "\\\\").replace(":", "\\:")
    sub_style = (
        "FontName=DejaVu Sans,FontSize=12,PrimaryColour=&H00F4F4F5,"
        "BackColour=&HA80A0A0B,BorderStyle=4,Outline=0,Shadow=0,MarginV=18"
    )
    run_cmd(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(video_raw),
            "-i",
            str(mixed_audio),
            "-vf",
            f"subtitles='{srt_escaped}':force_style='{sub_style}'",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            *detect_h264_encoder_args(crf="20", bitrate="4500k"),
            "-pix_fmt",
            "yuv420p",
            "-r",
            "30",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-movflags",
            "+faststart",
            "-shortest",
            str(FINAL_MP4),
        ]
    )
    print(f"[DONE] Exported {FINAL_MP4}")


def verify_and_extract_previews() -> None:
    proc = run_cmd(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate",
            "-of",
            "json",
            str(FINAL_MP4),
        ]
    )
    info = json.loads(proc.stdout)
    dur = float(info["format"]["duration"])
    size_mb = int(info["format"]["size"]) / (1024 * 1024)
    print(f"[VERIFY] {FINAL_MP4} | duration={dur:.2f}s | size={size_mb:.2f} MB")
    for s in info["streams"]:
        print(f"  stream: {s}")

    for i, frac in enumerate([0.04, 0.22, 0.45, 0.68, 0.94], start=1):
        ts = dur * frac
        out_png = DEMO_DIR / f"preview_0{i}.png"
        run_cmd(
            [
                "ffmpeg",
                "-y",
                "-ss",
                f"{ts:.2f}",
                "-i",
                str(FINAL_MP4),
                "-frames:v",
                "1",
                str(out_png),
            ]
        )
        print(f"[PREVIEW] {out_png} @ {ts:.2f}s")


def main() -> int:
    DEMO_DIR.mkdir(parents=True, exist_ok=True)
    durations = asyncio.run(generate_tts_audio())
    write_srt(durations)
    build_intro_outro_clips(durations)
    if not all((CLIPS_DIR / f"scene_0{i}.mp4").exists() for i in range(2, 7)) or "--rerecord" in sys.argv:
        record_live_scenes(durations)
    mix_audio_and_assemble(durations)
    verify_and_extract_previews()
    return 0


if __name__ == "__main__":
    sys.exit(main())
