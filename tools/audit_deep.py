"""Deep audit — finds layout/logic/UX bugs across the whole lab UI.

Run: python3 tools/audit_deep.py [--shot]
Exit code 0 = no failures. Every check prints PASS/FAIL with the measured value.
"""
import asyncio, json, sys, time
from playwright.async_api import async_playwright

URL = "http://localhost:8099/?start=0"
SHOT = "--shot" in sys.argv
OUT = "/home/user/lab/tools/audit"

fails, warns = [], []


def check(name, ok, detail=""):
    print(("  PASS " if ok else "  FAIL ") + name + (f"   [{detail}]" if detail else ""))
    if not ok:
        fails.append(f"{name}  {detail}")


def info(name, detail):
    print(f"  ---- {name}: {detail}")
    warns.append(f"{name}: {detail}")


async def boxes(pg, sel):
    return await pg.evaluate("""(sel)=>[...document.querySelectorAll(sel)].map(e=>{
        const r=e.getBoundingClientRect();
        return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height),
                cls:e.className, txt:(e.innerText||'').slice(0,40)};})""", sel)


async def menu_click(pg, menu, item):
    """Open a menubar menu and click an item by (partial) text."""
    ok = await pg.evaluate("""(menu)=>{const m=[...document.querySelectorAll('.menu')]
        .find(x=>x.querySelector('.dropdown') && x.childNodes.length &&
                 (x.firstChild.textContent||'').trim()===menu);
        if(!m) return false; m.click(); return true;}""", menu)
    if not ok:
        return False
    await pg.wait_for_timeout(250)
    return await pg.evaluate("""(t)=>{const it=[...document.querySelectorAll('.menu.open .dropdown .item')]
        .find(x=>x.textContent.includes(t));
        if(!it) return false; it.click(); return true;}""", item)


