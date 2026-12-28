/* Dataset Explorer window: browse all 278 .evtx files + deep search */
function openExplorer() {
  if (WM.exists('exp')) { WM.focus('exp'); return; }
  const body = el('div', 'exp');
  const top = el('div', 'exp-top');
  top.innerHTML = `<input type="text" id="fsearch" placeholder="Lọc theo tên file / tactic / event id…">
                   <input type="text" id="dsearch" placeholder="Tìm trong nội dung event (text)…" style="max-width:250px">
                   <button class="btn" id="dsearch-go" style="min-width:64px">Search</button>`;
  const eBody = el('div', 'exp-body');
  const list = el('div', 'exp-list');
  const side = el('div', 'exp-side');
  eBody.append(list, side);
  body.append(top, eBody);

  let selected = null;
  let mode = 'files';

  function renderFiles(q) {
    list.innerHTML = '';
    const ql = (q || '').toLowerCase();
    const groups = {};
    EV.files.forEach((f) => {
      if (ql && !(f.path.toLowerCase().includes(ql) || f.name.toLowerCase().includes(ql)
        || Object.keys(f.eventIds).some((e) => e === ql))) return;
      (groups[f.folder] = groups[f.folder] || []).push(f);
    });
    if (!Object.keys(groups).length) {
      list.innerHTML = `<div class="lv-empty">Không có file nào khớp “${esc(ql)}”.<br><br>
        Thử từ khoá ngắn hơn (vd <b>sysmon</b>, <b>lsass</b>) hoặc xoá ô lọc.</div>`;
      return;
    }
    Object.entries(groups).forEach(([folder, files]) => {
      const h = el('div', 'exp-folder');
      h.innerHTML = `<svg style="width:14px;height:14px"><use href="#i-folder"/></svg>
        <span>${esc(folder)}</span><span style="margin-left:auto;color:#8a8a8a;font-weight:400">${files.length} file · ${files.reduce((a, b) => a + b.count, 0).toLocaleString()} events</span>`;
      list.appendChild(h);
      files.forEach((f) => {
        const d = el('div', 'exp-file');
        d.innerHTML = `<svg style="width:13px;height:13px"><use href="#i-log"/></svg>
          <span class="fname">${esc(f.name)}</span>
          <span class="fcount">${f.count} · ${Object.keys(f.channels).map((c) => c.split('/')[0].replace('Microsoft-Windows-', '')).join(', ')}</span>`;
        d.title = f.path;
        d.onclick = () => { selected = f; $$('.exp-file', list).forEach((x) => x.classList.remove('sel')); d.classList.add('sel'); renderSide(f); };
        d.ondblclick = () => { App.addCase(f.id); openEventViewer({ fileId: f.id }); };
        list.appendChild(d);
      });
    });
    if (!list.children.length) list.innerHTML = '<div class="lv-empty">Không có file nào khớp.</div>';
  }

  function renderSide(f) {
    if (!f) {
      side.innerHTML = `<h4>Dataset</h4>
        <div class="kv"><b>${EV.stats.files}</b> file .evtx</div>
        <div class="kv"><b>${EV.stats.events.toLocaleString()}</b> event đã parse</div>
        <div class="kv" style="margin-top:8px;line-height:1.6">Double-click một file để mở trong Event Viewer.<br>
        Nút “Add to case” để PowerShell đọc file đó bằng <code>-LogName</code>.</div>
        <h4 style="margin-top:12px">Tactic</h4>
        ${Object.entries(EV.stats.folders).sort((a, b) => b[1] - a[1]).map(([k, v]) => `<div class="kv">${esc(k)} <span style="color:#777">(${v})</span></div>`).join('')}`;
      return;
    }
    const chans = Object.entries(f.channels).map(([c, n]) => `<div class="kv">${esc(c)} <span style="color:#777">(${n})</span></div>`).join('');
    const ids = Object.entries(f.eventIds).slice(0, 12).map(([e, n]) => `${e}×${n}`).join(', ');
    side.innerHTML = `<h4>Selected log</h4>
      <div class="kv"><b>${esc(f.name)}</b></div>
      <div class="path">${esc(f.path)}</div>
      <div class="kv" style="margin-top:6px"><b>Events:</b> ${f.count}</div>
      <div class="kv"><b>Size:</b> ${fmtSize(f.size)}</div>
      <div class="kv"><b>Computer:</b> ${esc((f.computers || []).join(', ') || 'n/a')}</div>
      <div class="kv"><b>Time range:</b><br>${esc(fmtTime(f.first))}<br>→ ${esc(fmtTime(f.last))}</div>
      <div class="kv"><b>SHA256:</b><br><span style="font-size:10px;word-break:break-all;color:#555">${esc(f.sha256)}</span></div>
      <h4 style="margin-top:10px">Channels</h4>${chans}
      <h4 style="margin-top:10px">Top Event IDs</h4><div class="kv" style="font-size:11px">${esc(ids)}</div>
      <div style="display:flex;flex-direction:column;gap:5px;margin-top:10px">
        <button class="btn" id="btn-open" style="width:100%">Open in Event Viewer</button>
        <button class="btn" id="btn-case" style="width:100%">Add to case</button>
        <button class="btn" id="btn-ps" style="width:100%">Run Get-WinEvent</button>
        <button class="btn" id="btn-dl" style="width:100%">Download .evtx</button>
      </div>`;
    side.querySelector('#btn-open').onclick = () => { App.addCase(f.id); openEventViewer({ fileId: f.id }); };
    side.querySelector('#btn-case').onclick = () => { App.addCase(f.id); WM.toast(`Đã thêm vào case: ${esc(f.name)} — PowerShell <code>-LogName</code> giờ đọc được file này.`); };
    side.querySelector('#btn-ps').onclick = () => {
      App.addCase(f.id);
      openTerminal('ps');
      setTimeout(() => {
        const t = Terminals.ps;
        if (t) { t.input.value = `Get-WinEvent -Path "${f.path}" -Oldest | Select-Object TimeCreated,Id,ProviderName -First 20`; t.input.focus(); }
      }, 220);
    };
    side.querySelector('#btn-dl').onclick = () => { window.open(`/api/file/${f.id}/download`, '_blank'); };
  }

  async function deepSearch(q) {
    mode = 'search';
    list.innerHTML = '<div class="lv-empty">Searching…</div>';
    const r = await fetch('/api/search?q=' + encodeURIComponent(q) + '&limit=300');
    const d = await r.json();
    list.innerHTML = '';
    const h = el('div', 'exp-folder');
    h.innerHTML = `<svg style="width:14px;height:14px"><use href="#i-search"/></svg><span>${d.hits.length} event khớp “${esc(q)}”</span>`;
    list.appendChild(h);
    d.hits.forEach((hit) => {
      const row = el('div', 'exp-file');
      row.innerHTML = `<svg style="width:13px;height:13px"><use href="#${levelIcon(hit.lvl)}"/></svg>
        <span class="fname">${esc(fmtTime(hit.t))} · ID ${hit.eid} · ${esc(hit.prov)}</span>
        <span class="fcount">${esc(hit.name)}</span>`;
      row.title = `${hit.prov} · event ${hit.eid} · ${hit.name}`;
      row.onclick = () => {
        App.addCase(hit.fileId);
        openEventViewer({ fileId: hit.fileId, q });
      };
      list.appendChild(row);
    });
    if (!d.hits.length) list.innerHTML = '<div class="lv-empty">Không tìm thấy.</div>';
    side.innerHTML = `<h4>Search</h4><div class="kv">Tìm “<b>${esc(q)}</b>” trong Message + EventData của cả 278 file.</div>
      <div class="kv" style="margin-top:8px">Click 1 kết quả để mở file đó trong Event Viewer với filter text.</div>`;
  }

  const fs = top.querySelector('#fsearch');
  fs.oninput = () => { if (mode !== 'files') { mode = 'files'; } renderFiles(fs.value.trim().toLowerCase()); };
  const ds = top.querySelector('#dsearch');
  const go = () => { if (ds.value.trim()) deepSearch(ds.value.trim()); };
  top.querySelector('#dsearch-go').onclick = go;
  ds.onkeydown = (e) => { if (e.key === 'Enter') go(); };

  if (!EV.files.length) {
    EV.loadIndex().then(() => { renderFiles(''); renderSide(null); });
  } else {
    renderFiles('');
    renderSide(null);
  }

  const dStat = (Domains.get('evtx') || {}).stats;
  const nFiles = dStat && dStat.files ? dStat.files : 278;
  WM.create({ id: 'exp', title: 'EVTX Dataset — ' + nFiles + ' saved logs', icon: 'i-db', domain: 'evtx',
              w: 900, h: 560, x: 110, y: 60, body });
}
