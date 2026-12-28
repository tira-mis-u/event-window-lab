/* ATT&CK Matrix: bản đồ điều tra theo kỹ thuật tấn công.
 *
 * Cửa sổ này chỉ làm một việc: cho biết một kỹ thuật để lại dấu vết gì trong dataset
 * (file nào, Event ID nào, soi trường nào) và mở ngay mấy event thật để đối chiếu.
 * Không có lệnh ở đây, lệnh nằm ở cửa sổ CLI Cheatsheet và Lệnh EVTX.
 */
const MX_STATE_KEY = 'evtxlab.matrix.v1';

/* Nghĩa tiếng Việt của 9 tactic có trong dataset — để không phải đoán thuật ngữ ATT&CK. */
const TAC_VI = {
  'Privilege Escalation': 'leo quyền, từ user thường lên admin hoặc SYSTEM',
  'Execution': 'chạy mã độc trên máy',
  'Credential Access': 'đánh cắp / dump mật khẩu, hash',
  'Lateral Movement': 'di chuyển sang máy khác',
  'Defense Evasion': 'né phát hiện & xoá dấu vết',
  'Persistence': 'cài cắm để tồn tại qua reboot',
  'Discovery': 'do thám máy/domain',
  'Command and Control': 'kênh điều khiển từ xa (C2)',
  'Defense Evasion / C2': 'né phát hiện và giữ kênh C2',
};

