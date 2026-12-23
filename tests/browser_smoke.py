"""Run separately with Playwright + a local Chromium. Uses no provider requests."""
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import urlopen
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8798"
env = os.environ | {"PYTHONDONTWRITEBYTECODE": "1", "XAGENT_REVIEW_COMMIT": "local-browser-smoke"}
with subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8798"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as srv:
    try:
        for _ in range(100):
            try:
                if urlopen(BASE + "/health", timeout=0.5).status == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            raise RuntimeError("Local API failed startup")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"), headless=True)
            context = browser.new_context(viewport={"width": 1280, "height": 900})
            context.route("**/*", lambda route: route.continue_() if route.request.url.startswith(BASE) else route.abort())
            page = context.new_page()
            page.goto(BASE + "/")
            page.get_by_role("button", name="Load Example Site").click()
            page.get_by_role("button", name="Run Qualification").click()
            page.wait_for_function("document.querySelector('#classification').textContent === 'READY'")
            page.screenshot(path="/tmp/qualifier-ready-smoke.png", full_page=True)
            page.get_by_role("button", name="Load Future-Power Scenario").click()
            page.get_by_role("button", name="Run Qualification").click()
            page.wait_for_function("document.querySelector('#classification').textContent === 'NEEDS DEVELOPMENT'")
            assert "Power is not explicitly available now" in page.locator("#blockers").inner_text()
            page.screenshot(path="/tmp/qualifier-future-smoke.png", full_page=True)
            page.route("**/v1/qualify", lambda route: route.fulfill(status=503, content_type="application/json", body='{"detail":"test unavailable"}'))
            page.get_by_role("button", name="Run Qualification").click()
            page.wait_for_function("document.querySelector('#form-status').classList.contains('error')")
            assert page.locator("#results").is_hidden()
            page.unroute("**/v1/qualify")
            page.goto(BASE + "/agentic/")
            page.get_by_role("button", name="Future-power trap").click()
            page.wait_for_function("document.querySelector('#demo-status').textContent.includes('NEEDS DEVELOPMENT')")
            page.get_by_role("button", name="Conflicting evidence").click()
            page.wait_for_function("document.querySelector('#demo-status').textContent.includes('NEAR READY')")
            page.wait_for_function("document.querySelector('#assistant-status').textContent.includes('Browser agent loaded')", timeout=20000)
            assert page.locator("#agent-app").is_visible()
            page.screenshot(path="/tmp/qualifier-agentic-smoke.png", full_page=True)
            page.route("**/v1/qualify", lambda route: route.fulfill(status=503, body="Unavailable"))
            page.get_by_role("button", name="Ready example").click()
            page.wait_for_function("document.querySelector('#demo-status').textContent.includes('unavailable')")
            assert "No current score" in page.locator("#demo-result").inner_text()
            browser.close()
        print("Browser smoke: actual UI ready/future, stale result cleared on outage, agentic runtime loaded, public conflict and outage handled")
        subprocess.run(["node", "--test", "tests/agentic_actions.test.mjs"], cwd=ROOT, check=True)
    finally:
        srv.terminate()
