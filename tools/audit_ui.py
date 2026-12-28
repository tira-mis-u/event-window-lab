"""Full UI audit of the lab: opens every window, checks for console errors,
left-over '[object Object]' / 'undefined' / 'NaN' text, cramped typography and
horizontal overflow. Saves one screenshot per window in tools/audit/.

Usage: python3 tools/audit_ui.py [--shot]
"""
import asyncio, json, sys
from playwright.async_api import async_playwright

URL = "http://localhost:8099/?start=0"
SHOT = "--shot" in sys.argv
OUT = "/home/user/lab/tools/audit"

WINDOWS = [
    ("Event Viewer", "openEventViewer()", ".ev-body", 2400),
    ("Dataset Explorer", "openExplorer()", ".exp-body", 1400),
    ("Missions", "openMissions()", ".missions", 2800),
    ("CLI Cheatsheet", "openCheatsheet()", ".cheat-body", 1500),
    ("PowerShell", "openTerminal('ps')", ".term.ps", 900),
    ("bash shell", "openTerminal('bash')", ".term.bash", 900),
    ("Readme", "openReadme()", ".wbody", 900),
]

BAD = ["[object Object]", "undefined", "NaN", "[object Promise]"]

# window -> {selector: minimum acceptable font-size (px)}
FONT_MIN = {
    "Event Viewer": {".lv-row": 11.5, ".lv-th": 11.5},
    "Missions": {".q-text": 12.5, ".q-input": 12.0, ".m-intro": 12.0, ".mission>header h3": 12.5},
    "CLI Cheatsheet": {".cheat-cmd": 12.5, ".cheat-note": 11.5, ".cheat-sub": 12.0,
                       ".cheat-tab": 12.0, ".cheat-gh": 14.0},
}


