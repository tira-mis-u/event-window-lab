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

async function openMissions(opts) {
  const wantFile = (opts && opts.file) || '';
  if (WM.exists('missions')) {
    WM.focus('missions');
    const target = wantFile && Array.from(document.querySelectorAll('.mission')).find(
      (c) => c.dataset.file === wantFile);
    if (target) {
      target.classList.add('open');
      target.scrollIntoView({ block: 'center' });
      target.querySelector('header').click();
    }
    return;
  }
  const body = el('div', 'missions');
  body.innerHTML = '<div class="lv-empty">Đang tải bài tập…</div>';
  const win = WM.create({ id: 'missions', title: 'Lab Missions', icon: 'i-mission', w: 1000, h: 740, x: 110, y: 20, body });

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
    <button class="btn" id="m-exam" style="min-width:0">Thi thử 15′</button>
    <button class="btn" id="m-expand" style="min-width:0">Mở tất cả</button>
    <button class="btn" id="m-collapse" style="min-width:0">Thu gọn</button>`;
  body.appendChild(bar);

  const examBar = el('div', 'm-exambar');
  examBar.style.display = 'none';
  body.appendChild(examBar);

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

  intro.innerHTML = `<b>${MS.length} bài, ${totalQ} câu hỏi, phủ ${new Set(MS.map((m) => m.file)).size} file .evtx</b>.
    Trong đó ${nDeep} bài phân tích sâu đi theo từng kỹ thuật ATT&CK, ${MS.length - nDeep} bài còn lại là drill
    nhanh để đọc đúng số liệu cơ bản của mỗi file. Bấm tiêu đề để mở bài, mở file bằng <i>Mở file</i> rồi tự
    điều tra, hoặc mở <i>Gợi ý và lệnh</i> và bấm chạy một trong ba lệnh ngắn: đếm số event, xem 5 event
    đầu, lọc theo ID. Gõ đáp án rồi bấm <i>Kiểm tra</i> hoặc Enter. Điểm lưu trong máy bạn.`;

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
      <button class="btn" id="m-reset" style="margin-top:7px;min-width:0;height:22px;font-size:11px">Xoá điểm</button>`;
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
    const bOpen = el('button', 'btn primary', 'Mở file');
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
    const bHint = el('button', 'btn', 'Gợi ý và lệnh');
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
        const run = el('button', 'btn mcmd-run', 'Chạy');
        run.onclick = () => runCmd(kind, c);
        cli.append(el('span', 'mcmd-n', String(i + 1)), code, run);
        cl.appendChild(cli);
      });
      hintBox.appendChild(cl);
    }
    cmdGroup('PowerShell, pipeline trên object', 'ps', psCmds);
    cmdGroup('Linux shell, pipeline văn bản và JSON', 'bash', shCmds);
    const altNote = el('div', 'mcmd-note');
    altNote.innerHTML = 'Câu trả lời được chấm theo <b>giá trị</b>, không theo lệnh. Dùng <code>jq</code>, <code>grep/rg</code>, ' +
      '<code>chainsaw</code> hay <code>Where-Object</code> cách nào cũng được.';
    hintBox.appendChild(altNote);
    bHint.onclick = () => { hintBox.style.display = hintBox.style.display === 'none' ? '' : 'none'; };
    bRun.classList.add('m-runbtn');
    bHint.classList.add('m-hintbtn');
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
    const bCheck = el('button', 'btn', 'Kiểm tra');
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
          if (q.type === 'open') ans.appendChild(selfMarkButton('Tôi trả lời đúng, tính điểm'));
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
        ans.appendChild(selfMarkButton('Tôi đã trả lời đúng, tính điểm'));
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
    card.dataset.mi = String(mi);
    const head = el('header');
    head.innerHTML = `<span class="chev"><svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg></span><div class="num">${mi + 1}</div><h3>${esc(m.title)}</h3>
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

  /* ---------------- thi thử: 6 bài ngẫu nhiên, 15 phút, không hint/không đáp án ---------------- */
  const EXAM_KEY = 'evtxlab.exam.v1';
  let EXAM = null;    // {set:Set<mi>, endAt, started, mins}

  function examPool() {
    const pool = [];
    MS.forEach((m, mi) => { if (m.kind !== 'drill') pool.push(mi); });
    return pool;
  }

  function loadBest() {
    try { return JSON.parse(localStorage.getItem(EXAM_KEY)) || null; } catch (e) { return null; }
  }

  function paintExamBar() {
    if (!EXAM) { examBar.style.display = 'none'; return; }
    const left = Math.max(0, Math.round((EXAM.endAt - Date.now()) / 1000));
    const mm = String(Math.floor(left / 60)).padStart(2, '0');
    const ss = String(left % 60).padStart(2, '0');
    const total = Array.from(EXAM.set).reduce((a, mi) => a + MS[mi].questions.length, 0);
    const ok = Array.from(EXAM.set).reduce((a, mi) => a + MS[mi].questions.filter((q, qi) => (state[mi] || {})[qi] === 'ok').length, 0);
    examBar.style.display = '';
    examBar.innerHTML = `<span class="ex-clock${left <= 120 ? ' low' : ''}">⏱ ${mm}:${ss}</span>
      <span class="ex-info"><b>${EXAM.set.size} bài · ${ok}/${total} câu đúng</b>. Chế độ thi: không hint, không xem đáp án</span>
      <button class="btn" id="ex-submit" style="min-width:0">Nộp bài</button>`;
    examBar.querySelector('#ex-submit').onclick = () => finishExam(false);
    if (left <= 0) finishExam(true);
  }

  function startExam() {
    const pool = examPool();
    for (let i = pool.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [pool[i], pool[j]] = [pool[j], pool[i]];
    }
    const mins = 15;
    EXAM = { set: new Set(pool.slice(0, 6)), endAt: Date.now() + mins * 60000, started: Date.now(), mins };
    document.body.classList.add('exam-mode');
    bar.querySelector('#m-q').value = '';
    bar.querySelector('#m-kind').value = '';
    bar.querySelector('#m-tactic').value = '';
    bar.querySelector('#m-todo').checked = false;
    domFilter = '';
    $$('.m-chip', body).forEach((c, i) => c.classList.toggle('active', i === 0));
    cards.forEach((rec) => rec.card.classList.remove('open'));
    const first = Math.min.apply(null, Array.from(EXAM.set));
    cards[first].card.classList.add('open');
    if (!cards[first].built) { buildBody(first, cards[first]); }
    applyFilter();
    paintExamBar();
    examTimer = setInterval(paintExamBar, 1000);
    opac();
  }

  let examTimer = 0;
  function finishExam(byTimer) {
    if (!EXAM) return;
    clearInterval(examTimer);
    examTimer = 0;
    const used = Math.round((Date.now() - EXAM.started) / 1000);
    let ok = 0, total = 0;
    Array.from(EXAM.set).forEach((mi) => {
      MS[mi].questions.forEach((q, qi) => {
        total++;
        if ((state[mi] || {})[qi] === 'ok') ok++;
      });
    });
    const best = loadBest();
    const score = total ? Math.round((ok / total) * 100) : 0;
    const better = !best || score > best.score || (score === best.score && used < best.used);
    if (better) { try { localStorage.setItem(EXAM_KEY, JSON.stringify({ score, used, at: Date.now() })); } catch (e) { } }
    const dlg = el('div', 'exam-result');
    dlg.innerHTML = `<h3>${byTimer ? 'Hết giờ' : 'Nộp bài'}</h3>
      <div class="ex-big">${ok}/${total} câu đúng · ${score}%</div>
      <div class="ex-sub">Thời gian: ${String(Math.floor(used / 60)).padStart(2, '0')}:${String(used % 60).padStart(2, '0')}
        ${best ? ` · kỷ lục trước: ${best.score}% trong ${Math.floor(best.used / 60)}′` : ''}
        ${better ? ' · <b>kỷ lục mới</b>' : ''}</div>
      <div class="ex-tip">Điểm chỉ tính các câu đã Check đúng trong đề. Xem lại bài bằng cách thoát chế độ thi rồi mở đáp án.</div>`;
    const row = el('div', 'ex-row');
    const bAgain = el('button', 'btn primary', 'Đề khác');
    bAgain.onclick = () => { dlg.remove(); startExam(); };
    const bOut = el('button', 'btn', 'Thoát chế độ thi');
    bOut.onclick = () => { dlg.remove(); stopExam(); };
    row.append(bAgain, bOut);
    dlg.appendChild(row);
    const host = body.closest('.win') || body;
    host.appendChild(dlg);
  }

  function stopExam() {
    EXAM = null;
    clearInterval(examTimer);
    examTimer = 0;
    document.body.classList.remove('exam-mode');
    examBar.style.display = 'none';
    applyFilter();
    paintScore();
  }
  function opac() { applyFilter(); }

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
      if (EXAM && !EXAM.set.has(Number(c.dataset.mi))) ok = false;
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
  bar.querySelector('#m-exam').onclick = () => { if (EXAM) { stopExam(); return; } startExam(); };

  paintScore();
  applyFilter();
  if (wantFile) {
    const idx = MS.findIndex((m) => m.file === wantFile);
    if (idx >= 0) {
      cards.forEach((rec) => rec.card.classList.remove('open'));
      cards[idx].card.classList.add('open');
      if (!cards[idx].built) buildBody(idx, cards[idx]);
      cards[idx].card.scrollIntoView({ block: 'center' });
    }
  }
  const best = loadBest();
  if (best) {
    const b = el('span', 'm-best');
    b.textContent = `Kỷ lục thi thử: ${best.score}% · ${Math.floor(best.used / 60)}′${String(best.used % 60).padStart(2, '0')}`;
    scoreBox.appendChild(b);
  }
  return win;
}
