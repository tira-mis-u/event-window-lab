/* App shell: desktop icons, case management, boot */
const App = {
  sid: 'sid-' + Math.random().toString(36).slice(2),
  caseSet: new Set(),
  addCase(id) {
    this.caseSet.add(id);
    this.paintCase();
  },
  toggleCase(id) {
    if (this.caseSet.has(id)) this.caseSet.delete(id);
    else this.caseSet.add(id);
    this.paintCase();
    return this.caseSet.has(id);
  },
  clearCase() { this.caseSet.clear(); this.paintCase(); },
  caseFiles() { return Array.from(this.caseSet); },
  paintCase() {
    const box = document.getElementById('case-ind');
    if (!box) return;
    const n = this.caseSet.size;
    box.textContent = n ? `đang mở ${n} log` : 'chưa mở vụ nào';
    box.style.color = n ? '#9ae6b4' : '#9fb6d4';
    /* trước đây chỉ thêm được vào vụ mà không có cách nào bỏ ra: bấm vào chỉ báo để xoá */
    box.title = n ? 'Bấm để xoá vụ đang mở' : 'Mở một file trong EVTX Dataset rồi bấm “Thêm vào vụ”';
    box.style.cursor = n ? 'pointer' : 'default';
    box.onclick = () => {
      if (!this.caseSet.size) return;
      if (!confirm(`Xoá vụ đang mở (${this.caseSet.size} log khỏi vụ)?`)) return;
      this.clearCase();
      WM.toast('Đã xoá vụ đang mở.');
    };
  },
};

function openTerminal(kind, x, y) {
  const id = kind === 'ps' ? 'ps' : 'bash';
  if (WM.exists(id)) { WM.focus(id); return; }
  const termEl = createTerminal({ id, kind });
  const vw = window.innerWidth, vh = window.innerHeight;
  const w = Math.min(760, Math.round(vw * 0.52)), h = Math.min(420, Math.round(vh * 0.46));
  const pos = WM.nextPos(w, h);       /* cascade from the top-left, like real Windows */
  WM.create({
    id,
    title: kind === 'ps' ? 'Windows PowerShell' : 'Linux shell (bash)',
    domain: null,   /* shell là công cụ dùng chung, không thuộc domain nào */
    icon: kind === 'ps' ? 'i-ps' : 'i-term',
    w, h,
    x: x != null ? x : pos.x,
    y: y != null ? y : pos.y,
    body: termEl,
  });
}

