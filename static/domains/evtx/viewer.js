/* Event Viewer — a Windows-style EVTX viewer over the lab dataset.
   Layout mirrors the real Windows 10/11 Event Viewer:
   menubar / tree | list + Actions / preview pane (General · Details) / status bar. */
const EV = { instances: {}, data: null, files: [] };

const LEVELS = [
  { n: 1, label: 'Critical', icon: 'i-critical' },
  { n: 2, label: 'Error', icon: 'i-err' },
  { n: 3, label: 'Warning', icon: 'i-warn' },
  { n: 4, label: 'Information', icon: 'i-info' },
  { n: 5, label: 'Verbose', icon: 'i-verbose' },
];
const levelIcon = (lvl) => (LEVELS.find((l) => l.n === lvl) || LEVELS[3]).icon;
const levelName = (lvl) => (LEVELS.find((l) => l.n === lvl) || LEVELS[3]).label;

/* Task Category comes from the server (single source of truth, also used for sorting). */
function taskCategory(ev) {
  if (ev.taskCat) return ev.taskCat;
  return 'None';
}

function kwName(kw) {
  const s = String(kw == null ? '' : kw).toLowerCase();
  if (s === '0x8020000000000000') return 'Audit Success';
  if (s === '0x8010000000000000') return 'Audit Failure';
  if (s === '0x0' || s === '0' || s === '') return 'Classic';
  return s;
}

/* The exact XML the event was saved from (server-side reconstruction). */
function buildXml(ev) {
  if (ev.xml) return ev.xml;
  const lines = [
    '<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event">',
    '  <System>',
    `    <Provider Name="${esc(ev.prov)}"/>`,
    `    <EventID>${ev.eid}</EventID>`,
    `    <Level>${ev.lvl}</Level>`,
    `    <Task>${ev.task || 0}</Task>`,
    `    <Keywords>${esc(ev.kw || '')}</Keywords>`,
    `    <TimeCreated SystemTime="${esc(ev.t)}"/>`,
    `    <EventRecordID>${ev.rid}</EventRecordID>`,
    `    <Channel>${esc(ev.chan)}</Channel>`,
    `    <Computer>${esc(ev.computer || '')}</Computer>`,
    '  </System>',
    '  <EventData>',
  ];
  Object.entries(ev.data || {}).forEach(([k, v]) => {
    lines.push(`    <Data Name="${esc(k)}">${esc(v)}</Data>`);
  });
  lines.push('  </EventData>', '</Event>');
  return lines.join('\r\n');
}

/* Message text the way Windows renders it (placeholders already filled server-side). */
function msgText(ev) {
  const m = ev.msg || '';
  if (m.trim()) return m;
  return `The description for Event ID ${ev.eid} from source ${ev.prov || 'unknown'} cannot be found. ` +
    `Either the component that raises this event is not installed on your local computer or the ` +
    `installation is corrupted. You can install or repair the component on the local computer.\n\n` +
    `If the event originated on another computer, the display information had to be saved with the event.`;
}

function userOf(ev) {
  const d = ev.data || {};
  const v = d.TargetUserName || d.SubjectUserName || d.User || d.AccountName || d.Account || '';
  return v ? String(v) : 'N/A';
}

/* Field list shown in the General tab — same order as the real Windows dialog. */
function fieldRows(ev) {
  return [
    ['Log Name', ev.chan || ''],
    ['Source', ev.prov || ''],
    ['Event ID', ev.eid],
    ['Level', levelName(ev.lvl)],
    ['User', userOf(ev)],
    ['OpCode', 'Info'],
    ['Logged', fmtTime(ev.t) + '  (UTC+7)'],
    ['Task Category', taskCategory(ev)],
    ['Keywords', kwName(ev.kw)],
    ['Computer', ev.computer || ''],
    ['Record ID', ev.rid],
  ];
}

/* Copy payload of the Copy button in Event Properties (message + fields, like Windows). */
function propsText(ev) {
  return msgText(ev) + '\n\n' + fieldRows(ev).map(([k, v]) => `${k}: ${v}`).join('\r\n');
}

/* Collapsible "Friendly View" tree for the Details tab. */
function friendlyTree(ev) {
  const sys = [
    ['Provider Name', ev.prov || ''],
    ['Event ID', ev.eid],
    ['Version', ev.ver || 0],
    ['Level', levelName(ev.lvl)],
    ['Task', ev.task || 0],
    ['OpCode', 'Info'],
    ['Keywords', kwName(ev.kw)],
    ['TimeCreated', fmtTime(ev.t) + ' (UTC+7)'],
    ['EventRecordID', ev.rid],
    ['Channel', ev.chan || ''],
    ['Computer', ev.computer || ''],
    ['Execution', `ProcessID: ${ev.pid || 'n/a'}  ·  ThreadID: ${ev.tid || 'n/a'}`],
    ['Security', ev.uid || ''],
  ];
  const dataEntries = Object.entries(ev.data || {}).map(([k, v]) => [k, v]);
  const groups = [
    { name: 'System', rows: sys },
    { name: 'EventData', rows: dataEntries.length ? dataEntries : [['(empty)', '']] },
  ];
  const box = el('div', 'ftree');
  const head = el('div', 'fnode froot', '<span class="fcaret">▾</span>Event');
  const kids = el('div', 'fkids');
  groups.forEach((g) => {
    const node = el('div', 'fnode', `<span class="fcaret">▾</span>${esc(g.name)}`);
    const body = el('div', 'fkids');
    g.rows.forEach(([k, v]) => {
      const r = el('div', 'frow');
      const kk = el('div', 'fkey', esc(k));
      const vv = el('div', 'fval', esc(v == null ? '' : v));
      r.append(kk, vv);
      body.appendChild(r);
    });
    node.onclick = (e) => {
      e.stopPropagation();
      const hidden = body.style.display === 'none';
      body.style.display = hidden ? '' : 'none';
      node.querySelector('.fcaret').textContent = hidden ? '▾' : '▸';
    };
    node.appendChild(body);
    kids.appendChild(node);
  });
  head.appendChild(kids);
  head.onclick = (e) => {
    if (e.target.closest('.fnode') !== head) return;
    const hidden = kids.style.display === 'none';
    kids.style.display = hidden ? '' : 'none';
    head.querySelector('.fcaret').textContent = hidden ? '▾' : '▸';
  };
  box.appendChild(head);
  return box;
}

