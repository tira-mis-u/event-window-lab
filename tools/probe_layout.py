"""Đo hình học cửa sổ terminal bằng Playwright.

In ra toạ độ và kích thước các cửa sổ đang mở, chiều rộng tài liệu và khung
cuộn của terminal, để bắt lỗi tràn ngang hoặc cuộn sai. Không tạo ảnh.
Chạy khi server đã bật ở cổng 8099.
"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=["--no-sandbox"])
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        await pg.goto("http://localhost:8099/", wait_until="networkidle")
        await pg.wait_for_timeout(1200)
        await pg.evaluate("WM.close('ev')")
        await pg.evaluate("openTerminal('ps', 24, 30)")
        await pg.wait_for_timeout(600)
        print(await pg.evaluate("JSON.stringify([...document.querySelectorAll('.win')].map(w=>[w.offsetLeft,w.offsetTop,w.offsetWidth,w.offsetHeight]))"))
        print(await pg.evaluate("JSON.stringify({iw:innerWidth, sw:document.documentElement.scrollWidth, sl:document.documentElement.scrollLeft, body: document.body.scrollLeft})"))
        print(await pg.evaluate("JSON.stringify(document.querySelector('.win .term-scroll').getBoundingClientRect())"))
        await b.close()

asyncio.run(main())
