#!/usr/bin/env python3
"""Soát chuyện kéo cạnh cửa sổ và chuyện nội dung co giãn theo cửa sổ.

Ba nhóm kiểm tra:
  1. Tay nắm: mỗi cửa sổ có đủ 8 tay nắm (4 cạnh, 4 góc), con trỏ đúng hướng, kéo thì
     width/height/left/top đổi đúng chiều, không cho kéo nhỏ hơn cỡ tối thiểu ghi trong CSS.
  2. Nội dung: ở nhiều cỡ cửa sổ, không phần tử nào lòi ra ngoài khung (trừ phần được
     phép cuộn như ô code), tức là bên trong đã xếp lại theo bề rộng cửa sổ.
  3. Phóng to: cửa sổ phóng to thì giấu tay nắm, không lòi xuống dưới taskbar.

Chạy khi server đã bật ở cổng 8099: python3 tools/audit_resize.py
Mã thoát 1 nếu có lỗi.
"""
import asyncio
import sys

from playwright.async_api import async_playwright

URL = 'http://localhost:8099/?start=0'
SIZES = [(1440, 880), (1080, 760), (900, 660), (760, 600), (640, 520), (500, 460), (440, 420)]
WINS = [
    ('cheat', 'openCheatsheet()'),
    ('cookbook', 'openCookbook()'),
    ('ctf', 'openCtf()'),
    ('missions', 'openMissions()'),
    ('matrix', 'openMatrix()'),
    ('readme', 'openReadme()'),
    ('exp', 'openExplorer()'),
]
# hướng kéo -> dấu mong đợi của từng con số (w/h là kích thước, l/t là vị trí).
# Bài test luôn kéo ra phía ngoài cửa sổ, nên cạnh nào cũng làm cửa sổ to ra:
# cạnh trên kéo lên thì height tăng và top giảm, cạnh trái kéo sang trái thì width tăng và left giảm.
# trạng thái đầy đủ hơn của từng cửa sổ: mở file, mở hộp thoại, chọn dòng, chạy lệnh
STATES = [  # (tên, id cửa sổ, hàm mở, thao tác thêm để vào trạng thái sâu hơn)
    ('ev-list', 'ev', "openEventViewer({fileId: 47})", None),
    ('ev-preview', 'ev', "openEventViewer({fileId: 47})",
     "document.querySelector('.lv-row').click()"),
    ('ev-props', 'ev', "openEventViewer({fileId: 47})",
     "document.querySelector('.lv-row').dispatchEvent(new MouseEvent('dblclick',{bubbles:true}))"),
    ('ev-filter', 'ev', "openEventViewer({fileId: 47})",
     "document.querySelector('.ev-actions .actions-item').click()"),
    ('matrix-detail', 'matrix', "openMatrix()", "document.querySelector('.mx-row').click()"),
    ('matrix-lost', 'matrix', "openMatrix()",
     'document.querySelector(".mx-tab[data-tab=lost]").click()'),
    ('ctf-case', 'ctf', "openCtf()", "document.querySelector('.ct-item').click()"),
    ('exp-sel', 'exp', "openExplorer()", "document.querySelector('.exp-file').click()"),
    ('term-ps', 'ps', "openTerminal('ps')",
     "Terminals.ps.run('Get-WinEvent -Path \"Security/EVTX-ATTACK-SAMPLES/"
     "Security_4624_LogonType2_LogonProc_chrome.evtx\" | Select-Object TimeCreated,Id -First 5')"),
    ('term-bash', 'bash', "openTerminal('bash')",
     'Terminals.bash.run("evtx_dump evtx/*/*1102* | jq -r .EventData.SubjectUserName | head -5")'),
]

DIRS = {
    'n': {'h': 1, 't': -1}, 's': {'h': 1}, 'e': {'w': 1}, 'w': {'w': 1, 'l': -1},
    'ne': {'w': 1, 'h': 1, 't': -1}, 'nw': {'w': 1, 'h': 1, 'l': -1, 't': -1},
    'se': {'w': 1, 'h': 1}, 'sw': {'w': 1, 'h': 1, 'l': -1},
}

fails = []


def check(name, ok, detail=''):
    print(('  PASS ' if ok else '  FAIL ') + name + (('   ' + str(detail)) if detail else ''))
    if not ok:
        fails.append(name + ' ' + str(detail))


