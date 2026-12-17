"""End-to-end Playwright browser QA across 5 viewports, console/network checks, and screenshots."""

from __future__ import annotations

import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT_DIR = Path(__file__).resolve().parent.parent
SCREENSHOTS_DIR = ROOT_DIR / "docs" / "screenshots"
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)

VIEWPORTS = [
    ("desktop_1440x900", 1440, 900),
    ("laptop_1366x768", 1366, 768),
    ("tablet_land_1024x768", 1024, 768),
    ("tablet_port_768x1024", 768, 1024),
    ("mobile_390x844", 390, 844),
]

BASE_URL = "http://127.0.0.1:8012"


def wait_for_server(url: str, timeout: float = 25.0) -> None:
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=2) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.3)
    raise RuntimeError(f"Server did not become healthy at {url}")


def check_no_overflow(page, label: str) -> None:
    overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
    if overflow > 4:
        offenders = page.evaluate("""() => {
            const w = window.innerWidth;
            return Array.from(document.querySelectorAll('*'))
                .map(el => ({ tag: el.tagName, cls: String(el.className).slice(0, 60), right: Math.round(el.getBoundingClientRect().right), text: (el.textContent || '').slice(0, 40) }))
                .filter(x => x.right > w + 2)
                .slice(0, 8);
        }""")
        raise AssertionError(f"Horizontal overflow detected on {label}: {overflow}px -> {offenders}")


def run_qa() -> dict:
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8012"],
        cwd=str(ROOT_DIR),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    console_errors: list[str] = []
    failed_api: list[str] = []
    viewport_checks: list[dict] = []

    try:
        wait_for_server(BASE_URL)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)

            # 1. Multi-viewport responsive check on key public & staff routes
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
            page.on("pageerror", lambda err: console_errors.append(str(err)))
            page.on(
                "response",
                lambda res: failed_api.append(f"{res.status} {res.url}")
                if "/api/" in res.url and res.status >= 400
                else None,
            )

            # Citizen Homepage
            page.goto(f"{BASE_URL}/", wait_until="networkidle")
            page.wait_for_selector("text=Your city. Your voice.")
            page.screenshot(path=str(SCREENSHOTS_DIR / "01_citizen_home.png"), full_page=False)

            # 4-step Complaint Submission Wizard
            page.goto(f"{BASE_URL}/report", wait_until="networkidle")
            page.fill(
                "textarea",
                "There is a huge pothole near Dadar primary school causing scooters to skid since yesterday.",
            )
            page.wait_for_selector("text=Smart Routing Preview", timeout=8000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "02_report_step1_preview.png"))
            page.click("text=Continue to Location & Evidence")
            page.wait_for_selector("text=2. Location and evidence")
            page.click("text=Check Similar Issues")
            page.wait_for_selector("text=3. Similar complaint check")
            page.click("text=Continue with Separate Complaint")
            page.wait_for_selector("text=4. Review and submit")
            page.click("button:has-text('Submit Grievance')")
            page.wait_for_selector("text=Complaint Logged Successfully", timeout=10000)
            page.screenshot(path=str(SCREENSHOTS_DIR / "03_submission_receipt.png"))

            # Track Page
            page.goto(f"{BASE_URL}/track?id=GRV-2026-0001", wait_until="networkidle")
            page.wait_for_selector("text=Live Case Timeline")
            page.screenshot(path=str(SCREENSHOTS_DIR / "04_track_complaint.png"))

            # Community Issues
            page.goto(f"{BASE_URL}/community", wait_until="networkidle")
            page.wait_for_selector("text=Community Issues")

            # Sign in via Demo Admin Account
            page.goto(f"{BASE_URL}/login", wait_until="networkidle")
            page.click("button:has-text('admin@civicflow.demo')")
            page.wait_for_url("**/staff/dashboard", timeout=8000)
            page.wait_for_selector("text=Operations Dashboard")
            page.wait_for_timeout(600)
            page.screenshot(path=str(SCREENSHOTS_DIR / "05_staff_dashboard.png"))

            # Department Workspace (Table + Kanban)
            page.goto(f"{BASE_URL}/staff/complaints", wait_until="networkidle")
            page.wait_for_selector("text=Department Workspace")
            page.click("button:has-text('Kanban')")
            page.wait_for_selector("text=Newly Assigned")
            page.screenshot(path=str(SCREENSHOTS_DIR / "06_kanban_workspace.png"))

            # Manual Review 3-Panel
            page.goto(f"{BASE_URL}/staff/review", wait_until="networkidle")
            page.wait_for_selector("text=Manual Review Workspace")
            page.screenshot(path=str(SCREENSHOTS_DIR / "07_manual_review_3panel.png"))

            # ML Intelligence Lab (Threshold Simulator + Confusion Matrix)
            page.goto(f"{BASE_URL}/staff/ml-lab", wait_until="networkidle")
            page.wait_for_selector("text=Experimentation, Calibration & Evaluation Workspace")
            page.click("button:has-text('Threshold Simulator')")
            page.wait_for_selector("text=Interactive Threshold Simulator")
            page.screenshot(path=str(SCREENSHOTS_DIR / "08_ml_threshold_simulator.png"))
            page.click("button:has-text('Confusion Matrix')")
            page.wait_for_selector("text=Interactive 7×7 Confusion Matrix")
            page.screenshot(path=str(SCREENSHOTS_DIR / "09_ml_confusion_matrix.png"))

            # Geographic Insights (Mumbai Map)
            page.goto(f"{BASE_URL}/staff/geo", wait_until="networkidle")
            page.wait_for_selector("text=Mumbai Geographic Insights")
            page.wait_for_timeout(500)
            page.screenshot(path=str(SCREENSHOTS_DIR / "10_geospatial_mumbai.png"))

            # SLA & Demo Console + Dark Theme Check
            page.goto(f"{BASE_URL}/staff/settings", wait_until="networkidle")
            page.wait_for_selector("text=SLA Configuration & Demonstration Controls")
            page.click("button[aria-label='Toggle color theme']")
            page.wait_for_timeout(300)
            page.screenshot(path=str(SCREENSHOTS_DIR / "11_dark_mode_demo_console.png"))
            # Switch back to light for viewport checks
            page.click("button[aria-label='Toggle color theme']")

            # Check all 5 viewports for zero horizontal overflow
            for vp_name, w, h in VIEWPORTS:
                page.set_viewport_size({"width": w, "height": h})
                for route_path in ["/", "/report", "/track?id=GRV-2026-0001", "/staff/dashboard", "/staff/complaints"]:
                    page.goto(f"{BASE_URL}{route_path}", wait_until="networkidle")
                    page.wait_for_timeout(200)
                    check_no_overflow(page, f"{vp_name}:{route_path}")
                viewport_checks.append({"viewport": vp_name, "width": w, "height": h, "overflow": "pass"})

            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)

    # Filter expected offline tile warnings if any; keep real app/API errors
    real_console_errors = [e for e in console_errors if "tile.openstreetmap.org" not in e]
    summary = {
        "console_errors": real_console_errors,
        "failed_api_requests": failed_api,
        "viewport_checks": viewport_checks,
        "screenshots_captured": sorted(p.name for p in SCREENSHOTS_DIR.glob("*.png")),
    }
    print(json.dumps(summary, indent=2))
    assert not real_console_errors, f"Console errors: {real_console_errors}"
    assert not failed_api, f"Failed API calls: {failed_api}"
    return summary


if __name__ == "__main__":
    run_qa()
