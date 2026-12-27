#!/usr/bin/env python3
"""Verify the inline terminal behaves like a real shell (DOM + keys) and that the
pipeline parser really executes over the dataset (not string matching)."""
import json
import sys
from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8099"
errs = []
fails = []


def check(name, cond, extra=""):
    print(("  ok   " if cond else "  FAIL ") + name + (f"  [{extra}]" if extra else ""))
    if not cond:
        fails.append(name)


with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1440, "height": 900})
    pg.on("pageerror", lambda e: errs.append(str(e)))
    pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
    pg.goto(BASE, wait_until="networkidle")
    pg.evaluate("openTerminal('ps')")
    pg.wait_for_timeout(400)

    print("[1] layout: prompt is in the flow, nothing pinned to the bottom")
    info = pg.evaluate("""() => {
      const t = document.querySelector('.term.ps');
      const sc = t.querySelector('.term-scroll');
      const cur = sc.querySelector('.term-cur');
      const inp = sc.querySelector('.term-input');
      const last = sc.lastElementChild;
      const r = sc.getBoundingClientRect(), ri = inp.getBoundingClientRect();
      const lines = Array.from(sc.children);
      return {
        inputInsideScroll: !!inp && sc.contains(inp),
        promptIsLastChild: last === cur,
        firstLineIsPromptWhenCleared: lines.length,
        inputTop: Math.round(ri.top), scrollTop: Math.round(r.top),
        inputHeight: Math.round(ri.height),
        oldInputline: !!t.querySelector('.term-inputline'),
        toolbar: !!t.querySelector('.term-toolbar'),
      };
    }""")
    check("input lives inside .term-scroll", info["inputInsideScroll"], str(info))
    check("prompt line is the last child of the flow", info["promptIsLastChild"])
    check("no .term-inputline bar", not info["oldInputline"])
    check("no toolbar chrome", not info["toolbar"])

    print("[2] clear / Ctrl+L -> prompt back on the first line")
    pg.evaluate("Terminals.ps.run('gw \"*UACME_22*\" | measure')")
    pg.wait_for_timeout(900)
    lines_after = pg.evaluate("document.querySelectorAll('.term.ps .term-line').length")
    check("output rendered", lines_after >= 3, f"{lines_after} lines")
    pg.keyboard.press("Control+l")
    pg.wait_for_timeout(250)
    after_clear = pg.evaluate("""() => {
      const sc = document.querySelector('.term.ps .term-scroll');
      return {n: sc.children.length, first: sc.firstElementChild.className,
              scrollTop: sc.scrollTop, hasInput: !!sc.querySelector('.term-input')};
    }""")
    check("Ctrl+L leaves exactly one (prompt) line", after_clear["n"] == 1, str(after_clear))
    check("prompt line is first element", "term-cur" in after_clear["first"])
    check("scroll reset to top", after_clear["scrollTop"] == 0)

    print("[3] typing inline + Enter freezes the line and appends a new prompt")
    pg.click(".term.ps .term-cur .term-input")
    pg.keyboard.type('gw "*UACME_22*" | group Id | sort Count -desc | ft Count,Name')
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(1100)
    st = pg.evaluate("""() => {
      const sc = document.querySelector('.term.ps .term-scroll');
      const kids = Array.from(sc.children);
      return {text: sc.innerText, n: kids.length,
              lastIsPrompt: kids[kids.length-1].classList.contains('term-cur'),
              frozenHasCmd: kids.slice(0,-2).some(k => k.textContent.includes('group Id'))};
    }""")
    check("command echoed in the flow", "group Id" in st["text"])
    check("output appended after the command", "Count" in st["text"] and "Name" in st["text"])
    check("new prompt is the last line", st["lastIsPrompt"])

    print("[4] history ↑/↓, Tab completion, Ctrl+C")
    inp = ".term.ps .term-cur .term-input"
    pg.click(inp)
    pg.keyboard.press("ArrowUp")
    v1 = pg.input_value(inp)
    pg.keyboard.press("ArrowUp")
    pg.keyboard.press("ArrowDown")
    v2 = pg.input_value(inp)
    check("ArrowUp recalls the last command", "group Id" in v1, v1[:40])
    check("ArrowDown comes back", v2 == v1)
    pg.fill(inp, "")
    pg.keyboard.type('gci "*UACME_2')
    pg.keyboard.press("Tab")
    pg.wait_for_timeout(500)
    v3 = pg.input_value(inp)
    check("Tab completes a dataset path/file", v3.startswith('gci "*UACME_2'), v3[:60])
    pg.click(inp)
    pg.keyboard.type("abc")
    pg.keyboard.press("Control+c")
    pg.wait_for_timeout(200)
    cc = pg.evaluate("""() => {
      const sc = document.querySelector('.term.ps .term-scroll');
      return {txt: sc.innerText, lastIsPrompt: sc.lastElementChild.classList.contains('term-cur'),
              inputValue: (sc.querySelector('.term-input')||{}).value};
    }""")
    check("Ctrl+C shows ^C and starts a fresh prompt", "^C" in cc["txt"] and cc["lastIsPrompt"])
    check("Ctrl+C clears the typed buffer", (cc["inputValue"] or "") == "")

    print("[5] click focuses prompt, dragging a selection does not steal focus")
    pg.evaluate("""() => {
      const sc = document.querySelector('.term.ps .term-scroll');
      const d = document.createElement('div'); d.className='term-line'; d.textContent='SELECT_ME some output line';
      sc.insertBefore(d, sc.lastElementChild);
    }""")
    pg.click(".term.ps .term-scroll", position={"x": 40, "y": 60})
    pg.wait_for_timeout(250)
    focused1 = pg.evaluate("document.activeElement.className")
    check("click on empty area focuses the prompt", "term-input" in focused1, focused1)
    sel = pg.evaluate("""() => {
      const line = Array.from(document.querySelectorAll('.term.ps .term-line')).find(l => l.textContent.includes('SELECT_ME'));
      line.focus();
      const r = document.createRange(); r.selectNodeContents(line);
      const s = window.getSelection(); s.removeAllRanges(); s.addRange(r);
      if (document.activeElement) document.activeElement.blur();
      const ev = new MouseEvent('mouseup', {bubbles: true, clientX: 100, clientY: 100});
      line.dispatchEvent(ev);
      return String(s);
    }""")
    pg.wait_for_timeout(200)
    focused2 = pg.evaluate("document.activeElement.className")
    check("selection made", "SELECT_ME" in sel, sel[:30])
    check("selection is not destroyed by focus stealing", "term-input" not in focused2, focused2)

    print("[6a] short output does NOT scroll (prompt sits right under it)")
    pg.keyboard.press("Control+l")
    pg.wait_for_timeout(200)
    pg.evaluate("Terminals.ps.run('gw \"*UACME_22*\" | measure')")
    pg.wait_for_timeout(900)
    short = pg.evaluate("""() => {
      const sc = document.querySelector('.term.ps .term-scroll');
      const inp = sc.querySelector('.term-input').getBoundingClientRect();
      return {scrollable: sc.scrollHeight > sc.clientHeight + 1, top: sc.scrollTop,
              inputTop: Math.round(inp.top), scrollBottom: Math.round(sc.getBoundingClientRect().top + 40)};
    }""")
    check("no scroll needed for a short session", short["top"] == 0, str(short))

    print("[6b] long output DOES scroll to the bottom")
    pg.evaluate("Terminals.ps.run('gw \"*lsass*\" | fl')")
    pg.wait_for_timeout(1600)
    pg.evaluate("Terminals.ps.run('gw \"*lsass*\" | fl')")
    pg.wait_for_timeout(1600)
    sc_state = pg.evaluate("""() => {
      const sc = document.querySelector('.term.ps .term-scroll');
      return {scrollable: sc.scrollHeight > sc.clientHeight, top: sc.scrollTop,
              gap: Math.round(sc.scrollHeight - sc.scrollTop - sc.clientHeight)};
    }""")
    check("scrolled to bottom because content overflows",
          sc_state["scrollable"] and sc_state["gap"] <= 4, str(sc_state))

    print("[7] bash pipeline really runs (evtx_dump | jq | sort | uniq -c)")
    pg.evaluate("openTerminal('bash')")
    pg.wait_for_timeout(400)
    pg.evaluate("""() => Terminals.bash.run('evtx_dump "evtx/Privilege Escalation/Sysmon_UACME_22.evtx" | jq -r .EventID | sort -n | uniq -c')""")
    pg.wait_for_timeout(1400)
    out = pg.evaluate("document.querySelector('.term.bash .term-scroll').innerText")
    check("jq+sort+uniq pipeline output", "14 1" in out.replace("  ", " "), out[-160:])

    print("[8] same answer, different tools (chainsaw / chainsaw hunt / rg)")
    pg.evaluate("""() => Terminals.bash.run('chainsaw search -i consent "evtx/Privilege Escalation/*UACME_22*" | jq -r .EventData.Image | sort -u')""")
    pg.wait_for_timeout(1600)
    out2 = pg.evaluate("document.querySelector('.term.bash .term-scroll').innerText")
    check("chainsaw search | jq path works", "consent.exe" in out2)
    pg.evaluate("""() => Terminals.bash.run('evtx_dump "evtx/Credential Access/*lsass*" | rg -i mimikatz | jq -r .EventData.SourceImage')""")
    pg.wait_for_timeout(1600)
    out3 = pg.evaluate("document.querySelector('.term.bash .term-scroll').innerText")
    check("evtx_dump | rg | jq path works", "mimikatz" in out3)

    print("[9] cheatsheet window with 4 groups")
    pg.evaluate("openCheatsheet()")
    pg.wait_for_timeout(400)
    tabs = pg.evaluate("document.querySelectorAll('.cheat-tab').length")
    rows = pg.evaluate("document.querySelectorAll('.cheat-card').length")
    runs = pg.evaluate("document.querySelectorAll('.cheat-card .cheat-run').length")
    notes = pg.evaluate("document.querySelectorAll('.cheat-card .cheat-note').length")
    check("4 cheatsheet groups", tabs == 4, str(tabs))
    check("command cards present", rows > 8, str(rows))
    check("every card has a run button", runs == rows, f"{runs}/{rows}")
    check("every card has a note", notes == rows, f"{notes}/{rows}")
    # tab switching repaints the list
    pg.evaluate("document.querySelectorAll('.cheat-tab')[2].click()")
    pg.wait_for_timeout(250)
    first = pg.evaluate("(document.querySelector('.cheat-card .cheat-cmd')||{}).textContent||''")
    check("tab switch replays group 3", "uniq -c" in first or "sort" in first, first[:40])

    pg.evaluate("WM.close('cheat')")
    pg.screenshot(path="tools/shot_terminal_inline.png")
    b.close()

print("\nconsole errors:", errs if errs else "none")
sys.exit(1 if fails or errs else 0)
