# Lab đa chủ đề: Event Log (EVTX) + Khai phá ổ đĩa (Disk) — thiết kế

Mục tiêu: thêm module **disk forensics** mà không làm lẫn với EVTX, không phải bảo trì 2 app.

---

> **Trạng thái (v37):** P1 đã xong — `server/domains/<id>/manifest.py`, `static/shell/`
> (registry + wm + desktop + signin), `static/common/` (terminal, missions, cheatsheet),
> `static/domains/evtx/`, `/api/domains`, route namespaced `/api/evtx/*`, tab chủ đề trong
> Cheatsheet, thanh màu taskbar (chỉ bật khi >1 chủ đề).
> **Đã bỏ** hướng "launcher Lab Home" và mọi khái niệm nhiều máy: lab chỉ có **một máy Windows**
> (`WIN-LAB`, user `lab`), người học vào bằng màn hình đăng nhập rồi làm việc trên desktop thật
> (icon desktop + Start menu kiểu Windows 11).
> Còn lại: P3 (`domains/disk` thật) chờ dataset.

## 0. Kết luận ngắn

Ổn — **nhưng đừng nhân bản app**. Cái đang có đã là 3 lớp tách rời được:

```
wm.js (desktop, cửa sổ, taskbar)   ← không biết gì về EVTX
  └── app con (evtx.js, terminal.js, missions.js, explorer.js, cheatsheet.js)
        └── API (/api/query, /api/search, /api/missions…)  →  STORE (dữ liệu)
```

Việc cần làm là **biến lớp "app con + API + dữ liệu" thành một *domain module* có manifest**, rồi:
thêm domain = thêm 1 thư mục + 1 dòng đăng ký. Không copy-paste app EVTX thành app Disk.

Điều **phải tránh** (đây là các kiểu lẫn lộn thường gặp):

| Anti-pattern | Hậu quả thực tế |
|---|---|
| Copy nguyên thư mục app → `lab-disk/` | Sửa 1 bug phải sửa 2 nơi, CSS/logic trôi khỏi nhau sau 2 tuần |
| Chung `id` cửa sổ (`viewer`, `explorer`) | `WM.create` thấy id đã tồn tại → focus nhầm cửa sổ của domain khác |
| Chung 1 `_sessions` cho PowerShell/bash | Case của EVTX lẫn file của Disk trong cùng phiên `Get-WinEvent` |
| Một `missions.json` gộp | Mission disk trỏ vào file evtx, chấm điểm chéo, không lọc được theo chủ đề |
| Một dataset root phẳng | Học viên mở "ổ đĩa" nhưng thấy `Sysmon_UACME_22.evtx` |
| Chung cheatsheet | Lệnh `evtx_dump` nằm cạnh `mmls`, người mới không biết cái nào dùng ở đâu |
| Chung màu/icon | Không biết mình đang ở module nào |

---

## 1. Cấu trúc thư mục (đã hiện thực ở P1/P2)

```
lab/
  shell/                 # DÙNG CHUNG, không chứa logic domain
    wm.js                # cửa sổ, taskbar, toast, focus, cascade
    desktop.js           # icon desktop, launcher
    theme.css            # biến màu, font
  common/                # component dùng lại giữa các domain
    tableview.js         # bảng + header + sort + infinite scroll (tách từ evtx.js)
    treeview.js          # cây điều hướng (tách từ evtx.js)
    filterdialog.js      # dialog lọc
    terminal.js          # bash/PowerShell (đã generic sẵn)
    missions-engine.js   # chấm điểm, reveal, tiến độ
    cheatsheet.js        # render cheatsheet theo domain
  domains/
    evtx/
      manifest.py        # KHAI BÁO domain (xem §2)
      api.py             # /api/evtx/*
      ui.js              # window "Event Viewer"
      parse.py, messages.py, store.py
      content/missions.json
      content/cheatsheet.json
    disk/
      manifest.py
      api.py             # /api/disk/*
      ui.js              # window "Disk Image"
      parse.py           # Sleuth Kit wrapper / pytsk3
      content/missions.json
      content/cheatsheet.json
  data/                  # KHÔNG commit (xem §6)
    evtx/…
    disk/…
  bin/
    evtx/                # evtx_dump, chainsaw…
    disk/                # mmls, fls, icat, ewfmount…
  app.py                 # chỉ lắp ráp: mount shell + registry các domain
```

