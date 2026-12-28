# EVTX Lab — Windows Event Log Playground (web)

Một web app chạy local, biến dataset [sbousseaden/EVTX-ATTACK-SAMPLES](https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES)
(278 file `.evtx`, 37.364 event) thành một **lab thực hành**:

* **Event Viewer** bám theo Event Viewer của Windows 10/11 thật: cây log · listview sắp xếp được theo mọi cột ·
  **khung Preview (General/Details) hiện ngay message đầy đủ + 11 field của event đang chọn** · **Event Properties**
  với General (message + field) và Details (**Friendly View** dạng cây *hoặc* **XML View** đúng XML gốc), nút Copy và
  ◀/▶ Next · **Filter Current Log** (Level, Provider, Event ID include/exclude, khoảng thời gian *Logged*, text) kèm
  tab **XML** hiện query tương đương · Find (Ctrl+F) · ẩn/hiện preview, kéo splitter, điều hướng bằng `↑`/`↓`/`Enter`.
  Đọc trực tiếp 278 file `.evtx` thật.
* **Windows PowerShell** — interpreter PowerShell thu nhỏ nhưng *chạy thật* trên dữ liệu
  (`Get-WinEvent`, `Where-Object`, `Select-Object`, `Format-Table`, `Group-Object`, pipeline, `$_.Prop`…).
* **bash sandbox** — shell Linux thật với `evtx_dump`, `python3`, `evtx` (pyevtx-rs) để dump XML/JSON.
* **EVTX Dataset explorer** — duyệt/tìm 278 file, xem metadata (SHA256, channel, event ID, time range), tải file về.
* **Terminal = shell thật (inline prompt, không có ô nhập ghim ở đáy)**: dòng nhắc nằm ngay dòng đầu,
  gõ nối tiếp sau dấu nhắc, Enter là câu lệnh "đóng băng" lại và prompt mới xuất hiện dưới output cuối.
  `↑/↓` lịch sử · `Tab` autocomplete lệnh & file · `Ctrl+L`/`clear`/`cls` xoá màn hình · `Ctrl+C` huỷ dòng ·
  `Ctrl+U` xoá dòng · bôi đen copy không bị giật focus · chỉ auto-scroll khi nội dung vượt khung.
* **Cửa sổ kiểu Windows**: cửa sổ mới xếp cascade từ góc trên-trái, không nằm dưới taskbar/status bar.
* **CLI theo tư duy "bộ khung lõi + pipe"** — mỗi lệnh chạy thật trên dataset, không match chuỗi:
  * Linux: `evtx_dump` (JSONL mặc định, `--native`/`--xml`), `chainsaw` (`dump`/`search`/`hunt`), `hayabusa`
    (`search`/`csv-timeline`/`json-timeline`) → pipe → `grep`/`rg`/`jq`/`sort`/`uniq -c`/`awk`/`cut`/`wc`,
    `base64 -d`/`iconv`/`xxd`/`hd`/`file`/`strings`.
  * PowerShell: `Get-WinEvent -FilterHashtable @{Path=…; Id=…}` (kể cả `Path`) + `Where/Select/Group/Sort/
    Measure/Format-Table/Format-List/Select-String` (và alias `? select group sort ft fl sls`), `Get-Content`, `cls`.
  * Cùng một câu hỏi có nhiều lời giải (`evtx_dump|jq`, `evtx_dump|rg`, `chainsaw search`, `Get-WinEvent|?`) —
    điểm chấm theo **giá trị**, không theo lệnh. Kiểm chứng: `tools/verify_cli.py` chạy **1.668 lệnh hint + 43
    lệnh cheatsheet** trên API thật.
* **CLI Cheatsheet** (desktop): 4 nhóm tư duy — *Mở/Đổ dữ liệu → Lọc → Gom nhóm/Đếm → Giải mã/Soi byte* —
  trình bày lại cho dễ đọc: tiêu đề nhóm, câu giải thích, rồi từng **card** = 1 lệnh monospace cỡ lớn + 1 dòng
  ghi chú + nút *Chạy* (mở đúng terminal và thực thi). Dữ liệu nằm ở `data/cheatsheet.json` (`GET /api/cheatsheet`).
