#!/usr/bin/env python3
"""Playwright check of the Missions window with the full 278-mission set."""
import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099"
errors = []

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(BASE, wait_until="networkidle")
    t0 = pg.evaluate("performance.now()")
    pg.evaluate("openMissions()")
    pg.wait_for_selector(".mission")
    pg.wait_for_timeout(500)
    print("open+render ms:", round(pg.evaluate("performance.now()") - t0))
    cards = pg.locator(".mission")
    print("mission cards:", cards.count())
    body = pg.inner_text(".missions")
    print("[object Object] present:", "[object Object]" in body)
    print("intro:", pg.inner_text(".m-intro").split("\n")[0])
    print("lazy: bodies built before expand:", pg.locator(".mbody .q-item").count())

    # filter by kind = drill
    pg.select_option("#m-kind", "drill")
    pg.wait_for_timeout(300)
    print("visible after kind=drill:", sum(1 for c in cards.all() if c.is_visible()))
    pg.select_option("#m-kind", "")
    pg.wait_for_timeout(200)

    # search
    pg.fill("#m-q", "kerberos")
    pg.wait_for_timeout(250)
    print("visible after search 'kerberos':", sum(1 for c in cards.all() if c.is_visible()))
    pg.fill("#m-q", "")
    pg.wait_for_timeout(200)

    # open a drill mission (index 40) and grade two answers from its own data
    card = cards.nth(40)
    card.locator("header").click()
    pg.wait_for_timeout(400)
    print("drill card questions:", card.locator(".q-item").count())
    q1 = card.locator(".q-item").nth(0)
    print("q1:", q1.locator(".q-text").inner_text().replace("\n", " ")[:80])
    # read the count straight from the file to answer correctly
    n = pg.evaluate("""async () => {
        const m = (await (await fetch('/api/missions')).json()).missions[40];
        const idx = await (await fetch('/api/index')).json();
        const f = idx.files.find(x => x.path === m.file);
        return f.count;
    }""")
    q1.locator(".q-input").fill(str(n))
    q1.locator("button.btn", has_text="Kiểm tra").click()
    pg.wait_for_timeout(700)
    print(f"q1 answer {n} ->", q1.locator(".q-fb").inner_text()[:60])
    print("score:", pg.inner_text(".m-score").replace("\n", " | ")[:60])
    print("badge:", card.locator(".mprog").inner_text())

    # wrong answer on q2
    q2 = card.locator(".q-item").nth(1)
    q2.locator(".q-input").fill("0")
    q2.locator(".q-input").press("Enter")
    pg.wait_for_timeout(500)
    print("q2 wrong ->", q2.locator(".q-fb").inner_text()[:60])

    card.scroll_into_view_if_needed()
    pg.screenshot(path="tools/shot_missions.png")
    b.close()

print("console errors:", errors if errors else "none")
sys.exit(1 if errors or "[object Object]" in body else 0)