Quy ước đặt tên (chống lẫn lộn ở tầng thấp nhất):

| Thứ | EVTX | Disk |
|---|---|---|
| window id | `evtx.viewer` | `disk.browser` |
| API | `/api/evtx/query` | `/api/disk/query` |
| mission id | `evtx:0142` | `disk:0007` |
| session key | `sid + ':evtx'` | `sid + ':disk'` |
| thư mục dataset | `evtx/Execution/…` | `disk/case01/…` |
| màu nhấn | `#0a63b0` (xanh Windows) | `#b8860b` (hổ phách) |
| icon | `#i-eventvwr` | `#i-disk` |

---

## 2. Manifest — chỗ duy nhất khai báo một domain

`domains/disk/manifest.py`:

```python
MANIFEST = {
    "id": "disk",
    "label": "Disk Forensics",
    "short": "DISK",
    "icon": "i-disk",
    "accent": "#b8860b",
    "api_prefix": "/api/disk",
    "windows": [{"id": "disk.browser", "title": "Disk Image", "icon": "i-disk",
                 "entry": "openDiskBrowser()"}],
    "dataset_root": "disk",          # data/disk → mount vào /work/disk
    "bin_path": "bin/disk",          # thêm vào PATH khi học viên mở terminal của domain này
    "missions": "domains/disk/content/missions.json",
    "cheatsheet": "domains/disk/content/cheatsheet.json",
    "enabled": True,                 # False = chưa có dataset thì ẩn khỏi launcher
}
```

`app.py` chỉ làm 3 việc: đọc mọi manifest → mount route → gửi `/api/domains` cho shell dựng icon.
Shell không hard-code chữ "EVTX" ở đâu nữa.

---

## 3. Lớp dữ liệu: `EvidenceSource` chung

Đừng để disk phải viết lại bảng/lọc/sort. Định nghĩa interface mà UI đã dùng sẵn:

```python
class EvidenceSource:
    id: str
    stats: dict                      # {"files": 278, "events": 37364} / {"images": 1, "files": 41233}
    def index(self) -> dict: ...     # dữ liệu cho cây điều hướng
    def query(self, **filters) -> dict:
        # trả {"total", "offset", "limit", "rows":[{id, t, lvl, prov, ...}]}
    def search(self, q, limit) -> list: ...
    def get(self, item_id) -> dict:  # 1 bản ghi đầy đủ để hiện chi tiết
```

`STORE` hiện tại chính là `EvtxSource`. `DiskSource` implement cùng 4 hàm trên bằng Sleuth Kit,
UI `tableview` + `filterdialog` dùng lại nguyên xi → **một bug sửa một lần**.

---

## 4. Chống lẫn lộn ở tầng người dùng (quan trọng nhất)

1. **Không dùng launcher riêng.** Lab trông như một máy Windows thật: màn hình đăng nhập →
   desktop có icon từng app → Start menu (danh sách app + ô tìm). Mỗi domain chỉ đóng góp icon
   và app của nó; người học không phải "chọn chủ đề" ở một màn hình trung gian.
2. **Mọi cửa sổ có nhãn domain**: tiêu đề `Event Viewer — EVTX`, `Disk Image — DISK`;
   taskbar hiện chấm màu accent của domain.
3. **Missions có bộ lọc domain** ở đầu trang: `Tất cả · EVTX · DISK · Liên chủ đề`,
   kèm bộ đếm riêng (`EVTX 0/1567`, `DISK 0/0`). Điểm tổng vẫn là 1, nhưng breakdown theo domain.
4. **Cheatsheet tách tab domain**, giữ nguyên 4 nhóm chức năng (dump → filter → count → decode)
   bên trong mỗi tab. Không bao giờ trộn `evtx_dump` với `mmls` trong cùng một khối.
5. **Terminal hiển thị domain đang mở**: prompt `lab@evtx:~/evtx$` vs `lab@disk:~/disk$`,
   PATH nạp thêm `bin/<domain>` theo manifest.

---

## 5. Liên chủ đề: thiết kế sẵn chỗ, làm sau

Đây là phần giá trị nhất về sau (điều tra thật luôn cần nhiều nguồn), nhưng **đừng làm ngay**.