* **Lab Missions** — **278 bài · 1.567 câu hỏi, phủ đủ 278 file `.evtx`**: 33 bài *phân tích sâu*
  (mỗi bài = 1 kỹ thuật ATT&CK, 5–9 câu điều tra: đếm event, Event ID, process cha/con, command line,
  đường dẫn, IP…) + 245 bài *drill nhanh* (đọc đúng số liệu cơ bản của từng file còn lại: số event,
  Event ID, channel, máy, nhóm kỹ thuật). Mỗi câu có **ô điền đáp án + nút Check**
  (chấm tự động ở server, đáp án không nằm trong JSON gửi xuống browser), câu tự luận thì hiện đáp án mẫu để tự chấm,
  có điểm/tổng số câu, lưu bằng `localStorage`, và nút *Open file* / *Chạy lệnh 1* / *Hint + lệnh gợi ý* (3 lệnh ngắn, bấm là chạy).
  *Xem đáp án* hiện ngay (lấy từ `/api/missions/reveal`) và **cache lại trong RAM** nên các lần sau tức thì (~35–60 ms);
  chữ/nhịp giãn rộng hơn, mỗi câu là 1 khối riêng (số thứ tự · câu hỏi · ô trả lời · đáp án).

## Chạy

```bash
cd lab
./start.sh            # tự pip install fastapi/uvicorn/evtx/python-evtx nếu thiếu, rồi serve ở :8099
# mở http://localhost:8099
```

Tuỳ chọn: `PORT=9000 ./start.sh`.

## Cấu trúc

Lab là **một desktop shell + nhiều "chủ đề" (domain)**. Thêm chủ đề mới = thêm 1 thư mục
`server/domains/<id>/` (khai báo trong `manifest.py`) + `static/domains/<id>/`, không sửa domain khác.

```
lab/
├── start.sh                    # launcher (cài deps + parse nếu cần + uvicorn)
├── evtx-repo/                  # 278 file .evtx gốc (dataset, GPL) — mount là ./evtx cho bash
├── data/
│   ├── index.json              # metadata cả dataset (size, sha256, channel, eventId, time range)
│   └── files/<id>.json         # event đã parse (compact tuple) cho từng file
├── server/
│   ├── app.py                  # lắp ráp: route + mount shell + registry domain
│   ├── domains/                # ★ MỖI CHỦ ĐỀ MỘT THƯ MỤC
│   │   ├── __init__.py         #    tự quét */manifest.py -> DOMAINS, /api/domains
│   │   ├── evtx/manifest.py    #    Windows Event Log: dataset ./evtx, accent xanh, 2 cửa sổ
│   │   └── disk/manifest.py    #    Khai phá ổ đĩa: KHUNG sẵn, đang enabled=False
│   ├── store.py                # load dataset + query/paging + virtual FS  (= EvidenceSource của evtx)
│   ├── tasks.py                # Task Category labels (dùng chung cho API + UI)
│   ├── powershell.py           # interpreter PowerShell-subset
│   ├── messages.py             # render message kiểu Windows (4624, 4688, Sysmon…)
│   └── shell.py                # chạy bash trong sandbox (timeout 30s, chặn lệnh phá hoại)
├── static/
│   ├── shell/                  # desktop shell — KHÔNG chứa logic chủ đề
│   │   ├── registry.js         #    Domains: nạp /api/domains, icon + accent + opener
│   │   ├── wm.js               #    cửa sổ, taskbar, toast, focus, cascade
│   │   ├── signin.js           #    màn hình đăng nhập kiểu Windows (một máy duy nhất)
│   │   └── desktop.js          #    icon desktop, Start menu, tray, boot
│   ├── common/                 # công cụ dùng chung mọi chủ đề
│   │   ├── terminal.js  missions.js (có lọc theo chủ đề)  cheatsheet.js (tab theo chủ đề)
│   ├── domains/
│   │   └── evtx/               # ★ viewer.js (Event Viewer) · dataset.js (EVTX Dataset)
│   └── css/app.css             # 1 stylesheet, biến --accent-<domain>
├── tools/                      # parse.py, verify_missions.py, gen_drills.py, verify_cli.py,
│                               # test_terminal.py, audit_ui.py, audit_deep*.py, ui_shots.py
├── bin/                        # evtx_dump / evtx_dump_json wrapper
├── missions.json               # 278 bài lab (33 phân tích sâu + 245 drill)
└── ARCHITECTURE-multi-domain.md # thiết kế khi mở rộng sang disk forensics
```

