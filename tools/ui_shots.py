#!/usr/bin/env python3
"""Capture every window/state of the lab for the UI/UX audit."""
import asyncio
import os

from playwright.async_api import async_playwright

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui")
os.makedirs(OUT, exist_ok=True)
BASE = "http://localhost:8099"


async def shot(pg, name, sel=None, pad=0):
    if sel:
        box = await pg.evaluate(
            """(sel)=>{const e=document.querySelector(sel); if(!e) return null;
                 const r=e.getBoundingClientRect();
                 return {x:r.left, y:r.top, width:r.width, height:r.height};}""", sel)
        if box:
            await pg.screenshot(path=os.path.join(OUT, name), clip=box)
            return
    await pg.screenshot(path=os.path.join(OUT, name))


async def boot(p, w, h, tag):
    b = await p.chromium.launch()
    pg = await b.new_page(viewport={"width": w, "height": h}, device_scale_factor=2)
    errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)))
    await pg.goto(f"{BASE}/?start=0&ui={tag}", wait_until="networkidle")
    await pg.wait_for_timeout(2400)
    return b, pg, errs


async def main():
    async with async_playwright() as p:
        # ---------------------------------------------------------- 1440x900
        b, pg, errs = await boot(p, 1440, 900, "1440")
        await pg.evaluate("""(()=>{const w=[...document.querySelectorAll('.win')].find(x=>x.querySelector('.ttext').textContent==='Event Viewer');
            w.style.left='10px'; w.style.top='8px'; w.style.width='1400px'; w.style.height='820px';
            const pv=w.querySelector('.ev-preview'); pv.style.height='330px'; pv.style.flex='0 0 330px';})()""")
        await pg.evaluate("""(()=>{const rows=[...document.querySelectorAll('.lv-row')];
            const i=rows.findIndex(r=>r.innerText.includes('Sysmon')); if(i>=0) rows[i].click();})()""")
        await pg.wait_for_timeout(700)
        await shot(pg, "01-ev-list.png", ".win")

        # filter dialog
        await pg.evaluate("""(()=>{const m=[...document.querySelectorAll('.menu')].find(x=>x.dataset.label==='Action');m.click();})()""")
        await pg.wait_for_timeout(250)
        await pg.evaluate("""[...document.querySelectorAll('.menu.open .dropdown .item')].find(x=>x.textContent.includes('Filter Current Log')).click()""")
        await pg.wait_for_timeout(600)
        await shot(pg, "02-ev-filter.png", ".win")
        await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")

        # event properties -> Details / XML
        await pg.evaluate("""(()=>{const r=document.querySelector('.lv-row'); r.dispatchEvent(new MouseEvent('dblclick',{bubbles:true}));})()""")
        await pg.wait_for_timeout(700)
        await shot(pg, "03-ev-props-general.png", ".win")
        await pg.evaluate("""(()=>{const d=[...document.querySelectorAll('.dialog')].pop();
            [...d.querySelectorAll('.tab')].find(x=>x.textContent.includes('Details')).click();
            return new Promise(r=>setTimeout(()=>{
              const x=[...d.querySelectorAll('.radio')].find(z=>/XML/i.test(z.textContent)); x.click(); r();},350));})()""")
        await pg.wait_for_timeout(700)
        await shot(pg, "04-ev-props-xml.png", ".win")
        await pg.evaluate("document.querySelectorAll('.overlay').forEach(o=>o.remove())")

        # explorer with deep search
        await pg.evaluate("openExplorer()")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("""(()=>{const i=document.querySelector('#dsearch'); i.value='mimikatz'; i.dispatchEvent(new Event('input',{bubbles:true}));
            i.dispatchEvent(new KeyboardEvent('keydown',{key:'Enter',bubbles:true}));})()""")
        await pg.wait_for_timeout(2500)
        await shot(pg, "05-explorer.png", ".win")
        await pg.evaluate("WM.close('ex')")

        # missions with one card open
        await pg.evaluate("openMissions()")
        await pg.wait_for_timeout(2200)
        await pg.evaluate("""(()=>{const c=document.querySelector('.mission'); c.querySelector('.mhead,.mtitle,h3')?.click();
            const b=c.querySelector('.mhead')||c.firstElementChild; b.click();})()""")
        await pg.wait_for_timeout(900)
        await shot(pg, "06-missions.png", ".win")
        await pg.evaluate("WM.close('missions')")

        # cheatsheet
        await pg.evaluate("openCheatsheet()")
        await pg.wait_for_timeout(1200)
        await shot(pg, "07-cheatsheet.png", ".win")
        await pg.evaluate("WM.close('cheat')")

        # terminal with real output
        await pg.evaluate("openTerminal('bash')")
        await pg.wait_for_timeout(800)
        await pg.evaluate("""(()=>{const inp=document.querySelector('.win input'); if(inp){inp.value='evtx_dump "evtx/*Sysmon_UACME_22*" -n 2 | head -4';}
            return null;})()""")
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(2500)
        await shot(pg, "08-terminal.png", ".win")

        # readme
        await pg.evaluate("openReadme()")
        await pg.wait_for_timeout(900)
        await shot(pg, "09-readme.png", ".win")

        # toast
        await pg.evaluate("WM.toast('Đã xuất <b>656</b> event ra CSV.', 30000)")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=os.path.join(OUT, "10-toast.png"))
        await b.close()

        # ---------------------------------------------------------- 1024x700
        b, pg, errs2 = await boot(p, 1024, 700, "1024")
        await pg.screenshot(path=os.path.join(OUT, "11-desktop-1024.png"))
        await pg.evaluate("openMissions()")
        await pg.wait_for_timeout(2200)
        await pg.evaluate("""(()=>{const c=document.querySelector('.mission'); const b=c.querySelector('.mhead')||c.firstElementChild; b.click();})()""")
        await pg.wait_for_timeout(800)
        await shot(pg, "12-missions-1024.png", ".win")
        await pg.evaluate("WM.close('missions')")
        await pg.evaluate("openCheatsheet()")
        await pg.wait_for_timeout(1000)
        await shot(pg, "13-cheatsheet-1024.png", ".win")
        await b.close()

        print("errors 1440:", errs[:3])
        print("errors 1024:", errs2[:3])
        print("shots in", OUT)


if __name__ == "__main__":
    asyncio.run(main())
