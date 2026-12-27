"""Screenshot the Event Viewer states (list+preview, properties, filter) for review."""
import asyncio, sys
from playwright.async_api import async_playwright

URL = "http://localhost:8099/"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/user/lab/tools/shot_ev"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1500, "height": 940})
        errs = []
        pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("openEventViewer()")
        await pg.wait_for_timeout(2600)
        rows = await pg.query_selector_all(".lv-row")
        if rows:
            await rows[3].click()
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=OUT + "_list.png")

        await rows[3].dblclick()
        await pg.wait_for_timeout(700)
        await pg.screenshot(path=OUT + "_props.png")
        # details tab
        await pg.click(".dialog .tab:nth-child(2)")
        await pg.wait_for_timeout(400)
        await pg.screenshot(path=OUT + "_details.png")
        await pg.click(".dialog .dfoot .btn.primary")
        await pg.wait_for_timeout(300)

        # filter dialog
        await pg.evaluate("document.querySelectorAll('.menu')[1].click()")
        await pg.wait_for_timeout(200)
        await pg.evaluate("""[...document.querySelectorAll('.menu.open .dropdown .item')]
            .find(x=>x.textContent.includes('Filter Current Log')).click()""")
        await pg.wait_for_timeout(600)
        await pg.screenshot(path=OUT + "_filter.png")
        await pg.click(".dialog .tab:nth-child(2)")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=OUT + "_filterxml.png")
        await pg.click(".dialog .dfoot .btn.primary")
        await pg.wait_for_timeout(900)
        await pg.screenshot(path=OUT + "_afterfilter.png")
        print("errors:", errs)
        await b.close()


asyncio.run(main())
