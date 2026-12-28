/* Màn hình đăng nhập kiểu Windows (lock screen) — thứ đầu tiên người học thấy.
 *
 * Không có "chọn máy", không có thẻ bài: đây là một máy Windows duy nhất.
 * Bấm Sign in (hoặc Enter / Space / click) để vào desktop.
 */
const SignIn = (() => {
  let box = null;
  let onDone = null;
  let clock = null;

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
        <div class="si-hint">Một máy duy nhất trong lab — bấm Đăng nhập để vào</div>
        <button class="si-btn" type="button">Đăng nhập</button>
      </div>
      <div class="si-corner">
        <span class="si-chip" title="Máy trong lab"><svg><use href="#i-pc"/></svg> WIN-LAB</span>
        <span class="si-chip p-dim">Windows 11 · Event Log Lab</span>
      </div>`;
    document.getElementById('desktop').appendChild(box);
    tick();
    clock = setInterval(tick, 10000);

    const go = () => enter();
    box.addEventListener('click', go);
    box.querySelector('.si-btn').addEventListener('click', (e) => { e.stopPropagation(); go(); });
    document.addEventListener('keydown', onKey);
    box.querySelector('.si-btn').focus();
  }

  function onKey(e) {
    if (!box) return;
    if (e.key === 'Enter' || e.key === ' ' || e.key === 'Escape') {
      e.preventDefault();
      enter();
    }
  }

  function enter() {
    if (!box || box.classList.contains('leaving')) return;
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

  return { show, enter, get visible() { return !!box; } };
})();