function openReadme() {
  if (WM.exists('readme')) { WM.focus('readme'); return; }
  const body = el('div', 'readme');
  body.innerHTML = `
    <h2>Hướng dẫn dùng lab</h2>
    <p>Máy này là một Windows giả lập, trong ổ có 278 file .evtx thật lấy từ bộ mẫu EVTX-ATTACK-SAMPLES.
    Mỗi file là một vụ tấn công đã cắt gọn nên ít nhiễu hơn log ngoài đời, tiện cho người mới tập đọc. Có
    mười cửa sổ, mỗi cửa sổ lo một việc.</p>

    <p>Event Viewer đọc log như bản của Windows: cây channel nằm bên trái, bấm một event thì khung dưới hiện
    message đầy đủ, bấm đúp để mở Event Properties và xem XML gốc ở tab Details. Còn EVTX Dataset liệt
    kê cả 278 file kèm máy nào, channel nào, bao nhiêu event, chạy từ giờ nào đến giờ nào và mã SHA256, để
    bạn chọn file trước khi mở.</p>

    <p>Lab Missions là phần chấm điểm. Mỗi bài một file, vài câu hỏi, gõ đáp án rồi bấm Kiểm tra. Trong đó có
    chế độ Thi thử 15 phút, đề bốc ngẫu nhiên và không xem được gợi ý.</p>

    <p>CTF ghép flag ra đề giống đề thi thật. Mỗi vụ hỏi những thành phần rời nhau của cùng một vụ việc:
    máy nào, tài khoản nào, Event ID nào, tiến trình nào, liên lạc ra địa chỉ nào, lúc mấy giờ. Trả lời đủ
    thì ghép ra flag. Còn ATT&amp;CK Matrix là bản đồ điều tra, chọn một kỹ thuật tấn công rồi xem nó để lại
    dấu vết ở file nào, Event ID nào, cần soi trường nào, kèm hai event thật của chính file đó để đối chiếu.</p>

    <p>CLI Cheatsheet dạy bốn động tác dùng cho mọi loại dữ liệu: lấy dòng dữ liệu, lọc, gom nhóm đếm, giải
    mã. Bấm một dòng là lệnh chạy thật trong terminal. Lệnh riêng cho file .evtx nằm ở cửa sổ Lệnh EVTX, xếp
    theo tình huống hay gặp: kiểm tra file, hỏi đúng trường, dựng timeline, sự kiện đặc thù, trích IOC.</p>

    <p>Windows PowerShell và Linux shell đều chạy thật. Bên PowerShell có Get-WinEvent cùng Where-Object,
    Select-Object, Group-Object; bên bash có evtx_dump, chainsaw, hayabusa, jq. Bên nào cũng đi tới cùng một
    đáp án, vì lab chấm theo giá trị trả lời chứ không theo lệnh bạn gõ.</p>

    <h3>Chấm điểm</h3>
    <p>Đáp án so theo giá trị nên Administrator, administrator hay IEWIN7\\Administrator đều tính đúng. Câu
    tự luận thì hiện đáp án mẫu để bạn tự chấm. Điểm lưu trong trình duyệt của bạn, nút Xoá điểm nằm ở góc phải
    cửa sổ bài tập.</p>

    <h3>Phím tắt</h3>
    <p>Trong Event Viewer, phím lên xuống đổi event, Enter mở Event Properties, F5 tải lại, Ctrl+F mở bộ lọc.
    Trong terminal, phím lên xuống lấy lại lệnh cũ, Tab tự hoàn thành, Ctrl+L xoá màn hình, Ctrl+C bỏ dòng
    đang gõ.</p>

    <h3>Mấy điều nên biết</h3>
    <p>Event Viewer hiện giờ theo UTC+7 còn dữ liệu trong file là UTC, lệch nhau 7 tiếng. Muốn tập với file
    nhiều nhiễu thì mở những file lớn nhất trong nhóm Credential Access. Dataset theo giấy phép GPL của Samir
    Bousseaden.</p>
    <p>Cửa sổ Event Viewer giữ nhãn tiếng Anh vì nó nhại bản Windows thật, bạn sẽ gặp đúng những chữ đó trên
    máy thật. Các cửa sổ còn lại đều tiếng Việt.</p>
    <p class="help-foot">Lab để học nghề, không phải công cụ DFIR đem ra dùng trong công việc thật.</p>`;
  WM.create({ id: 'readme', title: 'Hướng dẫn dùng lab', icon: 'i-help', w: 840, h: 680, x: 170, y: 26, body });
}

/* ---------------- desktop icons ---------------- */
function desktopItems() {
  const items = [];
  Domains.enabled().forEach((d) => Domains.iconsOf(d.id).forEach((i) => items.push(i)));
  Domains.tools().forEach((t) => items.push(t));
  return items;
}

function paintIcons() {
  const box = document.getElementById('icons');
  box.innerHTML = '';
  desktopItems().forEach((d) => {
    const n = el('div', 'dicon');
    if (d.domain) n.dataset.domain = d.domain;
    n.innerHTML = `<div class="glyph"><svg><use href="#${d.icon}"/></svg></div><div>${d.label}</div>`;
    n.onclick = (e) => {
      e.stopPropagation();
      $$('.dicon').forEach((x) => x.classList.remove('selected'));
      n.classList.add('selected');
    };
    n.ondblclick = () => d.action();
    box.appendChild(n);
  });
  box.onclick = () => $$('.dicon').forEach((x) => x.classList.remove('selected'));
}

