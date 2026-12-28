/* Lab missions — 1 .evtx per mission, many questions each, answers graded server-side.
   Card bodies are built lazily (278 missions × ~6 questions is a lot of DOM). */
const MISSION_STATE_KEY = 'evtxlab.missions.v2';
/* Answers are fetched once per question and then served from memory: “Xem đáp án”
   must feel instant on the second and later clicks. */
const ANS_CACHE = new Map();   // `${mission}:${question}` -> answer text

function missionLoadState() {
  try { return JSON.parse(localStorage.getItem(MISSION_STATE_KEY)) || {}; } catch (e) { return {}; }
}
function missionSaveState(s) {
  try { localStorage.setItem(MISSION_STATE_KEY, JSON.stringify(s)); } catch (e) { }
}

async function openMissions() {
  if (WM.exists('missions')) { WM.focus('missions'); return; }
  const body = el('div', 'missions');
  body.innerHTML = '<div class="lv-empty">Đang tải bài tập…</div>';
  const win = WM.create({ id: 'missions', title: 'Lab — Missions', icon: 'i-mission', w: 1000, h: 740, x: 110, y: 20, body });

  let data;
  try {
    const r = await fetch('/api/missions', { cache: 'no-store' });
    data = await r.json();
  } catch (e) {
    body.innerHTML = `<div class="lv-empty" style="color:#b00">Không tải được missions: ${esc(e.message)}</div>`;
    return;
  }

  const state = missionLoadState();          // {missionIdx: {qIdx: 'ok'|'revealed'}}
  const MS = data.missions;
  const totalQ = MS.reduce((a, m) => a + m.questions.length, 0);
  const nDeep = MS.filter((m) => m.kind !== 'drill').length;
  const cards = [];

  body.innerHTML = '';

  /* ---------------- toolbar ---------------- */
  const top = el('div', 'm-top');
  const intro = el('div', 'm-intro');
  const scoreBox = el('div', 'm-score');
  top.append(intro, scoreBox);
  body.appendChild(top);

  /* ---- lọc theo chủ đề: chỉ hiện khi lab có nhiều hơn 1 domain ---- */
  const DOMS = (data.domains || []).filter((d) => MS.some((m) => m.domain === d.id));
  let domFilter = '';
  const qCount = (domainId) => MS.reduce((a, m) => a + (domainId && m.domain !== domainId ? 0 : m.questions.length), 0);

  const bar = el('div', 'm-filter');
  bar.innerHTML = `<input type="text" id="m-q" placeholder="Tìm bài theo tên / file / tactic…">
    <select id="m-kind">
      <option value="">Mọi loại bài</option>
      <option value="deep">Phân tích sâu (${nDeep})</option>
      <option value="drill">Drill nhanh (${MS.length - nDeep})</option>
    </select>
    <select id="m-tactic"><option value="">Mọi tactic</option></select>
    <label class="m-check"><input type="checkbox" id="m-todo"> Chưa xong</label>
    <button class="btn" id="m-expand" style="min-width:0">Mở tất cả</button>
    <button class="btn" id="m-collapse" style="min-width:0">Thu gọn</button>`;
  body.appendChild(bar);

  const list = el('div', 'm-list');
  body.appendChild(list);

  if (DOMS.length > 1) {
    const chips = el('div', 'm-doms');
    const mk = (label, id, accent) => {
      const b = el('button', 'm-chip' + (domFilter === id ? ' active' : ''), label);
      if (accent) b.style.setProperty('--dom-color', accent);
      b.onclick = () => {
        domFilter = id;
        $$('.m-chip', chips).forEach((x) => x.classList.remove('active'));
        b.classList.add('active');
        applyFilter();
        paintScore();
      };
      return b;
    };
    chips.appendChild(mk('Tất cả chủ đề (' + MS.length + ')', ''));
    DOMS.forEach((d) => chips.appendChild(mk(d.short || d.label, d.id, d.accent)));
    bar.parentNode.insertBefore(chips, bar);
  }

  Array.from(new Set(MS.filter((m) => m.kind !== 'drill').map((m) => m.tactic.split('(')[0].trim())))
    .sort().forEach((t) => {
      const o = document.createElement('option');
      o.value = t; o.textContent = t;
      bar.querySelector('#m-tactic').appendChild(o);
    });

  intro.innerHTML = `<b>${MS.length} bài · ${totalQ} câu hỏi · phủ ${new Set(MS.map((m) => m.file)).size} file .evtx</b><br>
    <b>${nDeep} bài phân tích sâu</b> (từng kỹ thuật ATT&CK, câu hỏi điều tra) + <b>${MS.length - nDeep} bài drill nhanh</b>
    (đọc đúng số liệu cơ bản của từng file còn lại). Bấm tiêu đề để mở bài. Điều tra bằng
    <i>Open file</i>, hoặc mở <i>Hint + lệnh gợi ý</i> rồi bấm <i>chạy</i> một trong 3 lệnh ngắn (đếm → xem 5 event đầu → lọc theo ID). Gõ trả lời rồi <i>Check</i> (hoặc Enter). Điểm lưu trên máy bạn.`;

  function countOks() {
    let n = 0;
    Object.keys(state).forEach((mi) => {
      Object.keys(state[mi] || {}).forEach((qi) => { if (state[mi][qi] === 'ok') n++; });
    });
    return n;
  }

  function countOksIn(pred) {
    let n = 0;
    Object.keys(state).forEach((mi) => {
      const m = MS[Number(mi)];
      if (!m || (pred && !pred(m))) return;
      Object.keys(state[mi] || {}).forEach((qi) => { if (state[mi][qi] === 'ok') n++; });
    });
    return n;
  }

  function paintScore() {
    const n = countOksIn(domFilter ? (m) => m.domain === domFilter : null);
    const denom = qCount(domFilter);
    const pct = denom ? Math.round((n / denom) * 100) : 0;
    const pctTxt = pct === 0 && n > 0 ? '&lt;1' : pct;
    const dName = domFilter ? ((DOMS.find((d) => d.id === domFilter) || {}).short || '') : '';
    scoreBox.innerHTML = `<div class="m-score-num">${n}/${denom}</div>
      <div class="m-score-lab">câu đúng${dName ? ' · ' + esc(dName) : ''} · ${pctTxt}%</div>
      <div class="m-bar"><div class="m-bar-in" style="width:${Math.max(pct, 1)}%"></div></div>
      <button class="btn" id="m-reset" style="margin-top:7px;min-width:0;height:22px;font-size:11px">Reset điểm</button>`;
    scoreBox.querySelector('#m-reset').onclick = () => {
      if (!confirm('Xoá toàn bộ điểm đã làm?')) return;
      Object.keys(state).forEach((k) => delete state[k]);
      missionSaveState({});
      WM.close('missions');
      openMissions();
    };
  }

  function paintProgress(mi) {
    const rec = cards[mi];
    const total = MS[mi].questions.length;
    let ok = 0;
    MS[mi].questions.forEach((q, qi) => { if ((state[mi] || {})[qi] === 'ok') ok++; });
    rec.card.dataset.done = ok === total ? '1' : '0';
    rec.card.dataset.ok = String(ok);
    const prog = rec.card.querySelector('.mprog');
    prog.textContent = `${ok}/${total}`;
    prog.className = 'mprog' + (ok === total ? ' done' : '');
    if (rec.built) {
      const badges = rec.bodies.querySelectorAll('.q-badge');
      MS[mi].questions.forEach((q, qi) => {
        const b = badges[qi];
        if (!b) return;
        if ((state[mi] || {})[qi] === 'ok') { b.classList.add('ok'); b.textContent = '✓'; }
        else { b.classList.remove('ok'); b.textContent = String(qi + 1); }
      });
    }
    paintScore();
    scheduleFilter();
  }

  /* ---------------- build one mission body (lazy) ---------------- */
  function buildBody(mi, rec) {
    const m = MS[mi];
    const card = rec.card;
    const mbody = rec.card.querySelector('.mbody');
    rec.built = true;
    rec.bodies = mbody;

    const fileLine = el('div', 'mfile');
    fileLine.textContent = m.file;
    mbody.appendChild(fileLine);

    const row = el('div', 'mrow');
    const bOpen = el('button', 'btn primary', 'Open file');
    bOpen.onclick = async () => {
      if (!EV.files) await EV.loadIndex();
      const f = EV.files.find((x) => x.path === m.file) || EV.files.find((x) => x.name === m.file.split('/').pop());
      if (!f) { WM.toast('Không tìm thấy file trong dataset.'); return; }
      App.addCase(f.id);
      openEventViewer({ fileId: f.id });
      WM.focus('missions');
    };
    const psCmds = m.commands && m.commands.length ? m.commands : (m.command ? [m.command] : []);
    const shCmds = m.commandsBash || [];
    function runCmd(kind, cmd) {
      openTerminal(kind === 'bash' ? 'bash' : 'ps');
      let n = 0;
      const go = () => {
        const t = Terminals[kind === 'bash' ? 'bash' : 'ps'];
        if (t && t.run) { t.run(cmd); return; }
        if (n++ < 25) setTimeout(go, 80);
      };
      setTimeout(go, 160);
    }
    const bRun = el('button', 'btn', 'Chạy lệnh 1');
    bRun.onclick = () => { if (psCmds.length) runCmd('ps', psCmds[0]); };
    const bHint = el('button', 'btn', 'Hint + lệnh gợi ý');
    const hintBox = el('div', 'mhint');
    hintBox.style.display = 'none';
    const hintTxt = el('div', 'mhint-text');
    hintTxt.textContent = m.hint || '';
    hintBox.appendChild(hintTxt);
    function cmdGroup(title, kind, list) {
      if (!list.length) return;
      const cl = el('div', 'mcmds');
      cl.appendChild(el('div', 'mcmd-title', title));
      list.forEach((c, i) => {
        const cli = el('div', 'mcmd');
        const code = el('code', '', esc(c));
        const run = el('button', 'btn mcmd-run', 'chạy');
        run.onclick = () => runCmd(kind, c);
        cli.append(el('span', 'mcmd-n', String(i + 1)), code, run);
        cl.appendChild(cli);
      });
      hintBox.appendChild(cl);
    }
    cmdGroup('PowerShell — object pipeline', 'ps', psCmds);
    cmdGroup('Linux shell — text/JSON pipeline', 'bash', shCmds);
    const altNote = el('div', 'mcmd-note');
    altNote.innerHTML = 'Câu trả lời được chấm theo <b>giá trị</b>, không theo lệnh — dùng <code>jq</code>, <code>grep/rg</code>, ' +
      '<code>chainsaw</code> hay <code>Where-Object</code> cách nào cũng được.';
    hintBox.appendChild(altNote);
    bHint.onclick = () => { hintBox.style.display = hintBox.style.display === 'none' ? '' : 'none'; };
    row.append(bOpen, bRun, bHint);
    mbody.append(row, hintBox);

    const qWrap = el('div', 'q-wrap');
    m.questions.forEach((q, qi) => buildQuestion(mi, qi, m, q, qWrap, card));
    mbody.appendChild(qWrap);

    if (m.kind !== 'drill') {
      const tag = el('span', 'q-pill', '');
      tag.textContent = m.kind === 'drill' ? 'drill' : 'phân tích';
      card.querySelector('header').insertBefore(tag, card.querySelector('.mprog'));
    }
  }

  async function fetchAnswer(mi, qi) {
    const key = mi + ':' + qi;
    if (ANS_CACHE.has(key)) return ANS_CACHE.get(key);
    const r = await fetch('/api/missions/reveal', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mission: mi, question: qi }),
    });
    const d = await r.json();
    if (d.error) throw new Error(d.error);
    const txt = d.answer || '';
    ANS_CACHE.set(key, txt);
    return txt;
  }

  /* Warm the cache for one mission (max 3 requests in flight) after the user
     reveals something, so the next clicks are already answered. */
  function prefetchAnswers(mi, skipQi) {
    const n = MS[mi].questions.length;
    let next = 0, running = 0;
    const pump = () => {
      while (running < 3 && next < n) {
        const qi = next++;
        if (qi === skipQi || ANS_CACHE.has(mi + ':' + qi)) continue;
        running++;
        fetchAnswer(mi, qi).catch(() => {}).finally(() => { running--; pump(); });
      }
    };
    pump();
  }

  function buildQuestion(mi, qi, m, q, qWrap, card) {
    const item = el('div', 'q-item');
    const qText = el('div', 'q-text');
    qText.innerHTML = `<span class="q-badge">${qi + 1}</span><span>${esc(q.q)}</span>
      ${q.type === 'open' ? '<span class="q-pill">tự luận</span>' : ''}`;
    const irow = el('div', 'q-row');
    const input = document.createElement('input');
    input.className = 'q-input';
    input.type = 'text';
    input.placeholder = q.place || 'Nhập câu trả lời…';
    input.spellcheck = false;
    const bCheck = el('button', 'btn', 'Check');
    const bShow = el('a', 'q-link', 'Xem đáp án');
    irow.append(input, bCheck, bShow);
    const fb = el('div', 'q-fb');
    const ans = el('div', 'q-ans');
    item.append(qText, irow, fb, ans);
    qWrap.appendChild(item);

    const markOk = () => {
      state[mi] = state[mi] || {};
      state[mi][qi] = 'ok';
      missionSaveState(state);
      input.classList.remove('bad');
      input.classList.add('ok');
      paintProgress(mi);
    };

    function selfMarkButton(label) {
      const wrap = el('div');
      const self = el('button', 'btn', label);
      self.style.marginTop = '6px';
      self.onclick = () => { markOk(); self.disabled = true; self.textContent = 'Đã tính điểm ✓'; };
      wrap.appendChild(self);
      return wrap;
    }

    async function doCheck() {
      const val = input.value.trim();
      fb.className = 'q-fb';
      fb.textContent = '';
      if (!val) { fb.className = 'q-fb bad'; fb.textContent = 'Hãy nhập câu trả lời trước.'; input.focus(); return; }
      bCheck.disabled = true;
      try {
        const r = await fetch('/api/missions/check', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ mission: mi, question: qi, input: val })
        });
        const d = await r.json();
        if (d.error) throw new Error(d.error);
        if (d.correct || d.answer) {
          ans.className = 'q-ans show';
          ans.dataset.manual = '0';
          ans.innerHTML = `<b>${d.correct ? 'Giải thích' : 'Đáp án'}:</b> ${esc(d.answer || '').replace(/\n/g, '<br>')}`;
        } else {
          ans.className = 'q-ans';
          ans.innerHTML = '';
        }
        if (d.correct) {
          fb.className = 'q-fb ok';
          fb.innerHTML = `<b>✓ ${esc(d.feedback)}</b>`;
          input.classList.remove('bad');
          if (q.type === 'open') ans.appendChild(selfMarkButton('Tôi trả lời đúng — tính điểm'));
          else markOk();
        } else {
          fb.className = 'q-fb bad';
          fb.innerHTML = `<b>✗ ${esc(d.feedback)}</b>`;
          input.classList.remove('ok');
          input.classList.add('bad');
        }
      } catch (e) {
        fb.className = 'q-fb bad';
        fb.textContent = 'Lỗi khi chấm: ' + e.message;
      } finally {
        bCheck.disabled = false;
      }
    }

    bCheck.onclick = doCheck;
    input.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); doCheck(); } });
    function showAnswer(txt) {
      ans.className = 'q-ans show';
      ans.dataset.manual = '1';
      ans.innerHTML = `<b>Đáp án</b>${esc(txt || '(chưa có đáp án cho câu này)').replace(/\n/g, '<br>')}`;
      if (q.type === 'open' && (state[mi] || {})[qi] !== 'ok') {
        ans.appendChild(selfMarkButton('Tôi đã trả lời đúng — tính điểm'));
      }
      if ((state[mi] || {})[qi] !== 'ok') {
        state[mi] = state[mi] || {};
        state[mi][qi] = 'revealed';
        missionSaveState(state);
      }
    }

    bShow.onclick = async () => {
      if (ans.classList.contains('show') && ans.dataset.manual === '1') {
        ans.classList.remove('show');
        ans.dataset.manual = '0';
        return;
      }
      const key = mi + ':' + qi;
      if (ANS_CACHE.has(key)) { showAnswer(ANS_CACHE.get(key)); return; }   // instant
      ans.className = 'q-ans show';
      ans.innerHTML = '<b>Đáp án</b><span class="q-loading">Đang lấy đáp án…</span>';
      bShow.classList.add('busy');
      try {
        const txt = await fetchAnswer(mi, qi);
        showAnswer(txt);
        prefetchAnswers(mi, qi);      // các câu còn lại của bài này sẽ hiện tức thì
      } catch (e) {
        ans.className = 'q-ans';
        WM.toast('Không lấy được đáp án: ' + (e.message || e));
      } finally {
        bShow.classList.remove('busy');
      }
    };

    if ((state[mi] || {})[qi] === 'ok') {
      input.classList.add('ok');
      fb.className = 'q-fb ok';
      fb.innerHTML = '<b>✓ Bạn đã trả lời đúng câu này.</b>';
    }
    if (ANS_CACHE.has(mi + ':' + qi)) showAnswer(ANS_CACHE.get(mi + ':' + qi));
  }

  /* ---------------- mission cards ---------------- */
  let filterTimer = 0;
  function scheduleFilter() {
    if (filterTimer) return;
    filterTimer = requestAnimationFrame(() => { filterTimer = 0; applyFilter(); });
  }

  MS.forEach((m, mi) => {
    const card = el('div', 'mission');
    card.dataset.search = (m.title + ' ' + m.file + ' ' + m.tactic).toLowerCase();
    card.dataset.tactic = m.tactic.split('(')[0].trim();
    card.dataset.kind = m.kind || 'deep';
    card.dataset.domain = m.domain || '';
    card.dataset.file = m.file || '';
    const head = el('header');
    head.innerHTML = `<span class="chev">▾</span><div class="num">${mi + 1}</div><h3>${esc(m.title)}</h3>
      <span class="mtactic">${esc(m.tactic)}</span>
      <span class="mprog">0/${m.questions.length}</span>`;
    const mbody = el('div', 'mbody');
    card.append(head, mbody);
    list.appendChild(card);
    const rec = { card, built: false, bodies: null };
    cards.push(rec);

    head.tabIndex = 0;
    head.setAttribute('role', 'button');
    head.setAttribute('aria-expanded', mi === 0 ? 'true' : 'false');
    head.addEventListener('keydown', (e) => {
      if (e.target !== head) return;
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); head.click(); }
    });
    head.onclick = () => {
      const opening = !card.classList.contains('open');
      head.setAttribute('aria-expanded', opening ? 'true' : 'false');
      card.classList.toggle('open');
      if (opening && !rec.built) { buildBody(mi, rec); paintProgress(mi); }
    };
    if (mi === 0) { card.classList.add('open'); buildBody(mi, rec); }
    paintProgress(mi);
  });

  /* ---------------- filtering ---------------- */
  function applyFilter() {
    const q = (bar.querySelector('#m-q').value || '').trim().toLowerCase();
    const k = bar.querySelector('#m-kind').value;
    const t = bar.querySelector('#m-tactic').value;
    const todo = bar.querySelector('#m-todo').checked;
    let shown = 0;
    cards.forEach((rec) => {
      const c = rec.card;
      let ok = true;
      if (q && !c.dataset.search.includes(q)) ok = false;
      if (k && c.dataset.kind !== k) ok = false;
      if (t && c.dataset.tactic !== t) ok = false;
      if (todo && c.dataset.done === '1') ok = false;
      if (domFilter && c.dataset.domain !== domFilter) ok = false;
      c.style.display = ok ? '' : 'none';
      if (ok) shown++;
    });
    let empty = list.querySelector('.m-empty');
    if (!shown) {
      if (!empty) { empty = el('div', 'lv-empty m-empty', 'Không có bài nào khớp filter.'); list.appendChild(empty); }
    } else if (empty) empty.remove();
  }

  bar.querySelector('#m-q').oninput = applyFilter;
  bar.querySelector('#m-kind').onchange = applyFilter;
  bar.querySelector('#m-tactic').onchange = applyFilter;
  bar.querySelector('#m-todo').onchange = applyFilter;
  bar.querySelector('#m-expand').onclick = async () => {
    const todo = [];
    cards.forEach((rec, mi) => {
      if (rec.card.style.display === 'none') return;
      rec.card.classList.add('open');
      if (!rec.built) todo.push([mi, rec]);
    });
    if (!todo.length) return;
    /* build the question blocks in small chunks: 278 bài × nhiều câu would freeze the tab in one go */
    const btn = bar.querySelector('#m-expand');
    const old = btn.textContent;
    for (let i = 0; i < todo.length; i += 12) {
      todo.slice(i, i + 12).forEach(([mi, rec]) => { buildBody(mi, rec); paintProgress(mi); });
      btn.textContent = `Đang mở ${Math.min(i + 12, todo.length)}/${todo.length}…`;
      await new Promise((r) => setTimeout(r, 0));
    }
    btn.textContent = old;
  };
  bar.querySelector('#m-collapse').onclick = () => cards.forEach((rec) => rec.card.classList.remove('open'));

  paintScore();
  applyFilter();
  return win;
}
