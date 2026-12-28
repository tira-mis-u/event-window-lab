"""Kiểm tra nhanh Event Viewer bằng Playwright: chọn channel, mở event, lọc log,
và bắt lỗi console trên đường đi. In ra trạng thái từng bước để đọc bằng mắt.
Khác với verify_cli.py (kiểm tra lệnh trong cheatsheet) và audit_ui.py (soát
toàn bộ cửa sổ), tệp này chỉ đi một luồng ngắn.
"""
import asyncio
from playwright.async_api import async_playwright

URL = "http://localhost:8099/"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append("pageerror: " + str(e)))
        pg.on("console", lambda m: errs.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(1500)

        # 1. click Security channel node
        await pg.click("text=Security")
        await pg.wait_for_timeout(1200)
        print("status:", (await pg.inner_text(".ev-statusbar")).replace("\n", " | ")[:160])

        # 2. filter dialog
        await pg.evaluate("WM.get('ev').o.onFocus && null")
        await pg.click(".menu:has-text('Action')")
        await pg.click("text=Filter Current Log…")
        await pg.wait_for_timeout(400)
        await pg.fill("#eids", "4624, 4625")
        await pg.click(".dfoot .btn.primary")
        await pg.wait_for_timeout(1200)
        print("after filter:", (await pg.inner_text(".ev-statusbar")).replace("\n", " | ")[:180])
        rows = await pg.eval_on_selector_all(".lv-row", "els=>els.slice(0,3).map(e=>e.innerText.replace(/\\s+/g,' '))")
        print("rows:", rows)

        # 3. infinite scroll
        await pg.evaluate("document.querySelector('.lv-rows').scrollTop = 1e6")
        await pg.wait_for_timeout(1500)
        print("scroll status:", (await pg.inner_text(".ev-statusbar")).replace("\n", " | ")[:120])

        # 4. open a specific file and double click first row
        await pg.evaluate("openEventViewer({fileId: 19})")
        await pg.wait_for_timeout(1500)
        print("file19:", (await pg.inner_text(".ev-statusbar")).replace("\n", " | ")[:120])

        # 5. download endpoint + query API smoke
        r = await pg.evaluate("fetch('/api/file/19/download',{method:'HEAD'}).then(r=>r.status)")
        print("download status:", r)
        await pg.screenshot(path="/home/user/lab/tools/shot_filter.png")
        print("ERRORS:", errs[:10] if errs else "none")
        await b.close()

asyncio.run(main())
