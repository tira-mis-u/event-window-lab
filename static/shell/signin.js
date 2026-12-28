/* Màn hình đăng nhập kiểu Windows (lock screen) — thứ đầu tiên người học thấy.
 *
 * Không có "chọn máy", không có thẻ bài: đây là một máy Windows duy nhất.
 * Bấm Sign in (hoặc Enter / Space / click) để vào desktop.
 */
const SignIn = (() => {
  let box = null;
  let onDone = null;
  let clock = null;
  let ready = false;      /* dataset đã nạp xong chưa */
  let wantIn = false;     /* người dùng đã bấm đăng nhập khi còn đang nạp */

  const pad = (n) => String(n).padStart(2, '0');
  const DAYS = ['Chủ nhật', 'Thứ hai', 'Thứ ba', 'Thứ tư', 'Thứ năm', 'Thứ sáu', 'Thứ bảy'];

  function tick() {
    if (!box) return;
    const d = new Date();
    const t = box.querySelector('.si-time');
    const dt = box.querySelector('.si-date');
    if (t) t.textContent = pad(d.getHours()) + ':' + pad(d.getMinutes());
    if (dt) dt.textContent = DAYS[d.getDay()] + ', ' + d.getDate() + ' tháng ' + (d.getMonth() + 1);
  }

  function build() {
    box = el('div', 'signin');
    box.innerHTML = `
      <div class="si-clock">
        <div class="si-time">--:--</div>
        <div class="si-date"></div>
      </div>
      <div class="si-user">
        <div class="si-avatar">
          <svg><use href="#i-user"/></svg>
        </div>
        <div class="si-name">lab</div>
        <div class="si-hint">Đang nạp dataset…</div>
        <button class="si-btn" type="button" disabled>Đăng nhập</button>
      </div>
      <div class="si-corner">
        <span class="si-chip" title="Máy trong lab"><svg><use href="#i-pc"/></svg> WIN-LAB</span>
        <span class="si-chip p-dim">Windows 11</span>
      </div>`;
    document.getElementById('desktop').appendChild(box);
    tick();
    clock = setInterval(tick, 10000);

    const go = () => enter();
    box.addEventListener('click', go);
    box.querySelector('.si-btn').addEventListener('click', (e) => { e.stopPropagation(); go(); });
    document.addEventListener('keydown', onKey);
    box.querySelector('.si-btn').focus();
    paintReady();
  }

  function onKey(e) {
    if (!box) return;
    if (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') {
      e.preventDefault();
      enter();
    }
  }

  /* ready(true) do boot gọi khi /api/index đã nạp xong → nút Đăng nhập bấm được.
     Nếu người dùng đã bấm trước đó thì vào luôn, không bắt bấm lại. */
  function paintReady() {
    if (!box) return;
    const b = box.querySelector('.si-btn');
    const hint = box.querySelector('.si-hint');
    if (!b) return;
    b.disabled = !ready;
    b.textContent = ready ? 'Đăng nhập' : 'Đang nạp dataset…';
    if (hint) {
      hint.textContent = ready
        ? 'Đây là máy WIN-LAB, bấm Đăng nhập mà vào'
        : 'Đang nạp 278 file .evtx, 37.364 event…';
    }
    if (ready && wantIn) { wantIn = false; enter(); }
  }

  function setReady(v) {
    ready = !!v;
    paintReady();
  }

  function enter() {
    if (!box || box.classList.contains('leaving')) return;
    if (!ready) { wantIn = true; return; }   /* bấm sớm: đợi nạp xong rồi vào */
    box.classList.add('leaving');
    document.removeEventListener('keydown', onKey);
    clearInterval(clock);
    const b = box;
    box = null;
    setTimeout(() => {
      b.remove();
      document.body.classList.remove('at-signin');
      if (onDone) onDone();
    }, 260);
  }

  function show(cb) {
    onDone = cb || null;
    if (!box) build();
    document.body.classList.add('at-signin');
  }

  return { show, enter, ready: setReady, get visible() { return !!box; }, get isReady() { return ready; } };
})();