BOX = """(id)=>{const w=document.querySelector('[data-win-id="'+id+'"]');
  const r=w.getBoundingClientRect();
  return {l:Math.round(r.left),t:Math.round(r.top),w:Math.round(r.width),h:Math.round(r.height),
          max:w.classList.contains('max'),
          minW:parseFloat(getComputedStyle(w).getPropertyValue('--win-min-w')),
          minH:parseFloat(getComputedStyle(w).getPropertyValue('--win-min-h'))};}"""

OVER = """(id)=>{
  const w=document.querySelector('[data-win-id="'+id+'"]'); if(!w) return {err:'no-win'};
  const body=w.querySelector('.wbody'); const br=body.getBoundingClientRect();
  const out=[];
  const hscroll=body.scrollWidth-body.clientWidth;
  body.querySelectorAll('*').forEach(e=>{
    const r=e.getBoundingClientRect(); if(!r.width||!r.height) return;
    const over=Math.max(r.right-br.right, br.left-r.left, 0);
    if (over>1.5) out.push(((e.className||e.tagName).toString().slice(0,34))+':'+Math.round(over));
  });
  return {n:out.length+hscroll, top:out.slice(0,5).concat(hscroll>1?['body scrollX '+hscroll]:[])};}"""


async def reset(pg, opener, wid, size, pos=(0, 0)):
    # đóng qua nút X để WM quên cửa sổ, nếu xoá thẳng DOM thì WM.exists() vẫn đúng
    await pg.evaluate("document.querySelectorAll('.win .wbtn.close').forEach(b=>b.click())")
    await pg.wait_for_timeout(150)
    await pg.evaluate(opener)
    await pg.wait_for_timeout(1100)
    await pg.evaluate("""([id,W,H,X,Y])=>{const w=document.querySelector('[data-win-id="'+id+'"]');
        w.style.left=X+'px'; w.style.top=Y+'px'; w.style.width=W+'px'; w.style.height=H+'px';}""",
                      [wid, size[0], size[1], pos[0], pos[1]])
    await pg.wait_for_timeout(320)


