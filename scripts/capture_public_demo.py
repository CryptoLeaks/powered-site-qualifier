"""Record public-interface evidence; synthetic cases only; no AI provider."""
import os,json,time
from pathlib import Path
from playwright.sync_api import sync_playwright
out=Path("demo-capture"); out.mkdir(exist_ok=True)
BASE="https://qualifier.cryptoleaks.agency"
REV="022bcc9f4e6c68533d40c9fa9e1ba688d1ed113a"
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("CHROME_BIN"),headless=True)
    c=browser.new_context(viewport={"width":1280,"height":800},record_video_dir=str(out),record_video_size={"width":1280,"height":800},device_scale_factor=1)
    page=c.new_page()
    assert c.request.get(BASE+"/health").json()["commit"]==REV
    t=time.monotonic(); marks=[]
    def mark(s):
        marks.append({"seconds":round(time.monotonic()-t,1),"shot":s}); print(marks[-1],flush=True)
    def wait_until(sec):
        page.wait_for_timeout(max(0, int((sec-(time.monotonic()-t))*1000)))
    def scroll(selector,block="start"):
        page.locator(selector).evaluate("(e,b)=>e.scrollIntoView({behavior:'instant',block:b})",block)
        page.wait_for_timeout(350)
    def snap(name):
        page.screenshot(path=str(out/(name+".png")))
    page.goto(BASE+"/",wait_until="domcontentloaded")
    mark("Live public home"); snap("01_live_home"); wait_until(7)
    page.get_by_role("link",name="Try the tool").click()
    page.get_by_role("button",name="Load Example Site").click()
    scroll("#tool")
    mark("Fictional ready input"); snap("02_ready_input"); wait_until(16)
    page.get_by_role("button",name="Run Qualification").click()
    page.wait_for_function("document.querySelector('#classification').textContent === 'READY'")
    scroll("#results"); mark("Live READY result"); snap("03_ready"); wait_until(27)
    page.get_by_role("button",name="Load Future-Power Scenario").click()
    scroll("#tool"); mark("Fictional future power input"); snap("04_future_input"); wait_until(36)
    page.get_by_role("button",name="Run Qualification").click()
    page.wait_for_function("document.querySelector('#classification').textContent === 'NEEDS DEVELOPMENT'")
    assert "Power is not explicitly available now" in page.locator("#blockers").inner_text()
    scroll("#results"); mark("Live future power blocked"); snap("05_future_result"); wait_until(45)
    scroll("#blockers","center"); mark("Evidence, blockers and questions"); snap("06_future_blockers"); wait_until(56)
    page.goto(BASE+"/agentic/",wait_until="domcontentloaded")
    page.wait_for_function("document.querySelector('#assistant-status').textContent.includes('Browser agent loaded')",timeout=20000)
    mark("Live workbench and reference browser runtime"); snap("07_workbench"); wait_until(64)
    page.get_by_role("button",name="Conflicting evidence").click()
    page.wait_for_function("document.querySelector('#demo-status').textContent.includes('NEAR READY')")
    scroll("#conflict-demo","center")
    mark("Live conflict: high score withheld READY"); snap("08_conflict"); wait_until(74)
    scroll("#assistant-heading","start"); mark("Browser assistant runtime and BYOK controls, unconnected"); snap("09_runtime"); wait_until(86)
    page.goto("https://raw.githubusercontent.com/CryptoLeaks/powered-site-qualifier/"+REV+"/evals/evaluation-result.json",wait_until="domcontentloaded")
    assert "LocalEvaluator.contains" in page.locator("body").inner_text()
    assert '"after_passes": 13' in page.locator("body").inner_text()
    mark("Committed genuine Future AGI local benchmark"); snap("10_benchmark"); wait_until(101)
    c.close(); browser.close()
    (out/"timings.json").write_text(json.dumps(marks,indent=2)+"\n")
    print("Recorded actual public live UI on "+REV,flush=True)