async function openMatrix() {
  if (WM.exists('matrix')) { WM.focus('matrix'); return; }
  const body = el('div', 'matrix');
  body.innerHTML = '<div class="lv-empty">Đang dựng matrix từ dataset…</div>';
  WM.create({
    id: 'matrix', title: 'ATT&CK Matrix (bản đồ kỹ thuật)',
    icon: 'i-matrix', w: 1100, h: 720, x: 120, y: 24, body,
  });

  let d;
  try {
    const r = await fetch('/api/matrix', { cache: 'no-store' });
    d = await r.json();
  } catch (e) {
    body.innerHTML = `<div class="lv-empty" style="color:#b00">Không tải được matrix: ${esc(e.message)}</div>`;
    return;
  }

  const TECHS = d.techniques || [];
  const TACS = d.tactics || [];
  const FIELDS = d.fields || {};
  let tac = '';
  let q = '';
  let sel = null;                 // technique đang chọn
  let tab = 'matrix';

  /* ---------------- khung ---------------- */
  body.innerHTML = '';
  const top = el('div', 'mx-top');
  top.innerHTML = `<div class="mx-tabs">
      <button class="mx-tab active" data-tab="matrix">Bảng kỹ thuật (${TECHS.length})</button>
      <button class="mx-tab" data-tab="lost">Khi mất log (${(d.fallback || []).length})</button>
    </div>
    <input type="text" id="mx-q" class="mx-q" placeholder="Tìm kỹ thuật / Txxxx / Event ID / tên file…">`;
  body.appendChild(top);

  const how = el('div', 'mx-how');
  how.innerHTML = `<div class="mx-step">Cột trái là các giai đoạn của một vụ tấn công: leo quyền, đánh cắp
      mật khẩu, di chuyển ngang, xoá dấu vết. Bấm vào một kỹ thuật trong bảng thì khung dưới hiện file chứa
      kỹ thuật đó, Event ID then chốt, các trường cần soi và hai event thật của chính file ấy. Cần lệnh lọc
      thì mở CLI Cheatsheet hoặc Lệnh EVTX.</div>`;
  body.appendChild(how);

  const howLost = el('div', 'mx-how');
  howLost.style.display = 'none';
  howLost.innerHTML = `<div class="mx-step">Mất một nguồn log thì dấu vết dạt sang nguồn khác. Mỗi thẻ dưới
      đây nói mất cái gì và tìm ở đâu; nút trong thẻ mở cửa sổ Lệnh EVTX để lấy lệnh cho nguồn còn lại.</div>`;
  body.appendChild(howLost);

  const wrap = el('div', 'mx-wrap');
  const side = el('div', 'mx-side');
  const main = el('div', 'mx-main');
  const detail = el('div', 'mx-detail');
  wrap.append(side, main);
  body.append(wrap, detail);

  $$('.mx-tab', top).forEach((b) => {
    b.onclick = () => {
      tab = b.dataset.tab;
      $$('.mx-tab', top).forEach((x) => x.classList.toggle('active', x === b));
      render();
    };
  });
  top.querySelector('#mx-q').oninput = (e) => { q = e.target.value.trim().toLowerCase(); render(); };

  function eidsOf(t) { return Object.keys(t.eventIds || {}); }
  function match(t) {
    if (tac && t.tactic !== tac) return false;
    if (!q) return true;
    const hay = (t.title + ' ' + t.tech + ' ' + t.tactic + ' ' + t.file + ' ' +
      eidsOf(t).join(' ')).toLowerCase();
    return hay.includes(q);
  }

  /* ---------------- sidebar: tactics ---------------- */
  function renderSide() {
    side.innerHTML = '';
    const all = el('button', 'mx-tac' + (tac === '' ? ' active' : ''));
    all.innerHTML = `<span class="mx-tac-name">Tất cả</span><span class="mx-tac-n">${TECHS.length}</span>`;
    all.onclick = () => { tac = ''; sel = null; render(); };
    side.appendChild(all);
    TACS.forEach((t) => {
      const b = el('button', 'mx-tac' + (tac === t.id ? ' active' : ''));
      b.innerHTML = `<span class="mx-tac-name">${esc(t.id)}<span class="mx-gloss">${esc(TAC_VI[t.id] || '')}</span></span>
        <span class="mx-tac-n">${t.nFiles}</span>`;
      b.title = `${t.nFiles} file · ${t.nEvents.toLocaleString()} event\n` +
        Object.entries(t.eventIds).slice(0, 8).map(([k, v]) => `ID ${k}: ${v}`).join('\n');
      b.onclick = () => { tac = t.id; sel = null; render(); };
      side.appendChild(b);
    });
    const hint = el('div', 'mx-side-note');
    hint.innerHTML = 'Số bên phải là số file .evtx của chiến thuật đó. Rê chuột lên một dòng<br>để xem Event ID xuất hiện nhiều nhất.';
    side.appendChild(hint);
  }

  /* ---------------- bảng kỹ thuật ---------------- */
  function renderMain() {
    main.innerHTML = '';
    if (tab === 'lost') { renderLost(); return; }

    const head = el('div', 'mx-head');
    head.innerHTML = `<div class="mx-c-tac">Tactic</div><div class="mx-c-tech">Technique</div>
      <div class="mx-c-title">Kỹ thuật trong dataset</div><div class="mx-c-eids">Event ID (thật)</div>
      <div class="mx-c-n">Event</div>`;
    const rows = el('div', 'mx-rows');

    const list = TECHS.filter(match);
    if (!list.length) {
      rows.innerHTML = '<div class="lv-empty">Không có kỹ thuật nào khớp. Xoá ô tìm kiếm hoặc chọn "Tất cả".</div>';
    }
    list.forEach((t) => {
      const r = el('div', 'mx-row' + (sel === t ? ' sel' : ''));
      const ids = eidsOf(t);
      r.innerHTML = `<div class="mx-c-tac">${esc(t.tactic)}</div>
        <div class="mx-c-tech"><b>${esc(t.tech || 'chưa rõ')}</b></div>
        <div class="mx-c-title">${esc(t.title)}</div>
        <div class="mx-c-eids">${ids.slice(0, 6).map((k) => `<span class="mx-eid">${esc(k)}</span>`).join('')}${ids.length > 6 ? '<span class="mx-eid more">+' + (ids.length - 6) + '</span>' : ''}</div>
        <div class="mx-c-n">${t.count.toLocaleString()}</div>`;
      r.onclick = () => { sel = t; renderMain(); renderDetail(); };
      rows.appendChild(r);
    });
    main.append(head, rows);
  }

  function renderLost() {
    const box = el('div', 'mx-lost');
    (d.fallback || []).forEach((f) => {
      const c = el('div', 'mx-lost-card');
      c.innerHTML = `<div class="mx-lost-t">Mất: ${esc(f.lost)}</div>
        <div class="mx-lost-w">${esc(f.what)}</div>
        <ul class="mx-lost-ul">${(f.where || []).map((w) => `<li>${esc(w)}</li>`).join('')}</ul>`;
      const b = el('button', 'btn', 'Tra lệnh cho nguồn này');
      b.onclick = () => openCookbook();
      c.appendChild(b);
      box.appendChild(c);
    });
    main.appendChild(box);
  }

  /* ---------------- khung chi tiết: trường cần soi + event thật của chính file đó ---------------- */
  function renderDetail() {
    detail.innerHTML = '';
    if (tab === 'lost') { detail.style.display = 'none'; return; }
    detail.style.display = '';
    if (!sel) {
      detail.innerHTML = `<div class="mx-d-hint" style="padding:6px 2px">Bấm vào một dòng kỹ thuật ở trên.
        Khung dưới sẽ hiện file chứa kỹ thuật đó, Event ID then chốt, các trường XML cần soi và hai event
        thật của chính file ấy.</div>`;
      return;
    }
    const t = sel;
    const ids = eidsOf(t);
    const withFields = ids.filter((k) => FIELDS[k]);
    const other = ids.filter((k) => !FIELDS[k]);

    const left = el('div', 'mx-d-left');
    left.innerHTML = `<div class="mx-d-t"><b>${esc(t.tech || '')}</b> ${esc(t.title)}</div>
      <div class="mx-d-meta">${esc(t.file)}. File có ${t.count.toLocaleString()} event.</div>`;
    const btnRow = el('div', 'mx-d-btns');
    const bOpen = el('button', 'btn primary', 'Mở file trong Event Viewer');
    bOpen.onclick = () => openFileInViewer(t);
    const bTrain = el('button', 'btn', 'Luyện bài này');
    bTrain.onclick = () => openMissionFor(t.file);
    btnRow.append(bOpen, bTrain);
    left.appendChild(btnRow);

    const fl = el('div', 'mx-fields');
    if (withFields.length) {
      withFields.forEach((k) => {
        const grp = el('div', 'mx-field-grp');
        grp.innerHTML = `<div class="mx-field-id">Event ID ${esc(k)}</div>
          <table class="mx-field-tab">${(FIELDS[k] || []).map(([f, why]) =>
            `<tr><th>${esc(f)}</th><td>${esc(why)}</td></tr>`).join('')}</table>`;
        fl.appendChild(grp);
      });
    } else {
      fl.innerHTML = `<div class="mx-d-hint">Chưa có bảng trường cho ${ids.map(esc).join(', ')}.
        Mở file rồi bấm đúp một event để đọc toàn bộ field ở tab Details.</div>`;
    }
    if (other.length) {
      const o = el('div', 'mx-d-hint');
      o.style.marginTop = '6px';
      o.textContent = 'Event ID khác trong file: ' + other.join(', ');
      fl.appendChild(o);
    }
    left.appendChild(fl);

    const right = el('div', 'mx-d-right');
    right.innerHTML = '<div class="mx-d-h">Event thật trong file</div>' +
      '<div class="mx-d-hint mx-ev-wait">Đang lấy event…</div>';
    detail.append(left, right);
    renderEvidence(t, right, withFields.length ? withFields : ids.slice(0, 1));
  }

  /* Lấy 2 event thật của đúng file này, đúng Event ID then chốt, rồi in các trường
     đang được khuyên soi kèm giá trị thật. Đây là phần khác hẳn Cheatsheet:
     Cheatsheet dạy lệnh, còn đây là bằng chứng. */
  function mix() {
    for (const v of arguments) {
      const s2 = String(v == null ? '' : v).trim();
      if (s2 && s2 !== 'None' && s2 !== 'null') return s2;
    }
    return '';
  }

  async function renderEvidence(t, host, ids) {
    if (t.fid == null) { host.innerHTML = '<div class="mx-d-hint">Không có file.</div>'; return; }
    try {
      const want = ids.map(Number).slice(0, 2);
      const r = await fetch('/api/query', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ files: [t.fid], eids: want, limit: 60 }),
      });
      const d2 = await r.json();
      const all = d2.events || [];
      // một event thật cho mỗi Event ID then chốt, lấy cái sớm nhất của ID đó
      const evs = want.map((id) => all.find((e) => Number(e.eid) === id)).filter(Boolean);
      if (!evs.length) {
        host.innerHTML = '<div class="mx-d-hint">Không lấy được event mẫu.</div>';
        return;
      }
      host.innerHTML = '<div class="mx-d-h">Event thật trong file</div>';
      evs.forEach((e) => {
        const box = el('div', 'mx-ev');
        const head = el('div', 'mx-ev-h');
        head.innerHTML = `<span class="mx-ev-eid">ID ${esc(String(e.eid))}</span>
          <span>${esc(String(e.t || '').replace('T', ' ').slice(0, 19))} UTC</span>
          <span class="mx-d-hint">${esc(mix(e.taskCat, e.prov, e.chan))}</span>`;
        box.appendChild(head);
        const keys = ((FIELDS[String(e.eid)] || []).map(([f]) => f)).filter((k) => e.data && e.data[k]);
        if (keys.length) {
          const tab = el('table', 'mx-field-tab');
          keys.slice(0, 5).forEach((k) => {
            const tr = el('tr');
            const th = el('th', null, esc(k));
            const td = el('td', null, esc(String(e.data[k]).slice(0, 160)));
            tr.append(th, td);
            tab.appendChild(tr);
          });
          box.appendChild(tab);
        } else {
          box.appendChild(el('div', 'mx-d-hint', esc(String(e.msg || '').split('\n').slice(0, 3).join(' '))));
        }
        box.onclick = () => { App.addCase(t.fid); openEventViewer({ fileId: t.fid }); };
        box.title = 'Bấm để mở file này trong Event Viewer';
        host.appendChild(box);
      });
    } catch (e) {
      host.innerHTML = `<div class="mx-d-hint">Lỗi lấy event: ${esc(e.message)}</div>`;
    }
  }

  function openMissionFor(file) {
    openMissions({ file });
  }

  function openFileInViewer(t) {
    if (t.fid == null) { WM.toast('Không tìm thấy file trong dataset.'); return; }
    App.addCase(t.fid);
    openEventViewer({ fileId: t.fid });
  }

  function render() {
    side.style.display = tab === 'lost' ? 'none' : '';
    how.style.display = tab === 'lost' ? 'none' : '';
    howLost.style.display = tab === 'lost' ? '' : 'none';
    renderSide();
    renderMain();
    renderDetail();
  }
  render();

  const note = el('div', 'mx-note');
  note.textContent = d.note || '';
  body.appendChild(note);
}