async def drag(pg, wid, edge, dx, dy):
    handle = await pg.query_selector('[data-win-id="%s"] .rz-%s' % (wid, edge))
    box = await handle.bounding_box()
    x, y = box['x'] + box['width'] / 2, box['y'] + box['height'] / 2
    await pg.mouse.move(x, y)
    await pg.mouse.down()
    await pg.mouse.move(x + dx, y + dy, steps=6)
    await pg.mouse.up()
    await pg.wait_for_timeout(200)


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1480, 'height': 950})
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.goto(URL, wait_until='networkidle')
        await pg.wait_for_timeout(1200)

        print('[A] đủ 8 tay nắm và con trỏ đúng hướng')
        await reset(pg, 'openCheatsheet()', 'cheat', (1000, 700))
        got = await pg.evaluate("""()=>[...document.querySelectorAll('[data-win-id="cheat"] .rz')]
            .map(h=>h.className.replace('rz ','')+':'+getComputedStyle(h).cursor).sort()""")
        want = ['rz-e:ew-resize', 'rz-n:ns-resize', 'rz-ne:nesw-resize', 'rz-nw:nwse-resize',
                'rz-s:ns-resize', 'rz-se:nwse-resize', 'rz-sw:nesw-resize', 'rz-w:ew-resize']
        check('8 tay nắm, con trỏ đúng', got == want, got)

        print('[B] kéo từng cạnh, từng góc')
        for edge, want_delta in DIRS.items():
            await reset(pg, 'openCheatsheet()', 'cheat', (900, 640), (220, 160))
            before = await pg.evaluate(BOX, 'cheat')
            dx = 60 if ('e' in edge or 'w' in edge) else 0
            dy = 60 if ('n' in edge or 's' in edge) else 0
            if 'w' in edge:
                dx = -60
            if 'n' in edge:
                dy = -60
            await drag(pg, 'cheat', edge, dx, dy)
            after = await pg.evaluate(BOX, 'cheat')
            ok = True
            detail = []
            for key, sign in want_delta.items():
                delta = after[key] - before[key]
                good = (delta * sign) > 5
                ok = ok and good
                detail.append('%s%+d' % (key, delta))
            check('kéo cạnh %-2s' % edge, ok, ' '.join(detail))

        print('[C] không kéo nhỏ hơn cỡ tối thiểu')
        for edge, dx in (('e', -900), ('w', 900), ('s', -900), ('n', 900)):
            await reset(pg, 'openCheatsheet()', 'cheat', (900, 660))
            before = await pg.evaluate(BOX, 'cheat')
            await drag(pg, 'cheat', edge, dx, dx)
            after = await pg.evaluate(BOX, 'cheat')
            if edge in ('e', 'w'):
                ok = after['w'] >= before['minW'] - 1 and after['l'] >= 0
                check('cạnh %s dừng ở cỡ nhỏ nhất' % edge, ok, '%d / min %d' % (after['w'], before['minW']))
            else:
                ok = after['h'] >= before['minH'] - 1 and after['t'] >= 0
                check('cạnh %s dừng ở cỡ nhỏ nhất' % edge, ok, '%d / min %d' % (after['h'], before['minH']))

        print('[D] nội dung co giãn theo cửa sổ, không lòi ra ngoài')
        for wid, opener in WINS:
            bad = []
            for size in SIZES:
                await reset(pg, opener, wid, size)
                r = await pg.evaluate(OVER, wid)
                if r.get('n'):
                    bad.append('%dx%d %s' % (size[0], size[1], r.get('top')))
            check('%-8s %d cỡ cửa sổ' % (wid, len(SIZES)), not bad, bad[:2])

        print('[D2] trạng thái đầy đủ: mở file, hộp thoại, chọn dòng, chạy lệnh')
        for name, wid, opener, extra in STATES:
            bad = []
            for size in [(1200, 780), (820, 620), (620, 520), (460, 430)]:
                await reset(pg, opener, wid, size)
                if extra:
                    try:
                        await pg.evaluate(extra)
                        await pg.wait_for_timeout(900)
                    except Exception as e:
                        bad.append('thao tác lỗi: %s' % str(e)[:60])
                        continue
                r = await pg.evaluate(OVER, wid)
                if r.get('n'):
                    bad.append('%dx%d %s' % (size[0], size[1], r.get('top')))
            check('%-14s 4 cỡ cửa sổ' % name, not bad, bad[:2])

        print('[E] phóng to: giấu tay nắm, không lọt xuống taskbar')
        await reset(pg, 'openCheatsheet()', 'cheat', (700, 500))
        await pg.evaluate("document.querySelector('[data-win-id=\"cheat\"] .wbtn.maxb').click()")
        await pg.wait_for_timeout(400)
        st = await pg.evaluate("""()=>{const w=document.querySelector('[data-win-id="cheat"]');
            const vh=window.innerHeight; const tb=document.getElementById('taskbar').offsetHeight;
            return {max:w.classList.contains('max'), bottom:Math.round(w.getBoundingClientRect().bottom),
                    limit:vh-tb, grips:[...w.querySelectorAll('.rz')].filter(h=>getComputedStyle(h).display!=='none').length};}""")
        check('đang ở trạng thái phóng to', st['max'], st)
        check('giấu hết tay nắm khi phóng to', st['grips'] == 0, st['grips'])
        check('đáy cửa sổ nằm trên taskbar', st['bottom'] <= st['limit'] + 1, '%d <= %d' % (st['bottom'], st['limit']))

        print('[F] đang phóng to thì không kéo cạnh được')
        box = await pg.query_selector('[data-win-id="cheat"] .rz-e')
        vis = await box.is_visible() if box else False
        check('tay nắm bị giấu nên không kéo được', not vis, vis)

        print('[G] thu nhỏ cửa sổ trình duyệt: cửa sổ vẫn nằm trong màn hình')
        await reset(pg, 'openCheatsheet()', 'cheat', (1200, 800))
        await pg.set_viewport_size({'width': 700, 'height': 560})
        await pg.wait_for_timeout(500)
        st = await pg.evaluate(BOX, 'cheat')
        check('sau khi thu nhỏ viewport', st['l'] + st['w'] <= 700 and st['t'] + st['h'] <= 560 - 44 + 4,
              '%dx%d at %d,%d' % (st['w'], st['h'], st['l'], st['t']))
        await pg.set_viewport_size({'width': 1480, 'height': 950})

        check('không lỗi console', not errs, errs[:2])
        await b.close()

    print('\n--- failures ---')
    print('  none' if not fails else '\n'.join('  ' + f for f in fails))
    print('\nRESULT: ' + ('FAIL' if fails else 'PASS'))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(asyncio.run(main()))
