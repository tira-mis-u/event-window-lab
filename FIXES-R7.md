# Vòng 7 — Audit sâu toàn site & danh sách lỗi đã vá (v19 → v24)

Ngày: 2026-12-25 · Bộ kiểm: `tools/audit_deep.py`, `tools/audit_deep2.py`, `tools/audit_ui.py`
Kết quả cuối (v24): **41 + 30 check PASS, 0 FAIL, 0 warning, 0 console error**.

## 1. Taskbar tràn lên trên thanh (lỗi trong ảnh bạn gửi)

| # | Nguyên nhân gốc | Cách vá |
|---|---|---|
| 1 | `static/index.html` có `<div class="tb-items">` nhưng `app.css` **không có rule `.tb-items`** → khối block thường, các nút xếp dọc, tràn ra ngoài thanh 40 px | Thêm `.tb-items{display:flex;align-items:center;gap:4px;height:100%;flex:0 1 auto;min-width:0;overflow-x:auto;overflow-y:hidden}` + ẩn scrollbar; `.tb-app{flex:0 1 auto;min-width:56px;overflow:hidden}`; `.tb-spacer{flex:1 1 auto}` |
| 2 | Mọi cửa sổ không minimize đều có class `active` → nhiều nút cùng "sáng" | `WM` ghi nhớ `focusedId`, chỉ nút của cửa sổ đang focus có `.active`; cửa sổ thu nhỏ có `.min` |
| 3 | Nhiều cửa sổ: dải nút có thể đè lên khay (tray) | Dải nút tự cuộn ngang; khi focus, nút đang bấm được `scrollLeft` cho hiện ra (không dùng `scrollIntoView` để tránh cuộn cả desktop) |

Đã kiểm: 7 nút ở 1440 px và 1280 px, 16 nút (thử nghiệm) → luôn **1 hàng, nằm trong thanh, không đè tray**.

## 2. Quản lý cửa sổ (WM)

| # | Lỗi | Vá |
|---|---|---|
| 4 | Không có double-click title bar để maximize/restore (Windows có) | Thêm `dblclick` trên `.titlebar` (bỏ qua khi bấm nút min/max/close) |
| 5 | Thu nhỏ cửa sổ trình duyệt → cửa sổ giữ kích thước cũ, tràn ra ngoài màn hình | `WM.fitAll()` trên `resize` (debounce 80 ms): co cả `width/height` rồi kẹp `left/top` theo kích thước mới |
| 6 | `create()` không kẹp cửa sổ mới vào viewport; kéo title bar cho phép đẩy cửa sổ xuống dưới taskbar | Kẹp `w/h` theo viewport; kéo chỉ cho tối đa `desktopH - 32`, giữ ≥150 px title bar trên màn hình; tay nắm resize không vượt viewport |
| 7 | `.win` có `min-width:420px` cứng → màn hình nhỏ bị tràn | `min-width:min(420px, calc(100vw - 10px))`, `min-height:min(260px, calc(100vh - 60px))` |
| 8 | Không có `user-select:none` trên title bar/taskbar | Đã thêm (kéo cửa sổ không bôi đen chữ) |

## 3. Event Viewer — logic

