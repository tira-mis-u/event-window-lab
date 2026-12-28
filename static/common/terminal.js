/* PowerShell + bash terminals — real inline shell UI (no pinned input bar).
 *
 * DOM / layout (top-to-bottom, everything in one scroll flow):
 *   .term > .term-scroll > [ .term-line …frozen output… , .term-line.term-cur > span.p-prompt + input.term-input ]
 * The prompt line is the LAST child of the flow, so on open / after `clear` it sits on line 1,
 * and it always trails the latest output line.  Nothing is pinned to the bottom.
 */
const Terminals = {};

const TERM_CMDS = {
  ps: ['Get-WinEvent', 'gw', 'Get-ChildItem', 'gci', 'ls', 'Where-Object', '?', 'Select-Object', 'select',
    'Group-Object', 'group', 'Sort-Object', 'sort', 'Measure-Object', 'measure', 'Format-Table', 'ft',
    'Format-List', 'fl', 'Select-String', 'sls', 'Get-Content', 'cat', 'gc', 'Get-Help', 'Get-Command',
    'Get-Date', 'ConvertTo-Json', 'Export-Csv', 'clear', 'cls'],
  bash: ['evtx_dump', 'evtx_dump_json', 'chainsaw', 'hayabusa', 'ls', 'cat', 'head', 'tail', 'wc', 'grep',
    'rg', 'jq', 'sort', 'uniq', 'awk', 'cut', 'xxd', 'hd', 'file', 'strings', 'base64', 'iconv', 'python3',
    'clear', 'mmls', 'fls', 'icat', 'fsstat'],
};

let _labIndexCache = null;
async function labPathList() {
  if (_labIndexCache) return _labIndexCache;
  try {
    const r = await fetch('/api/index', { cache: 'no-store' });
    const d = await r.json();
    const files = d.files.map((f) => f.path);
    const folders = Array.from(new Set(d.files.map((f) => f.folder)));
    _labIndexCache = { files, folders };
  } catch (e) {
    _labIndexCache = { files: [], folders: [] };
  }
  return _labIndexCache;
}

