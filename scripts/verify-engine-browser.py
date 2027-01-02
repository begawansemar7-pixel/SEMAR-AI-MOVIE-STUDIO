"""Optional real browser integration test: requires Playwright and Chromium; starts isolated services."""
import os,sys,tempfile,subprocess,time,secrets,shutil
from pathlib import Path
import httpx
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
(ROOT/".test-results").mkdir(exist_ok=True)
with tempfile.TemporaryDirectory(prefix="semar-browser-test-") as temp:
    tok=secrets.token_urlsafe(32)
    env={**os.environ,"PYTHONPATH":str(ROOT/"apps/engine"),"SEMAR_MODE":"local","SEMAR_DEV_TOKEN":tok,"SEMAR_DATA_DIR":temp,"MODEL_HUB_ENABLE_EXTERNAL":"0"}
    port=18741;base=f"http://127.0.0.1:{port}"
    api=subprocess.Popen([sys.executable,"-m","uvicorn","semar_engine.api:create_app","--factory","--host","127.0.0.1","--port",str(port)],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    worker=subprocess.Popen([sys.executable,"-m","semar_engine.worker"],env=env,cwd=ROOT,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        with httpx.Client(trust_env=False) as client:
            for i in range(50):
                try:
                    if client.get(base+"/api/v1/health").status_code==200:break
                except httpx.HTTPError:pass
                time.sleep(.2)
            else:raise RuntimeError("API startup failed")
        with sync_playwright() as p:
            chromium=shutil.which("chromium") or shutil.which("google-chrome")
            browser=p.chromium.launch(headless=True,executable_path=chromium,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":1000},accept_downloads=True)
            errors=[];page.on("pageerror",lambda exc:errors.append(str(exc)))
            page.on("dialog",lambda dialog:dialog.accept())
            page.goto(base+"/engine.html")
            page.wait_for_function("document.querySelector('#healthBadge').textContent.includes('API online')")
            page.fill("#token",tok);page.click("#connectButton")
            page.locator("#workspace").wait_for(state="visible")
            page.fill("#title","Original browser integration test")
            page.fill("#brief","An original guardian finds hope at a temple.")
            page.fill("#duration","4")
            page.locator("#projectForm button[type=submit]").click()
            page.wait_for_function("document.querySelector('#projectSelect').value !== ''")
            page.locator("#planForm button[type=submit]").click()
            page.wait_for_function("!document.querySelector('#approve').disabled",timeout=20000)
            page.click("#approve")
            page.wait_for_function("document.querySelector('#approvalBadge').textContent === 'Plan approved'")
            page.click("#demo")
            page.wait_for_function("!document.querySelector('#render').disabled")
            page.click("#render")
            page.locator("[data-preview]").wait_for(timeout=35000)
            with page.expect_download() as download:
                page.locator("[data-preview]").click()
            assert Path(download.value.path()).stat().st_size>1000
            page.locator("#video").wait_for(state="visible")
            page.wait_for_function("document.querySelector('#video').readyState >= 1")
            assert page.evaluate("document.querySelector('#video').videoWidth")==1280
            assert not errors,errors
            page.screenshot(path=str(ROOT/".test-results/engine-desktop.png"),full_page=True)
            page.set_viewport_size({"width":390,"height":844})
            page.screenshot(path=str(ROOT/".test-results/engine-mobile.png"),full_page=True)
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"),"Mobile horizontal overflow"
            page.click("#disconnect");assert page.locator("#workspace").is_hidden()
            browser.close()
        print("PASS browser: connect, project, plan, approve, demo media, real render, play/download, responsive mobile, disconnect.")
    finally:
        for proc in (worker,api):
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:proc.kill()
