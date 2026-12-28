# EVTX Lab (Windows Event Log để luyện điều tra)

Một web app chạy trên máy bạn, dựng 278 file `.evtx` (37.364 event) của bộ
[sbousseaden/EVTX-ATTACK-SAMPLES](https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES) thành một máy Windows
giả lập để luyện đọc log. Mở lên là thấy desktop, đăng nhập, rồi làm việc trong các cửa sổ quen thuộc.

Mục đích là tập mấy việc mà đề CTF và công việc DFIR hay hỏi: event này của máy nào, tiến trình nào tạo ra
nó, command line gì, lúc mấy giờ, trong file có gì bất thường.

## Kéo và đổi kích thước cửa sổ

Mỗi cửa sổ kéo đi được bằng thanh tiêu đề và đổi kích thước được bằng cả bốn cạnh lẫn bốn góc: rê chuột
vào cạnh là con trỏ đổi thành mũi tên hai chiều, giữ rồi kéo. Kéo cạnh trái hay cạnh trên thì cửa sổ to ra
về phía con trỏ, không nhảy sang chỗ khác. Cỡ nhỏ nhất là 420 x 260 để nội dung bên trong không bị bóp méo,
và cửa sổ không bao giờ tràn ra ngoài màn hình hay lọt xuống dưới taskbar.

Nội dung bên trong co giãn theo bề rộng của chính cửa sổ, không theo bề rộng màn hình. Thu hẹp cửa sổ thì
cột phụ (danh sách vụ CTF, danh sách chiến thuật, bảng metadata của file) tự hẹp lại rồi tụt xuống dưới,
nút Chạy tụt xuống dưới ô lệnh, chữ dài trong bảng cắt bằng dấu ba chấm. Nhờ vậy kéo cửa sổ nhỏ bằng nửa
màn hình vẫn đọc được, không phải cuộn ngang.

Phóng to bằng nút vuông ở góc phải hoặc bấm đúp thanh tiêu đề, thu nhỏ bằng nút gạch ngang rồi bấm lại
vào nút trên taskbar. Khi cửa sổ đang phóng to thì các tay nắm cạnh được giấu đi, kéo cạnh không ăn.

## Các cửa sổ

### Event Viewer

Bám theo Event Viewer của Windows 10/11. Cây log bên trái, listview sắp xếp được theo mọi cột, khung Preview
hiện message đầy đủ và 11 field của event đang chọn. Bấm đúp để mở Event Properties với tab General và tab
Details, trong đó có Friendly View dạng cây và XML View đúng XML gốc. Có Filter Current Log theo level,
provider, Event ID, khoảng thời gian và text, kèm tab XML hiện câu query tương đương. Find bằng Ctrl+F,
kéo được splitter, điều hướng bằng phím lên xuống và Enter.

### EVTX Dataset

Duyệt và tìm trong 278 file, xem metadata của từng file (SHA256, channel, Event ID, khoảng thời gian) và tải
file gốc về.

Cạnh đó là vụ đang mở. Bấm "Thêm vào vụ" để gom file lại, nút đổi thành "Bỏ khỏi vụ" để lấy ra, chỉ báo trên
taskbar (đang mở N log) cập nhật theo, bấm vào chỉ báo đó để xoá cả vụ. Lệnh PowerShell chạy trên mọi file
trong vụ, nhờ vậy câu hỏi kiểu "máy này có mấy tài khoản" trả lời được trong một lần chạy.

### Lab Missions

278 bài, 1.567 câu hỏi, phủ đủ 278 file. Trong đó 33 bài phân tích sâu, mỗi bài đi theo một kỹ thuật ATT&CK
với 5 đến 9 câu điều tra: đếm event, Event ID, quan hệ tiến trình cha con, command line, đường dẫn, IP. 245
bài còn lại là drill nhanh, hỏi đúng số liệu cơ bản của file: bao nhiêu event, những Event ID nào, channel
nào, máy nào, thuộc nhóm kỹ thuật nào.

Mỗi câu có ô điền đáp án và nút Kiểm tra. Server chấm, đáp án không gửi xuống browser. Câu tự luận thì hiện
đáp án mẫu để bạn tự chấm. Điểm lưu bằng `localStorage`. Nút Mở file mở đúng file trong Event Viewer, nút Gợi
ý và lệnh hiện ba lệnh ngắn bấm là chạy. Nút Xem đáp án lấy từ `/api/missions/reveal` và cache trong RAM nên lần sau
gần như tức thì.

