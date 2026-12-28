/* Lệnh EVTX — cookbook: lệnh đặc thù cho event log, có ghi rõ lệnh nào chạy được ngay
 * trong lab (đã kiểm trên dataset này) và lệnh nào phải chạy trên máy Windows thật. */
async function openCookbook() {
  if (WM.exists('cookbook')) { WM.focus('cookbook'); return; }
  const body = el('div', 'cook');
  body.innerHTML = '<div class="lv-empty">Đang tải cookbook…</div>';
  WM.create({ id: 'cookbook', title: 'Lệnh EVTX (tra theo tình huống)', icon: 'i-cmd', w: 1040, h: 720, x: 130, y: 26, body });

  let d;
  try {
    const r = await fetch('/api/cookbook', { cache: 'no-store' });
    d = await r.json();
  } catch (e) {
    body.innerHTML = `<div class="lv-empty" style="color:#b00">Không tải được cookbook: ${esc(e.message)}</div>`;
    return;
  }

  body.innerHTML = '';
  const top = el('div', 'cook-top');
  top.innerHTML = `<div class="cook-note">${esc(d.note || '')}</div>
    <input type="text" class="cook-q" placeholder="Tìm lệnh / mục đích…">`;
  body.appendChild(top);

  const list = el('div', 'cook-list');
  body.appendChild(list);

  const GROUPS = d.groups || [];
  let q = '';
  top.querySelector('.cook-q').oninput = (e) => { q = e.target.value.trim().toLowerCase(); render(); };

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

  function render() {
    list.innerHTML = '';
    let shown = 0;
    GROUPS.forEach((g) => {
      const rows = (g.rows || []).filter((r) => !q ||
        (r.title + ' ' + r.why + ' ' + r.cmd).toLowerCase().includes(q));
      if (!rows.length) return;
      shown += rows.length;
      const sec = el('section', 'cook-grp');
      const h = el('div', 'cook-h');
      h.innerHTML = `<b>${esc(g.title)}</b><span class="cook-why">${esc(g.why || '')}</span>`;
      sec.appendChild(h);
      rows.forEach((r) => {
        const card = el('div', 'cook-card');
        const inLab = r.kind === 'ps' || r.kind === 'bash';
        const badge = inLab
          ? `<span class="cook-badge ok">${r.kind === 'ps' ? 'PowerShell' : 'bash'} · chạy được trong lab</span>`
          : '<span class="cook-badge out">cần Windows thật / tool ngoài</span>';
        card.innerHTML = `<div class="cook-t">${esc(r.title)} ${badge}</div>
          <div class="cook-w">${esc(r.why || '')}</div>`;
        const row = el('div', 'cook-row');
        const code = el('code', 'cook-code', esc(r.cmd));
        row.appendChild(code);
        if (inLab) {
          const b = el('button', 'btn', 'Chạy');
          b.onclick = () => runCmd(r.kind, r.cmd);
          row.appendChild(b);
        } else {
          const b = el('button', 'btn', 'Chép');
          b.onclick = () => copyText(r.cmd, 'lệnh');
          row.appendChild(b);
        }
        card.appendChild(row);
        sec.appendChild(card);
      });
      list.appendChild(sec);
    });
    if (!shown) list.innerHTML = '<div class="lv-empty">Không có lệnh nào khớp.</div>';
  }
  render();
}
