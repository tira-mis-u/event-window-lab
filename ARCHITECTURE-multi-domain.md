# Lab nhiều chủ đề: Event Log (EVTX) và khai phá ổ đĩa (Disk)

Mục tiêu là thêm module disk forensics mà không để lẫn với EVTX, và không phải bảo trì hai app riêng.

---

> Trạng thái v39: P1 và P2 đã xong, gồm `server/domains/<id>/manifest.py`, `static/shell/` (registry, wm,
> desktop, signin), `static/common/` (terminal, missions, cheatsheet), `static/domains/evtx/`, `/api/domains`,
> route namespaced `/api/evtx/*`, tab chủ đề trong Cheatsheet và thanh màu taskbar chỉ bật khi có hơn một chủ đề.
> Hướng launcher Lab Home và mọi khái niệm nhiều máy đã bỏ. Lab chỉ có một máy Windows tên `WIN-LAB` với user
> `lab`; người học vào bằng màn hình đăng nhập rồi làm việc trên desktop thật, có icon desktop và Start menu
> kiểu Windows 11.
> v38 thêm cửa sổ ATT&CK Matrix (`/api/matrix` và `static/common/matrix.js`) và chế độ thi thử trong Missions.
> Lộ trình học nằm ở `PLAN-ctf-evtx.md`.
> v39 thêm CTF ghép flag (`/api/ctf*`, `static/common/ctf.js`) và Lệnh EVTX (`/api/cookbook`,
> `static/common/cookbook.js`). Ba cửa sổ dễ lẫn nhau nay tách vai: Matrix là bản đồ kỹ thuật kèm event thật và
> không có lệnh, Cheatsheet là lệnh dùng chung cho mọi loại dữ liệu, cookbook là lệnh đặc thù `.evtx` có nhãn
> lệnh nào chạy được ngay trong lab.
> Còn lại P3, phần `domains/disk` thật, đang chờ dataset.

## 0. Kết luận ngắn

Thiết kế hiện tại ổn, chỉ cần tránh nhân bản app. Ba lớp đã tách rời được từ trước:

```
wm.js (desktop, cửa sổ, taskbar)   ← không biết gì về EVTX
  └── app con (domains/evtx/viewer.js, domains/evtx/dataset.js, common/terminal.js,
      common/missions.js, common/cheatsheet.js, common/matrix.js, common/ctf.js, common/cookbook.js)
        └── API (/api/query, /api/search, /api/missions…) truy vấn STORE (dữ liệu)
```

Việc cần làm là biến lớp app con, API và dữ liệu thành một domain module có manifest. Khi đó thêm domain chỉ
là thêm một thư mục và một dòng đăng ký, không copy app EVTX thành app Disk.

Mấy kiểu lẫn lộn hay gặp:

| Anti-pattern | Hậu quả thực tế |
|---|---|
| Copy nguyên thư mục app thành `lab-disk/` | Sửa 1 bug phải sửa 2 nơi, CSS và logic trôi khỏi nhau sau 2 tuần |
| Chung `id` cửa sổ (`viewer`, `explorer`) | `WM.create` thấy id đã tồn tại nên focus nhầm cửa sổ của domain khác |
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
    tableview.js         # bảng + header + sort + infinite scroll (tách từ app EVTX hiện tại)
    treeview.js          # cây điều hướng (tách từ app EVTX hiện tại)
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

