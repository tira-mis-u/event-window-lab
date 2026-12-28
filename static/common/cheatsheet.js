/* CLI Cheatsheet — 4 nhóm tư duy: Đổ dữ liệu → Lọc → Gom nhóm/Đếm → Giải mã/Soi byte.
   Dữ liệu nằm ở /api/cheatsheet (lab/data/cheatsheet.json) để tools/verify_cli.py
   kiểm tra đúng những lệnh đang hiển thị ở đây. */
let CHEATSHEET = [];

async function openCheatsheet() {
  if (WM.exists('cheat')) { WM.focus('cheat'); return; }
  if (!CHEATSHEET.length) {
    try {
      const r = await fetch('/api/cheatsheet', { cache: 'no-store' });
      CHEATSHEET = (await r.json()).groups || [];
    } catch (e) { CHEATSHEET = []; }
  }
  if (!CHEATSHEET.length) { WM.toast('Không tải được cheatsheet'); return; }

  const body = el('div', 'cheat');
  const head = el('div', 'cheat-head');
  const doms = Domains.enabled();
  const dom = doms[0] || { id: 'evtx', label: 'Windows Event Log', short: 'EVTX', accent: '#0a63b0' };
  const title = el('div', 'cheat-title', 'CLI cheatsheet');
  if (doms.length > 1) {
    /* nhiều chủ đề: mỗi chủ đề một tab, không trộn lệnh của domain này sang domain khác */
    const dtabs = el('div', 'cheat-dtabs');
    doms.forEach((d, i) => {
      const b = el('button', 'm-chip' + (i === 0 ? ' active' : ''), d.short || d.label);
      b.style.setProperty('--dom-color', d.accent || '#0a63b0');
      b.onclick = () => window.openCheatsheetDomain && window.openCheatsheetDomain(d.id);
      dtabs.appendChild(b);
    });
    head.appendChild(dtabs);
  }
  const sub = el('div', 'cheat-sub',
    'Lệnh ở đây dùng được cho mọi loại dữ liệu, đi theo bốn bước: lấy dòng dữ liệu, lọc, gom nhóm đếm, ' +
    'giải mã. Lệnh riêng cho file .evtx nằm ở cửa sổ Lệnh EVTX. Bấm “Chạy” là chạy thật trong terminal.');
  head.append(title, sub);
  const tabs = el('div', 'cheat-tabs');
  head.appendChild(tabs);
  const pane = el('div', 'cheat-body');
  body.append(head, pane);

  let active = CHEATSHEET[0].id;

  function runIn(kind, cmd) {
    openTerminal(kind);
    let n = 0;
    const go = () => {
      const t = Terminals[kind === 'ps' ? 'ps' : 'bash'];
      if (t && t.run) { t.run(cmd); return; }
      if (n++ < 30) setTimeout(go, 80);
    };
    setTimeout(go, 160);
  }

  function cmdCard(kind, cmd, note) {
    const card = el('div', 'cheat-card');
    const top = el('div', 'cheat-cmdrow');
    const code = el('code', 'cheat-cmd', esc(cmd));
    const btn = el('button', 'cheat-run ' + kind, kind === 'ps' ? 'Chạy PowerShell' : 'Chạy bash');
    btn.title = 'Mở terminal và chạy lệnh này ngay';
    btn.onclick = () => runIn(kind, cmd);
    const cp = el('button', 'cheat-copy', 'Chép');
    cp.title = 'Chép lệnh vào clipboard';
    cp.onclick = () => copyText(cmd, 'lệnh');
    top.append(code, cp, btn);
    const n = el('div', 'cheat-note', esc(note));
    card.append(top, n);
    return card;
  }

  function shellSection(kind, rows) {
    const sec = el('div', 'cheat-shell');
    const h = el('div', 'cheat-shellh');
    h.innerHTML = kind === 'bash'
      ? '<span class="shell-tag bash">bash</span>Linux shell, nối các bước bằng pipe <code>|</code>'
      : '<span class="shell-tag ps">PS</span>PowerShell, pipeline trên object';
    sec.appendChild(h);
    rows.forEach(([cmd, note]) => sec.appendChild(cmdCard(kind, cmd, note)));
    return sec;
  }

  function paint() {
    const sec = CHEATSHEET.find((s) => s.id === active) || CHEATSHEET[0];
    tabs.innerHTML = '';
    CHEATSHEET.forEach((s) => {
      const [num, ...rest] = s.title.split('·');
      const t = el('button', 'cheat-tab' + (s.id === active ? ' on' : ''));
      t.innerHTML = `<span class="tab-num">${esc(num.trim())}</span>
        <span class="tab-label">${esc(rest.join('·').trim() || s.title)}</span>
        <span class="tab-count">${s.bash.length + s.ps.length}</span>`;
      t.onclick = () => { active = s.id; paint(); };
      tabs.appendChild(t);
    });
    pane.innerHTML = '';
    const wrap = el('div', 'cheat-inner');
    const h = el('h2', 'cheat-gh', esc(sec.title.replace(/^\d+\s*·\s*/, '')));
    const idea = el('p', 'cheat-idea', esc(sec.idea));
    wrap.append(h, idea, shellSection('bash', sec.bash), shellSection('ps', sec.ps));
    const foot = el('div', 'cheat-foot',
      'Cùng một việc có nhiều cách viết: rg thay cho grep, ? thay cho Where-Object, ft thay cho Format-Table.');
    wrap.appendChild(foot);
    pane.appendChild(wrap);
    pane.scrollTop = 0;
  }

  paint();
  WM.create({ id: 'cheat', title: 'CLI Cheatsheet', icon: 'i-doc', w: 1060, h: 720, body });
}