async def main():
    fails, warns = [], []
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        errs = []
        pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type in ("error",) else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(1200)
        ver = await pg.evaluate("fetch('/api/version').then(r=>r.json())")
        print("server version:", ver)

        for name, call, sel, wait in WINDOWS:
            before = len(errs)
            await pg.evaluate(call)
            await pg.wait_for_timeout(wait)
            ok = await pg.evaluate("!!document.querySelector(%s)" % json.dumps(sel))
            if not ok:
                fails.append(f"{name}: selector {sel} not found")
            txt = await pg.evaluate("(document.querySelector(%s)||{}).innerText||''" % json.dumps(sel))
            for bad in BAD:
                if bad in txt:
                    fails.append(f"{name}: text contains {bad}")
            if len(errs) > before:
                fails.append(f"{name}: console errors -> {errs[before:]}")
            print(f"  {name:<16} ok={ok}  text={len(txt)} chars")
            for sel, minimum in FONT_MIN.get(name, {}).items():
                size = await pg.evaluate("""(sel)=>{const e=document.querySelector(sel);
                    return e?parseFloat(getComputedStyle(e).fontSize):null;}""", sel)
                if size is None:
                    fails.append(f"typography: {name} {sel} not found")
                elif size < minimum:
                    fails.append(f"typography: {name} {sel} is {size}px (< {minimum}px)")
            if SHOT:
                import os
                os.makedirs(OUT, exist_ok=True)
                await pg.screenshot(path=f"{OUT}/{name.replace(' ', '_')}.png")
            # close it again so the next window is not hidden behind it
            await pg.evaluate("""(()=>{const ids=['ev','exp','missions','cheat','ps','bash','readme'];
                ids.forEach(i=>{try{WM.close(i)}catch(e){}})})()""")
            await pg.wait_for_timeout(250)

        # ---- Event Viewer deep checks ----
        await pg.evaluate("openEventViewer()")
        await pg.wait_for_timeout(2400)
        rows = await pg.evaluate("document.querySelectorAll('.lv-row').length")
        if rows < 100:
            fails.append(f"Event Viewer: only {rows} rows rendered")
        # preview pane shows the full message of the selected event
        await pg.click(".lv-row")
        await pg.wait_for_timeout(400)
        pv = await pg.evaluate("(document.querySelector('.pv-msg')||{}).innerText||''")
        if len(pv) < 20:
            fails.append("Event Viewer: preview message empty after selecting a row")
        for sel, minimum in ((".pv-msg", 12.0), (".pv-k", 11.0)):
            size = await pg.evaluate("""(sel)=>{const e=document.querySelector(sel);
                return e?parseFloat(getComputedStyle(e).fontSize):null;}""", sel)
            if size is None or size < minimum:
                fails.append(f"typography: preview {sel} is {size}px (< {minimum}px)")
        fields = await pg.evaluate("document.querySelectorAll('.pv-f').length")
        if fields < 8:
            fails.append(f"Event Viewer: preview shows {fields} fields (expected >= 8)")
        # properties dialog: General + Details + XML
        await pg.dblclick(".lv-row")
        await pg.wait_for_timeout(700)
        tabs = await pg.evaluate("document.querySelectorAll('.dialog .tabs .tab').length")
        if tabs != 2:
            fails.append("Event Properties: expected General + Details tabs")
        grid = await pg.evaluate("document.querySelectorAll('.props-grid .pg-row').length")
        if grid < 10:
            fails.append(f"Event Properties: {grid} fields (expected >= 10)")
        await pg.locator(".dialog .tabs .tab").nth(1).click()
        await pg.wait_for_timeout(300)
        ftree = await pg.evaluate("document.querySelectorAll('.dialog .ftree .frow').length")
        if ftree < 8:
            fails.append(f"Event Properties: friendly view has {ftree} rows")
        await pg.locator(".dialog .props-radio .radio").nth(1).click()
        await pg.wait_for_timeout(300)
        xml = await pg.evaluate("(document.querySelector('.dialog .xmlview')||{}).textContent||''")
        if "<Event" not in xml or "</EventData>" not in xml:
            fails.append("Event Properties: XML view incomplete")
        # previous/next work
        first_id = await pg.evaluate("(document.querySelector('.props-msg')||{}).textContent")
        await pg.locator(".dialog .dfoot .btn").nth(2).click()
        await pg.wait_for_timeout(400)
        second_id = await pg.evaluate("(document.querySelector('.props-msg')||{}).textContent")
        rid_a = await pg.evaluate("(document.querySelectorAll('.props-grid .pg-row'))[10].innerText")
        if first_id == second_id:
            fails.append("Event Properties: Next did not move to another event")
        await pg.locator(".dialog .dfoot .btn.primary").click()
        await pg.wait_for_timeout(300)
        # sorting
        for idx, label in ((3, "Event ID"), (0, "Level")):
            await pg.locator(".lv-th").nth(idx).click()
            await pg.wait_for_timeout(1000)
            if not await pg.evaluate("document.querySelectorAll('.lv-th.sorted').length"):
                fails.append(f"sorting: header {label} not marked as sorted")
            await pg.locator(".lv-th").nth(idx).click()
            await pg.wait_for_timeout(900)
        # filter dialog applies and clears
        await pg.locator(".menu").nth(1).click()
        await pg.locator(".menu.open .dropdown .item", has_text="Filter Current Log").click()
        await pg.wait_for_timeout(500)
        if not await pg.evaluate("!!document.querySelector('.fdlg #eids')"):
            fails.append("Filter dialog: filter fields missing")
        await pg.fill(".dialog #eids", "1116")
        await pg.locator(".dialog .dfoot .btn.primary").click()
        await pg.wait_for_timeout(1200)
        st = await pg.evaluate("document.querySelector('.ev-statusbar').innerText")
        if "1116" not in st:
            fails.append(f"Filter: status bar does not show the filter ({st[:80]})")
        # preview pane toggle from the View menu
        await pg.locator(".menu").nth(2).click()
        await pg.locator(".menu.open .dropdown .item", has_text="Preview pane").click()
        await pg.wait_for_timeout(300)
        hidden = await pg.evaluate("getComputedStyle(document.querySelector('.ev-preview')).display")
        if hidden != "none":
            fails.append("View > Preview pane did not hide the pane")
        await pg.locator(".menu").nth(2).click()
        await pg.locator(".menu.open .dropdown .item", has_text="Preview pane").click()
        await pg.wait_for_timeout(300)
        # keyboard navigation
        await pg.click(".lv-row")
        await pg.keyboard.press("ArrowDown")
        await pg.wait_for_timeout(300)
        sel_rows = await pg.evaluate("document.querySelectorAll('.lv-row.sel').length")
        if sel_rows != 1:
            fails.append(f"keyboard: {sel_rows} selected rows after ArrowDown")

        # ---- answer reveal latency ----
        await pg.evaluate("WM.close('ev')")
        await pg.evaluate("openMissions()")
        await pg.wait_for_timeout(2600)
        t0 = await pg.evaluate("performance.now()")
        await pg.locator(".mission.open .q-link").nth(0).click()
        await pg.wait_for_selector(".mission.open .q-ans.show", timeout=6000)
        t1 = await pg.evaluate("performance.now()")
        first_ms = round(t1 - t0)
        if first_ms > 400:
            fails.append(f"reveal: first answer took {first_ms} ms")
        await pg.wait_for_timeout(1200)
        t2 = await pg.evaluate("performance.now()")
        await pg.locator(".mission.open .q-link").nth(1).click()
        await pg.wait_for_selector(".mission.open .q-item:nth-child(2) .q-ans.show", timeout=6000)
        t3 = await pg.evaluate("performance.now()")
        second_ms = round(t3 - t2)
        if second_ms > 250:
            fails.append(f"reveal: cached answer took {second_ms} ms")
        print(f"  reveal latency: first {first_ms} ms, cached {second_ms} ms")

        # ---- horizontal overflow on main panels ----
        overflow = await pg.evaluate("""(()=>{
            const out=[];
            document.querySelectorAll('.cheat-body,.m-list,.lv-rows,.pv-body,.exp-list,.wbody').forEach(e=>{
              if (e.scrollWidth > e.clientWidth + 4) out.push(e.className+':'+e.scrollWidth+'>'+e.clientWidth);
            });
            return out;})()""")
        for o in overflow:
            warns.append("overflow: " + o)

        if errs:
            fails.append(f"console: {errs[:6]}")
        await b.close()

    print("\n--- warnings ---")
    for w in warns or ["none"]:
        print("  " + w)
    print("\n--- failures ---")
    for f in fails or ["none"]:
        print("  " + f)
    print("\nRESULT:", "PASS" if not fails else f"FAIL ({len(fails)})")
    sys.exit(1 if fails else 0)


asyncio.run(main())