### Thêm một chủ đề mới

1. `server/domains/<id>/manifest.py` — khai báo id/label/accent/icon, `api_prefix`, `dataset_root`,
   `windows`, `stats()`, `enabled`.
2. Route của chủ đề: đặt dưới `/api/<id>/…` (helper `app.add_api_route` trong `app.py` đã tự mount
   `index|file|query|search|missions|cheatsheet` cho mọi domain đang khai báo).
3. `static/domains/<id>/…` + một dòng trong `OPENERS` của `static/shell/registry.js`.
4. Missions/cheatsheet của chủ đề: id có prefix `<id>:…`, `domain: "<id>"` trong JSON — UI tự lọc.
5. Dataset: thư mục riêng (`data/<id>/` hoặc `./<id>`), **không commit** ảnh/log nặng.

Khi lab có >1 chủ đề, shell tự bật `body.multi-domain`: chip lọc chủ đề trong Missions,
tab chủ đề trong Cheatsheet, và thanh màu chủ đề trên taskbar. Với 1 chủ đề, giao diện giữ
nguyên như Windows thật (không thêm nhãn thừa).

## API (dùng lại được cho script của bạn)

| Endpoint | Mô tả |
|---|---|
| `GET /api/domains` | danh sách chủ đề (label/accent/icon/dataset_root/stats/enabled) — shell dựng UI từ đây |
| `GET /api/index` | danh sách 278 file + stats |
| `GET /api/evtx/…` | bản namespaced của mọi route dưới đây (`/api/evtx/query`, `/api/evtx/file/12`, …); đường phẳng cũ vẫn giữ |
| `GET /api/file/{id}?offset=&limit=&q=&eids=&levels=&provider=&sort=&sortby=&tsince=` | event của 1 file, có phân trang/lọc/sắp xếp |
| `POST /api/query` | `{files,channel,provider,eids,levels,q,sort,offset,limit,sortby,tsince,tuntil}` — truy vấn nhiều file (`sortby`: `time|id|level|source|task`) |
| `POST /api/ps` | `{cmd, sid, case:[ids]}` → chạy PowerShell-subset |
| `POST /api/shell` | `{cmd}` → chạy bash, trả stdout/stderr/code |
| `GET /api/search?q=` | text search trong Message + EventData cả dataset |
| `GET /api/file/{id}/download` | tải `.evtx` gốc |
| `GET /api/cheatsheet` | 4 nhóm lệnh CLI (dùng chung cho UI + test) |
| `GET /api/missions` | missions đã **lược bỏ đáp án** (chỉ câu hỏi + placeholder) |
| `POST /api/missions/check` | `{mission,question,input}` → `{correct, feedback, missing?, answer?}` (bài drill không trả `missing` để khỏi lộ đáp án) |
| `POST /api/missions/reveal` | `{mission,question}` → `{answer}` |

## Ghi chú

* Event Viewer gửi kèm `taskCat` và `xml` đã dựng sẵn cho từng event → browser không phải tự đoán field.
* Giờ hiển thị theo **UTC+7** (giờ máy bạn); dữ liệu gốc trong `.evtx` là UTC.
* Shell bash chạy trong sandbox của app: đừng dùng cho dữ liệu thật/quan trọng.
* `pip` deps không được lưu cùng workspace snapshot → `start.sh` tự cài lại khi cần.
* Dataset: giấy phép GPL, tác giả Samir Bousseaden. App này là môi trường luyện tập, không phải sản phẩm DFIR.
