"""Chụp một ảnh trạng thái của lab, chọn cảnh bằng tham số.

Cách dùng: python3 tools/shot.py [đường_dẫn_png] [cảnh]
Cảnh nhận các giá trị boot, file, macros, terms. Muốn chụp toàn bộ cửa sổ một
lượt thì dùng tools/ui_shots.py.
"""
import asyncio, sys
from playwright.async_api import async_playwright

URL = "http://localhost:8099/"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/user/lab/tools/shot.png"
ACTIONS = sys.argv[2] if len(sys.argv) > 2 else "boot"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        errs = []
        pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(1500)

        if ACTIONS == "file":
            await pg.evaluate("openEventViewer({fileId: 47})")
            await pg.wait_for_timeout(1200)
            await pg.click(".lv-row")
            await pg.dblclick(".lv-row")
            await pg.wait_for_timeout(600)
        elif ACTIONS == "macros":
            await pg.evaluate("openEventViewer({fileId: 47})")
            await pg.wait_for_timeout(1000)
            await pg.evaluate("openTerminal('ps')")
            await pg.wait_for_timeout(500)
            await pg.evaluate("""(async()=>{ await Terminals.ps.run('Get-WinEvent -Path "Persistence/sysmon_20_21_1_CommandLineEventConsumer.evtx" -Oldest | ? { $_.CommandLine -like "*CommandLineEventConsumer*" } | ft TimeCreated,Id,CommandLine'); })()""")
            await pg.wait_for_timeout(2500)
            await pg.evaluate("openTerminal('bash')")
            await pg.wait_for_timeout(400)
            await pg.evaluate("""(async()=>{ await Terminals.bash.run('evtx_dump "evtx/Lateral Movement/LM_Remote_Service02_7045.evtx" | grep -E "EventID|ServiceName" | head -8'); })()""")
            await pg.wait_for_timeout(2500)
            await pg.evaluate("openExplorer()")
            await pg.wait_for_timeout(900)
        elif ACTIONS == "terms":
            await pg.evaluate("WM.close('ev')")
            await pg.evaluate("openTerminal('ps', 24, 30)")
            await pg.wait_for_timeout(500)
            await pg.evaluate("""(async()=>{ await Terminals.ps.run('Get-WinEvent -Path "Persistence/sysmon_20_21_1_CommandLineEventConsumer.evtx" -Oldest | ? { $_.CommandLine -like "*CommandLineEventConsumer*" } | ft TimeCreated,Id,CommandLine'); })()""")
            await pg.wait_for_timeout(2000)
            await pg.evaluate("""(async()=>{ await Terminals.ps.run('Get-WinEvent -FilterHashtable @{Id=1102} -Oldest -MaxEvents 4 | ft TimeCreated,Id,LogName'); })()""")
            await pg.wait_for_timeout(2500)
            await pg.evaluate("openTerminal('bash', 780, 30)")
            await pg.wait_for_timeout(400)
            await pg.evaluate("""(async()=>{ await Terminals.bash.run('ls evtx/Execution | head -4 && evtx_dump "evtx/Lateral Movement/LM_Remote_Service02_7045.evtx" | grep -E "EventID|ServiceName|ImagePath" | head -12'); })()""")
            await pg.wait_for_timeout(3000)
        elif ACTIONS == "missions":
            await pg.evaluate("openMissions()")
            await pg.wait_for_timeout(1200)

        print("WINS:", await pg.evaluate("JSON.stringify([...document.querySelectorAll('.win')].map(w=>[w.querySelector('.ttext').textContent,w.offsetLeft,w.offsetTop,w.offsetWidth,w.offsetHeight]))"))
        await pg.screenshot(path=OUT, full_page=False)
        print("shot:", OUT)
        if errs:
            print("CONSOLE:", *errs[:25], sep="\n  ")
        else:
            print("no console errors")
        await b.close()


asyncio.run(main())