Trong đó có chế độ Thi thử 15 phút: bốc ngẫu nhiên 6 bài phân tích sâu, ẩn nút Gợi ý và lệnh, ẩn Xem đáp
án, ẩn nút chạy lệnh, có đồng hồ đếm ngược, nộp bài thì ra bảng kết quả và kỷ lục lưu trên máy.

### CTF ghép flag

231 case, 1.672 câu hỏi thành phần, sinh tự động từ chính dataset bằng `tools/gen_ctf.py`. Mỗi case dựa trên
một file thật và hỏi những thành phần rời nhau: máy nào, tài khoản nào, Event ID nào, tiến trình hay tệp
nào, địa chỉ nào liên lạc ra ngoài, lúc mấy giờ, command line gì. Trả lời đủ thì ghép ra `flag{<host>_<user>_<proc>}`.
Công thức hiện ngay từ đầu, flag chỉ mở khi trả lời hết: browser gửi kèm đáp án đã nhập, server chấm lại từng
câu rồi mới trả flag, nên gọi thẳng API bằng số case cũng không lấy được flag.

Đây là kiểu đề CTF thật: mỗi câu là một mẩu sự thật lấy ra từ log, ghép lại thành đáp án. Không phải trò tìm
flag giấu trong ảnh.

### ATT&CK Matrix

Bản đồ điều tra, không có lệnh. 33 kỹ thuật của dataset, mỗi dòng là tactic, mã Txxxx, tên file thật và các
Event ID thật kèm số event. Bấm một dòng thì khung dưới hiện file chứa kỹ thuật đó, Event ID then chốt, các
trường XML cần soi và lý do, rồi hai event thật lấy từ chính file ấy in ra giá trị của đúng những trường đó.
Bấm vào event là mở file trong Event Viewer, nút Luyện bài này nhảy sang bài tương ứng trong Lab Missions.

Tab thứ hai là Khi mất log: mất Security, mất Sysmon hay máy không còn log thì dấu vết dạt sang nguồn nào,
mỗi thẻ có nút mở cửa sổ Lệnh EVTX.

### CLI Cheatsheet

Tra cứu lệnh dùng chung, đi theo bốn bước: lấy dòng dữ liệu, lọc, gom nhóm đếm, giải mã. Mỗi card là một lệnh
monospace, một dòng ghi chú, nút Chép và nút Chạy mở đúng terminal rồi thực thi. Lệnh riêng cho `.evtx` nằm ở cửa sổ
Lệnh EVTX, cheatsheet chỉ giữ một dòng vào đại diện. Dữ liệu ở `data/cheatsheet.json`, 42 lệnh.

### Lệnh EVTX

30 lệnh đặc thù cho event log, xếp theo tình huống gặp khi làm bài: kiểm tra file, hỏi đúng trường của event,
dựng timeline và hunt, sự kiện đặc thù, trích IOC. Nhãn xanh là chạy được ngay trong lab và đã chạy thử trên
dataset này (`evtx_dump` qua jq, `chainsaw`, `hayabusa`, `Get-WinEvent` với FilterHashtable hoặc FilterXPath).
Nhãn vàng là lệnh thật nhưng cần Windows hoặc công cụ ngoài (`wevtutil`, `EvtxECmd`, Timeline Explorer,
plaso), bấm Chép rồi chạy trên máy bạn.

### Windows PowerShell và bash

PowerShell là interpreter thu nhỏ nhưng chạy thật trên dữ liệu: `Get-WinEvent` với `-FilterHashtable` và
`-FilterXPath`, rồi `Where-Object`, `Select-Object`, `Group-Object`, `Sort-Object`, `Measure-Object`,
`Format-Table`, `Format-List`, `Select-String`, cùng alias `? select group sort ft fl sls`, `Get-Content`, `cls`.

Bash là shell Linux thật, có `evtx_dump`, `chainsaw`, `hayabusa`, `python3` và các lệnh văn bản thường dùng:
`grep`, `rg`, `jq`, `sort`, `uniq -c`, `awk`, `cut`, `wc`, `base64 -d`, `iconv`, `xxd`, `file`, `strings`.
Prompt nằm ngay dòng đầu, gõ nối tiếp sau dấu nhắc, Enter là câu lệnh đóng băng lại và prompt mới xuất hiện
dưới output. Phím lên xuống lấy lại lệnh cũ, Tab tự hoàn thành tên lệnh và tên file, Ctrl+L xoá màn hình,
Ctrl+C huỷ dòng đang gõ.

