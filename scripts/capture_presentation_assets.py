#!/usr/bin/env python3
"""Capture light-mode SkillForge AI logo PNG and 2x retina live UI screenshots."""

from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "docs" / "assets"
FRONTEND_URL = "http://127.0.0.1:5173"
RESUME_PATH = ROOT / "pipeline" / "main_Resume-2.pdf"
JD_PATH = ROOT / "tests" / "corpus" / "jds" / "ml_engineer_jd.txt"


def export_light_logo(out_png: Path) -> None:
    html = """<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { background: transparent; display: inline-block; }
  .lockup {
    display: inline-flex;
    align-items: center;
    gap: 18px;
    padding: 14px 22px;
    background: transparent;
    font-family: Inter, "DejaVu Sans", system-ui, sans-serif;
  }
  .wordmark {
    font-size: 56px;
    font-weight: 800;
    letter-spacing: -0.03em;
    color: #0F172A;
    line-height: 1;
  }
  .wordmark .ai {
    color: #0F766E;
    margin-left: 8px;
  }
</style>
</head>
<body>
  <div class="lockup" id="logo">
    <svg viewBox="0 0 48 48" width="60" height="60" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="brandSparkGrad" x1="0%" y1="100%" x2="100%" y2="0%">
          <stop offset="0%" stop-color="#0F766E" />
          <stop offset="45%" stop-color="#0D9488" />
          <stop offset="100%" stop-color="#2563EB" />
        </linearGradient>
        <linearGradient id="brandSparkAccent" x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stop-color="#14B8A6" />
          <stop offset="100%" stop-color="#0F766E" />
        </linearGradient>
      </defs>
      <path
        d="M24 3 C24 14.5 14.5 24 3 24 C14.5 24 24 33.5 24 45 C24 33.5 33.5 24 45 24 C33.5 24 24 14.5 24 3 Z"
        fill="url(#brandSparkGrad)"
      />
      <path
        d="M24 3 C24 14.5 14.5 24 24 24 C24 24 33.5 24 45 24 C33.5 24 24 14.5 24 3 Z"
        fill="url(#brandSparkAccent)"
        opacity="0.65"
      />
      <circle cx="24" cy="24" r="3.8" fill="#FFFFFF" />
    </svg>
    <div class="wordmark">SkillForge<span class="ai">AI</span></div>
  </div>
</body>
</html>"""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 800, "height": 200}, device_scale_factor=2)
        page.set_content(html, wait_until="load")
        page.locator("#logo").screenshot(path=str(out_png), omit_background=True)
        browser.close()
    print(f"[LOGO] Exported {out_png}")


def capture_live_screenshots() -> None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    export_light_logo(ASSETS_DIR / "skillforge_logo_light.png")

    jd_text = JD_PATH.read_text(encoding="utf-8").strip()

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            device_scale_factor=2,
        )
        page = context.new_page()
        page.goto(FRONTEND_URL, wait_until="networkidle")
        time.sleep(0.8)

        # 1. Onboarding screen (with file selected & JD filled for rich visual)
        page.locator('input[type="file"]').nth(0).set_input_files(str(RESUME_PATH))
        page.get_by_label("Job description text").fill(jd_text)
        time.sleep(0.4)
        page.evaluate("window.scrollTo(0, 0)")
        time.sleep(0.3)
        page.screenshot(path=str(ASSETS_DIR / "01_onboarding.png"))
        print("[SHOT] 01_onboarding.png")

        # Run live analysis
        page.get_by_role("button", name="Generate insight dashboard from uploaded resume").click()
        page.locator("section.results").wait_for(state="visible", timeout=60000)
        time.sleep(1.0)

        # 2. Overview, Verified Prerequisites, Recommended Roles & Skill Gaps
        # Scroll to AI Career Advisor / Prerequisites / Best-Fit Roles
        advisor = page.locator(".advisor-summary-panel").first
        if advisor.count() > 0:
            advisor.scroll_into_view_if_needed()
            time.sleep(0.5)
        else:
            page.locator("section.results").scroll_into_view_if_needed()
            time.sleep(0.5)
        page.screenshot(path=str(ASSETS_DIR / "02_overview_gaps.png"))
        print("[SHOT] 02_overview_gaps.png")

        # 3. Track Switcher, Study Budget Slider & Interactive Layered DAG
        dag = page.locator(".react-flow").first
        if dag.count() > 0:
            # Scroll to budget bar / DAG area so both slider/header and DAG are visible
            slider = page.locator("#study-budget-slider").first
            if slider.count() > 0:
                slider.fill("60")
                slider.dispatch_event("change")
                time.sleep(1.2)
            page.evaluate(
                """(el) => {
                    const rect = el.getBoundingClientRect();
                    window.scrollTo({ top: window.scrollY + rect.top - 140, behavior: 'instant' });
                }""",
                dag.element_handle(),
            )
            time.sleep(1.2)
        page.screenshot(path=str(ASSETS_DIR / "03_dag_optimizer.png"))
        print("[SHOT] 03_dag_optimizer.png")

        # 4. Roadmap Recommendations, Budget Optimizer & Learning Resources
        roadmap_hdr = page.locator('h3:has-text("Roadmap Recommendations")').first
        if roadmap_hdr.count() > 0:
            page.evaluate(
                """(el) => {
                    const rect = el.getBoundingClientRect();
                    window.scrollTo({ top: window.scrollY + rect.top - 90, behavior: 'instant' });
                }""",
                roadmap_hdr.element_handle(),
            )
            time.sleep(0.8)
        page.screenshot(path=str(ASSETS_DIR / "04_growth_prep.png"))
        print("[SHOT] 04_growth_prep.png")

        context.close()
        browser.close()


if __name__ == "__main__":
    capture_live_screenshots()