/* ---------------- Start menu (kiểu Windows 11) ---------------- */
const Start = (() => {
  let panel = null;

  function items() {
    return desktopItems();
  }

  function build(withSearch) {
    panel = el('div', 'start-menu');
    const head = el('div', 'sm-h', 'Đã ghim');
    panel.appendChild(head);
    let input = null;
    if (withSearch) {
      input = el('input', 'sm-input');
      input.type = 'text';
      input.placeholder = 'Tìm ứng dụng';
      input.setAttribute('aria-label', 'Tìm ứng dụng');
      panel.appendChild(input);
    }
    const grid = el('div', 'sm-grid');
    const tiles = [];
    items().forEach((it) => {
      const b = el('button', 'sm-app');
      b.type = 'button';
      b.dataset.q = it.label.toLowerCase();
      b.innerHTML = `<span class="sm-ico"><svg><use href="#${it.icon}"/></svg></span><span class="sm-lbl">${it.label}</span>`;
      b.onclick = () => { close(); it.action(); };
      grid.appendChild(b);
      tiles.push(b);
    });
    panel.appendChild(grid);
    if (input) {
      grid.classList.add('searching');
      input.oninput = () => {
        const q = input.value.trim().toLowerCase();
        let shown = 0;
        tiles.forEach((t) => {
          const hit = !q || t.dataset.q.includes(q);
          t.style.display = hit ? '' : 'none';
          if (hit) shown++;
        });
        head.textContent = q ? (shown ? 'Kết quả' : 'Không có ứng dụng nào khớp') : 'Đã ghim';
      };
    }
    const foot = el('div', 'sm-foot');
    foot.innerHTML = '<span class="sm-user"><span class="sm-avatar"><svg><use href="#i-user"/></svg></span>lab</span>';
    const pw = el('button', 'sm-power');
    pw.type = 'button';
    pw.title = 'Sign out';
    pw.innerHTML = '<svg><use href="#i-power"/></svg>';
    pw.onclick = () => { close(); SignIn.show(() => openEventViewer()); };
    foot.appendChild(pw);
    panel.appendChild(foot);
    panel.addEventListener('click', (e) => e.stopPropagation());
    document.getElementById('taskbar').appendChild(panel);
    document.addEventListener('click', close);
    document.addEventListener('keydown', onKey);
  }

  function onKey(e) { if (e.key === 'Escape') close(); }

  function close() {
    if (!panel) return;
    panel.remove();
    panel = null;
    document.removeEventListener('click', close);
    document.removeEventListener('keydown', onKey);
    const b = document.querySelector('.tb-start');
    if (b) b.classList.remove('open');
  }

  function toggle(withSearch) {
    if (panel) { close(); return; }
    build(!!withSearch);
    const b = document.querySelector('.tb-start');
    if (b) b.classList.add('open');
    const inp = panel && panel.querySelector('.sm-input');
    if (inp) inp.focus();
  }

  return { toggle, close, get open() { return !!panel; } };
})();

/* ---------------- boot ---------------- */
/* Thứ tự quan trọng: màn hình đăng nhập (khoá máy) phải hiện NGAY, trước khi nạp
   dataset — người học không được thấy desktop / cửa sổ app trước khi đăng nhập.
   Dataset nạp song song trong lúc còn ở màn hình khoá, nên bấm Đăng nhập là vào
   thẳng, không có màn "loading" thứ hai. */
(async function boot() {
  const _startParam = new URLSearchParams(location.search).get('start');
  const skipLock = _startParam === '0';        /* chỉ dùng cho tools/audit_*.py */

  if (!skipLock) SignIn.show(() => { openEventViewer(); bootToast(); });

  await Domains.load();
  paintIcons();

  document.querySelector('.tb-start').onclick = (e) => { e.stopPropagation(); Start.toggle(); };
  document.querySelector('.tb-search').onclick = (e) => { e.stopPropagation(); Start.toggle(true); };
  document.querySelector('.tb-showdesk').onclick = () => $$('#windows > .win').forEach((w) => WM.minimize(w.dataset.winId));
  App.paintCase();

  /* đo bề rộng tray để giới hạn dải nút cửa sổ (thanh taskbar kiểu Windows) */
  const measureTray = () => {
    const t = document.querySelector('.tb-tray');
    if (t) document.documentElement.style.setProperty('--tray-w', Math.ceil(t.getBoundingClientRect().width) + 'px');
  };
  measureTray();
  window.addEventListener('resize', () => setTimeout(measureTray, 60));

  try {
    await EV.loadIndex();
  } catch (e) {
    WM.toast('Không tải được dataset index: ' + esc(e.message));
    if (!skipLock) SignIn.ready(true);        /* vẫn cho vào, chỉ thiếu dataset */
    return;
  }
  if (!skipLock) SignIn.ready(true);          /* nút Đăng nhập bấm được */

  if (skipLock) {
    openEventViewer();
    bootToast();
  }
})();

function bootToast() {
  setTimeout(() => {
    const ev = Domains.get('evtx');
    const st = (ev && ev.stats) || { files: 278, events: 37364 };
    WM.toast('Đã nạp <b>' + st.files + ' file log</b> với <b>' +
      (st.events || 0).toLocaleString() + ' event</b>. Muốn có bài làm ngay thì mở <b>Lab Missions</b>, ' +
      'hoặc bấm đúp một file trong <b>EVTX Dataset</b> để mở nó trong Event Viewer.', 6000);
  }, 700);
}