function createTerminal(opts) {
  const kind = opts.kind || 'ps';
  const isPS = kind === 'ps';
  const wrap = el('div', 'term ' + kind);
  const scroll = el('div', 'term-scroll');
  wrap.appendChild(scroll);

  const state = { history: [], hi: 0, draft: '', busy: false, ready: false };
  const promptText = () => (isPS ? 'PS C:\\lab\\evtx> ' : 'lab@evtx:~/lab$ ');

  let cur = null;                       // { line, input }

  /* ---------- writing ---------- */
  function atBottom() {
    return scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 40;
  }
  function maybeScroll(force) {
    if (force || atBottom()) {
      if (scroll.scrollHeight > scroll.clientHeight) scroll.scrollTop = scroll.scrollHeight;
    }
  }
  function push(node) {
    if (cur) scroll.insertBefore(node, cur.line);
    else scroll.appendChild(node);
    maybeScroll(true);
    return node;
  }
  function writeText(text, cls) {
    const d = el('div', 'term-line ' + (cls || ''));
    d.textContent = text == null ? '' : String(text);
    return push(d);
  }
  function writeBlock(blocks) {
    (blocks || []).forEach((b) => {
      if (!b) return;
      writeText(b.text == null ? '' : b.text, b.cls || '');
    });
  }

  /* ---------- the live prompt line ---------- */
  function newPrompt(value) {
    const line = el('div', 'term-line term-cur');
    const p = el('span', 'p-prompt');
    p.textContent = promptText();
    const input = document.createElement('input');
    input.className = 'term-input';
    input.type = 'text';
    input.spellcheck = false;
    input.autocomplete = 'off';
    input.autocapitalize = 'off';
    input.setAttribute('aria-label', 'terminal input');
    line.append(p, input);
    scroll.appendChild(line);
    cur = { line, input };
    bindKeys(input);
    if (value) input.value = value;
    maybeScroll(true);
    if (state.ready) input.focus();
    return input;
  }

  function freeze(text, cls) {
    if (!cur) return null;
    const line = cur.line;
    line.classList.remove('term-cur');
    line.className = 'term-line' + (cls ? ' ' + cls : '');
    line.textContent = promptText() + text;
    cur = null;
    return line;
  }

  /* ---------- history + completion ---------- */
  function historyPrev(input) {
    if (!state.history.length) return;
    if (state.hi === state.history.length) state.draft = input.value;
    state.hi = Math.max(0, state.hi - 1);
    input.value = state.history[state.hi] || '';
    const n = input.value.length;
    setTimeout(() => input.setSelectionRange(n, n), 0);
  }
  function historyNext(input) {
    if (!state.history.length) return;
    state.hi = Math.min(state.history.length, state.hi + 1);
    input.value = state.hi === state.history.length ? state.draft : (state.history[state.hi] || '');
    const n = input.value.length;
    setTimeout(() => input.setSelectionRange(n, n), 0);
  }

  async function complete(input) {
    const value = input.value;
    const m = value.match(/^(.*?)([^\s|;]*)$/);
    const head = m[1];
    const token = m[2];
    const cmds = TERM_CMDS[kind];
    let cands = [];

    if (!head.trim() && !token.includes('/')) {
      cands = cmds.filter((c) => c.toLowerCase().startsWith(token.toLowerCase()));
    } else {
      const idx = await labPathList();
      const pool = [];
      const bare = token.replace(/^["']/, '').replace(/^evtx\//, '');
      idx.folders.forEach((f) => pool.push(f + '/'));
      idx.files.forEach((f) => pool.push(f));
      cands = pool.filter((p) => p.toLowerCase().startsWith(bare.toLowerCase()));
      if (!cands.length) {
        const needle = bare.toLowerCase();
        cands = pool.filter((p) => p.toLowerCase().includes(needle)).slice(0, 30);
      }
      cands = cands.map((c) => (token.startsWith('evtx/') ? 'evtx/' + c : c));
    }
    if (!cands.length) return;

    const quoted = (s) => (/[\s]/.test(s) ? `"${s}"` : s);
    if (cands.length === 1) {
      const c = cands[0];
      freeze(value);           // show what was typed, like bash does after completion? no: keep line
      // undo freeze of the *prompt* text: rewrite the line so it looks like the original prompt
      const line = scroll.querySelector('.term-line:last-of-type');
      if (line) line.remove();
      const done = quoted(c) + (c.endsWith('/') ? '' : ' ');
      cur = null;
      newPrompt(head + done);
      return;
    }
    // several matches: print them as a grid, then give the prompt back with the same text
    const cols = Math.max(1, Math.min(4, Math.floor(scroll.clientWidth / 190)));
    const rows = Math.ceil(cands.length / cols);
    const grid = [];
    for (let r = 0; r < rows; r++) {
      const line = [];
      for (let c = 0; c < cols; c++) {
        const v = cands[r + c * rows];
        if (v != null) line.push(v.length > 30 ? v.slice(0, 29) + '…' : v.padEnd(31));
      }
      grid.push(line.join(''));
    }
    state.ready = true;
    freeze(value);
    grid.forEach((g) => writeText(g, 'p-dim'));
    newPrompt(value);
    state.ready = true;
  }

  /* ---------- execution ---------- */
  async function execute(cmd) {
    const text = (cmd || '').trim();
    state.history.push(cmd);
    state.hi = state.history.length;
    state.draft = '';
    freeze(cmd);

    if (!text) { newPrompt(); return; }
    if (/^(clear|cls|clear-host)$/i.test(text) && (isPS || /^(clear|cls)$/i.test(text))) {
      scroll.innerHTML = '';
      newPrompt();
      return;
    }

    state.busy = true;
    try {
      if (isPS) {
        const r = await fetch('/api/ps', {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ cmd: text, case: (window.App && App.caseFiles && App.caseFiles()) || [], sid: App.sid })
        });
        const data = await r.json();
        const blocks = (data.blocks || []).map((b) => {
          if (b.kind === 'error') return { text: b.text, cls: 'p-err' };
          if (b.kind === 'table') return { text: b.text };
          if (b.kind === 'clear') return { text: '', cls: 'p-clear' };
          return { text: b.text || '' };
        });
        if (blocks.some((b) => b.cls === 'p-clear')) { scroll.innerHTML = ''; }
        writeBlock(blocks.filter((b) => b.cls !== 'p-clear'));
      } else {
        const r = await fetch('/api/shell', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ cmd: text })
        });
        const d = await r.json();
        if (d.stdout) writeText(d.stdout.replace(/\n$/, ''));
        if (d.stderr) writeText(d.stderr.replace(/\n$/, ''), 'p-err');
      }
    } catch (e) {
      writeText('Request failed: ' + e.message, 'p-err');
    } finally {
      state.busy = false;
      newPrompt();
    }
  }

  /* ---------- key handling ---------- */
  function bindKeys(input) {
    input.addEventListener('keydown', (e) => {
      if (e.key === 'Enter') {
        e.preventDefault();
        const v = input.value;
        if (state.busy) return;
        execute(v);
      } else if (e.key === 'ArrowUp') {
        e.preventDefault();
        historyPrev(input);
      } else if (e.key === 'ArrowDown') {
        e.preventDefault();
        historyNext(input);
      } else if (e.key === 'Tab') {
        e.preventDefault();
        complete(input);
      } else if (e.key === 'l' && e.ctrlKey) {
        e.preventDefault();
        scroll.innerHTML = '';
        newPrompt();
      } else if (e.key === 'c' && e.ctrlKey) {
        e.preventDefault();
        if (window.getSelection()) window.getSelection().removeAllRanges();
        const typed = input.value;
        freeze(typed + '^C');
        newPrompt();
      } else if (e.key === 'u' && e.ctrlKey) {
        e.preventDefault();
        input.value = '';
      }
    });
  }

  /* click anywhere in the terminal -> focus the live prompt, but never while selecting text */
  function focusPrompt() {
    if (cur && cur.input) {
      if (document.activeElement !== cur.input) cur.input.focus();
    }
  }
  wrap.addEventListener('mouseup', (e) => {
    if (e.target.closest('.term-input')) return;
    const sel = window.getSelection();
    if (sel && String(sel).length > 0) return;      // user is copying output: hands off
    if (e.target.closest('.term-line')) {
      // single click on output text: only focus if nothing got selected
      setTimeout(() => {
        const s2 = window.getSelection();
        if (!s2 || String(s2).length === 0) focusPrompt();
      }, 0);
      return;
    }
    focusPrompt();
  });

  /* ---------- boot ---------- */
  if (isPS) {
    const lines = [
      'Windows PowerShell, EVTX Lab',
      'Copyright (C) EVTX Lab. Get-Help Get-WinEvent · Get-Command · alias: gw gci ? % ft fl group sort measure sls',
      'Ví dụ:',
      '  gw -FilterHashtable @{Path=\'evtx/Credential Access/*lsass*\'; Id=10} | fl',
      '  gw "*UACME_22*" | group Id | sort Count -desc | ft Count,Name',
      '  gci "*lsass*" | measure',
    ];
    lines.forEach((l) => writeText(l, 'p-dim'));
  } else {
    const lines = [
      'kali@lab, EVTX Lab shell. Dataset chỉ đọc ở ./evtx, thư mục nháp ở ./work',
      'Bộ lõi: evtx_dump (JSONL) · chainsaw (hunt/search/dump) · hayabusa (search/csv-timeline)',
      'Xử lý pipe: grep · rg · jq · sort · uniq -c · awk · cut · wc -l · base64 -d · iconv · xxd',
      'Ví dụ:',
      '  evtx_dump "evtx/Privilege Escalation/Sysmon_UACME_22.evtx" | jq -r .EventID | sort | uniq -c',
      '  evtx_dump "evtx/Credential Access/*lsass*" | rg -i mimikatz | jq -r .EventData.TargetImage',
      '  chainsaw hunt "evtx/Defense Evasion/*.evtx"',
    ];
    lines.forEach((l) => writeText(l, 'p-dim'));
  }
  writeText('');
  newPrompt();
  state.ready = true;
  setTimeout(() => cur && cur.input.focus(), 80);

  const inst = {
    wrap, scroll,
    get input() { return cur && cur.input; },
    run: (cmd) => execute(cmd),
    write: (html, cls) => { const d = el('div', 'term-line ' + (cls || ''), html); push(d); },
    writeText,
    clear: () => { scroll.innerHTML = ''; newPrompt(); },
  };
  Terminals[opts.id || kind] = inst;
  return wrap;
}
