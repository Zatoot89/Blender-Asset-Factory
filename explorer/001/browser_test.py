"""Real Chromium smoke and route regression; runs offline file://."""
import json, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright

out=Path(sys.argv[1]).resolve()
qa=out/"qa"
qa.mkdir(exist_ok=True)
report={"tests":[],"errors":[],"screenshots":[]}
def check(name,value):
    report["tests"].append({"name":name,"passed":bool(value)})
    assert value,name
def capture(page,name):
    page.wait_for_timeout(250)
    path=qa/(name+".png")
    page.screenshot(path=str(path))
    report["screenshots"].append(path.name)

try:
    with sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True,args=[
            "--use-angle=swiftshader","--enable-unsafe-swiftshader",
            "--disable-dev-shm-usage"
        ])
        context=browser.new_context(viewport={"width":1280,"height":800},device_scale_factor=1,offline=True)
        page=context.new_page()
        page.on("pageerror",lambda e:report["errors"].append(str(e)))
        page.on("console",lambda m:report["errors"].append(m.text) if m.type=="error" else None)
        page.goto((out/"WHO_DID_IT_Explorer.html").as_uri()+"?qa=1",wait_until="domcontentloaded",timeout=60000)
        page.wait_for_function("window.__qa || document.getElementById('loadStatus').textContent.startsWith('Unable')",timeout=90000)
        check("Offline WebGL2 startup",page.evaluate("!!window.__qa"))
        check("Exact triangle count",page.evaluate("__qa.stats().triangles===29678"))
        check("Start enabled",page.locator("#start").is_enabled())
        capture(page,"00_title")
        page.locator("#start").click()
        page.evaluate("__qa.enter()")
        page.wait_for_function("__qa.stats().frames>0")
        p0=page.evaluate("__qa.stats().position")
        page.keyboard.down("KeyW")
        page.wait_for_timeout(500)
        page.keyboard.up("KeyW")
        p1=page.evaluate("__qa.stats().position")
        check("Real keyboard movement",p1["y"]>p0["y"]+.05)
        page.keyboard.down("ArrowRight")
        frames0=page.evaluate("__qa.stats().frames")
        page.wait_for_timeout(500)
        page.keyboard.up("ArrowRight")
        check("Keyboard rotation renders new frame",page.evaluate("__qa.stats().frames")>frames0)
        page.evaluate("__qa.reset()")
        # These waypoints are authored walkable positions, not teleportation.
        for label,x,y,z,yaw,pitch in [
            ("01_foyer",0,-4.5,0,0,.12),
            ("02_crime_scene",-8,-1.65,0,-1.15,0),
            ("03_dining_hall",8.0,2.0,0,1.4,0),
            ("04_conservatory",12.2,9.0,0,0,.12),
            ("05_pantry",8.0,-4.8,0,2.1,0),
            ("06_upper_balcony",-5.25,2.4,4.7,1.4,-.15),
            ("07_master_suite",-8.1,.85,4.7,-1.55,0),
        ]:
            ok=page.evaluate("([x,y,z])=>__qa.routeTo(x,y,z)",[x,y,z])
            check("Walk to "+label,ok)
            page.evaluate("([a,b])=>__qa.look(a,b)",[yaw,pitch])
            capture(page,label)
            check("No GL error "+label,page.evaluate("__qa.stats().glError===0"))
        for i in range(7):
            check("Reach visible clue "+str(i+1),page.evaluate("i=>__qa.seekClue(i)",i))
            page.wait_for_timeout(180)
            page.keyboard.press("KeyE")
            check("Inspect clue "+str(i+1),page.evaluate("__qa.stats().found")==i+1)
            if i in (0,6):capture(page,"clue_"+str(i+1))
        check("All seven recovered",page.locator("#counter").inner_text()=="7 / 7")
        page.keyboard.press("Tab")
        check("Case file opens",page.locator("#notebook").is_visible())
        check("All seven entries recorded",page.locator("#entries .entry").count()==7 and "7 of 7" in page.locator("#noteCount").inner_text())
        capture(page,"08_case_file")
        page.locator("#reset").click()
        check("Reset clears evidence",page.evaluate("__qa.stats().found===0"))
        check("No browser errors",not report["errors"])
        report["stats"]=page.evaluate("__qa.stats()")
        browser.close()
    report["status"]="passed"
except BaseException as exc:
    report["status"]="failed"
    report["failure"]=str(exc)
    raise
finally:
    (qa/"browser_validation.json").write_text(json.dumps(report,indent=2))