async def close_all(pg):
    await pg.evaluate("""(()=>{['ev','exp','missions','cheat','ps','bash','readme'].forEach(i=>{
        try{WM.close(i)}catch(e){}})})()""")
    await pg.wait_for_timeout(200)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        ctx = await b.new_context(viewport={"width": 1440, "height": 900})
        pg = await ctx.new_page()
        errs = []
        pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(1600)

        # ---------------------------------------------------------------- A. taskbar
        print("\n[A] Taskbar layout")
        await close_all(pg)
        for call in ["openExplorer()", "openTerminal('bash')", "openMissions()", "openCheatsheet()",
                     "openTerminal('ps')", "openReadme()", "openEventViewer()"]:
            await pg.evaluate(call)
            await pg.wait_for_timeout(350)
        await pg.wait_for_timeout(1200)
        tb = (await boxes(pg, "#taskbar"))[0]
        items = await boxes(pg, ".tb-app")
        check("7 taskbar items", len(items) == 7, str(len(items)))
        ys = sorted({i["y"] for i in items})
        check("taskbar items on one row", len(ys) == 1, f"y={ys}")
        inside = all(i["y"] >= tb["y"] - 1 and i["y"] + i["h"] <= tb["y"] + tb["h"] + 1 for i in items)
        check("items inside taskbar box", inside,
              f"tb={tb['y']}..{tb['y']+tb['h']} items={[(i['y'], i['y']+i['h']) for i in items][:3]}")
        right = max(i["x"] + i["w"] for i in items)
        tray_x = (await boxes(pg, ".tb-tray"))[0]["x"]
        check("items do not overlap tray", right <= tray_x + 1, f"items right={right} tray left={tray_x}")
        check("exactly one active item", sum(1 for i in items if "active" in i["cls"]) == 1,
              str([i["cls"] for i in items]))
        if SHOT:
            await pg.screenshot(path=f"{OUT}/taskbar_7win.png")

        # minimize / restore / taskbar click semantics
        await pg.evaluate("WM.minimize('missions')")
        await pg.wait_for_timeout(300)
        act = [i["txt"] for i in await boxes(pg, ".tb-app.active")]
        check("minimized window loses active state", "Lab Missions" not in " ".join(act), str(act))
        disp = await pg.evaluate("getComputedStyle(WM.get('missions').el).display")
        check("minimized window hidden", disp == "none", disp)
        await pg.click(".tb-app:has-text('Lab Missions')")
        await pg.wait_for_timeout(400)
        disp = await pg.evaluate("getComputedStyle(WM.get('missions').el).display")
        act = [i["txt"] for i in await boxes(pg, ".tb-app.active")]
        check("click taskbar restores window", disp != "none" and "Missions" in " ".join(act), f"{disp} {act}")
        # clicking the already-active item must minimize it
        await pg.click(".tb-app:has-text('Lab Missions')")
        await pg.wait_for_timeout(350)
        disp = await pg.evaluate("getComputedStyle(WM.get('missions').el).display")
        check("click active item minimizes", disp == "none", disp)
        await pg.evaluate("WM.focus('missions')")
        await pg.wait_for_timeout(200)

        # ---------------------------------------------------------------- B. windows
        print("\n[B] Window manager")
        wins = await boxes(pg, ".win")
        vw, vh = 1440, 900
        bad = [w for w in wins if w["x"] < -2 or w["y"] < -2 or w["x"] + w["w"] > vw + 2 or w["y"] + w["h"] > vh - 40]
        # minimized windows report 0x0 — ignore those
        bad = [w for w in bad if w["w"] > 0]
        check("all windows inside viewport / above taskbar", not bad, str(bad[:2]))
        # maximize + restore
        await pg.evaluate("""(()=>{const r=WM.get('ps'); r.el.querySelector('.wbtn.maxb').click();})()""")
        await pg.wait_for_timeout(400)
        mx = (await boxes(pg, ".win >>> nth=0")) if False else None
        geom = await pg.evaluate("""(()=>{const r=WM.get('ps').el.getBoundingClientRect();
            return {x:r.x,y:r.y,w:r.width,h:r.height};})()""")
        check("maximize fills viewport above taskbar",
              geom["w"] >= 1430 and geom["h"] >= 850 and geom["y"] <= 2, json.dumps(geom))
        await pg.evaluate("""(()=>{const r=WM.get('ps'); r.el.querySelector('.wbtn.maxb').click();})()""")
        await pg.wait_for_timeout(400)
        geom2 = await pg.evaluate("""(()=>{const r=WM.get('ps').el.getBoundingClientRect();
            return {w:Math.round(r.width),h:Math.round(r.height)};})()""")
        check("restore returns to previous size", geom2["w"] < 900, json.dumps(geom2))
        # double-click titlebar maximizes (Windows behaviour)
        await pg.evaluate("""(()=>{const r=WM.get('ps'); const ev=new MouseEvent('dblclick',{bubbles:true});
            r.el.querySelector('.titlebar').dispatchEvent(ev);})()""")
        await pg.wait_for_timeout(350)
        maximized = await pg.evaluate("WM.get('ps').el.classList.contains('max')")
        check("double-click titlebar maximizes", maximized, str(maximized))
        if maximized:
            await pg.evaluate("""(()=>{const r=WM.get('ps'); r.el.querySelector('.wbtn.maxb').click();})()""")
        await pg.wait_for_timeout(300)
        # drag far below/right must keep the titlebar reachable
        await pg.evaluate("""(()=>{const r=WM.get('ps'); r.el.style.left='300px'; r.el.style.top='200px';})()""")
        tb0 = await pg.evaluate("""(()=>{const t=WM.get('ps').el.querySelector('.titlebar').getBoundingClientRect();
            return {x:t.x+40,y:t.y+8};})()""")
        await pg.mouse.move(tb0["x"], tb0["y"])
        await pg.mouse.down()
        await pg.mouse.move(tb0["x"] + 50, 4000, steps=6)
        await pg.mouse.up()
        await pg.wait_for_timeout(250)
        top = await pg.evaluate("WM.get('ps').el.getBoundingClientRect().top")
        check("drag clamps titlebar above taskbar", top >= 0 and top <= 900 - 40 - 24, f"top={round(top)}")
        # close removes taskbar entry
        n_before = len(await boxes(pg, ".tb-app"))
        await pg.evaluate("WM.close('ps')")
        await pg.wait_for_timeout(300)
        n_after = len(await boxes(pg, ".tb-app"))
        check("close removes taskbar item", n_after == n_before - 1, f"{n_before}->{n_after}")
        # singleton windows
        await pg.evaluate("openExplorer(); openExplorer();")
        await pg.wait_for_timeout(400)
        cnt = await pg.evaluate("document.querySelectorAll('.win').length")
        check("no duplicate window on double open", cnt <= 7, str(cnt))

        # viewport shrink must keep windows usable
        await pg.set_viewport_size({"width": 1000, "height": 700})
        await pg.wait_for_timeout(500)
        off = await pg.evaluate("""(()=>[...document.querySelectorAll('.win')].map(e=>{
            const r=e.getBoundingClientRect(); return {x:Math.round(r.x),w:Math.round(r.width),
            over:Math.round(r.x+r.width-1000)};}).filter(o=>o.w>0 && o.over>2))()""")
        check("viewport shrink keeps windows on screen", not off, str(off[:3]))
        await pg.set_viewport_size({"width": 1440, "height": 900})
        await pg.wait_for_timeout(400)

        # ---------------------------------------------------------------- C. keyboard
        print("\n[C] Keyboard isolation")
        await close_all(pg)
        await pg.evaluate("openMissions()")
        await pg.wait_for_timeout(2500)
        await pg.click(".mission.open .q-input")
        await pg.wait_for_timeout(200)
        await pg.keyboard.press("Control+f")
        await pg.wait_for_timeout(500)
        dlg = await pg.evaluate("document.querySelectorAll('.dialog').length")
        check("Ctrl+F in an input does not open EV filter", dlg == 0, f"dialogs={dlg}")
        if dlg:
            await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")
        typed = await pg.evaluate("document.activeElement && document.activeElement.className")
        check("focus stays in the answer input", "q-input" in (typed or ""), str(typed))
        await pg.keyboard.press("Control+a")
        await pg.keyboard.type("12")
        val = await pg.evaluate("document.querySelector('.mission.open .q-input').value")
        check("typing works in the input", val.endswith("12"), val)
        # arrow keys must move the caret, not the EV list
        await pg.keyboard.press("ArrowLeft")
        caret = await pg.evaluate("document.activeElement.selectionStart")
        check("ArrowLeft moves caret", caret == 1, str(caret))
        await close_all(pg)
        await pg.keyboard.press("Control+f")
        await pg.wait_for_timeout(300)
        check("Ctrl+F with EV closed does nothing", await pg.evaluate("document.querySelectorAll('.dialog').length") == 0)

        # ---------------------------------------------------------------- D. Event Viewer
        print("\n[D] Event Viewer logic")
        await pg.evaluate("openEventViewer()")
        await pg.wait_for_timeout(2600)
        # exclude-ids filter must keep the counter truthful
        await pg.evaluate("""(()=>{const m=[...document.querySelectorAll('.menu')].find(x=>x.textContent.trim().startsWith('Action'));m.click();})()""")
        await pg.wait_for_timeout(200)
        await pg.evaluate("""[...document.querySelectorAll('.menu.open .dropdown .item')]
            .find(x=>x.textContent.includes('Filter Current Log')).click()""")
        await pg.wait_for_timeout(400)
        await pg.fill(".dialog #exeids", "1116")
        await pg.locator(".dialog .dfoot .btn.primary").click()
        await pg.wait_for_timeout(1500)
        stat = await pg.inner_text(".ev-statusbar")
        rows_ids = await pg.evaluate("""[...document.querySelectorAll('.lv-row')]
            .slice(0,120).map(r=>r.children[3].innerText)""")
        check("excluded Event ID absent from rows", "1116" not in rows_ids, str(rows_ids[:5]))
        check("status bar reflects exclude filter", "Exclude" in stat, stat[:70])
        # CSV export must contain every matching event, not only the loaded page
        total = await pg.evaluate(r"""(()=>{const t=document.querySelector('.ev-statusbar').innerText;
            const m=t.match(/Number of events:\s*(\d+)/); return m?+m[1]:0;})()""")
        try:
            async with pg.expect_download(timeout=20000) as dl:
                opened = await menu_click(pg, "File", "Save All Events")
            check("CSV menu item reachable", opened, str(opened))
            path = await (await dl.value).path()
            rows = len(open(path, encoding="utf-8", errors="replace").read().splitlines()) - 1
            # total includes events removed by the client-side "Exclude Event IDs" filter,
            # so allow a small tolerance but require clearly more than one server page (400).
            check("CSV exports ALL matching events (not just loaded page)",
                  rows > 400 and rows >= total * 0.97, f"rows={rows} total={total}")
        except Exception as e:
            check("CSV export works", False, str(e)[:120])
        # find-next behaviour (must not permanently filter the list)
        await menu_click(pg, "Action", "Find")
        await pg.wait_for_timeout(400)
        needle = "the"
        await pg.fill(".dialog #q", needle)
        await pg.locator(".dialog .dfoot .btn.primary").click()
        await pg.wait_for_timeout(1500)
        sel = await pg.evaluate("(document.querySelector('.lv-row.sel')||{}).innerText||''")
        rows_n = await pg.evaluate("document.querySelectorAll('.lv-row').length")
        info("find result", f"rows={rows_n} selected={sel[:50]!r}")
        pv = await pg.evaluate("""(()=>{const r=document.querySelector('.lv-row.sel');
            const m=document.querySelector('.pv-msg'); return r&&m?m.innerText.toLowerCase():'';})()""")
        check("Find selects a matching row (no permanent filter needed)", needle in pv, pv[:60])

        total_after = await pg.evaluate("""(()=>{const t=document.querySelector('.ev-statusbar').innerText;
            const m=t.match(/Number of events:\\s*(\\d+)/); return m?+m[1]:0;})()""")
        check("Find does not filter the list (event count unchanged)", total_after == total,
              f"{total} -> {total_after}")
        prev_idx = await pg.evaluate("""(()=>{const r=document.querySelector('.lv-row.sel');
            return r? [...r.parentNode.children].indexOf(r) : -1;})()""")
        prev_pv = await pg.evaluate("(document.querySelector('.pv-msg')||{}).innerText||''")
        await pg.keyboard.press("F3")
        await pg.wait_for_timeout(900)
        idx2 = await pg.evaluate("""(()=>{const r=document.querySelector('.lv-row.sel');
            return r? [...r.parentNode.children].indexOf(r) : -1;})()""")
        pv2 = await pg.evaluate("(document.querySelector('.pv-msg')||{}).innerText||''")
        check("F3 = Find Next moves to another match",
              idx2 > prev_idx or (idx2 >= 0 and pv2 != prev_pv), f"idx {prev_idx} -> {idx2}")
        await pg.keyboard.press("Escape")
        await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")

        # ---------------------------------------------------------------- E. Missions perf
        print("\n[E] Missions")
        await close_all(pg)
        await pg.evaluate("openMissions()")
        await pg.wait_for_timeout(2600)
        await pg.evaluate("window.confirm = () => true")
        t0 = time.time()
        await pg.evaluate("""(()=>{[...document.querySelectorAll('.m-filter .btn')]
            .find(b=>b.textContent.includes('Mở tất cả')).click();})()""")
        await pg.wait_for_timeout(1500)
        n_bodies = await pg.evaluate("document.querySelectorAll('.mission .q-text').length")
        dt = round((time.time() - t0) * 1000)
        info("open-all cost", f"{dt} ms, {n_bodies} questions in DOM")
        check("open-all does not blow up the DOM", n_bodies < 2000, f"{n_bodies} nodes")
        # score persistence
        await pg.evaluate("""(()=>{const i=document.querySelector('.mission.open .q-input');
            i.value='2'; i.dispatchEvent(new Event('input'));
            [...document.querySelectorAll('.mission.open .btn')].find(b=>b.textContent.trim()==='Kiểm tra').click();})()""")
        await pg.wait_for_timeout(1200)
        sc = await pg.inner_text(".m-score-num")
        info("score after correct answer", sc)
        await pg.reload(wait_until="networkidle")
        await pg.wait_for_timeout(2200)
        await pg.evaluate("openMissions()")
        await pg.wait_for_timeout(2200)
        sc2 = await pg.inner_text(".m-score-num")
        check("score survives reload", sc2.split("/")[0] != "0", sc2)

        # ---------------------------------------------------------------- F. Explorer / case
        print("\n[F] Explorer")
        await close_all(pg)
        await pg.evaluate("openExplorer()")
        await pg.wait_for_timeout(1200)
        await pg.fill("#fsearch", "mimikatz")
        await pg.wait_for_timeout(400)
        n_files = await pg.evaluate("document.querySelectorAll('.exp-file').length")
        check("file search filters list", 0 < n_files < 20, str(n_files))
        await pg.click(".exp-file")
        await pg.wait_for_timeout(400)
        side_txt = await pg.inner_text(".exp-side")
        check("side panel shows metadata", "SHA256" in side_txt.upper() or "sha256" in side_txt.lower(), side_txt[:60])
        add = await pg.evaluate("""(()=>{const b=[...document.querySelectorAll('.btn')].find(x=>/Thêm vào vụ/i.test(x.textContent));
            if(!b) return 'no-button'; b.click(); return 'ok';})()""")
        await pg.wait_for_timeout(400)
        case_txt = await pg.inner_text("#case-ind")
        check("add-to-case updates the tray", add == 'ok' and 'đang mở 1 log' in case_txt, f"{add} {case_txt}")

        # ---------------------------------------------------------------- G. Cheatsheet run
        print("\n[G] Cheatsheet")
        await close_all(pg)
        await pg.evaluate("openCheatsheet()")
        await pg.wait_for_timeout(1200)
        await pg.locator(".cheat-card .cheat-run").nth(0).click()
        await pg.wait_for_timeout(2500)
        out = await pg.evaluate("(document.querySelector('.term.bash .term-scroll')||{}).innerText||''")
        check("run button executes in bash terminal", "EventID" in out or "Timestamp" in out, out[-80:].replace("\n", " "))

        # ---------------------------------------------------------------- H. Terminal state
        print("\n[H] Terminals")
        await close_all(pg)
        await pg.evaluate("openTerminal('bash'); openTerminal('ps');")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("""(async()=>{await Terminals.bash.run('echo one'); })()""")
        await pg.wait_for_timeout(900)
        await pg.evaluate("""(async()=>{await Terminals.ps.run('Write-Output two'); })()""")
        await pg.wait_for_timeout(900)
        b_out = await pg.evaluate("document.querySelector('.term.bash .term-scroll').innerText")
        p_out = await pg.evaluate("document.querySelector('.term.ps .term-scroll').innerText")
        check("shells keep separate output", "one" in b_out and "one" not in p_out, f"bash={len(b_out)} ps={len(p_out)}")
        # clear must actually clear
        await pg.evaluate("""(async()=>{await Terminals.bash.run('clear'); })()""")
        await pg.wait_for_timeout(800)
        b_out2 = await pg.evaluate("document.querySelector('.term.bash .term-scroll').innerText")
        check("clear empties the screen", len(b_out2) < 60, b_out2.replace("\n", " ")[:50])

        # ---------------------------------------------------------------- I. responsive
        print("\n[I] Responsive 1024x700")
        await pg.set_viewport_size({"width": 1024, "height": 700})
        await pg.reload(wait_until="networkidle")
        await pg.wait_for_timeout(2600)
        icons = await boxes(pg, ".dicon")
        last = icons[-1] if icons else None
        check("desktop icons fit above taskbar", last and last["y"] + last["h"] <= 700 - 40,
              f"last bottom={last['y']+last['h'] if last else '-'}")
        allic = await pg.evaluate("""(()=>{const ic=[...document.querySelectorAll('.dicon')].map(e=>e.getBoundingClientRect());
            const tb=document.getElementById('taskbar').getBoundingClientRect();
            return {n:ic.length, below:ic.filter(x=>x.bottom>tb.top).length,
                    cols:new Set(ic.map(x=>Math.round(x.left))).size};})()""")
        check("every desktop icon sits above the taskbar", allic["below"] == 0,
              f"{allic['n']} icon(s) in {allic['cols']} column(s), {allic['below']} below the taskbar")
        w = await pg.evaluate("""(()=>{const r=document.querySelector('.win').getBoundingClientRect();
            return {x:Math.round(r.x),y:Math.round(r.y),w:Math.round(r.width),h:Math.round(r.height)};})()""")
        check("EV window fits 1024x700", w["x"] + w["w"] <= 1026 and w["y"] + w["h"] <= 660, json.dumps(w))
        await pg.evaluate("openTerminal('bash'); openMissions(); openCheatsheet();")
        await pg.wait_for_timeout(1200)
        items = await boxes(pg, ".tb-app")
        ys = sorted({i["y"] for i in items})
        check("taskbar one row at 1024", len(ys) == 1, f"y={ys}")
        right = max([i["x"] + i["w"] for i in items] or [0])
        tray = (await boxes(pg, ".tb-tray"))[0]["x"]
        check("taskbar items fit at 1024", right <= tray + 1, f"right={right} tray={tray}")
        if SHOT:
            await pg.screenshot(path=f"{OUT}/responsive_1024.png")

        if errs:
            fails.append("console errors: " + str(errs[:5]))
        print("\n--- console errors:", errs[:5] if errs else "none")
        await b.close()

    print("\n================ RESULT ================")
    print(f"failures: {len(fails)}")
    for f in fails:
        print("  ✗ " + f)
    print(f"notes: {len(warns)}")
    for w in warns:
        print("  · " + w)
    sys.exit(1 if fails else 0)


asyncio.run(main())
