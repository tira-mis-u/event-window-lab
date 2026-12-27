/* App shell: desktop icons, case management, boot */
const App = {
  sid: 'sid-' + Math.random().toString(36).slice(2),
  caseSet: new Set(),
  addCase(id) {
    this.caseSet.add(id);
    this.paintCase();
  },
  clearCase() { this.caseSet.clear(); this.paintCase(); },
  caseFiles() { return Array.from(this.caseSet); },
  paintCase() {
    const box = document.getElementById('case-ind');
    if (!box) return;
    const n = this.caseSet.size;
    box.textContent = n ? `case: ${n} log(s)` : 'case: (none)';
    box.style.color = n ? '#9ae6b4' : '#9fb6d4';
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
    title: kind === 'ps' ? 'Windows PowerShell' : 'Ubuntu — bash',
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
    <h2>EVTX Lab — Windows Event Log Playground</h2>
    <p>Web app mô phỏng <b>Event Viewer</b> của Windows và 2 shell thật (PowerShell mô phỏng + bash sandbox) trên
    toàn bộ <b>278 file .evtx / 37.364 event</b> của dataset <i>sbousseaden/EVTX-ATTACK-SAMPLES</i>.</p>

    <h3>1. Event Viewer (app chính)</h3>
    <ul>
      <li><b>File → Open Saved Log…</b> để mở 1 file .evtx (giống Windows). File đã mở xuất hiện dưới <b>Saved Logs</b>.</li>
      <li>Chọn channel ở cây trái (<b>Windows Logs → Security/System</b>, hoặc <b>Applications and Services Logs → Microsoft → Windows → Sysmon</b>…)
        để xem event của channel đó trong các file đang mở.</li>
      <li><b>Click 1 event</b> → khung <b>Preview</b> dưới danh sách hiện ngay message đầy đủ (tab <b>General</b>: message + 11 field
        Log Name/Source/Event ID/Level/User/OpCode/Logged/Task Category/Keywords/Computer/Record ID; tab <b>Details</b>: cây field đầy đủ).</li>
      <li><b>Double-click</b> hoặc <b>Enter</b> → hộp <b>Event Properties</b>: <b>General</b> = message đầy đủ + toàn bộ field,
        <b>Details</b> = <b>Friendly View</b> (cây System/EventData) hoặc <b>XML View</b> (đúng XML gốc của event), có nút Copy và ◀/▶ Next.</li>
      <li><b>Action → Filter Current Log…</b> (Ctrl+F): lọc theo Level, Provider, Event ID (include/exclude),
        khoảng thời gian (<i>Logged</i>) và text; tab <b>XML</b> hiện query tương đương với <code>Get-WinEvent</code>/<code>jq</code>.</li>
      <li>Click <b>tiêu đề cột</b> để sắp xếp (Level / Date and Time / Source / Event ID / Task Category) — sắp xếp trên toàn bộ log, không chỉ trang đang tải.</li>
      <li>Phím <code>↑</code>/<code>↓</code> di chuyển giữa các event, <code>Enter</code> mở Event Properties, <code>F5</code> refresh,
        <code>Ctrl+F</code> filter. Kéo thanh giữa để đổi chiều cao khung Preview (<b>View → Preview pane</b> để ẩn/hiện).</li>
      <li>Cuộn xuống để tải thêm event (mỗi lần 400). Status bar ghi số event, số đã tải, filter đang áp dụng; giờ hiển thị theo UTC+7.</li>
    </ul>

    <h3>2. Terminal = shell thật (prompt nằm trong luồng, không có ô nhập ở đáy)</h3>
    <ul>
      <li>Mở <b>Windows PowerShell</b> / <b>Linux shell</b>: dòng nhắc nằm ngay <b>dòng đầu</b>; gõ inline sau dấu nhắc,
        Enter là dòng lệnh “đóng băng” lại và prompt mới xuất hiện ngay dưới output cuối cùng.</li>
      <li><code>↑</code>/<code>↓</code> lịch sử · <code>Tab</code> autocomplete lệnh &amp; tên file · <code>Ctrl+L</code>/<code>clear</code>/<code>cls</code>
        xoá màn hình (prompt về dòng 1) · <code>Ctrl+C</code> huỷ dòng đang gõ · <code>Ctrl+U</code> xoá nhanh dòng.</li>
      <li>Bôi đen để copy output bình thường — terminal không giật focus khi bạn đang chọn text.</li>
    </ul>

    <h3>3. Tư duy lệnh: bộ khung lõi + pipe (không học thuộc từng lệnh)</h3>
    <p style="font-size:11.5px">Nhớ 4 nhóm: <b>Đổ dữ liệu → Lọc → Gom nhóm/Đếm → Giải mã/Soi byte</b>. Mở
      <b>CLI Cheatsheet</b> trên desktop để xem đủ 4 nhóm, mỗi dòng bấm <i>chạy</i> được ngay.</p>
    <pre># 1. đổ dữ liệu ra (JSONL — pipe được cho mọi thứ)
evtx_dump "evtx/*UACME_22*" -n 3
chainsaw hunt "evtx/*lsass_mimikatz*"
gw -FilterHashtable @{Path='*DE_1102*'; Id=1102} | fl

# 2. lọc
evtx_dump "evtx/*UACME_22*" | jq -r 'select(.EventID==10) | .EventData.GrantedAccess'
evtx_dump "evtx/*UACME_22*" | rg -i -c consent
gw -FilterHashtable @{Path='*UACME_22*'} | ? { $_.Image -like '*consent*' } | ft TimeCreated,Image

# 3. gom nhóm / đếm
evtx_dump "evtx/*UACME_22*" | jq -r .EventID | sort -n | uniq -c | sort -rn
gw -FilterHashtable @{Path='*UACME_22*'} | group Id | sort Count -desc | ft Count,Name

# 4. giải mã / soi byte
printf '%s' 'VQBBAEMATQBFAC4AZQB4AGUA' | base64 -d | iconv -f utf-16le -t utf8
xxd -l 64 "evtx/Privilege Escalation/Sysmon_UACME_22.evtx"</pre>
    <p style="font-size:11.5px">Mỗi bước chạy thật trên dataset: cùng một câu hỏi có thể giải bằng
      <code>evtx_dump|jq</code>, <code>evtx_dump|grep</code>, <code>chainsaw</code>, <code>hayabusa</code> hay
      <code>Get-WinEvent|Where-Object</code> — điểm chấm theo <b>giá trị</b>, không theo lệnh bạn dùng.</p>
    <p style="font-size:11.5px"><b>Đã hỗ trợ</b> · PowerShell: Get-WinEvent (-Path, -LogName,
      -FilterHashtable <i>kể cả Path=</i>, -FilterXPath, -MaxEvents), Where/Select/Group/Sort/Measure/Format-Table/Format-List,
      Select-String, Get-Content, Get-Help, Get-Command, ConvertTo-Json, Export-Csv.
      · bash: evtx_dump (JSONL/--native/--xml), chainsaw (dump/search/hunt), hayabusa (search/csv-timeline/json-timeline),
      jq, grep, rg, sort, uniq, awk, cut, wc, base64, iconv, xxd, hd, file, strings, python3.</p>

    <h3>4. Event ID / Sysmon ID cần thuộc</h3>
    <table>
      <tr><th>Security</th><td>4624 logon (LogonType 2/3/10) · 4625 fail · 4648 explicit creds · 4672 special privs · 4688 process create ·
        4697/7045 service install · 4698 task · 4720 user · 4728/4732 group · 4768/4769 Kerberos · 4662 DCSync · 4663 object access ·
        5145 detailed file share · 1102 log cleared</td></tr>
      <tr><th>Sysmon</th><td>1 process · 3 network · 7 image load · 8 CreateRemoteThread · 10 ProcessAccess (LSASS) · 11 file create ·
        12/13/14 registry · 17/18 pipe · 19/20/21 WMI · 22 DNS · 25 tampering</td></tr>
      <tr><th>Khác</th><td>PowerShell 4104 · BITS 3/4/59/60 · RDP 1149, RdpCoreTS 104/131/168 · System 7045/7036/104 · Defender 1116/1117</td></tr>
    </table>

    <h3>5. Ba câu hỏi cho mọi event</h3>
    <p><b>Ai/cái gì</b> (SubjectUserName, User, Image, LogonId) → <b>làm gì/với cái gì</b> (CommandLine, TargetObject, GrantedAccess, ServiceName) →
      <b>từ đâu/khi nào</b> (IpAddress, WorkstationName, UtcTime, LogonType). Thiếu 1 trong 3 = phải tìm event bù ở channel khác.</p>
    <p style="color:#666;font-size:11px">Dataset: GPL, tác giả Samir Bousseaden. App này là môi trường lab, không phải sản phẩm DFIR thật.</p>`;
  WM.create({ id: 'readme', title: 'How to use this lab', icon: 'i-doc', w: 820, h: 660, x: 200, y: 26, body });
}

/* ---------------- desktop icons ---------------- */
const DESKTOP = [
  { icon: 'i-eventvwr', label: 'Event Viewer', action: () => openEventViewer() },
  { icon: 'i-db', label: 'EVTX Dataset', action: () => openExplorer() },
  { icon: 'i-ps', label: 'Windows PowerShell', action: () => openTerminal('ps') },
  { icon: 'i-term', label: 'Linux shell', action: () => openTerminal('bash') },
  { icon: 'i-mission', label: 'Lab Missions', action: () => openMissions() },
  { icon: 'i-doc', label: 'CLI Cheatsheet', action: () => openCheatsheet() },
  { icon: 'i-doc', label: 'How to use', action: () => openReadme() },
];

function paintIcons() {
  const box = document.getElementById('icons');
  box.innerHTML = '';
  DESKTOP.forEach((d) => {
    const n = el('div', 'dicon');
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

/* ---------------- boot ---------------- */
(async function boot() {
  paintIcons();
  document.querySelector('.tb-start').onclick = () => WM.toast(
    'Double-click icon trên desktop để mở app.<br>Bắt đầu từ <b>Event Viewer</b>, <b>Lab Missions</b> hoặc <b>PowerShell</b>.', 4200);

  // case indicator in tray
  const tray = document.querySelector('.tb-tray');
  const ind = el('span', null, 'case: (none)');
  ind.id = 'case-ind';
  ind.title = 'Các log đang mở trong Event Viewer = “case”. PowerShell dùng case cho -LogName.';
  tray.insertBefore(ind, tray.firstChild);
  App.paintCase();

  try {
    await EV.loadIndex();
  } catch (e) {
    WM.toast('Không tải được dataset index: ' + esc(e.message));
    return;
  }
  // open Event Viewer maximised-ish on start
  openEventViewer();
  setTimeout(() => {
    WM.toast('Lab sẵn sàng: <b>278 saved logs</b> · <b>37.364 events</b>. Thử <b>Lab Missions</b> hoặc double-click 1 file trong <b>EVTX Dataset</b>.', 6000);
  }, 700);
})();