Cùng một câu hỏi giải bằng `evtx_dump | jq`, `evtx_dump | rg`, `chainsaw search` hay `Get-WinEvent | ?` đều
được, vì lab chấm theo giá trị trả lời. `tools/verify_cli.py` chạy 1.668 lệnh gợi ý trong missions và 42 lệnh
cheatsheet trên API thật để chắc không có lệnh nào chết.

## Tự kiểm

`tools/verify_missions.py` nộp 1.534 đáp án, `tools/verify_ctf.py` thử 1.672 câu với mọi biến thể viết đúng,
`tools/audit_deep.py` và `tools/audit_deep2.py` kiểm API và luồng mở flag, `tools/audit_api.py` soát hợp đồng
tham số của cả 18 route (sai kiểu, thiếu tham số, số âm, số quá lớn) và đòi mọi lỗi phải là câu tiếng Việt chứ
không phải tên lớp exception của Python, `tools/audit_ui.py` mở cả 10 cửa sổ bằng Playwright và bắt lỗi console. `tools/audit_resize.py` kéo thử cả 8 tay nắm của từng cửa sổ, soát cỡ nhỏ nhất, rồi thu
cửa sổ về 7 cỡ khác nhau để tìm phần tử lòi ra ngoài khung. `tools/humanize_text.py` dọn dấu câu trong phần chữ của missions và CTF, chỉ đụng vào câu hỏi
và đáp án mẫu, không đụng lệnh hay danh sách đáp án dùng để chấm. Lần chạy gần nhất: không có lỗi nào.

## Chạy

```bash
cd lab
./start.sh            # tự pip install fastapi/uvicorn/evtx/python-evtx nếu thiếu, rồi serve ở :8099
# mở http://localhost:8099
```

Đổi cổng: `PORT=9000 ./start.sh`.

## Cấu trúc

Lab là một desktop shell cộng nhiều chủ đề (domain). Thêm chủ đề mới nghĩa là thêm một thư mục
`server/domains/<id>/` khai báo trong `manifest.py`, thêm `static/domains/<id>/`, và không sửa gì trong domain
khác.

```
lab/
├── start.sh                    # launcher (cài deps + parse nếu cần + uvicorn)
├── evtx-repo/                  # 278 file .evtx gốc (dataset, GPL), mount là ./evtx cho bash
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
│   ├── matrixdata.py           # ATT&CK matrix: số liệu thật + bảng trường cần soi / khi mất log (không có lệnh)
│   ├── ctf.py                  # bộ bài CTF: 231 case, chấm thành phần, mở flag
│   ├── powershell.py           # interpreter PowerShell-subset
│   ├── messages.py             # render message kiểu Windows (4624, 4688, Sysmon…)
│   └── shell.py                # chạy bash trong sandbox (timeout 30s, chặn lệnh phá hoại)
├── static/
│   ├── shell/                  # desktop shell, không chứa logic chủ đề
│   │   ├── registry.js         #    Domains: nạp /api/domains, icon + accent + opener
│   │   ├── wm.js               #    cửa sổ, taskbar, toast, focus, cascade
│   │   ├── signin.js           #    màn hình đăng nhập kiểu Windows (một máy duy nhất)
│   │   └── desktop.js          #    icon desktop, Start menu, tray, boot
│   ├── common/                 # công cụ dùng chung mọi chủ đề
│   │   ├── terminal.js  missions.js (lọc + thi thử)  cheatsheet.js
│   │   ├── matrix.js (ATT&CK Matrix)  ctf.js (ghép flag)  cookbook.js (lệnh EVTX)
│   ├── domains/
│   │   └── evtx/               # ★ viewer.js (Event Viewer) · dataset.js (EVTX Dataset)
│   └── css/app.css             # 1 stylesheet, biến --accent-<domain>
├── data/evtx-cookbook.json     # 30 lệnh EVTX (đã kiểm chạy được trong lab)
├── data/ctf.json               # 231 case CTF (sinh bằng tools/gen_ctf.py)
├── tools/                      # parse.py, verify_missions.py, verify_ctf.py, gen_ctf.py, gen_drills.py, verify_cli.py,
│                               # test_terminal.py, audit_ui.py, audit_deep*.py, audit_resize.py, audit_api.py,
│                               # audit_text.py, dump_text.py, ui_shots.py, humanize_text.py
├── bin/                        # evtx_dump / evtx_dump_json wrapper
├── missions.json               # 278 bài lab (33 phân tích sâu + 245 drill)
└── ARCHITECTURE-multi-domain.md # thiết kế khi mở rộng sang disk forensics
```