Khái niệm `Case` dùng chung:

```json
{ "case": "case01", "evidence": { "evtx": [12, 47], "disk": ["disk/case01/root.raw"] } }
```

- `App.addCase(fileId)` hiện tại đã là mầm của khái niệm này → mở rộng thành `addEvidence(domain, id)`.
- Mission loại `cross` khai báo hai bước: `opens: ["evtx:sysmon_lsass", "disk:case01"]`,
  yêu cầu học viên lấy artifact ở module A rồi xác nhận ở module B.
- Chấm điểm vẫn do `missions-engine` chung đảm nhiệm; chỉ thêm field `domain`.

---

## 6. Dataset & hạ tầng — cảnh báo thật

| Vấn đề | EVTX hiện tại | Disk (dự kiến) |
|---|---|---|
| Kích thước | 60 MB, 278 file | 1 ảnh raw/E01 thực tế: 5–100 GB |
| Repo | code-only, data tải riêng | y như vậy — **ảnh ổ đĩa không bao giờ vào git** |
| Xử lý | parse sẵn → `data/index.json` | bắt buộc precompute: `mmls/fls` chạy offline → JSON index; runtime chỉ đọc index + `icat` khi mở 1 file cụ thể |
| RAM free tier (Render 512 MB) | vừa | **không đủ** để mount E01 + parse |
| Shell | `evtx_dump`, `chainsaw` | cần `sleuthkit`, `ewf-tools` → image Docker phình |

Khuyến nghị:

- Dùng **ảnh nhỏ huấn luyện**: raw 50–200 MB cắt từ VM mini (Windows 7/10 tối giản), hoặc
  chia thành nhiều ảnh nhỏ "mỗi máy nạn nhân một ảnh" để mỗi mission chỉ mở 1 ảnh.
- Ship kèm `tools/build_index.py` + `manifest.sha256`; app chỉ cần index JSON (~vài MB).
- Deploy: một Docker image chung (union toolset) cho đơn giản; nếu nặng quá thì tách
  `deploy/evtx.Dockerfile` và `deploy/disk.Dockerfile`, cùng `render.yaml` với 2 service.
- Vẫn giữ nguyên cảnh báo bảo mật: `/api/shell` chạy bash thật → **bắt buộc `LAB_PASSWORD`**
  khi public, lý tưởng là chạy trong container chỉ-mount `data/` (read-only) và `work/` (rw).

---

## 7. Lộ trình (không làm gãy app đang chạy)

| Phase | Việc | Ước lượng | Rủi ro |
|---|---|---|---|
| P1 | Tách `shell/` + `common/` khỏi `evtx.js`; thêm `manifest.py` + `/api/domains`; route → `/api/evtx/*` (giữ alias cũ để không vỡ test) | ~nửa ngày | trung bình (đụng nhiều file) — làm khi bạn rảnh review |
| P2 | ~~Launcher "Lab Home"~~ (đã bỏ — desktop Windows thật) + lọc domain trong Missions + tab domain trong Cheatsheet | ~2–3 giờ | thấp |
| P3 | Skeleton `domains/disk`: `DiskSource` (đọc index precompute) + window "Disk Image" dùng lại tableview/treeview + 15–20 mission | 1–2 ngày sau khi có dataset | trung bình |
| P4 | `Case` + mission `cross` (EVTX ↔ DISK) | 1 ngày | thấp |

P1 và P2 làm được **ngay bây giờ** mà chưa cần dataset disk — sau đó chỉ việc thả `domains/disk` vào.

---

## 8. Checklist trước khi thêm bất kỳ domain mới

- [ ] id/prefix/màu/icon riêng, không đụng domain khác
- [ ] route dưới `/api/<domain>/`, không thêm route phẳng mới
- [ ] `EvidenceSource` implement đủ `index/query/search/get`
- [ ] missions + cheatsheet để trong `domains/<id>/content/`, id có prefix
- [ ] dataset mount riêng, `.gitignore`, có `build_index.py` + sha256
- [ ] `manifest.enabled=False` cho tới khi dataset có mặt (launcher không hiện module rỗng)
- [ ] test: mở cả 2 domain cùng lúc, kiểm tra taskbar/cửa sổ/session không lẫn
