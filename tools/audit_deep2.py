#!/usr/bin/env python3
"""Round-7 deep audit #2 — interaction flows that audit_deep.py does not cover.

Run:  python3 tools/audit_deep2.py          (needs the server on :8099)
"""
import asyncio
import json
import sys
import time

from playwright.async_api import async_playwright

BASE = "http://localhost:8099"
FAIL, WARN, OK = [], [], []


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(f"  {'PASS' if cond else 'FAIL'} {name}" + (f"   [{detail}]" if detail else ""))


def warn(name, detail=""):
    WARN.append(name)
    print(f"  WARN {name}" + (f"   [{detail}]" if detail else ""))


def section(t):
    print(f"\n{t}")


async def boot(p, w=1440, h=900, tag=""):
    b = await p.chromium.launch()
    pg = await b.new_page(viewport={"width": w, "height": h})
    pg.errors = []
    pg.on("pageerror", lambda e: pg.errors.append(str(e)))
    pg.on("console", lambda m: pg.errors.append("console: " + m.text) if m.type == "error" else None)
    await pg.goto(f"{BASE}/?start=0&audit2={tag or int(time.time())}", wait_until="networkidle")
    await pg.wait_for_timeout(2200)
    return b, pg


async def main():
    async with async_playwright() as p:
        # ---------------------------------------------------------------- A. Explorer -> Event Viewer
        b, pg = await boot(p, tag="A")
        section("[A] Explorer deep search opens the right event")
        await pg.evaluate("openExplorer()")
        await pg.wait_for_timeout(900)
        has_deep = await pg.evaluate("!!document.querySelector('#ex-deep, .exp-deep, #deep, input.exp-q')")
        info_deep = await pg.evaluate("""(()=>{const i=[...document.querySelectorAll('input')]
            .find(x=>/text|nội dung|message|tìm trong/i.test((x.placeholder||'')+(x.id||'')));
            return i? {id:i.id, ph:i.placeholder} : null;})()""")
        check("explorer exposes a deep-search box", has_deep or bool(info_deep), str(info_deep))
        if info_deep and info_deep.get("id"):
            await pg.fill("#" + info_deep["id"], "mimikatz")
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(3000)
            rows = await pg.evaluate("""document.querySelectorAll('.exp-deep-hit, .deep-hit, .exp-file').length""")
            info = await pg.evaluate("(document.querySelector('#ex-deep-out, .exp-deep-out')||{}).innerText||''")
            check("deep search returns hits", rows > 0, f"{rows} rows")
            hit = await pg.evaluate("""(()=>{const h=document.querySelector('.exp-deep-hit, .deep-hit');
                return h? h.innerText.slice(0,60):'';})()""")
            if hit:
                await pg.evaluate("""(()=>{const h=document.querySelector('.exp-deep-hit, .deep-hit');
                    h.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));})()""")
                await pg.wait_for_timeout(3500)
                st = await pg.evaluate("""(()=>{const s=document.querySelector('.ev-statusbar');
                    return s? s.innerText.replace(/\\n/g,' | '):'';})()""")
                n = await pg.evaluate("document.querySelectorAll('.lv-row').length")
                check("deep hit opens Event Viewer with a filtered/selected result",
                      ("mimikatz" in st.lower()) or n > 0, f"rows={n} status={st[:70]}")
                sel = await pg.evaluate("""(()=>{const m=document.querySelector('.pv-msg');
                    return m? m.innerText.toLowerCase():'';})()""")
                check("opened event message matches the searched text", "mimikatz" in sel, sel[:50])

        # ---------------------------------------------------------------- B. window buttons and state
        section("[B] Window buttons / state machine")
        await pg.evaluate("openTerminal('bash')")
        await pg.wait_for_timeout(700)
        n0 = await pg.evaluate("document.querySelectorAll('.win').length")
        await pg.evaluate("""(()=>{const w=[...document.querySelectorAll('.win')].pop();
            w.querySelector('.wbtn.maxb').click();})()""")
        await pg.wait_for_timeout(300)
        is_max = await pg.evaluate("[...document.querySelectorAll('.win')].pop().classList.contains('max')")
        box = await pg.evaluate("""(()=>{const w=[...document.querySelectorAll('.win')].pop();
            const r=w.getBoundingClientRect(); const tb=document.getElementById('taskbar').getBoundingClientRect();
            return {top:r.top,left:r.left,bottom:r.bottom,tbTop:tb.top,w:r.width};})()""")
        check("maximize button fills the desktop area", is_max and box["bottom"] <= box["tbTop"] + 1, str(box))
        await pg.evaluate("""(()=>{const w=[...document.querySelectorAll('.win')].pop();
            w.querySelector('.wbtn.maxb').click();})()""")
        await pg.wait_for_timeout(250)
        check("restore button returns to a windowed size",
              not await pg.evaluate("[...document.querySelectorAll('.win')].pop().classList.contains('max')"))
        await pg.evaluate("""(()=>{const w=[...document.querySelectorAll('.win')].pop();
            w.querySelector('.wbtn.min').click();})()""")
        await pg.wait_for_timeout(250)
        hidden = await pg.evaluate("[...document.querySelectorAll('.win')].pop().style.display === 'none'")
        pressed = await pg.evaluate("document.querySelectorAll('.tb-app.active').length")
        check("minimize hides the window and releases the pressed button", hidden and pressed <= 1,
              f"active={pressed}")
        await pg.evaluate("""(()=>{const b=[...document.querySelectorAll('.tb-app')].find(x=>x.className.includes('min'));
            if(b) b.click();})()""")
        await pg.wait_for_timeout(300)
        check("taskbar restores a minimized window",
              await pg.evaluate("[...document.querySelectorAll('.win')].pop().style.display === ''"))

        # ---------------------------------------------------------------- C. listener leaks
        section("[C] No listener / instance leaks after close + reopen")
        await pg.evaluate("WM.close('ev')")
        await pg.wait_for_timeout(300)
        await pg.evaluate("openEventViewer()")
        await pg.wait_for_timeout(2500)
        await pg.keyboard.press("Control+f")
        await pg.wait_for_timeout(500)
        n_dlg = await pg.evaluate("document.querySelectorAll('.overlay .dialog').length")
        check("Ctrl+F opens exactly one Filter dialog after a reopen", n_dlg == 1, f"dialogs={n_dlg}")
        await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")
        await pg.keyboard.press("Control+f")
        await pg.wait_for_timeout(400)
        n_dlg2 = await pg.evaluate("document.querySelectorAll('.overlay .dialog').length")
        check("Ctrl+F is not bound twice", n_dlg2 == 1, f"dialogs={n_dlg2}")
        await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")

        # ---------------------------------------------------------------- D. event properties / full text
        section("[D] Event Properties shows the full event")
        await pg.click(".lv-row")
        await pg.wait_for_timeout(500)
        await pg.evaluate("""(()=>{const r=document.querySelector('.lv-row'); r.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));})()""")
        await pg.wait_for_timeout(700)
        props = await pg.evaluate("""(()=>{const d=[...document.querySelectorAll('.dialog')].pop();
            return d? {txt:d.innerText.length, hasXml:/<Event/.test(d.innerText), bad:document.body.innerText.includes('[object Object]')} : null;})()""")
        check("double-click opens Event Properties with a long body", bool(props) and props["txt"] > 400, str(props))
        tabs = await pg.evaluate("""(()=>{const d=[...document.querySelectorAll('.dialog')].pop();
            return d? d.querySelectorAll('.tab').length : 0;})()""")
        check("Event Properties has General + Details tabs", tabs >= 2, f"tabs={tabs}")
        if props:
            xmlok = await pg.evaluate("""(()=>{const d=[...document.querySelectorAll('.dialog')].pop();
                const t=[...d.querySelectorAll('.tab')].find(x=>x.textContent.includes('Details'));
                if(!t) return false;
                t.click();
                return new Promise(r=>setTimeout(()=>{
                   const x=[...d.querySelectorAll('.radio')].find(z=>/XML/i.test(z.textContent));
                   if(!x) return r(false);
                   x.click();
                   setTimeout(()=>r(/<(Event|System|EventData)/.test(d.innerText)), 400);}, 400));})()""")
            check("Details tab renders the XML view", xmlok is True, str(xmlok))
        check("no [object Object] anywhere in the DOM",
              not await pg.evaluate("document.body.innerText.includes('[object Object]')"))
        await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")

        # ---------------------------------------------------------------- E. 1280x800 + many windows
        section("[E] 1280x800 with every window open")
        await b.close()
        b, pg = await boot(p, 1280, 800, tag="E")
        for fn in ["openEventViewer()", "openTerminal('bash')", "openTerminal('ps')",
                   "openExplorer()", "openCheatsheet()", "openMissions()", "openReadme()"]:
            await pg.evaluate(fn)
            await pg.wait_for_timeout(700)
        geo = await pg.evaluate("""(()=>{const items=[...document.querySelectorAll('.tb-items .tb-app')]
            .map(x=>x.getBoundingClientRect()); const tb=document.getElementById('taskbar').getBoundingClientRect();
            const tray=document.querySelector('.tb-tray').getBoundingClientRect();
            return {n:items.length, tops:[...new Set(items.map(r=>Math.round(r.top)))],
                    inside: items.every(r=>r.top>=tb.top-0.5 && r.bottom<=tb.bottom+0.5),
                    right: Math.max(...items.map(r=>r.right)), trayLeft: tray.left,
                    scrollW: document.getElementById('tb-items').scrollWidth,
                    clientW: document.getElementById('tb-items').clientWidth};})()""")
        check("7 taskbar buttons stay on one row inside the bar", geo["inside"] and len(geo["tops"]) == 1, str(geo))
        check("taskbar buttons never run under the tray", geo["right"] <= geo["trayLeft"] - 2 or geo["scrollW"] > geo["clientW"],
              f"right={geo['right']} tray={geo['trayLeft']}")
        off = await pg.evaluate("""(()=>{const W=innerWidth,H=innerHeight-40;
            return [...document.querySelectorAll('.win')].filter(w=>{const r=w.getBoundingClientRect();
              return r.right>W+2 || r.bottom>H+2 || r.left<-140;}).length;})()""")
        check("no window hangs off the 1280x800 desktop", off == 0, f"{off} windows")
        check("no page errors with everything open", not pg.errors, str(pg.errors[:2]))

        # many windows: the strip must scroll, never wrap or cover the tray
        await pg.evaluate("""(()=>{for(let i=0;i<9;i++){
            WM.create({id:'stress'+i, title:'Stress window '+i+' with a long title', icon:'i-doc',
                       w:420, h:260, body:document.createElement('div')});}})()""")
        await pg.wait_for_timeout(500)
        many = await pg.evaluate("""(()=>{const box=document.getElementById('tb-items');
            const items=[...box.querySelectorAll('.tb-app')].map(x=>x.getBoundingClientRect());
            const tb=document.getElementById('taskbar').getBoundingClientRect();
            const tray=document.querySelector('.tb-tray').getBoundingClientRect();
            const act=box.querySelector('.tb-app.active');
            const ar=act?act.getBoundingClientRect():null;
            return {n:items.length, rows:[...new Set(items.map(r=>Math.round(r.top)))].length,
                    inside: items.every(r=>r.top>=tb.top-0.5 && r.bottom<=tb.bottom+0.5),
                    noTrayOverlap: items.every(r=>r.right<=tray.left+0.5),
                    activeVisible: !!ar && ar.left>=tb.left-0.5 && ar.right<=tray.left+0.5,
                    scrolls: box.scrollWidth>box.clientWidth};})()""")
        check("16 windows: still one row, inside the bar", many["inside"] and many["rows"] == 1, str(many))
        check("16 windows: never overlaps the tray", many["noTrayOverlap"], str(many))
        check("16 windows: the pressed button stays visible", many["activeVisible"], str(many))

        # ---------------------------------------------------------------- F. cheatsheet groups
        section("[F] Cheatsheet readability + groups")
        cs = await pg.evaluate("""(()=>{const g=[...document.querySelectorAll('.cheat-tab')];
            const rows=[...document.querySelectorAll('.cheat-card, .cheat-cmdrow')];
            const small=[...document.querySelectorAll('.cheat-cmd code, .cheat-cmd pre')]
              .filter(x=>parseFloat(getComputedStyle(x).fontSize)<11.5).length;
            return {groups:g.length, rows:rows.length, small,
                    overflow: rows.filter(r=>r.scrollWidth>r.clientWidth+4).length};})()""")
        check("cheatsheet has the 4 purpose tabs", cs["groups"] == 4, str(cs))
        check("cheatsheet text is not tiny (<11.5px)", cs["small"] == 0, str(cs))
        check("cheatsheet rows do not overflow horizontally", cs["overflow"] <= 2, str(cs))

        # ---------------------------------------------------------------- G. resize / reload persistence
        section("[G] Window resize while many windows are open")
        await pg.set_viewport_size({"width": 1024, "height": 700})
        await pg.wait_for_timeout(900)
        over = await pg.evaluate("""(()=>{const W=innerWidth,H=innerHeight-40;
            return [...document.querySelectorAll('.win')].filter(w=>{const r=w.getBoundingClientRect();
              return r.right>W+2 || r.bottom>H+2;}).map(w=>w.querySelector('.ttext').textContent);})()""")
        check("all windows fit after shrinking to 1024x700", not over, str(over))
        check("no page errors after viewport change", not pg.errors, str(pg.errors[:2]))
        await b.close()

        # ---------------------------------------------------------------- H. API sanity
        section("[H] API contract")
        b, pg = await boot(p, tag="H")
        api = await pg.evaluate("""(async()=>{const j=async(u,o)=>(await fetch(u,o)).json();
            const h=await j('/api/health'); const v=await j('/api/version');
            const idx=await j('/api/index'); const mi=await j('/api/missions');
            const ch=await j('/api/cheatsheet'); const mx=await j('/api/matrix');
            const cf=await j('/api/ctf'); const cb=await j('/api/cookbook');
            const q=await j('/api/query',{method:'POST',headers:{'Content-Type':'application/json'},
                 body:JSON.stringify({eids:[4688],limit:5})});
            return {ok:h.ok, files:h.files, ver:v.version, files2:idx.files.length,
                    ev:idx.stats.events, missions:mi.missions? mi.missions.length : (Array.isArray(mi)?mi.length:0),
                    cheat: (ch.groups || []).length, q:q.events? q.events.length : -1,
                    mxTech: (mx.techniques||[]).length, mxFields: Object.keys(mx.fields||{}).length,
                    mxNoEid: (mx.techniques||[]).filter(t=>!t.eventIds||!Object.keys(t.eventIds).length).length,
                    ctfCases: (cf.cases||[]).length, ctfQ: (cf.stats||{}).questions||0,
                    ctfLeak: (cf.cases||[]).some(c=>(c.steps||[]).some(st=>'accept' in st || 'answer' in st)) || (cf.cases||[]).some(c=>'flag' in c),
                    cookRows: (cb.groups||[]).reduce((a,g)=>a+(g.rows||[]).length,0),
                    cookKinds: [...new Set((cb.groups||[]).flatMap(g=>(g.rows||[]).map(r=>r.kind)))].sort().join(',')};})()""")
        check("/api/health ok", api["ok"] is True, str(api.get("files")))
        check("/api/index lists 278 logs", api["files2"] == 278, str(api["files2"]))
        check("/api/missions returns the mission set", api["missions"] > 200, str(api["missions"]))
        check("/api/cheatsheet returns 4 groups", api["cheat"] == 4, str(api["cheat"]))
        check("/api/query event-id filter works", api["q"] > 0, str(api["q"]))
        check("/api/matrix has techniques + field map", api["mxTech"] >= 30 and api["mxFields"] >= 40,
              f"tech={api['mxTech']} fields={api['mxFields']}")
        check("/api/matrix every technique has real event ids", api["mxNoEid"] == 0, f"missing={api['mxNoEid']}")
        check("/api/ctf has 200+ cases with component questions",
              api["ctfCases"] >= 200 and api["ctfQ"] >= 800, f"cases={api['ctfCases']} questions={api['ctfQ']}")
        check("/api/ctf never ships answers or flags to the browser", api["ctfLeak"] is False, f"leak={api['ctfLeak']}")
        check("/api/cookbook rows + kinds", api["cookRows"] >= 25, f"rows={api['cookRows']} kinds={api['cookKinds']}")
        check("no page errors on boot", not pg.errors, str(pg.errors[:2]))
        await b.close()

        # ------------------------------------------------- I. flag CTF + vụ đang mở (round 20)
        section("[I] Flag CTF khoá theo đáp án · nút Chép · vụ đang mở bỏ ra được")
        b, pg = await boot(p, tag="I")
        pg.on("dialog", lambda d: asyncio.ensure_future(d.accept()))
        ctf = await pg.evaluate("""(async()=>{
            const j=async(u,o)=>(await fetch(u,o)).json();
            const d=await j('/api/ctf'); const c=d.cases[0]; const ans=[];
            for (let i=0;i<c.steps.length;i++){
              ans.push((await j('/api/ctf/reveal',{method:'POST',headers:{'Content-Type':'application/json'},
                        body:JSON.stringify({case:c.id,step:i})})).answer);
            }
            const st={[c.id]:{}}, as={[c.id]:{}};
            c.steps.forEach((_,i)=>{ st[c.id][i]='ok'; as[c.id][i]=ans[i]; });
            localStorage.setItem('evtxlab.ctf.v1', JSON.stringify(st));
            localStorage.setItem('evtxlab.ctf.answers.v1', JSON.stringify(as));
            return {id:c.id, n:c.steps.length};})()""")
        await pg.reload(wait_until="networkidle")
        await pg.wait_for_timeout(1600)
        await pg.evaluate("openCtf()")
        await pg.wait_for_timeout(2000)
        await pg.click(".ct-item .ct-item-n, .ct-item")
        await pg.wait_for_timeout(1500)
        flag_txt = await pg.evaluate("(document.querySelector('.ct-flag')||{}).textContent||''")
        check("CTF: có đáp án đúng thì mở được flag", "flag{" in flag_txt, flag_txt.strip()[:60])
        await pg.evaluate("localStorage.removeItem('evtxlab.ctf.answers.v1')")
        await pg.evaluate("document.querySelectorAll('.win .wbtn.close').forEach(b=>b.click())")
        await pg.wait_for_timeout(400)
        await pg.evaluate("openCtf()")
        await pg.wait_for_timeout(1800)
        await pg.click(".ct-item .ct-item-n, .ct-item")
        await pg.wait_for_timeout(1200)
        flag_txt2 = await pg.evaluate("(document.querySelector('.ct-flag')||{}).textContent||''")
        check("CTF: thiếu đáp án thì flag bị khoá", "flag{" not in flag_txt2 and "🔒" in flag_txt2,
              flag_txt2.strip()[:60])

        await pg.evaluate("document.querySelectorAll('.win .wbtn.close').forEach(b=>b.click())")
        await pg.wait_for_timeout(400)
        await pg.evaluate("openCheatsheet()")
        await pg.wait_for_timeout(1400)
        await pg.evaluate("document.querySelectorAll('#toast .toast').forEach(n=>n.remove())")
        await pg.click(".win[data-win-id='cheat'] .cheat-copy")
        await pg.wait_for_timeout(500)
        toast = await pg.evaluate("(document.querySelector('#toast .toast:last-child')||{}).textContent||''")
        check("Cheatsheet: nút Chép chép được lệnh", "chép" in toast.lower() or "clipboard" in toast.lower(),
              toast.strip()[:50])

        await pg.evaluate("openExplorer()")
        await pg.wait_for_timeout(1500)
        await pg.evaluate("document.querySelector('.exp-file').click()")
        await pg.wait_for_timeout(600)
        first = await pg.evaluate("document.querySelector('#btn-case').textContent")
        await pg.evaluate("document.querySelector('#btn-case').click()")
        await pg.wait_for_timeout(500)
        second = await pg.evaluate("document.querySelector('#btn-case').textContent")
        ind1 = await pg.evaluate("document.querySelector('#case-ind').textContent")
        await pg.evaluate("document.querySelector('#btn-case').click()")
        await pg.wait_for_timeout(500)
        ind2 = await pg.evaluate("document.querySelector('#case-ind').textContent")
        check("vụ: nút đổi Thêm vào vụ ↔ Bỏ khỏi vụ", "Thêm" in first and "Bỏ" in second, f"{first}|{second}")
        check("vụ: chỉ báo trên taskbar cập nhật và bỏ ra được",
              "1" in ind1 and "chưa" in ind2, f"{ind1} → {ind2}")
        check("no page errors in flag/case flow", not pg.errors, str(pg.errors[:2]))
        await b.close()

    print("\n================ RESULT ================")
    print(f"failures: {len(FAIL)}")
    for f in FAIL:
        print("  x", f)
    if WARN:
        print("warnings:", len(WARN))
        for w in WARN:
            print("  !", w)
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
