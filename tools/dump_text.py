#!/usr/bin/env python3
"""Dump mọi chữ người học nhìn thấy ra file .txt để soi giọng văn.

Mở từng cửa sổ bằng Playwright, lấy innerText, ghi vào tools/textdump/.
Dùng kèm tools/audit_text.py; thư mục textdump không đưa vào git.
"""
import asyncio
import os

from playwright.async_api import async_playwright

BASE = "http://localhost:8099"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "textdump")

WINDOWS = [
    ("01-readme", "openReadme()", ".readme"),
    ("02-matrix", "openMatrix()", ".matrix"),
    ("03-matrix-lost", "openMatrix()", ".matrix"),
    ("04-cheatsheet", "openCheatsheet()", ".cheat"),
    ("05-cookbook", "openCookbook()", ".cook"),
    ("06-ctf", "openCtf()", ".ctf"),
    ("07-missions", "openMissions()", ".missions"),
    ("08-dataset", "openExplorer()", ".exp"),
]


async def main():
    os.makedirs(OUT, exist_ok=True)
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1440, "height": 900})
        await pg.goto(f"{BASE}/?start=0&ui=dump", wait_until="networkidle")
        await pg.wait_for_timeout(2500)
        # nhãn icon desktop và tiêu đề cửa sổ
        await pg.evaluate("document.querySelector('#icons') && (document.querySelector('#icons').style.display='')")
        icons = await pg.evaluate("(()=>{const e=document.querySelector('#icons');return e? e.innerText : '';})()")
        open(os.path.join(OUT, "00-icons.txt"), "w", encoding="utf-8").write(icons)
        for name, opener, sel in WINDOWS:
            await pg.evaluate(opener)
            await pg.wait_for_timeout(1800)
            if name == "03-matrix-lost":
                await pg.click('.mx-tab[data-tab="lost"]')
                await pg.wait_for_timeout(600)
            if name == "06-ctf":
                await pg.evaluate("document.querySelectorAll('.ct-item')[0].click()")
                await pg.wait_for_timeout(900)
            if name == "07-missions":
                await pg.evaluate("document.querySelectorAll('.mission')[0].querySelector('header').click()")
                await pg.wait_for_timeout(900)
            txt = await pg.evaluate("""(sel)=>{const e=document.querySelector(sel);
                return e? e.innerText : '';}""", sel)
            open(os.path.join(OUT, name + ".txt"), "w", encoding="utf-8").write(txt)
            print(f"{name}: {len(txt)} chars")
        # toast + taskbar + tiêu đề mọi cửa sổ đang mở
        tb = await pg.evaluate("document.querySelector('#taskbar').innerText")
        titles = await pg.evaluate("[...document.querySelectorAll('.ttext')].map(e=>e.innerText).join('\\n')")
        open(os.path.join(OUT, "09-shell.txt"), "w", encoding="utf-8").write(tb + "\n" + titles)
        # màn hình đăng nhập: tab mới, boot bình thường
        pg2 = await b.new_page(viewport={"width": 1440, "height": 900})
        await pg2.goto(f"{BASE}/?ui=signin", wait_until="networkidle")
        await pg2.wait_for_timeout(2200)
        si = await pg2.evaluate("(()=>{const s=document.querySelector('.signin');return s? s.innerText : '';})()")
        open(os.path.join(OUT, "00-signin.txt"), "w", encoding="utf-8").write(si)
        await b.close()


asyncio.run(main())
