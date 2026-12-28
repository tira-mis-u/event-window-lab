/* Minimal Windows-like window manager */
const WM = (() => {
  const wins = new Map();
  let z = 10;
  let focusedId = null;   // only this window's taskbar button looks pressed
  const tb = () => document.getElementById('tb-items');
  const layer = () => document.getElementById('windows');

  /* Nhãn domain chỉ hiện khi lab có nhiều hơn 1 chủ đề (body.multi-domain),
     nên giao diện Event Viewer vẫn giống Windows thật khi chỉ có EVTX. */
  function domAccent(id) {
    return getComputedStyle(document.documentElement).getPropertyValue('--accent-' + id).trim();
  }

  function iconSvg(id, cls) {
    return `<svg class="${cls || ''}"><use href="#${id}"/></svg>`;
  }

  /* Windows-like placement: cascade from the top-left, never under the taskbar/status bar.
     (Before this, terminals were pinned to the bottom of the screen.) */
  let _cascade = 0;
  /* chiều cao taskbar lấy từ CSS để CSS và JS không lệch nhau (trước đây JS ghi 44, CSS 48) */
  const tbH = () => {
    const t = document.getElementById('taskbar');
    return (t && t.offsetHeight) ||
      parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--taskbar-h')) || 48;
  };
  const vw = () => window.innerWidth;
  const vh = () => window.innerHeight - tbH();

  /* cỡ nhỏ nhất của một cửa sổ, đọc đúng hai biến CSS --win-min-w/--win-min-h */
  function minSize(winEl) {
    const cs = getComputedStyle(winEl);
    const num = (v, d) => { const n = parseFloat(v); return isFinite(n) && n > 0 ? n : d; };
    const mw = num(cs.getPropertyValue('--win-min-w'), 420);
    const mh = num(cs.getPropertyValue('--win-min-h'), 260);
    return { w: Math.min(mw, vw() - 10), h: Math.min(mh, vh() - 12) };
  }

  /* Windows-like placement: cascade from the top-left corner, never under the taskbar.
     (Before: terminals were pinned to the bottom of the screen.) */
  function nextPos(w, h) {
    const vw = window.innerWidth;
    const vh = window.innerHeight - tbH();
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
    const dw = window.innerWidth, dh = window.innerHeight - tbH();
    const w = Math.max(320, Math.min(o.w || 900, dw - 16));
    const h = Math.max(200, Math.min(o.h || 560, dh - 12));
    const maxX = Math.max(20, dw - w), maxY = Math.max(20, dh - h);
    const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
    const auto = (o.x == null && o.y == null) ? nextPos(w, h) : null;
    const x = clamp(o.x != null ? o.x : auto.x, 0, Math.max(0, dw - w - 6));
    const y = clamp(o.y != null ? o.y : auto.y, 0, Math.max(0, dh - h - 6));
    el.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px;z-index:${++z}`;
    el.innerHTML = `
      <div class="titlebar">
        <div class="ticon">${iconSvg(o.icon || 'i-doc')}</div>
        <div class="ttext">${esc(o.title || 'Window')}</div>
        <div class="wbtns">
          <div class="wbtn min"><svg viewBox="0 0 10 10"><path d="M2 5h6" stroke="currentColor" stroke-width="1.2"/></svg></div>
          <div class="wbtn maxb"><svg viewBox="0 0 10 10"><rect x="2.2" y="2.2" width="5.6" height="5.6" fill="none" stroke="currentColor" stroke-width="1.1"/></svg></div>
          <div class="wbtn close"><svg viewBox="0 0 10 10"><path d="M2.4 2.4l5.2 5.2M7.6 2.4L2.4 7.6" stroke="currentColor" stroke-width="1.3"/></svg></div>
        </div>
      </div>
      <div class="wbody"></div>
      <div class="rz rz-n"></div>
      <div class="rz rz-s"></div>
      <div class="rz rz-e"></div>
      <div class="rz rz-w"></div>
      <div class="rz rz-ne"></div>
      <div class="rz rz-nw"></div>
      <div class="rz rz-se"></div>
      <div class="rz rz-sw"></div>`;
    layer().appendChild(el);
    /* CSS đặt cỡ nhỏ nhất riêng, nên đo lại kích thước thật rồi kéo cửa sổ vào trong màn hình.
       Màn hình hẹp mà mở cửa sổ theo toạ độ cố định thì nó sẽ lòi ra ngoài. */
    const rw = el.offsetWidth, rh = el.offsetHeight;
    if (el.offsetLeft + rw > vw() - 2) el.style.left = Math.max(0, vw() - rw - 4) + 'px';
    if (el.offsetTop + rh > vh() - 2) el.style.top = Math.max(0, vh() - rh - 4) + 'px';
    const body = el.querySelector('.wbody');
    if (o.body) body.appendChild(o.body);
    const rec = { id: o.id || ('w' + Math.random().toString(36).slice(2)), el, body, title: o.title || '',
                  domain: o.domain || null, minimized: false, o };
    if (o.domain) el.dataset.domain = o.domain;
    el.dataset.winId = rec.id;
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
      const dragW = el.offsetWidth;
      const move = (ev) => {
        el.style.left = Math.max(-(dragW - 150), Math.min(vw() - 150, ox + ev.clientX - sx)) + 'px';
        el.style.top = Math.max(0, Math.min(vh() - 32, oy + ev.clientY - sy)) + 'px';
      };
      const up = () => { document.removeEventListener('mousemove', move); document.removeEventListener('mouseup', up); };
      document.addEventListener('mousemove', move);
      document.addEventListener('mouseup', up);
      e.preventDefault();
    });
    // double-click the title bar = maximize / restore, like Windows
    tbEl.addEventListener('dblclick', (e) => {
      if (e.target.closest('.wbtn')) return;
      el.classList.toggle('max');
      o.onMax && o.onMax(el.classList.contains('max'));
    });

    // resize: 4 cạnh và 4 góc, kéo cạnh nào cũng đổi được width/height
    el.querySelectorAll('.rz').forEach((h) => {
      h.addEventListener('mousedown', (e) => {
        if (el.classList.contains('max')) return;   /* cửa sổ đang phóng to thì không kéo cạnh */
        e.preventDefault();
        e.stopPropagation();
        focus(rec.id);
        const dir = (h.className.match(/rz-([nsew]{1,2})/) || [, 'se'])[1];
        const MIN = minSize(el);
        const start = { x: e.clientX, y: e.clientY, left: el.offsetLeft, top: el.offsetTop,
                        w: el.offsetWidth, h: el.offsetHeight };
        let raf = 0;
        document.body.classList.add('resizing');
        el.classList.add('resizing');
        const paint = () => {
          raf = 0;
          o.onResize && o.onResize();
        };
        const move = (ev) => {
          const dx = ev.clientX - start.x, dy = ev.clientY - start.y;
          const right = start.left + start.w, bottom = start.top + start.h;
          let left = start.left, top = start.top, w = start.w, hh = start.h;
          if (dir.includes('e')) w = Math.max(MIN.w, Math.min(vw() - start.left - 2, start.w + dx));
          if (dir.includes('s')) hh = Math.max(MIN.h, Math.min(vh() - start.top - 2, start.h + dy));
          if (dir.includes('w')) {
            w = Math.max(MIN.w, Math.min(right - 2, start.w - dx));
            left = Math.max(0, right - w);
            w = right - left;
          }
          if (dir.includes('n')) {
            hh = Math.max(MIN.h, Math.min(bottom - 2, start.h - dy));
            top = Math.max(0, bottom - hh);
            hh = bottom - top;
          }
          el.style.left = Math.round(left) + 'px';
          el.style.top = Math.round(top) + 'px';
          el.style.width = Math.round(w) + 'px';
          el.style.height = Math.round(hh) + 'px';
          if (!raf) raf = requestAnimationFrame(paint);
        };
        const up = () => {
          document.removeEventListener('mousemove', move);
          document.removeEventListener('mouseup', up);
          document.body.classList.remove('resizing');
          el.classList.remove('resizing');
          if (raf) { cancelAnimationFrame(raf); raf = 0; }
          o.onResize && o.onResize();
        };
        document.addEventListener('mousemove', move);
        document.addEventListener('mouseup', up);
      });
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
    focusedId = id;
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
    if (focusedId === id) focusedId = null;
    renderTaskbar();
  }

  function close(id) {
    const rec = wins.get(id);
    if (!rec) return;
    rec.o.onClose && rec.o.onClose();
    rec.el.remove();
    wins.delete(id);
    if (focusedId === id) focusedId = null;
    renderTaskbar();
  }

  function renderTaskbar() {
    const box = tb();
    box.innerHTML = '';
    wins.forEach((r) => {
      const d = document.createElement('div');
      const active = !r.minimized && r.id === focusedId;
      d.className = 'tb-app' + (active ? ' active' : '') + (r.minimized ? ' min' : '');
      if (r.domain) {
        d.dataset.domain = r.domain;               /* thanh màu domain chỉ hiện khi có >1 chủ đề */
        const acc = domAccent(r.domain);
        if (acc) d.style.setProperty('--dom-color', acc);
      }
      d.title = r.title + (r.minimized ? ' (đang thu nhỏ)' : '');
      d.innerHTML = `${iconSvg(r.o.icon || 'i-doc')}<span class="tname">${esc(r.title)}</span>`;
      d.onclick = () => {
        if (r.minimized) focus(r.id);
        else if (r.id === focusedId) minimize(r.id);
        else focus(r.id);
      };
      box.appendChild(d);
    });
    /* keep the pressed button visible when the strip has to scroll (many windows) */
    const act = box.querySelector('.tb-app.active');
    if (act && box.scrollWidth > box.clientWidth) {
      const l = act.offsetLeft, r = l + act.offsetWidth;
      if (l < box.scrollLeft) box.scrollLeft = Math.max(0, l - 4);
      else if (r > box.scrollLeft + box.clientWidth) box.scrollLeft = r - box.clientWidth + 4;
    }
  }

  /* Keep every window inside the viewport after a browser resize/zoom. */
  function fitAll() {
    const W = window.innerWidth, H = vh();
    wins.forEach((r) => {
      if (r.minimized) return;
      if (r.el.classList.contains('max')) { r.o.onResize && r.o.onResize(); return; }
      const MIN = minSize(r.el);
      const w = Math.min(r.el.offsetWidth, Math.max(MIN.w, W - 8));
      const h = Math.min(r.el.offsetHeight, Math.max(MIN.h, H - 8));
      const x = Math.max(0, Math.min(r.el.offsetLeft, Math.max(0, W - w)));
      const y = Math.max(0, Math.min(r.el.offsetTop, Math.max(0, H - h)));
      r.el.style.width = w + 'px';
      r.el.style.height = h + 'px';
      r.el.style.left = x + 'px';
      r.el.style.top = y + 'px';
      r.o.onResize && r.o.onResize();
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

  let _rzT = null;
  window.addEventListener('resize', () => {
    clearTimeout(_rzT);
    _rzT = setTimeout(fitAll, 80);
  });
  /* đồng hồ tray kiểu Windows: giờ ở trên, ngày ở dưới */
  const pad2 = (n) => String(n).padStart(2, '0');
  const paintClock = () => {
    const c = document.getElementById('clock');
    if (!c) return;
    const d = new Date();
    c.innerHTML = pad2(d.getHours()) + ':' + pad2(d.getMinutes()) +
      '<br><span class="tb-date">' + pad2(d.getDate()) + '/' + pad2(d.getMonth() + 1) + '/' + d.getFullYear() + '</span>';
    c.title = d.toLocaleString('vi-VN');
  };
  paintClock();
  setInterval(paintClock, 10000);

  return { create, close, focus, minimize, exists, get, toast, iconSvg, nextPos, fitAll, minSize,
           get focused() { return focusedId; } };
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
/* Chép vào clipboard. Trước đây hàm này nằm trong closure của Event Viewer nên nút Chép
   ở Lệnh EVTX và nút chép flag của CTF gọi vào thì không có hàm. Đưa ra shell dùng chung. */
async function copyText(text, what) {
  const label = what || 'nội dung';
  try {
    await navigator.clipboard.writeText(text);
    WM.toast('Đã chép ' + label + '.');
    return true;
  } catch (e) {
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.cssText = 'position:fixed;left:-9999px;top:0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (_) { ok = false; }
    ta.remove();
    WM.toast(ok ? 'Đã chép ' + label + '.' : 'Không chép được, trình duyệt chặn clipboard. Bôi đen rồi bấm Ctrl+C.');
    return ok;
  }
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
