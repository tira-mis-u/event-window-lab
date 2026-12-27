/* Minimal Windows-like window manager */
const WM = (() => {
  const wins = new Map();
  let z = 10;
  const tb = () => document.getElementById('tb-items');
  const layer = () => document.getElementById('windows');

  function iconSvg(id, cls) {
    return `<svg class="${cls || ''}"><use href="#${id}"/></svg>`;
  }

  /* Windows-like placement: cascade from the top-left, never under the taskbar/status bar.
     (Before this, terminals were pinned to the bottom of the screen.) */
  let _cascade = 0;
  const TASKBAR_H = 44;

  /* Windows-like placement: cascade from the top-left corner, never under the taskbar.
     (Before: terminals were pinned to the bottom of the screen.) */
  function nextPos(w, h) {
    const vw = window.innerWidth;
    const vh = window.innerHeight - TASKBAR_H;
    const maxX = Math.max(8, vw - w - 10);
    const maxY = Math.max(8, vh - h - 10);
    const sx = Math.min(150, Math.max(44, Math.round(w * 0.17)));
    const sy = Math.min(110, Math.max(34, Math.round(h * 0.22)));
    const k = _cascade++;
    const slot = k % 5;
    const round = Math.floor(k / 5);
    const x = Math.max(8, Math.min(maxX, 52 + slot * sx + round * 14));
    const y = Math.max(8, Math.min(maxY, 30 + slot * sy + round * 14));
    return { x, y };
  }

  function create(o) {
    if (o.id && wins.has(o.id)) { focus(o.id); return wins.get(o.id); }
    const el = document.createElement('div');
    el.className = 'win';
    const w = o.w || 900, h = o.h || 560;
    const dw = window.innerWidth, dh = window.innerHeight - 40;
    const maxX = Math.max(20, dw - w), maxY = Math.max(20, dh - h);
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    const auto = (o.x == null && o.y == null) ? nextPos(w, h) : null;
    const x = clamp(o.x != null ? o.x : auto.x, 0, Math.max(0, dw - w - 6));
    const y = clamp(o.y != null ? o.y : auto.y, 0, Math.max(0, dh - h - 6));
    el.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px;z-index:${++z}`;
    el.innerHTML = `
      <div class="titlebar">
        <div class="ticon">${iconSvg(o.icon || 'i-doc')}</div>
        <div class="ttext">${o.title || 'Window'}</div>
        <div class="wbtns">
          <div class="wbtn min"><svg viewBox="0 0 10 10"><path d="M2 5h6" stroke="currentColor" stroke-width="1.2"/></svg></div>
          <div class="wbtn maxb"><svg viewBox="0 0 10 10"><rect x="2.2" y="2.2" width="5.6" height="5.6" fill="none" stroke="currentColor" stroke-width="1.1"/></svg></div>
          <div class="wbtn close"><svg viewBox="0 0 10 10"><path d="M2.4 2.4l5.2 5.2M7.6 2.4L2.4 7.6" stroke="currentColor" stroke-width="1.3"/></svg></div>
        </div>
      </div>
      <div class="wbody"></div>
      <div class="rz"></div>`;
    layer().appendChild(el);
    const body = el.querySelector('.wbody');
    if (o.body) body.appendChild(o.body);
    const rec = { id: o.id || ('w' + Math.random().toString(36).slice(2)), el, body, title: o.title || '', minimized: false, o };
    wins.set(rec.id, rec);

    el.addEventListener('mousedown', () => focus(rec.id), true);
    el.querySelector('.wbtn.close').onclick = (e) => { e.stopPropagation(); close(rec.id); };
    el.querySelector('.wbtn.min').onclick = (e) => { e.stopPropagation(); minimize(rec.id); };
    el.querySelector('.wbtn.maxb').onclick = (e) => { e.stopPropagation(); el.classList.toggle('max'); o.onMax && o.onMax(el.classList.contains('max')); };

    // drag
    const tbEl = el.querySelector('.titlebar');
    tbEl.addEventListener('mousedown', (e) => {
      if (e.target.closest('.wbtn')) return;
      if (el.classList.contains('max')) return;
      const sx = e.clientX, sy = e.clientY, ox = el.offsetLeft, oy = el.offsetTop;
      const move = (ev) => {
        el.style.left = Math.max(-w + 120, Math.min(window.innerWidth - 80, ox + ev.clientX - sx)) + 'px';
        el.style.top = Math.max(0, Math.min(window.innerHeight - 80, oy + ev.clientY - sy)) + 'px';
      };
      const up = () => { document.removeEventListener('mousemove', move); document.removeEventListener('mouseup', up); };
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
      e.preventDefault();
    });
    // resize
    const rz = el.querySelector('.rz');
    rz.addEventListener('mousedown', (e) => {
      const sx = e.clientX, sy = e.clientY, ow = el.offsetWidth, oh = el.offsetHeight;
      const move = (ev) => {
        el.style.width = Math.max(420, ow + ev.clientX - sx) + 'px';
        el.style.height = Math.max(240, oh + ev.clientY - sy) + 'px';
        o.onResize && o.onResize();
      };
      const up = () => { document.removeEventListener('mousemove', move); document.removeEventListener('mouseup', up); };
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
      e.preventDefault();
    });

    renderTaskbar();
    focus(rec.id);
    return rec;
  }

  function focus(id) {
    const rec = wins.get(id);
    if (!rec) return;
    if (rec.minimized) { rec.minimized = false; rec.el.style.display = ''; }
    rec.el.style.zIndex = ++z;
    wins.forEach((r) => r.el.classList.add('inactive'));
    rec.el.classList.remove('inactive');
    renderTaskbar();
    rec.o.onFocus && rec.o.onFocus();
  }

  function minimize(id) {
    const rec = wins.get(id);
    if (!rec) return;
    rec.minimized = true;
    rec.el.style.display = 'none';
    renderTaskbar();
  }

  function close(id) {
    const rec = wins.get(id);
    if (!rec) return;
    rec.o.onClose && rec.o.onClose();
    rec.el.remove();
    wins.delete(id);
    renderTaskbar();
  }

  function renderTaskbar() {
    const box = tb();
    box.innerHTML = '';
    wins.forEach((r) => {
      const d = document.createElement('div');
      d.className = 'tb-app' + (r.minimized ? '' : ' active');
      d.innerHTML = `${iconSvg(r.o.icon || 'i-doc')}<span class="tname">${r.title}</span>`;
      d.onclick = () => { if (r.minimized) focus(r.id); else if (r.el.style.zIndex == z) minimize(r.id); else focus(r.id); };
      box.appendChild(d);
    });
  }

  function exists(id) { return wins.has(id); }
  function get(id) { return wins.get(id); }

  function toast(msg, ms = 3600) {
    const box = document.getElementById('toast');
    const d = document.createElement('div');
    d.className = 'toast';
    d.innerHTML = msg;
    box.appendChild(d);
    setTimeout(() => { d.style.transition = 'opacity .25s'; d.style.opacity = 0; setTimeout(() => d.remove(), 260); }, ms);
  }

  window.addEventListener('resize', () => { });
  setInterval(() => {
    const c = document.getElementById('clock');
    if (c) c.textContent = new Date().toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' });
  }, 1000);

  return { create, close, focus, minimize, exists, get, toast, iconSvg, nextPos };
})();

/* tiny helpers */
const $ = (sel, root) => (root || document).querySelector(sel);
const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
function el(tag, cls, html) {
  const d = document.createElement(tag);
  if (cls) d.className = cls;
  if (html != null) d.innerHTML = html;
  return d;
}
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
function fmtTime(iso) {
  if (!iso) return '';
  const d = new Date(iso.endsWith('Z') ? iso : iso + 'Z');
  if (isNaN(d)) return iso;
  const p = (n) => String(n).padStart(2, '0');
  let h = d.getHours();
  const ap = h >= 12 ? 'PM' : 'AM';
  h = h % 12 || 12;
  return `${d.getMonth() + 1}/${d.getDate()}/${d.getFullYear()} ${h}:${p(d.getMinutes())}:${p(d.getSeconds())} ${ap}`;
}
function fmtSize(n) {
  if (n > 1048576) return (n / 1048576).toFixed(1) + ' MB';
  if (n > 1024) return (n / 1024).toFixed(0) + ' KB';
  return n + ' B';
}