async function openEventViewer(opts = {}) {
  if (WM.exists('ev') && !opts.forceNew) {
    WM.focus('ev');
    if (opts.fileId != null) EV.instances.ev.openFile(opts.fileId, opts.q);
    else if (opts.q) EV.instances.ev.applyQ(opts.q);
    return;
  }
  if (!EV.data) await EV.loadIndex();

  const body = el('div', 'wbody');
  const root = el('div');
  root.style.cssText = 'flex:1;display:flex;flex-direction:column;overflow:hidden';
  const menu = el('div', 'menubar');
  const evBody = el('div', 'ev-body');
  const tree = el('div', 'ev-tree');
  const main = el('div', 'ev-main');
  const listwrap = el('div', 'ev-listwrap');
  const lvHead = el('div', 'lv-head');
  const lvRows = el('div', 'lv-rows');
  lvRows.tabIndex = 0;
  const split = el('div', 'ev-split');
  split.title = 'Kéo để đổi chiều cao khung xem trước';
  const preview = el('div', 'ev-preview');
  const pvTabs = el('div', 'pv-tabs');
  const pvBody = el('div', 'pv-body');
  preview.append(pvTabs, pvBody);
  const actions = el('div', 'ev-actions');
  const status = el('div', 'ev-statusbar');
  listwrap.append(lvHead, lvRows, split, preview);
  main.append(listwrap, actions);
  evBody.append(tree, main);
  root.append(menu, evBody, status);
  body.appendChild(root);

  const st = {
    logs: [],           // opened saved logs [{fileId,name,path,meta}]
    /* Mở Event Viewer khi đang ở một "máy" thì mặc định là TOÀN BỘ event của máy đó;
       không chọn máy thì giữ đúng mặc định của Windows là Administrative Events. */
    view: App.machine
      ? { type: 'machine', label: 'Máy: ' + App.machine.label }
      : { key: 'levels:Administrative Events', type: 'admin', label: 'Administrative Events' },
    filter: { eids: [], exEids: [], levels: App.machine ? [] : [1, 2, 3], q: '', prov: '', sort: 'asc', sortby: 'time',
              range: 'any', tsince: null, tuntil: null, channel: '' },
    rows: [], total: 0, offset: 0, loading: false, sel: null,
    pvTab: 'general', dvTab: 'friendly', pvOpen: true, pvH: 216,
  };

  /* Anything that answers to a mouse click must answer to Enter/Space too — the whole window
     used to be unreachable by keyboard (only the event list had tabindex). */
  function kbdify(node, onActivate) {
    node.tabIndex = 0;
    node.addEventListener('keydown', (e) => {
      if (e.target !== node) return;
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        if (onActivate) onActivate(); else node.click();
      }
    });
    return node;
  }

  /* Clipboard is unavailable on http:// hosts and when the user denies permission:
     say so instead of toasting success. */
  async function copyText(text, what) {
    try {
      await navigator.clipboard.writeText(text);
      WM.toast('Đã copy ' + what + '.');
      return true;
    } catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.cssText = 'position:fixed;left:-9999px;top:0';
      body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
      ta.remove();
      WM.toast(ok ? 'Đã copy ' + what + '.' : 'Không copy được — trình duyệt chặn clipboard. Hãy bôi đen và Ctrl+C.');
      return ok;
    }
  }

  // ---------------- menus ---------------- (same command set as the real viewer)
  function menuDefs() {
    return [
      ['File', [
        ['Open Saved Log…', () => dlgOpenSaved()],
        ['Save All Events As… (CSV)', () => saveCsv(), st.total === 0],
        ['sep'],
        ['Remove Filter', () => { clearFilter(); }],
        ['sep'],
        ['Exit', () => WM.close('ev')],
      ]],
      ['Action', [
        ['Refresh', () => reload(), false, 'F5'],
        ['Filter Current Log…', () => dlgFilter(), false, 'Ctrl+F'],
        ['Find…', () => dlgFind(), false, 'Ctrl+Shift+F'],
        ['Clear Filter', () => clearFilter()],
        ['sep'],
        ['Event Properties…', () => st.sel && dlgEvent(st.sel), !st.sel, 'Enter'],
        ['Copy Message', () => st.sel && copyText(msgText(st.sel), 'message'), !st.sel],
        ['Copy XML', () => st.sel && copyText(buildXml(st.sel), 'XML'), !st.sel],
        ['sep'],
        ['Show all dataset events', () => { st.view = { type: 'all', label: 'All dataset events' }; reload(); }],
      ]],
      ['View', [
        ['Oldest first', () => { st.filter.sort = 'asc'; reload(); }],
        ['Newest first', () => { st.filter.sort = 'desc'; reload(); }],
        ['sep'],
        ['Preview pane', () => { togglePreview(); }, false, st.pvOpen ? '✓' : ''],
        ['sep'],
        ['Dataset Explorer', () => openExplorer()],
        ['PowerShell', () => openTerminal('ps')],
        ['Linux shell', () => openTerminal('bash')],
      ]],
      ['Help', [
        ['How to use this lab', () => openReadme()],
        ['Missions', () => openMissions()],
        ['sep'],
        ['About Event Viewer (lab)', () => dlgAbout()],
      ]],
    ];
  }

  function renderMenu() {
    menu.innerHTML = '';
    menuDefs().forEach(([label, items]) => {
      const m = el('div', 'menu', label);
      const dd = el('div', 'dropdown');
      items.forEach((it) => {
        if (it[0] === 'sep') { dd.appendChild(el('div', 'sep')); return; }
        const [text, fn, disabled, kbd] = it;
        const d = el('div', 'item' + (disabled ? ' disabled' : ''), esc(text));
        if (kbd) d.innerHTML += `<span class="kbd">${kbd}</span>`;
        if (!disabled) {
          d.onclick = (e) => { e.stopPropagation(); closeAllMenus(); fn(); };
          d.setAttribute('role', 'menuitem');
          kbdify(d);
        }
        dd.appendChild(d);
      });
      m.dataset.label = label;
      m.setAttribute('role', 'menuitem');
      m.appendChild(dd);
      kbdify(m);
      /* Disabled state (e.g. "Save All Events" needs a loaded view) changes as the user works,
         so the bar is rebuilt every time a menu is opened instead of once at page load. */
      m.addEventListener('keydown', (e) => {
        if (e.key !== 'ArrowDown') return;
        e.preventDefault();
        /* opening rebuilds the whole bar, so re-find our node before focusing inside it */
        if (!m.classList.contains('open')) m.click();
        const nm = $$('.menu', menu).find((x) => x.dataset.label === label) || m;
        const first = nm.querySelector('.dropdown .item:not(.disabled)');
        if (first) first.focus();
      });
      const toggle = (wantOpen) => {
        renderMenu();
        closeAllMenus();
        if (wantOpen) {
          const nm = $$('.menu', menu).find((x) => x.dataset.label === label);
          if (nm) nm.classList.add('open');
        }
      };
      m.onclick = (e) => {
        e.stopPropagation();
        toggle(!m.classList.contains('open'));
      };
      m.onmouseenter = () => {
        if ($$('.menu.open', menu).length && !m.classList.contains('open')) toggle(true);
      };
      menu.appendChild(m);
    });
  }
  function closeAllMenus() { $$('.menu', menu).forEach((m) => m.classList.remove('open')); }
  if (EV._docClick) document.removeEventListener('click', EV._docClick);
  EV._docClick = closeAllMenus;
  document.addEventListener('click', EV._docClick);

  // ---------------- tree ----------------
  function treeData() {
    const machine = App.machine;
    let channelsAll = EV.channels || {};
    let scoped = null;
    if (machine && machine.files && machine.files.length) {
      const ids = new Set(machine.files);
      const files = (EV.files || []).filter((f) => ids.has(f.id));
      scoped = files;
      channelsAll = {};
      files.forEach((f) => Object.entries(f.channels || {}).forEach(([c, n]) => {
        channelsAll[c] = (channelsAll[c] || 0) + n;
      }));
    }
    const winLogs = ['Application', 'Security', 'System', 'Setup', 'ForwardedEvents'];
    const asChannels = Object.entries(channelsAll).filter(([c]) => !winLogs.includes(c));
    const node = (label, icon, type, extra, count, children) => ({ label, icon, type, extra, count, children });
    const saved = st.logs.map((l) => node(l.name, 'i-log', 'saved', { fileId: l.fileId }, l.meta.count));
    const machineNodes = machine
      ? [node('Máy: ' + machine.label + ' (' + (scoped || []).length + ' log)', 'i-eventvwr', 'machine',
              {}, (scoped || []).reduce((a, f) => a + (f.count || 0), 0))]
      : [];
    return [
      node('Event Viewer (Local)', 'i-eventvwr', 'root', {}, null, [
        ...machineNodes,
        node('Custom Views', 'i-folder', 'folder', {}, null, [
          node('Administrative Events', 'i-log', 'levels', { levels: [1, 2, 3] }, null),
        ]),
        node('Windows Logs', 'i-folder', 'folder', {}, null,
          winLogs.map((c) => node(c, 'i-log', 'channel', { channel: c }, channelsAll[c] || 0))),
        node('Applications and Services Logs', 'i-folder', 'folder', {}, null,
          asChannels.length
            ? [node('Microsoft', 'i-folder', 'folder', {}, null,
                [node('Windows', 'i-folder', 'folder', {}, null,
                  asChannels.map(([c, n]) => node(c.replace('Microsoft-Windows-', '').replace('/Operational', ''),
                    'i-log', 'channel', { channel: c }, n)))])]
            : []),
        node('Saved Logs', 'i-folder', 'folder', {}, null, saved),
        machine
          ? node('Toàn bộ dataset (' + ((EV.stats && EV.stats.files) || 278) + ' files)', 'i-db', 'all', {}, EV.stats ? EV.stats.events : null)
          : node('EVTX dataset (' + ((EV.stats && EV.stats.files) || 278) + ' files)', 'i-db', 'all', {}, EV.stats ? EV.stats.events : null),
      ]),
    ];
  }

  function renderTree() {
    tree.innerHTML = '';
    const walk = (nodes, container) => {
      nodes.forEach((n) => {
        const row = el('div', 'tnode' + (st.view.key === n.key ? ' sel' : ''));
        const hasKids = n.children && n.children.length;
        row.innerHTML = `<span class="tw">${hasKids ? '▾' : ''}</span>
          <span class="ticon"><svg><use href="#${n.icon}"/></svg></span>
          <span class="tlabel">${esc(n.label)}</span>
          ${n.count != null ? `<span class="tcount">${n.count}</span>` : ''}`;
        n.key = n.key || (n.type + ':' + (n.extra.channel || n.extra.fileId || n.label));
        row.dataset.key = n.key;
        row.title = n.label;
        row.onclick = () => { selectNode(n); };
        row.setAttribute('role', 'treeitem');
        kbdify(row);
        if (hasKids) row.querySelector('.tw').onclick = (e) => {
          e.stopPropagation();
          const ch = row.nextElementSibling;
          if (ch && ch.classList.contains('tchildren')) {
            ch.style.display = ch.style.display === 'none' ? '' : 'none';
            row.querySelector('.tw').textContent = ch.style.display === 'none' ? '▸' : '▾';
          }
        };
        container.appendChild(row);
        if (hasKids) {
          const ch = el('div', 'tchildren');
          walk(n.children, ch);
          container.appendChild(ch);
        }
      });
    };
    walk(treeData(), tree);
    const rootKids = tree.children[0] && tree.children[0].nextElementSibling;
    if (rootKids) {
      Array.from(rootKids.children).forEach((c) => {
        if (c.classList.contains('tchildren')) {
          const label = c.previousElementSibling.querySelector('.tlabel').textContent;
          if (!/Saved Logs|Windows Logs|Custom Views/.test(label)) {
            c.style.display = 'none';
            c.previousElementSibling.querySelector('.tw').textContent = '▸';
          }
        }
      });
    }
    highlightTree();
  }

  function highlightTree() {
    $$('.tnode', tree).forEach((r) => r.classList.toggle('sel', r.dataset.key === st.view.key));
  }

  function selectNode(n) {
    st.view = { key: n.key, type: n.type, label: n.label, ...n.extra };
    if (n.type === 'levels') st.filter.levels = n.extra.levels;
    else if (n.type !== 'root' && n.type !== 'folder') st.filter.levels = [];
    if (n.type === 'folder' || n.type === 'root') return;
    highlightTree();
    reload();
  }

  function clearFilter() {
    st.filter = { eids: [], exEids: [], levels: [], q: '', prov: '', sort: st.filter.sort,
                  sortby: st.filter.sortby, range: 'any', tsince: null, tuntil: null };
    reload();
  }

  // ---------------- actions pane ----------------
  function renderActions() {
    actions.innerHTML = '';
    const head = el('div', 'actions-h', esc(st.view.label || 'Event Viewer'));
    const g1 = el('div', 'actions-group');
    const item = (text, fn, disabled) => {
      const d = el('div', 'actions-item' + (disabled ? ' disabled' : ''), esc(text));
      if (!disabled) d.onclick = fn;
      return d;
    };
    g1.append(
      item('Open Saved Log…', dlgOpenSaved),
      item('Filter Current Log…', dlgFilter),
      item('Find…', dlgFind),
      item('Clear Filter', clearFilter),
      item('Save All Events As… (CSV)', saveCsv, st.total === 0),
      item('Refresh', reload),
    );
    const head2 = el('div', 'actions-h', 'Event actions');
    const g2 = el('div', 'actions-group');
    g2.append(
      item('Event Properties…', () => st.sel && dlgEvent(st.sel), !st.sel),
      item('Copy event message', () => st.sel && copyText(msgText(st.sel), 'message'), !st.sel),
      item('Copy event XML', () => st.sel && copyText(buildXml(st.sel), 'XML'), !st.sel),
    );
    actions.append(head, g1, head2, g2);
  }

  // ---------------- list view ----------------
  const COLS = [
    { k: 'lvl', label: 'Level', w: 78, sortable: true },
    { k: 'time', label: 'Date and Time', w: 152, sortable: true },
    { k: 'source', label: 'Source', w: 186, sortable: true },
    { k: 'eid', label: 'Event ID', w: 72, sortable: true },
    { k: 'task', label: 'Task Category', w: 140, sortable: true },
  ];

  function colsNow() {
    return st.multifile ? [...COLS, { k: 'file', label: 'Log file', w: 158, sortable: false }] : COLS;
  }

  function renderHead() {
    lvHead.innerHTML = '';
    colsNow().forEach((c) => {
      const active = st.filter.sortby === c.k;
      const d = el('div', 'lv-th' + (active ? ' sorted' : '') + (c.sortable ? ' sortable' : ''),
        esc(c.label) + (active ? `<span class="sarrow">${st.filter.sort === 'desc' ? '▼' : '▲'}</span>` : ''));
      d.style.width = c.w + 'px';
      d.style.flex = '0 0 ' + c.w + 'px';
      if (c.sortable) {
        d.title = 'Sắp xếp theo ' + c.label;
        d.setAttribute('role', 'columnheader');
        kbdify(d);
        d.onclick = () => {
          if (st.filter.sortby === c.k) st.filter.sort = st.filter.sort === 'asc' ? 'desc' : 'asc';
          else { st.filter.sortby = c.k; st.filter.sort = 'asc'; }
          reload();
        };
      }
      lvHead.appendChild(d);
    });
    const filler = el('div', 'lv-th');
    filler.style.flex = '1 1 auto';
    filler.style.background = 'linear-gradient(#fafafa,#ededed)';
    lvHead.appendChild(filler);
  }

  function rowEl(ev) {
    const r = el('div', 'lv-row');
    r.dataset.i = ev.i;
    const sel = st.sel && st.sel.fileId === ev.fileId && st.sel.i === ev.i && st.sel.rid === ev.rid;
    if (sel) r.classList.add('sel');
    const cell = (w, html, title) => {
      const d = el('div', 'lv-td', html);
      d.style.width = w + 'px';
      d.style.flex = '0 0 ' + w + 'px';
      if (title) d.title = title;
      return d;
    };
    const c = colsNow();
    r.appendChild(cell(c[0].w, `<svg class="lvl-ico"><use href="#${levelIcon(ev.lvl)}"/></svg>`, levelName(ev.lvl)));
    r.appendChild(cell(c[1].w, esc(fmtTime(ev.t))));
    r.appendChild(cell(c[2].w, esc(ev.prov || ''), ev.prov || ''));
    r.appendChild(cell(c[3].w, esc(ev.eid)));
    r.appendChild(cell(c[4].w, esc(taskCategory(ev)), taskCategory(ev)));
    if (st.multifile) r.appendChild(cell(c[5].w, esc(ev.file || ''), ev.file || ''));
    r.onclick = () => selectRow(ev, r);
    r.ondblclick = () => dlgEvent(ev);
    return r;
  }

  function selectRow(ev, r) {
    st.sel = ev;
    $$('.lv-row.sel', lvRows).forEach((x) => x.classList.remove('sel'));
    if (r) r.classList.add('sel');
    renderActions();
    renderPreview();
    updateStatus();
  }

  function appendRows(events) {
    const frag = document.createDocumentFragment();
    events.forEach((ev) => frag.appendChild(rowEl(ev)));
    lvRows.appendChild(frag);
  }

  function updateStatus() {
    const f = st.filter;
    const bits = [];
    if (f.levels.length) bits.push('Level: ' + f.levels.map(levelName).join(' / '));
    if (f.prov) bits.push('Source ~ ' + f.prov);
    if (f.eids.length) bits.push('Event IDs: ' + f.eids.join(', '));
    if (f.exEids.length) bits.push('Exclude IDs: ' + f.exEids.join(', '));
    if (f.q) bits.push(`"${f.q}"`);
    if (f.range && f.range !== 'any') bits.push('Logged: ' + rangeLabel(f.range));
    status.innerHTML = `<span><b>Number of events:</b> ${st.total.toLocaleString()}</span>
      <span>${st.rows.length.toLocaleString()} loaded</span>
      <span><b>Filter:</b> ${bits.length ? esc(bits.join(' · ')) : 'none'}</span>
      <span class="st-right">${App.machine && !String(st.view.label || '').startsWith('Máy:') ? 'Máy: ' + esc(App.machine.label) + ' · ' : ''}${esc(st.view.label || '')} · times shown in UTC+7</span>`;
  }

  function rangeLabel(r) {
    return ({ h1: 'Last 1 hour', h12: 'Last 12 hours', d1: 'Last 24 hours', d7: 'Last 7 days' })[r] || r;
  }

  // ---------------- preview pane ----------------
  function togglePreview() {
    st.pvOpen = !st.pvOpen;
    preview.style.display = st.pvOpen ? '' : 'none';
    split.style.display = st.pvOpen ? '' : 'none';
    renderMenu();
  }

  function paintPvTabs() {
    pvTabs.innerHTML = '';
    [['general', 'General'], ['details', 'Details']].forEach(([k, label]) => {
      const t = el('div', 'pv-tab' + (st.pvTab === k ? ' active' : ''), label);
      t.setAttribute('role', 'tab');
      t.onclick = () => { st.pvTab = k; paintPvTabs(); renderPreview(); };
      kbdify(t);
      pvTabs.appendChild(t);
    });
    if (st.sel) {
      const hint = el('div', 'pv-hint', 'Double-click hoặc Enter để mở Event Properties');
      pvTabs.appendChild(hint);
    }
  }

  function renderPreview() {
    paintPvTabs();
    pvBody.innerHTML = '';
    pvBody.scrollTop = 0;
    if (!st.sel) {
      const wrap = el('div', 'pv-summary');
      const files = st.multifile ? 'all opened logs / dataset' : (st.view.label || 'current view');
      const rows = [
        ['Log Name', st.view.type === 'saved' ? st.view.label : (st.view.channel || st.view.label || '')],
        ['Source', st.view.provider || 'All sources'],
        ['Number of events', st.total.toLocaleString() + ' in view'],
        ['Scope', files],
        ['Description', 'Chọn một event trong danh sách để xem toàn bộ nội dung ở đây ' +
          '(General = message đầy đủ, Details = toàn bộ field/XML).'],
      ];
      rows.forEach(([k, v]) => {
        const r = el('div', 'pv-srow');
        r.append(el('div', 'pv-skey', esc(k)), el('div', 'pv-sval', esc(v)));
        wrap.appendChild(r);
      });
      pvBody.appendChild(wrap);
      return;
    }
    if (st.pvTab === 'general') {
      const msg = el('div', 'pv-msg');
      msg.textContent = msgText(st.sel);
      const grid = el('div', 'pv-fields');
      fieldRows(st.sel).forEach(([k, v]) => {
        const r = el('div', 'pv-f');
        r.append(el('div', 'pv-k', esc(k)), el('div', 'pv-v', esc(v)));
        grid.appendChild(r);
      });
      pvBody.append(msg, grid);
    } else {
      pvBody.appendChild(friendlyTree(st.sel));
    }
  }

  // drag the splitter
  split.addEventListener('mousedown', (e) => {
    e.preventDefault();
    const startY = e.clientY;
    const startH = preview.getBoundingClientRect().height;
    const maxH = Math.max(140, listwrap.getBoundingClientRect().height - 120);
    const move = (ev2) => {
      const h = Math.min(maxH, Math.max(90, startH - (ev2.clientY - startY)));
      preview.style.height = h + 'px';
      preview.style.flex = '0 0 ' + h + 'px';
    };
    const up = () => {
      document.removeEventListener('mousemove', move);
      document.removeEventListener('mouseup', up);
    };
    document.addEventListener('mousemove', move);
    document.addEventListener('mouseup', up);
  });

  // ---------------- data ----------------
  function rangeBounds() {
    const f = st.filter;
    if (!f.range || f.range === 'any') return [null, null];
    const base = EV.stats && EV.stats.last ? new Date(EV.stats.last) : new Date();
    const ms = { h1: 3600e3, h12: 12 * 3600e3, d1: 24 * 3600e3, d7: 7 * 24 * 3600e3 }[f.range] || 0;
    if (!ms) return [null, null];
    return [new Date(base.getTime() - ms).toISOString(), null];
  }

  /* header keys → the key names /api/query understands */
  const SORT_KEYS = { lvl: 'level', time: 'time', source: 'source', eid: 'id', task: 'task' };

  async function fetchPage(offset) {
    const f = st.filter;
    const sortby = SORT_KEYS[f.sortby] || 'time';
    const limit = 400;
    const [tsince] = rangeBounds();
    if (st.view.type === 'saved') {
      const qs = new URLSearchParams({ offset, limit, q: f.q || '', eids: (f.eids || []).join(','),
        levels: (f.levels || []).join(','), sort: f.sort || 'asc', sortby });
      if (tsince) qs.set('tsince', tsince);
      if (f.prov) qs.set('provider', f.prov);
      const r = await fetch(`/api/file/${st.view.fileId}?` + qs.toString());
      const d = await r.json();
      d.rawCount = (d.events || []).length;
      return d;
    }
    const scope = (App.machine && App.machine.files && App.machine.files.length) ? App.machine.files : null;
    const body = {
      files: st.view.type === 'channel' || st.view.type === 'provider'
        ? (App.caseFiles().length ? App.caseFiles() : scope)
        : scope,
      channel: st.view.channel || null,
      provider: f.prov || st.view.provider || null,
      eids: f.eids && f.eids.length ? f.eids : null,
      levels: f.levels && f.levels.length ? f.levels : null,
      q: f.q || null,
      sort: f.sort || 'asc',
      sortby,
      tsince,
      offset, limit,
    };
    const r = await fetch('/api/query', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    });
    const data = await r.json();
    /* "Exclude Event IDs" is applied client-side (server takes an include list only).
       rawCount is kept so paging/export still advance by the server page size. */
    data.rawCount = (data.events || []).length;
    if (f.exEids && f.exEids.length && data.events) {
      data.events = data.events.filter((e) => !f.exEids.includes(e.eid));
    }
    return data;
  }

  async function reload() {
    st.rows = [];
    st.offset = 0;
    st.total = 0;
    st.multifile = st.view.type !== 'saved';
    lvRows.innerHTML = '<div class="lv-empty">Loading…</div>';
    renderHead();
    renderActions();
    try {
      const data = await fetchPage(0);
      lvRows.innerHTML = '';
      st.total = data.total;
      st.rows = data.events || [];
      st.offset = st.rows.length;
      st.sel = null;
      if (!st.rows.length) {
        lvRows.innerHTML = `<div class="lv-empty">There are no events in this view.<br><br>
          ${st.view.type === 'channel'
            ? 'Channel này không có event trong phạm vi đang xem.<br>Mở một file .evtx (File → Open Saved Log…) có channel đó rồi chọn lại channel.'
            : 'Thử Clear Filter, hoặc mở một saved log.'}</div>`;
      } else {
        appendRows(st.rows);
      }
      updateStatus();
      renderPreview();
      highlightTree();
    } catch (e) {
      lvRows.innerHTML = `<div class="lv-empty" style="color:#b00">Failed to load: ${esc(e.message)}</div>`;
    }
  }

  lvRows.addEventListener('scroll', async () => {
    if (st.loading || st.rows.length >= st.total) return;
    if (lvRows.scrollTop + lvRows.clientHeight < lvRows.scrollHeight - 200) return;
    st.loading = true;
    try {
      const data = await fetchPage(st.offset);
      const got = data.events || [];
      st.rows = st.rows.concat(got);
      st.offset = st.rows.length;
      appendRows(got);
      /* no more server rows: mark the view as fully loaded so we stop re-fetching */
      if (!data.rawCount) st.total = Math.min(st.total, st.rows.length);
      updateStatus();
    } finally { st.loading = false; }
  });

  // keyboard navigation, like the real list view
  lvRows.addEventListener('keydown', (e) => {
    if (!st.rows.length) return;
    const idx = st.sel ? st.rows.findIndex((x) => x.fileId === st.sel.fileId && x.i === st.sel.i) : -1;
    let next = null;
    if (e.key === 'ArrowDown') next = Math.min(st.rows.length - 1, idx + 1);
    else if (e.key === 'ArrowUp') next = Math.max(0, idx <= 0 ? 0 : idx - 1);
    else if (e.key === 'Home') next = 0;
    else if (e.key === 'End') next = st.rows.length - 1;
    else if (e.key === 'Enter' && st.sel) { dlgEvent(st.sel); e.preventDefault(); return; }
    else return;
    e.preventDefault();
    const ev = st.rows[next];
    if (!ev) return;
    const row = lvRows.children[next] || null;
    selectRow(ev, row && row.classList.contains('lv-row') ? row : null);
    if (row && row.scrollIntoView) row.scrollIntoView({ block: 'nearest' });
  });

  // ---------------- dialogs ----------------
  function modal(title, contentNode, buttons, w = 620) {
    /* Windows shows one dialog: a second Ctrl+F must not stack another */
    $$('.overlay', body).forEach((o) => o.remove());
    const ov = el('div', 'overlay');
    const d = el('div', 'dialog');
    d.style.width = w + 'px';
    d.innerHTML = `<div class="dtitle"><span>${esc(title)}</span><div class="dclose">✕</div></div>`;
    const bodyC = el('div', 'dbody');
    bodyC.appendChild(contentNode);
    const foot = el('div', 'dfoot');
    (buttons || []).forEach(([label, fn, primary]) => {
      const b = el('button', 'btn' + (primary ? ' primary' : ''), esc(label));
      b.onclick = () => { if (fn && fn() === false) return; ov.remove(); };
      foot.appendChild(b);
    });
    d.append(bodyC, foot);
    ov.appendChild(d);
    ov.onclick = (e) => { if (e.target === ov) ov.remove(); };
    d.querySelector('.dclose').onclick = () => ov.remove();
    /* Enter in a text field = the default (primary) button */
    d.addEventListener('keydown', (e) => {
      if (e.key !== 'Enter' || !e.target.matches('input[type=text],input:not([type])')) return;
      const primary = d.querySelector('.dfoot .btn.primary');
      if (primary) { e.preventDefault(); primary.click(); }
    });
    body.appendChild(ov);
    return ov;
  }

  /* Event Properties — General (message + fields) and Details (Friendly View | XML View). */
  function dlgEvent(ev) {
    const wrap = el('div', 'props');
    const tabs = el('div', 'tabs');
    const t1 = el('div', 'tab active', 'General');
    const t2 = el('div', 'tab', 'Details');
    tabs.append(t1, t2);
    const pane = el('div', 'props-pane');
    let cur = ev;

    const general = el('div', 'props-general');
    const msg = el('div', 'props-msg');
    const grid = el('div', 'props-grid');
    general.append(msg, el('div', 'props-sep'), grid);

    const details = el('div', 'props-details');
    details.style.display = 'none';
    const radioRow = el('div', 'props-radio');
    const rF = el('label', 'radio' + (st.dvTab === 'friendly' ? ' on' : ''), '<input type="radio" name="dv" value="friendly">Friendly View');
    const rX = el('label', 'radio' + (st.dvTab === 'xml' ? ' on' : ''), '<input type="radio" name="dv" value="xml">XML View');
    radioRow.append(rF, rX);
    const dvBody = el('div', 'props-dvbody');
    details.append(radioRow, dvBody);

    let ov = null;
    function paint() {
      msg.textContent = msgText(cur);
      grid.innerHTML = '';
      fieldRows(cur).forEach(([k, v]) => {
        const r = el('div', 'pg-row');
        r.append(el('div', 'pg-k', esc(k) + ':'), el('div', 'pg-v', esc(v)));
        grid.appendChild(r);
      });
      dvBody.innerHTML = '';
      if (st.dvTab === 'friendly') dvBody.appendChild(friendlyTree(cur));
      else {
        const pre = el('pre', 'xmlview');
        pre.textContent = buildXml(cur);
        dvBody.appendChild(pre);
      }
      rF.classList.toggle('on', st.dvTab === 'friendly');
      rX.classList.toggle('on', st.dvTab === 'xml');
      if (ov) ov.querySelector('.dtitle span').textContent = 'Event Properties';
    }
    rF.onclick = () => { st.dvTab = 'friendly'; paint(); };
    rX.onclick = () => { st.dvTab = 'xml'; paint(); };

    pane.append(general, details);
    wrap.append(tabs, pane);
    t1.onclick = () => {
      t1.classList.add('active'); t2.classList.remove('active');
      general.style.display = ''; details.style.display = 'none';
    };
    t2.onclick = () => {
      t2.classList.add('active'); t1.classList.remove('active');
      general.style.display = 'none'; details.style.display = '';
      paint();
    };

    function step(delta) {
      const idx = st.rows.findIndex((x) => x.fileId === cur.fileId && x.i === cur.i);
      const next = st.rows[idx + delta];
      if (!next) return;
      cur = next;
      selectRow(next, null);
      paint();
    }

    ov = modal('Event Properties', wrap, [
      ['Copy', () => { copyText(propsText(cur), 'message + field của event'); return false; }],
      ['◀ Previous', () => { step(-1); return false; }],
      ['Next ▶', () => { step(1); return false; }],
      ['Close', null, true],
    ], 800);
    paint();
    return ov;
  }

  /* Filter Current Log — same three blocks as Windows (levels · sources/IDs · time). */
  function dlgFilter() {
    const wrap = el('div', 'fdlg');
    const tabs = el('div', 'tabs');
    const t1 = el('div', 'tab active', 'Filter');
    const t2 = el('div', 'tab', 'XML');
    tabs.append(t1, t2);
    const fPane = el('div');
    const xPane = el('div', 'xpathpane');
    xPane.style.display = 'none';
    const pre = el('pre', 'xmlview');
    xPane.appendChild(pre);

    wrap.append(tabs, fPane, xPane);
    fPane.innerHTML = `
      <div class="fgrid">
        <div class="frow"><label>Logged:</label>
          <select id="range">
            <option value="any">Any time</option>
            <option value="h1">Last 1 hour</option>
            <option value="h12">Last 12 hours</option>
            <option value="d1">Last 24 hours</option>
            <option value="d7">Last 7 days</option>
          </select>
          <span class="fnote">mốc thời gian tính từ event mới nhất của dataset</span>
        </div>
        <div class="frow"><label>Event level:</label><div class="checks" id="lv"></div></div>
        <div class="frow"><label>By source (provider):</label><input type="text" id="prov" placeholder="vd: Sysmon, Security-Auditing, TerminalServices"></div>
        <div class="frow"><label>Includes Event IDs:</label><input type="text" id="eids" placeholder="vd: 4624, 4688 (rỗng = tất cả)"></div>
        <div class="frow"><label>Excludes Event IDs:</label><input type="text" id="exeids" placeholder="vd: 4634, 5156"></div>
        <div class="frow"><label>Keywords / text:</label><input type="text" id="q" placeholder="tìm trong message + EventData: mimikatz, lsass…"></div>
      </div>
      <div class="hintline">Đây là bộ lọc thật của viewer: kết quả trả về đúng như khi bạn gõ <code>Get-WinEvent -FilterHashtable</code>
      hoặc <code>evtx_dump | jq 'select(...)'</code>. Xem tab <b>XML</b> để thấy query tương đương.</div>`;

    const lvBox = wrap.querySelector('#lv');
    LEVELS.slice().reverse().forEach((l) => {
      const lab = el('label', 'chk');
      const cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.value = l.n;
      cb.checked = st.filter.levels.includes(l.n);
      lab.append(cb, document.createTextNode(l.label));
      lvBox.appendChild(lab);
    });
    wrap.querySelector('#range').value = st.filter.range || 'any';
    wrap.querySelector('#prov').value = st.filter.prov || '';
    wrap.querySelector('#eids').value = (st.filter.eids || []).join(', ');
    wrap.querySelector('#exeids').value = (st.filter.exEids || []).join(', ');
    wrap.querySelector('#q').value = st.filter.q || '';

    function readForm() {
      return {
        levels: $$('#lv input:checked', wrap).map((x) => parseInt(x.value, 10)),
        prov: wrap.querySelector('#prov').value.trim(),
        eids: wrap.querySelector('#eids').value.split(/[,\s]+/).filter((x) => x).map(Number).filter((n) => !isNaN(n)),
        exEids: wrap.querySelector('#exeids').value.split(/[,\s]+/).filter((x) => x).map(Number).filter((n) => !isNaN(n)),
        q: wrap.querySelector('#q').value.trim(),
        range: wrap.querySelector('#range').value,
      };
    }
    function syncXml() {
      const v = readForm();
      const parts = [];
      if (v.levels.length) parts.push('(' + v.levels.map((l) => `Level=${l}`).join(' or ') + ')');
      if (v.eids.length) parts.push('(' + v.eids.map((i) => `EventID=${i}`).join(' or ') + ')');
      if (v.prov) parts.push(`Provider[@Name='${v.prov}']`);
      if (v.q) parts.push(`(Data[contains(., '${v.q}')])`);
      const path = '*[System[' + (parts.length ? parts.join(' and ') : 'true()') + ']]';
      pre.textContent =
        '<QueryList>\r\n  <Query Id="0" Path="' + (st.view.type === 'saved' ? st.view.label : 'Application') + '">\r\n' +
        '    <Select Path="' + esc(st.view.channel || st.view.label || 'Application') + '">\r\n' +
        '      ' + path + '\r\n    </Select>\r\n  </Query>\r\n</QueryList>';
    }
    wrap.addEventListener('input', syncXml);
    wrap.addEventListener('change', syncXml);
    syncXml();
    t1.onclick = () => { t1.classList.add('active'); t2.classList.remove('active'); fPane.style.display = ''; xPane.style.display = 'none'; };
    t2.onclick = () => { t2.classList.add('active'); t1.classList.remove('active'); fPane.style.display = 'none'; xPane.style.display = ''; syncXml(); };

    modal('Filter Current Log', wrap, [
      ['Clear', () => { clearFilter(); }],
      ['OK', () => {
        const v = readForm();
        st.filter.levels = v.levels;
        st.filter.prov = v.prov;
        st.filter.eids = v.eids;
        st.filter.exEids = v.exEids;
        st.filter.q = v.q;
        st.filter.range = v.range;
        reload();
      }, true],
      ['Cancel', null],
    ], 640);
  }

  /* ---- Find: jump to the next matching event (does NOT filter the list, like the real viewer) ---- */
  const findState = { q: '', from: -1 };

  function evText(e) {
    let t = msgText(e) + ' ' + (e.prov || '') + ' ' + (e.chan || '') + ' ' + e.eid + ' ' + (e.rid || '') +
      ' ' + (e.file || '');
    if (e.data && typeof e.data === 'object') {
      try { t += ' ' + JSON.stringify(e.data); } catch (_) {}
    }
    return t.toLowerCase();
  }

  function highlightHit(i) {
    $$('.lv-row.hit', lvRows).forEach((x) => x.classList.remove('hit'));
    const row = lvRows.children[i];
    if (row && row.classList.contains('lv-row')) row.classList.add('hit');
  }

  async function findNext(q) {
    q = (q || '').trim();
    if (!q) return false;
    const needle = q.toLowerCase();
    if (findState.q !== needle) { findState.q = needle; findState.from = -1; }
    let i = findState.from + 1;
    for (;;) {
      for (; i < st.rows.length; i++) {
        if (evText(st.rows[i]).includes(needle)) {
          findState.from = i;
          const row = lvRows.children[i];
          selectRow(st.rows[i], row && row.classList.contains('lv-row') ? row : null);
          if (row && row.scrollIntoView) row.scrollIntoView({ block: 'center' });
          highlightHit(i);
          return true;
        }
      }
      /* not in the loaded rows yet: pull the next page from the server */
      if (st.loading || st.rows.length >= st.total) break;
      st.loading = true;
      let data;
      try { data = await fetchPage(st.offset); } finally { st.loading = false; }
      const got = data.events || [];
      if (!got.length) { st.total = Math.min(st.total, st.rows.length); break; }
      st.rows = st.rows.concat(got);
      st.offset = st.rows.length;
      appendRows(got);
      updateStatus();
    }
    WM.toast(`Find: không còn event nào khớp “${esc(q)}” trong view hiện tại.`);
    return false;
  }

  function dlgFind() {
    const wrap = el('div');
    wrap.innerHTML = `<div class="field"><label>Find what:</label><input type="text" id="q" value=""></div>
      <div class="hintline">Nhảy tới event khớp tiếp theo trong view hiện tại (giống Find của Event Viewer):
        tìm trong Message, Provider, Event ID, Record ID, tên file và toàn bộ EventData. Danh sách <b>không</b> bị lọc.
        Muốn lọc hẳn thì dùng <i>Action → Filter Current Log</i>.</div>`;
    const inp = wrap.querySelector('#q');
    setTimeout(() => inp.focus(), 30);
    const ov = modal('Find', wrap, [
      ['Find Next', () => { findNext(inp.value).then(() => setTimeout(() => inp.focus(), 10)); return false; }, true],
      ['Close', null],
    ], 520);
    inp.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); findNext(inp.value); }
    });
    /* F3 = find next, like Windows */
    return ov;
  }

  function dlgOpenSaved() {
    const wrap = el('div');
    wrap.innerHTML = `<div class="field"><input type="text" id="s" placeholder="Tìm file .evtx theo tên hoặc tactic…"></div>
      <div id="list" style="max-height:46vh;overflow:auto;border:1px solid #cfcfcf;background:#fff"></div>
      <div class="hintline">Mở file .evtx như “Open Saved Log…” của Windows: chọn 1 file trong 278 file của dataset rồi Open.</div>`;
    const list = wrap.querySelector('#list');
    let picked = null;
    const render = (q) => {
      list.innerHTML = '';
      EV.files.filter((f) => !q || (f.path.toLowerCase().includes(q) || f.name.toLowerCase().includes(q)))
        .slice(0, 400)
        .forEach((f) => {
          const d = el('div', 'exp-file');
          d.style.paddingLeft = '8px';
          d.innerHTML = `<svg style="width:14px;height:14px"><use href="#i-log"/></svg>
            <span class="fname">${esc(f.path)}</span><span class="fcount">${f.count}</span>`;
          d.onclick = () => { picked = f; $$('.exp-file', list).forEach((x) => x.classList.remove('sel')); d.classList.add('sel'); };
          d.ondblclick = () => { picked = f; openFile(f.id); ov.remove(); };
          list.appendChild(d);
        });
    };
    render('');
    wrap.querySelector('#s').oninput = (e) => render(e.target.value.trim().toLowerCase());
    const ov = modal('Open Saved Log', wrap, [
      ['Open', () => { if (picked) openFile(picked.id); else WM.toast('Chọn một file .evtx trước.'); }, true],
      ['Cancel', null],
    ], 680);
    return ov;
  }

  function dlgAbout() {
    const wrap = el('div');
    wrap.style.cssText = 'font-size:12.5px;line-height:1.7;max-width:540px';
    wrap.innerHTML = `<b>Event Viewer (lab edition)</b><br>
      Đọc trực tiếp 278 file .evtx trong dataset <i>sbousseaden/EVTX-ATTACK-SAMPLES</i>, bố cục giống Event Viewer của Windows 10/11.<br><br>
      • Chọn event → khung <b>Preview</b> bên dưới hiện ngay message đầy đủ (tab General) và toàn bộ field/XML (tab Details)<br>
      • Double-click hoặc <b>Enter</b> → <b>Event Properties</b> (General · Details, có Previous/Next)<br>
      • <b>Action → Filter Current Log</b> (Ctrl+F) lọc theo Level / Provider / Event ID / khoảng thời gian, tab XML cho thấy query tương đương<br>
      • Click tiêu đề cột để sắp xếp; <b>Saved Logs</b> trên cây = các file .evtx đã mở`;
    modal('About Event Viewer', wrap, [['OK', null, true]], 580);
  }

  let exporting = false;
  async function saveCsv() {
    if (exporting) { WM.toast('Đang xuất CSV, đợi một chút…', 2000); return; }
    if (st.total > 120000 && !confirm(`View đang có ${st.total.toLocaleString()} event. Xuất hết ra CSV?`)) return;
    exporting = true;
    WM.toast('Đang xuất CSV: toàn bộ event của view (không chỉ phần đã cuộn)…', 2600);
    const all = [];
    let off = 0;
    try {
      for (;;) {
        const d = await fetchPage(off);
        const got = d.events || [];
        off += (d.rawCount != null ? d.rawCount : got.length);
        all.push(...got);
        if (!d.rawCount) break;
        if (all.length >= (d.total || 0)) break;
        if (all.length > 250000) break;
      }
    } catch (e) {
      WM.toast('Xuất CSV lỗi: ' + esc(e.message), 5000);
      exporting = false;
      return;
    }
    const lines = ['TimeCreated,EventID,Level,Provider,Channel,RecordId,TaskCategory,File'];
    all.forEach((e) => lines.push([e.t, e.eid, e.lvlName, e.prov, e.chan, e.rid, taskCategory(e), e.file || '']
      .map((x) => `"${String(x == null ? '' : x).replace(/"/g, '""')}"`).join(',')));
    const blob = new Blob([lines.join('\r\n')], { type: 'text/csv;charset=utf-8' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = 'eventviewer_export.csv';
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 4000);
    exporting = false;
    WM.toast(`Đã xuất <b>${all.length.toLocaleString()}</b> event ra CSV (đủ view, gồm cả phần chưa cuộn tới).`, 4200);
  }

  // ---------------- open logs ----------------
  async function openFile(fileId, q) {
    const f = EV.files.find((x) => x.id === fileId);
    if (!f) return;
    if (!st.logs.find((l) => l.fileId === fileId)) {
      st.logs.push({ fileId, name: f.name, path: f.path, meta: f });
    }
    App.addCase(f.id);
    st.view = { key: 'saved:' + fileId, type: 'saved', label: f.name, fileId };
    st.filter = { eids: [], exEids: [], levels: [], q: (q || '').trim(), prov: '', sort: 'asc', sortby: 'time',
                  range: 'any', tsince: null, tuntil: null };
    renderTree();
    highlightTree();
    await reload();
    const kid = $$('.tnode', tree).find((r) => r.dataset.key === 'saved:' + fileId);
    if (kid) kid.scrollIntoView({ block: 'nearest' });
    WM.toast(`Opened <b>${esc(f.path)}</b> — ${f.count} events, channel: ${Object.keys(f.channels)[0] || 'n/a'}`);
  }

  /* applied when another window (Explorer deep search) asks to show a text match */
  async function applyQ(q) {
    q = (q || '').trim();
    if (!q) return;
    st.filter.q = q;
    await reload();
    const hit = await findNext(q);
    if (!hit) WM.toast(`Đã lọc theo “${esc(q)}”.`);
  }

  // ---------------- init ----------------
  renderMenu();
  renderTree();
  renderActions();
  renderHead();
  renderPreview();
  status.innerHTML = '<span>Ready</span>';

  if (EV._keyHandler) document.removeEventListener('keydown', EV._keyHandler);
  EV._keyHandler = (e) => {
    const w = WM.get('ev');
    /* WM puts our panel inside the window body, so test containment — `w.body !== body`
       was always true and silently disabled every shortcut (Ctrl+F, Ctrl+Shift+F, F5, F3). */
    if (!w || !w.body.contains(body)) return;                // stale instance after close/reopen
    /* F3 (Find Next) must work even while the caret is in the Find box, like the real viewer */
    if (e.key === 'F3') { findNext(findState.q); e.preventDefault(); return; }
    const t = e.target;
    if (t && t.closest && t.closest('input,textarea,select,[contenteditable="true"]')) return;  // never steal typing
    if (e.key === 'F5' && !e.ctrlKey) { reload(); e.preventDefault(); return; }
    if ((e.key === 'f' || e.key === 'F') && e.ctrlKey && e.shiftKey) { dlgFind(); e.preventDefault(); return; }
    if ((e.key === 'f' || e.key === 'F') && e.ctrlKey) { dlgFilter(); e.preventDefault(); }
  };
  document.addEventListener('keydown', EV._keyHandler);

  if (EV._escHandler) document.removeEventListener('keydown', EV._escHandler, true);
  EV._escHandler = (e) => {
    if (e.key !== 'Escape') return;
    const w = WM.get('ev');
    if (!w || !w.body.contains(body)) return;
    const ovs = $$('.overlay', body);
    if (!ovs.length) { if (typeof closeAllMenus === 'function') closeAllMenus(); return; }
    ovs[ovs.length - 1].remove();
    e.preventDefault();
    e.stopPropagation();
  };
  document.addEventListener('keydown', EV._escHandler, true);

  EV.instances.ev = { openFile, reload, applyQ, body, findNext, resync: () => { renderTree(); reload(); } };

  const win = WM.create({
    id: 'ev', title: 'Event Viewer', icon: 'i-eventvwr', domain: 'evtx', w: Math.min(1380, window.innerWidth - 40),
    h: Math.min(790, window.innerHeight - 72), x: 32, y: 12, body,
  });
  if (opts.fileId != null) openFile(opts.fileId, opts.q);
  else reload();
  return win;
}

/* ---------------- dataset index ---------------- */
EV.loadIndex = async function () {
  const r = await fetch('/api/index');
  const d = await r.json();
  EV.stats = d.stats;
  EV.files = d.files;
  const stamps = d.files.map((f) => f.last).filter(Boolean).sort();
  EV.stats.first = stamps[0] || null;
  EV.stats.last = stamps[stamps.length - 1] || null;
  const agg = {};
  d.files.forEach((f) => Object.entries(f.channels).forEach(([c, n]) => { agg[c] = (agg[c] || 0) + n; }));
  EV.channels = agg;
  const s = document.getElementById('tray-stats');
  if (s) s.textContent = `${d.stats.files} logs · ${d.stats.events.toLocaleString()} events`;
  return d;
};