### Thêm một chủ đề mới

1. `server/domains/<id>/manifest.py` khai báo id, label, accent, icon, `api_prefix`, `dataset_root`,
   `windows`, `stats()` và `enabled`.
2. Route của chủ đề đặt dưới `/api/<id>/…`. Helper `app.add_api_route` trong `app.py` tự mount
   `index|file|query|search|missions|cheatsheet` cho mọi domain đang khai báo.
3. Thêm `static/domains/<id>/…` và một dòng trong `OPENERS` của `static/shell/registry.js`.
4. Missions và cheatsheet của chủ đề dùng id có prefix `<id>:…` và trường `domain: "<id>"` trong JSON, UI tự lọc.
5. Dataset để ở thư mục riêng (`data/<id>/` hoặc `./<id>`). Đừng commit ảnh và log nặng.

Khi lab có nhiều hơn một chủ đề, shell tự bật `body.multi-domain` để hiện chip lọc chủ đề trong Missions, tab
chủ đề trong Cheatsheet và thanh màu trên taskbar. Với một chủ đề thì giao diện giữ nguyên như Windows thật.

## API

| Endpoint | Việc nó làm |
|---|---|
| `GET /api/domains` | danh sách chủ đề (label, accent, icon, dataset_root, stats, enabled), shell dựng UI từ đây |
| `GET /api/index` | danh sách 278 file kèm stats |
| `GET /api/evtx/…` | bản namespaced của các route bên dưới (`/api/evtx/query`, `/api/evtx/file/12`, …), đường phẳng cũ vẫn giữ |
| `GET /api/file/{id}?offset=&limit=&q=&eids=&levels=&provider=&sort=&sortby=&tsince=` | event của một file, có phân trang, lọc và sắp xếp |
| `POST /api/query` | `{files,channel,provider,eids,levels,q,sort,offset,limit,sortby,tsince,tuntil}`, truy vấn nhiều file, `sortby` nhận `time|id|level|source|task`; `limit` kẹp trong khoảng 1 đến 2000, `offset` không âm, sai kiểu thì 400 |
| `POST /api/ps` | `{cmd, sid, case:[ids]}`, chạy PowerShell-subset |
| `POST /api/shell` | `{cmd}`, chạy bash và trả stdout, stderr, exit code |
| `GET /api/search?q=` | tìm text trong Message và EventData của cả dataset |
| `GET /api/file/{id}/download` | tải file `.evtx` gốc |
| `GET /api/cheatsheet` | bốn nhóm lệnh CLI, dùng chung cho UI và test |
| `GET /api/matrix` | số liệu ATT&CK đếm từ dataset, bảng trường cần soi và nguồn thay thế khi mất log |
| `GET /api/ctf` | 231 case, chỉ câu hỏi, không có đáp án |
| `POST /api/ctf/check` | `{case,step,input}`, chấm một thành phần |
| `POST /api/ctf/reveal` | `{case,step}`, xem đáp án của một thành phần |
| `POST /api/ctf/flag` | `{case,answers:[…]}`, chấm lại toàn bộ đáp án rồi mới trả flag; thiếu hoặc sai thì 400 và giữ khoá |
| `GET /api/cookbook` | 30 lệnh EVTX chia 5 nhóm, có nhãn lệnh nào chạy được trong lab |
| `GET /api/missions` | missions đã lược bỏ đáp án, chỉ còn câu hỏi và placeholder |
| `POST /api/missions/check` | `{mission,question,input}` trả `{correct, feedback, missing?, answer?}`; bài drill không trả `missing` để khỏi lộ đáp án |
| `POST /api/missions/reveal` | `{mission,question}` trả `{answer}` |

## Ghi chú

Event Viewer gửi kèm `taskCat` và `xml` đã dựng sẵn cho từng event, nên browser không phải tự đoán field.
Giờ hiển thị theo UTC+7, còn dữ liệu gốc trong file là UTC. Shell bash chạy trong sandbox của app, đừng dùng
cho dữ liệu thật hay dữ liệu quan trọng. `pip` deps không nằm trong workspace snapshot nên `start.sh` tự cài
lại khi cần. Dataset theo giấy phép GPL của Samir Bousseaden. App này để luyện tập, không phải sản phẩm DFIR
đem ra dùng trong công việc thật.
