/* CTF — Ghép flag: mỗi case là một file .evtx, câu hỏi là các *thành phần* (host, user,
 * Event ID, tiến trình, IP…) — đúng kiểu đề CTF/DFIR; trả lời đủ thì ghép ra flag.
 *
 * Đáp án không nằm trong JSON gửi xuống browser (chấm ở /api/ctf/check).
 */
const CTF_KEY = 'evtxlab.ctf.v1';
const CTF_ANS_KEY = 'evtxlab.ctf.answers.v1';

function ctfLoadState() {
  try { return JSON.parse(localStorage.getItem(CTF_KEY)) || {}; } catch (e) { return {}; }
}
function ctfSaveState(s) {
  try { localStorage.setItem(CTF_KEY, JSON.stringify(s)); } catch (e) { }
}
/* Đáp án đã nhập, lưu riêng để lần mở flag sau (kể cả sau khi tải lại trang) server vẫn
   chấm lại được. Server chỉ trả flag khi mọi thành phần đều đúng. */
function ctfLoadAnswers() {
  try { return JSON.parse(localStorage.getItem(CTF_ANS_KEY)) || {}; } catch (e) { return {}; }
}
function ctfSaveAnswer(cid, si, val) {
  const a = ctfLoadAnswers();
  a[cid] = a[cid] || {};
  a[cid][si] = val;
  try { localStorage.setItem(CTF_ANS_KEY, JSON.stringify(a)); } catch (e) { }
}