## 2. Manifest, chỗ duy nhất khai báo một domain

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
    "dataset_root": "disk",          # data/disk, mount vào /work/disk
    "bin_path": "bin/disk",          # thêm vào PATH khi học viên mở terminal của domain này
    "missions": "domains/disk/content/missions.json",
    "cheatsheet": "domains/disk/content/cheatsheet.json",
    "enabled": True,                 # False = chưa có dataset thì ẩn khỏi launcher
}
```

`app.py` chỉ làm ba việc: đọc mọi manifest, mount route, rồi gửi `/api/domains` cho shell dựng icon.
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
UI `tableview` và `filterdialog` dùng lại nguyên xi, nên một bug chỉ phải sửa một lần.

---

## 4. Chống lẫn lộn ở tầng người dùng (quan trọng nhất)

1. Không dùng launcher riêng. Lab trông như một máy Windows thật: màn hình đăng nhập, desktop có
   icon từng app, Start menu gồm danh sách app và ô tìm. Mỗi domain chỉ đóng góp icon
   và app của nó; người học không phải "chọn chủ đề" ở một màn hình trung gian.
2. Mọi cửa sổ mang nhãn domain: tiêu đề `Event Viewer (EVTX)`, `Disk Image (DISK)`;
   taskbar hiện chấm màu accent của domain.
3. **Missions có bộ lọc domain** ở đầu trang: `Tất cả · EVTX · DISK · Liên chủ đề`,
   kèm bộ đếm riêng (`EVTX 0/1567`, `DISK 0/0`). Điểm tổng vẫn là 1, nhưng breakdown theo domain.
4. Cheatsheet tách tab theo domain, trong mỗi tab vẫn giữ bốn nhóm chức năng: đổ dữ liệu, lọc, đếm, giải mã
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

- `App.addCase(fileId)` hiện tại đã là mầm của khái niệm này, sau này mở rộng thành `addEvidence(domain, id)`.
- Mission loại `cross` khai báo hai bước: `opens: ["evtx:sysmon_lsass", "disk:case01"]`,
  yêu cầu học viên lấy artifact ở module A rồi xác nhận ở module B.
- Chấm điểm vẫn do `missions-engine` chung đảm nhiệm; chỉ thêm field `domain`.

---

## 6. Dataset và hạ tầng, mấy chỗ cần cảnh báo

| Vấn đề | EVTX hiện tại | Disk (dự kiến) |
|---|---|---|
| Kích thước | 60 MB, 278 file | một ảnh raw hoặc E01 thực tế nặng 5 đến 100 GB |
| Repo | code-only, data tải riêng | y như vậy, ảnh ổ đĩa không bao giờ vào git |
| Xử lý | parse sẵn ra `data/index.json` | phải precompute: chạy `mmls` và `fls` offline rồi ghi JSON index, lúc chạy chỉ đọc index và gọi `icat` khi mở một file cụ thể |
| RAM free tier (Render 512 MB) | vừa | **không đủ** để mount E01 + parse |
| Shell | `evtx_dump`, `chainsaw` | cần thêm `sleuthkit`, `ewf-tools`, image Docker sẽ phình |

Khuyến nghị:

- Dùng ảnh nhỏ để luyện: raw 50 đến 200 MB cắt từ VM mini (Windows 7 hoặc 10 tối giản), hoặc
  chia thành nhiều ảnh nhỏ "mỗi máy nạn nhân một ảnh" để mỗi mission chỉ mở 1 ảnh.
- Ship kèm script dựng index (giống `tools/parse.py` bên EVTX) và `manifest.sha256`; app chỉ cần index JSON (~vài MB).
- Deploy: một Docker image chung (union toolset) cho đơn giản; nếu nặng quá thì tách
  `deploy/evtx.Dockerfile` và `deploy/disk.Dockerfile`, cùng `render.yaml` với 2 service.
- Vẫn giữ cảnh báo bảo mật: `/api/shell` chạy bash thật nên bắt buộc đặt `LAB_PASSWORD`
  khi public, lý tưởng là chạy trong container chỉ-mount `data/` (read-only) và `work/` (rw).

---

## 7. Lộ trình (không làm gãy app đang chạy)

| Phase | Việc | Ước lượng | Rủi ro |
|---|---|---|---|
| P1 | Tách `shell/` và `common/` ra khỏi đám file JS của app EVTX; thêm `manifest.py` và `/api/domains`; route sang `/api/evtx/*` nhưng giữ alias cũ để không vỡ test | khoảng nửa ngày | trung bình vì đụng nhiều file, nên làm lúc bạn rảnh review |
| P2 | Bỏ launcher "Lab Home", dùng desktop Windows thật; thêm lọc domain trong Missions và tab domain trong Cheatsheet | 2 đến 3 giờ | thấp |
| P3 | Khung `domains/disk`: `DiskSource` đọc index precompute, cửa sổ "Disk Image" dùng lại tableview và treeview, thêm 15 đến 20 mission | 1 đến 2 ngày sau khi có dataset | trung bình |
| P4 | `Case` + mission `cross` (EVTX ↔ DISK) | 1 ngày | thấp |

P1 và P2 làm được ngay mà chưa cần dataset disk, sau đó chỉ việc thả `domains/disk` vào.

---

## 8. Checklist trước khi thêm bất kỳ domain mới

- [ ] id/prefix/màu/icon riêng, không đụng domain khác
- [ ] route dưới `/api/<domain>/`, không thêm route phẳng mới
- [ ] `EvidenceSource` implement đủ `index/query/search/get`
- [ ] missions + cheatsheet để trong `domains/<id>/content/`, id có prefix
- [ ] dataset mount riêng, `.gitignore`, có script dựng index và sha256
- [ ] `manifest.enabled=False` cho tới khi dataset có mặt (launcher không hiện module rỗng)
- [ ] test: mở cả 2 domain cùng lúc, kiểm tra taskbar/cửa sổ/session không lẫn