| # | Lỗi | Vá |
|---|---|---|
| 9 | **Toàn bộ phím tắt chết**: guard `w.body !== body` luôn đúng → `Ctrl+F`, `Ctrl+Shift+F`, `F5`, `F3` không làm gì | Đổi thành `!w.body.contains(body)`; thêm `F3 = Find Next` |
| 10 | `Find…` thực chất **lọc** danh sách (gõ "mimikatz" → list rỗng) | Viết lại: `findNext()` chọn + cuộn tới event khớp, tự nạp thêm trang khi cần, **không đổi filter**; hộp Find giữ mở như Windows; dòng khớp có viền vàng |
| 11 | `Save All Events As… (CSV)` chỉ xuất phần đã cuộn tới | Xuất **toàn bộ** event của view (lặp `fetchPage` theo `rawCount`), có hộp xác nhận khi >120 k event, toast số dòng thật |
| 12 | Menu File/Action bị **disable vĩnh viễn** (trạng thái tính 1 lần lúc load, khi đó view rỗng) | Menu được dựng lại mỗi lần mở → trạng thái Enable/Disable luôn đúng |
| 13 | Cuộn vô hạn bị "kẹt" khi bật *Exclude Event IDs* (luôn `rows < total` → request lặp mãi) | Ghi `rawCount` của trang; khi server trả 0 dòng thì chốt `total` và dừng |
| 14 | Double-click từ Dataset Explorer (deep search) truyền `q` nhưng Event Viewer bỏ qua → mở file mà không tới event | `openFile(fileId, q)` / `applyQ(q)` được dùng: mở file → lọc theo text → chọn event khớp đầu tiên |
| 15 | Listener `document.click` + `keydown` được thêm mỗi lần mở cửa sổ → rò rỉ, mở lại 2 lần thì `Ctrl+F` bật 2 dialog | Giữ 1 listener duy nhất (`EV._docClick`, `EV._keyHandler`), gỡ trước khi gắn; bỏ qua khi con trỏ đang ở `input/textarea`, trừ `F3` |

## 4. Hiệu năng / UX khác

| # | Lỗi | Vá |
|---|---|---|
| 16 | "Mở tất cả" 278 bài dựng 1.567 câu hỏi trong 1 nhịp → treo tab ~1,5 s | Dựng theo lô 12 bài/frame, nút hiện tiến độ `Đang mở 24/278…` |
| 17 | Taskbar nút bị cắt chữ mà không có tooltip | `title` đầy đủ + `(đang thu nhỏ)` |

## 5. EventData thô `{"#text": [...]}` lọt ra UI (v24 → v25)

**Hiện tượng:** event 1040 của `Microsoft-Windows-Security-SPP` / `MsiInstaller` hiện nguyên chuỗi
`Data: {"#text": ["55c92734-…", "e838d943-…"]}` — không giống Event Viewer thật.

**Nguyên nhân gốc:** pyevtx trả `<EventData>` không tên dưới 3 dạng khác nhau (list, `{"#text": …}` dict,
hoặc *chuỗi JSON* của chúng). `tools/parse.py` chỉ xử lý dict một lớp rồi `json.dumps` → chuỗi JSON thô
được lưu vào `data`, và `messages._build()` in thẳng ra. Ảnh hưởng **396/37.364 event (1,06%)**.

**Vá:**
- `server/messages.py`: thêm `norm_eventdata()` — bóc mọi lớp (`#text`, list, JSON/Python-repr string)
  thành `Data`, `Data2`, `Data3`… giữ nguyên các field có tên; `xml_for()` in `<Data>` không kèm
  `Name="Data2"` sai.
- Bỏ fallback tự chế `Event 1040 — MsiInstaller [Application]`; `build()` giờ trả đúng câu của Windows:
  “The description for Event ID … cannot be found …” + danh sách chuỗi chèn, mỗi giá trị một dòng,
  kết bằng “The message resource is present but the message was not found in the message table”.
- `server/store.py`: chuẩn hoá khi load (index cũ vẫn dùng được, không phải parse lại).
- `tools/parse.py`: chuẩn hoá ngay lúc parse (dùng chung `norm_eventdata`) → index build trên Render sạch.
- `static/index.html` + `server/app.py`: v24 → v25.

**Kiểm:** quét đủ 37.364 event → `msg` thô: 0, `data` thô: 0; 3 bộ audit + verify_missions vẫn 0 FAIL.
Ảnh: `tools/audit/msg-fix-after.png`.

## 6. Cách tự kiểm lại

```bash
cd evtx-lab && PORT=8099 ./start.sh          # cửa sổ 1
python3 tools/audit_deep.py                  # 41 check: taskbar, WM, keyboard, EV, missions, explorer, cheatsheet, terminal, 1024x700
python3 tools/audit_deep2.py                 # 30 check: Explorer→EV, nút cửa sổ, rò rỉ listener, Event Properties, 1280x800 + 16 cửa sổ, API
python3 tools/audit_ui.py                    # smoke test 7 cửa sổ + độ trễ reveal
```

Ảnh bằng chứng: `tools/audit/after-taskbar.png`, `tools/audit/after-desktop-1440.png`.