async function openCtf() {
  if (WM.exists('ctf')) { WM.focus('ctf'); return; }
  const body = el('div', 'ctf');
  body.innerHTML = '<div class="lv-empty">Đang tải bộ bài CTF…</div>';
  WM.create({ id: 'ctf', title: 'CTF ghép flag (câu hỏi thành phần)', icon: 'i-flag', w: 1060, h: 720, x: 120, y: 24, body });

  let d;
  try {
    const r = await fetch('/api/ctf', { cache: 'no-store' });
    d = await r.json();
  } catch (e) {
    body.innerHTML = `<div class="lv-empty" style="color:#b00">Không tải được bộ bài: ${esc(e.message)}</div>`;
    return;
  }

  const CASES = d.cases || [];
  const state = ctfLoadState();          // {caseId: {step: 'ok'}}
  let cur = null;                        // case đang mở
  let f = '';

  body.innerHTML = '';
  const top = el('div', 'ct-top');
  top.innerHTML = `<div class="ct-intro"><b>${d.stats.cases} vụ, ${d.stats.questions} câu hỏi thành phần</b>.
    Mỗi vụ dựa trên một file .evtx thật, hỏi những thành phần rời nhau: máy nào, tài khoản nào,
    Event ID nào, tiến trình hay tệp nào, liên lạc ra địa chỉ nào, lúc mấy giờ. Trả lời đủ thì ghép ra
    flag, đúng kiểu đề CTF hay ra. <i>Đáp án do server giữ và chấm, trang không có đáp án.</i></div>
    <input type="text" class="ct-q" placeholder="Tìm theo tên file / kỹ thuật…">`;
  body.appendChild(top);

  const wrap = el('div', 'ct-wrap');
  const side = el('div', 'ct-side');
  const main = el('div', 'ct-main');
  wrap.append(side, main);
  body.appendChild(wrap);

  top.querySelector('.ct-q').oninput = (e) => { f = e.target.value.trim().toLowerCase(); renderSide(); };

  function okCount(c) {
    const st = state[c.id] || {};
    return c.steps.filter((s, i) => st[i] === 'ok').length;
  }
  function isDone(c) { return okCount(c) === c.steps.length; }

  function renderSide() {
    side.innerHTML = '';
    const list = CASES.filter((c) => !f || (c.title + ' ' + c.file).toLowerCase().includes(f));
    const doneN = CASES.filter(isDone).length;
    const head = el('div', 'ct-side-h');
    head.innerHTML = `<b>${doneN}/${CASES.length}</b> vụ đã ghép được flag`;
    side.appendChild(head);
    list.forEach((c) => {
      const b = el('button', 'ct-item' + (cur && cur.id === c.id ? ' active' : '') + (isDone(c) ? ' done' : ''));
      const ok = okCount(c);
      b.innerHTML = `<span class="ct-item-t">${esc(c.title)}</span>
        <span class="ct-item-n">${isDone(c) ? '🏁' : ok + '/' + c.steps.length}</span>`;
      b.title = c.file;
      b.onclick = () => { cur = c; renderMain(); renderSide(); };
      side.appendChild(b);
    });
    if (!list.length) side.appendChild(el('div', 'lv-empty', 'Không có vụ nào khớp từ khoá này.'));
  }

  function renderMain() {
    main.innerHTML = '';
    if (!cur) {
      main.innerHTML = `<div class="ct-empty">
        <h3>Chọn một vụ ở bên trái</h3>
        <p>Mỗi vụ hỏi 4 đến 8 thành phần của cùng một file log: máy nạn nhân tên gì, tài khoản nào bị
        dùng, tiến trình độc hại là gì, Event ID nào là then chốt, địa chỉ nào liên lạc ra ngoài, event
        đầu tiên lúc mấy giờ (UTC), command line đầy đủ ra sao. Trả lời đúng hết thì ô <b>FLAG</b> hiện ra
        kèm công thức ghép, ví dụ <code>flag{&lt;host&gt;_&lt;user&gt;_&lt;proc&gt;}</code>, để bạn thấy
        flag trong đề thật được dựng từ mấy mảnh rời nhau như thế nào.</p></div>`;
      return;
    }
    const c = cur;
    const st = state[c.id] || {};
    const head = el('div', 'ct-head');
    head.innerHTML = `<div class="ct-title">${esc(c.title)}</div>
      <div class="ct-meta">${esc(c.file)} · ${c.count.toLocaleString()} event · ${c.steps.length} câu</div>
      <div class="ct-formula">Flag có dạng <b>${esc(c.formula)}</b>. Phần trong ngoặc là những câu bạn phải trả lời.</div>`;
    main.appendChild(head);

    const tools = el('div', 'ct-tools');
    const bOpen = el('button', 'btn primary', 'Mở file');
    bOpen.onclick = async () => {
      if (!EV.files) await EV.loadIndex();
      const file = EV.files.find((x) => x.path === c.file) || EV.files.find((x) => x.name === c.file.split('/').pop());
      if (!file) { WM.toast('Không tìm thấy file.'); return; }
      App.addCase(file.id);
      openEventViewer({ fileId: file.id });
      WM.focus('ctf');
    };
    const bHint = el('button', 'btn', 'Gợi ý và lệnh');
    tools.appendChild(bOpen);
    tools.appendChild(bHint);
    main.appendChild(tools);

    const hintBox = el('div', 'ct-hint');
    hintBox.style.display = 'none';
    hintBox.innerHTML = `<div>${esc(c.hint || '')}</div>`;
    const cmds = (c.commands || []).map((x) => ({ kind: 'ps', x })).concat((c.commandsBash || []).map((x) => ({ kind: 'bash', x })));
    cmds.forEach((cm) => {
      const row = el('div', 'ct-cmd');
      const code = el('code', '', esc(cm.x));
      const run = el('button', 'btn', 'Chạy');
      run.onclick = () => {
        openTerminal(cm.kind);
        let n = 0;
        const go = () => {
          const t = Terminals[cm.kind];
          if (t && t.run) { t.run(cm.x); return; }
          if (n++ < 25) setTimeout(go, 80);
        };
        setTimeout(go, 160);
      };
      row.append(el('span', 'ct-cmd-k', cm.kind === 'ps' ? 'PS' : 'sh'), code, run);
      hintBox.appendChild(row);
    });
    bHint.onclick = () => { hintBox.style.display = hintBox.style.display === 'none' ? '' : 'none'; };
    main.appendChild(hintBox);

    c.steps.forEach((s, si) => {
      const item = el('div', 'ct-step' + (st[si] === 'ok' ? ' ok' : ''));
      const qt = el('div', 'ct-q-text');
      qt.innerHTML = `<span class="ct-badge">${si + 1}</span><span>${esc(s.q)}</span>
        ${s.type === 'open' ? '<span class="q-pill">tự luận</span>' : ''}`;
      const row = el('div', 'ct-row');
      const inp = document.createElement('input');
      inp.className = 'q-input';
      inp.type = 'text';
      inp.placeholder = s.place || 'Nhập câu trả lời…';
      inp.spellcheck = false;
      inp.value = (st['v' + si] || '');
      inp.oninput = () => { state[c.id] = state[c.id] || {}; state[c.id]['v' + si] = inp.value; ctfSaveState(state); };
      const bCheck = el('button', 'btn', 'Kiểm tra');
      const bShow = el('a', 'q-link', 'Xem đáp án');
      row.append(inp, bCheck, bShow);
      const fb = el('div', 'q-fb');
      const ans = el('div', 'q-ans');
      item.append(qt, row, fb, ans);
      main.appendChild(item);

      const markOk = () => {
        state[c.id] = state[c.id] || {};
        state[c.id][si] = 'ok';
        ctfSaveState(state);
        ctfSaveAnswer(c.id, si, inp.value.trim());
        inp.classList.remove('bad');
        inp.classList.add('ok');
        item.classList.add('ok');
        renderSide();
        paintFlag();
      };

      bCheck.onclick = async () => {
        const val = inp.value.trim();
        fb.className = 'q-fb';
        fb.textContent = '';
        if (!val) { fb.className = 'q-fb bad'; fb.textContent = 'Nhập câu trả lời trước.'; return; }
        bCheck.disabled = true;
        try {
          const r = await fetch('/api/ctf/check', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ case: c.id, step: si, input: val }),
          });
          const res = await r.json();
          if (res.error) throw new Error(res.error);
          if (res.correct) {
            fb.className = 'q-fb ok';
            fb.innerHTML = `<b>✓ ${esc(res.feedback)}</b>`;
            if (res.answer) {
              ans.className = 'q-ans show';
              ans.innerHTML = `<b>Chi tiết:</b> ${esc(res.answer)}`;
            }
            if (s.type === 'open') {
              const self = el('button', 'btn', 'Tôi viết đúng, tính điểm');
              self.style.marginTop = '6px';
              self.onclick = () => { markOk(); self.disabled = true; self.textContent = 'Đã tính ✓'; };
              ans.appendChild(self);
            } else {
              markOk();
            }
          } else {
            fb.className = 'q-fb bad';
            fb.innerHTML = `<b>✗ ${esc(res.feedback)}</b>`;
            inp.classList.add('bad');
          }
        } catch (e) {
          fb.className = 'q-fb bad';
          fb.textContent = 'Lỗi khi chấm: ' + e.message;
        } finally {
          bCheck.disabled = false;
        }
      };
      inp.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); bCheck.click(); } });
      bShow.onclick = async () => {
        if (ans.classList.contains('show')) { ans.className = 'q-ans'; return; }
        try {
          const r = await fetch('/api/ctf/reveal', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ case: c.id, step: si }),
          });
          const res = await r.json();
          ans.className = 'q-ans show';
          ans.innerHTML = `<b>Đáp án</b> ${esc(res.answer || '')}`;
        } catch (e) {
          WM.toast('Không lấy được đáp án: ' + e.message);
        }
      };
    });

    const flagBox = el('div', 'ct-flag');
    main.appendChild(flagBox);
    paintFlag();

    async function paintFlag() {
      const done = isDone(c);
      if (!done) {
        const left = c.steps.length - okCount(c);
        flagBox.className = 'ct-flag';
        flagBox.innerHTML = `<span class="ct-flag-lock">🔒 Còn ${left} câu nữa mới mở được flag</span>`;
        return;
      }
      /* Thiếu đáp án (ví dụ phiên trước chỉ lưu tiến độ) thì khoá luôn, không gọi API
         để khỏi sinh lỗi 400 vô ích trong console. Server vẫn là nơi chấm cuối cùng. */
      const mine = ctfLoadAnswers()[c.id] || {};
      const answers = c.steps.map((s, i) => mine[i] || '');
      if (answers.some((a) => !String(a).trim())) {
        flagBox.className = 'ct-flag';
        flagBox.innerHTML = `<span class="ct-flag-lock">🔒 Chưa đủ đáp án để mở flag</span>
          <div class="ct-flag-parts">Tiến độ đã tính từ phiên trước nhưng máy chưa giữ đáp án: bấm Kiểm tra lại từng câu để mở flag.</div>`;
        return;
      }
      try {
        const r = await fetch('/api/ctf/flag', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ case: c.id, answers }),
        });
        const res = await r.json();
        if (res.error) throw new Error(res.error);
        flagBox.className = 'ct-flag open';
        flagBox.innerHTML = `<div class="ct-flag-h">🏁 FLAG</div>
          <code class="ct-flag-v">${esc(res.flag)}</code>
          <button class="btn" id="ct-copy" style="margin-left:8px">Chép</button>
          <div class="ct-flag-parts">${(res.parts || []).map((p) =>
            `<span class="ct-part">${esc(p.label)} = <b>${esc(p.value)}</b></span>`).join('')}</div>`;
        flagBox.querySelector('#ct-copy').onclick = () => copyText(res.flag, 'flag');
      } catch (e) {
        flagBox.className = 'ct-flag';
        flagBox.innerHTML = `<span class="ct-flag-lock">🔒 ${esc(e.message)}</span>
          <div class="ct-flag-parts">Đáp án đã tính từ phiên trước thì bấm Kiểm tra lại từng câu để mở flag.</div>`;
      }
    }
  }

  renderSide();
  renderMain();
}
