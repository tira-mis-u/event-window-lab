# Kế hoạch: làm trùm EVTX trong CTF

Nhận xét gốc: chỉ cày EVTX-ATTACK-SAMPLES thì phần Forensics trong CTF sẽ hổng khá lớn. Nhận xét đó đúng.
Nhưng cách sửa không phải là bỏ EVTX ra học dàn trải. Cách sửa là luyện EVTX thành phản xạ có số đo, rồi thêm
ba bốn mảng còn thiếu vào đúng lúc, theo thứ tự ở mục 6.

## 1. Nhận xét đó đúng ở đâu

| Nhận xét | Đúng hay sai | Xử lý |
|---|---|---|
| Sample ít nhiễu nên ra đề thật dễ rối | Đúng | Luyện trên file lớn nhất trong dataset, khoảng 29k event ở nhóm Credential Access, và tập dựng timeline trước khi đi tìm |
| Mất log là cụt đường, nhất là khi có 1102 hoặc máy không cài Sysmon | Đúng | Tab Khi mất log trong cửa sổ ATT&CK Matrix, cộng bài tập chuyển kênh ở tuần 7 |
| Repo không đụng tới file, hex, stego, network, disk, memory, Linux | Đúng | Học sau, theo thứ tự ưu tiên ở mục 6. Đừng học song song năm mảng ngay từ đầu |
| Chỉ biết EVTX thì hổng lớn | Đúng một nửa | Đề sinh viên và giải phổ thông thường cho điểm nhiều ở file, hex, stego và network. Nhưng giải DFIR chuyên và công việc SOC thì Windows log là xương sống, và đó là chỗ bạn có thể nhanh hơn người khác nhiều lần nếu luyện đúng |

Cách đo cũng phải đổi. Giỏi EVTX không có nghĩa là đã đọc hết 278 file. Nó có nghĩa là mở một file 30k
event, trả lời 8 câu điều tra trong 10 phút, đúng từ 90% trở lên, và viết được timeline gọn một trang.

## 2. Thước đo

| Mã | Bài kiểm tra | Ngưỡng đạt |
|---|---|---|
| K1 | 25 Event ID cốt lõi: nói được ý nghĩa, ba trường phải soi, một hành vi của attacker | không nhìn tài liệu, dưới 3 giây mỗi ID |
| K2 | Mở một file lạ, trong 60 giây đầu trả lời được: log gì, của máy nào, khung thời gian nào, có gì bất thường | đúng từ 3/4 |
| K3 | Một bài phân tích sâu trong Lab Missions | dưới 6 phút, không mở phần gợi ý |
| K4 | Một đề Thi thử 15 phút, 6 bài ngẫu nhiên, không hint, không xem đáp án | từ 85%, khoảng 30/35 câu |
| K5 | File từ 1.000 event trở lên: dựng timeline, chỉ ra event bất thường, giải thích vì sao | dưới 15 phút, viết được 5 dòng kết luận |
| K6 | Kịch bản Security log bị xoá bằng 1102: chỉ ra ba nguồn khác chứng minh cùng hành vi | dưới 10 phút |
| K7 | Một case ngoài repo, ví dụ DFIR Madness 001 hoặc CyberDefenders | report đủ 5 phần: timeline, host, user, malware, kết luận |

Ghi K3, K4, K5 mỗi tuần vào bảng ở mục 8. Không có số thì không biết mình tiến bộ hay chỉ quen tay.

## 3. Bản đồ kỹ năng, tự chấm 0 đến 3 mỗi dòng

T0, từ vựng event

- [ ] Security: 4624, 4625, 4648, 4672, 4688, 4697, 4698, 4720, 4728, 4732, 4768, 4769, 4771, 4662, 4656, 4663, 4657, 5145, 1102
- [ ] System: 7045, 7036, 104, 1074, 6005, 6006
- [ ] PowerShell: 4103, 4104, 400, 800
- [ ] Sysmon: 1, 2, 3, 5, 7, 8, 10, 11, 12, 13, 14, 16 đến 22, 25
- [ ] RDP và Terminal Services: 1149, 1136, 1155, 258, 261, và 4624 với LogonType 10
- [ ] Defender, BITS, WMI, TaskScheduler: 1116, 1117, 59, 60, 5857, 106, 200

T1, đọc đúng một event

- [ ] Phân biệt `System/EventID` với `EventData` hoặc `UserData`, đọc được XML gốc
- [ ] Biết event nào ghi UTC và quy đổi sang giờ máy; lab này hiển thị UTC+7
- [ ] Nhận ra event thiếu trường vì Audit Policy chưa bật, ví dụ 4688 không có CommandLine

T2, dựng chuỗi trên một host

- [ ] Sắp theo thời gian, gộp nhiều channel, tách nhiễu nền như service start, Defender update, logon hệ thống
- [ ] Viết được năm mốc: entry, execution, persistence, privilege hoặc C2, cleanup

T3, truy vết có giả thuyết

- [ ] Từ một IOC như tên file, IP, hash hay key registry, đi ra mọi event liên quan
- [ ] Chứng minh hoặc bác bỏ một giả thuyết bằng ít nhất hai nguồn log khác nhau

T4, ra khỏi EVTX

- [ ] Registry hive thật: Run, RunOnce, Services, IFEO, COM hijack, Amcache, ShimCache, UserAssist, USBSTOR, ShellBags
- [ ] File system: `$MFT`, `$UsnJrnl`, Prefetch, LNK, JumpList, `$Recycle.Bin`
- [ ] Network: PCAP bằng Wireshark hoặc tshark, cộng log firewall và proxy
- [ ] Memory: Volatility 3 với `pslist`, `malfind`, `netscan`, `cmdline`
- [ ] File, hex, stego: magic bytes, carving, sửa header, LSB và metadata, archive lồng nhau

## 4. Lộ trình 8 tuần, mỗi ngày 60 đến 90 phút

Tuần 1, từ vựng và phản xạ đọc event

Ngày 1 và 2 đọc 25 Event ID ở mục 3, mỗi ID ghi một dòng gồm nghĩa, ba trường phải soi và hành vi tương ứng.
Cửa sổ ATT&CK Matrix dùng để tra chéo file thật và event thật của từng kỹ thuật.

Ngày 3 đến 5 làm 8 đến 10 bài phân tích sâu trong Lab Missions, chọn nhóm Privilege Escalation và Execution,
không mở phần gợi ý. Sai thì mở gợi ý đọc lại rồi làm một bài khác cùng chiến thuật.

Ngày 6 và 7 tự kiểm K1 và K2.

Tuần 2, Persistence, Credential Access, Lateral Movement

Mỗi ngày 3 đến 4 bài phân tích sâu. Bắt buộc mở Event Properties rồi sang tab Details để đọc trường thô trong XML.

Cuối tuần viết một trang bản đồ dấu vết cho ba chiến thuật này: kỹ thuật, event, trường, lệnh bắt. Viết lại
bằng lời của mình, đừng chép từ cửa sổ nào.

Tuần 3, nhiễu và timeline

Lấy file lớn nhất trong dataset, khoảng 29k event, rồi dựng timeline theo bốn bước: đếm theo Event ID, lọc bỏ
nhiễu nền, tìm cụm thời gian bất thường, giải thích cụm đó bằng ba event cụ thể.

Luyện K5 mỗi ngày một lần với một file trên 1.000 event. Xen vào đó làm 10 bài drill nhanh mỗi ngày, mục tiêu
45 giây một bài.

Tuần 4, tốc độ

Mỗi ngày làm một đề Thi thử 15 phút. Ghi điểm vào bảng ở mục 8. Cuối tuần cần K4 từ 85% trở lên.

Tuần 5 và 6, ra khỏi repo

DFIR Madness Case 001 là bộ miễn phí, có image và log. Trả lời hết câu hỏi rồi tự viết report. Làm thêm hai
hoặc ba lab Windows trên CyberDefenders và một case Windows trên HTB Sherlock.

Mỗi case phải ra một report năm phần gồm timeline, host, user, malware và kết luận, cộng một file `IOCs.csv`.

Tuần 7, khi log bị xoá

Kịch bản 1102 hoặc 104: chứng minh lại chuỗi tấn công bằng Sysmon còn sống, System 7045, PowerShell 4104 hoặc
TaskScheduler.

Học registry hive thật bằng công cụ của Eric Zimmerman như `RECmd`, `AmcacheParser`, `MFTECmd` trên một hive
mẫu, đối chiếu với Sysmon 12, 13, 14 đã học để biết attacker hay đụng đường dẫn nào. Cuối tuần kiểm K6.

Tuần 8, mock CTF

Tự làm một thử thách: lấy hai sample, trộn thêm một file log hệ thống bình thường, viết 8 câu hỏi kèm đáp án,
rồi tự giải trong 20 phút. Viết writeup công khai, vì dạy lại là cách nhớ nhanh nhất.

## 5. Dùng app này cho đúng việc

| Cửa sổ | Dùng cho |
|---|---|
| CTF ghép flag | Đúng dạng câu hỏi CTF: 231 case, mỗi case hỏi máy, user, Event ID, tiến trình, IP, thời gian, command line rồi ghép `flag{…}`. Luyện K2 và K3 |
| Lệnh EVTX | 30 lệnh đặc thù event log. Nhãn xanh chạy được ngay trong lab, nhãn vàng cần Windows hoặc công cụ ngoài. Luyện phản xạ công cụ |
| ATT&CK Matrix | Tra kỹ thuật, xem file thật và Event ID thật, biết phải soi trường nào, và xem hai event thật của file đó. Không có lệnh ở đây. Tab Khi mất log dùng cho K6 |
| Thi thử 15 phút | Luyện K4: 6 bài ngẫu nhiên, ẩn hint và đáp án, có đồng hồ và kỷ lục |
| Lab Missions | Luyện K3: mở bài, mở file, trả lời. Mỗi câu chấm theo giá trị nên dùng lệnh nào cũng được |
| Event Viewer | Học cấu trúc XML, các cột, bộ lọc, khung Preview và Event Properties |
| PowerShell và Linux shell | `Get-WinEvent`, `evtx_dump`, `jq`, `chainsaw`, `hayabusa`, luyện đúng lệnh dùng ngoài đời |
| EVTX Dataset | Chọn file lớn để luyện nhiễu, chọn file cùng chiến thuật để so sánh |

## 6. Bù các mảng còn thiếu, theo thứ tự

| Thứ tự | Mảng | Vì sao để sau EVTX | Nguồn miễn phí | Mốc hoàn thành |
|---|---|---|---|---|
| 1 | Registry và artifact file system | Nối trực tiếp từ event 12, 13, 14 và 4657 đã học | DFIR Madness 001, Eric Zimmerman tools, Registry Explorer | Trả lời được attacker để persistence ở đâu mà không cần log |
| 2 | Disk với Sleuth Kit | Cần biết artifact là gì trước đã | DFIR Madness, NIST Hacking Case, `mmls`, `fls`, `icat` | Tìm được file đã xoá và dựng lại cây thư mục từ file `.dd` |
| 3 | Memory với Volatility 3 | Khó nhất về khái niệm | MemLabs, CyberDefenders memory labs | `pslist`, `malfind`, `netscan`, `cmdline` ra được tiến trình độc hại |
| 4 | Network, PCAP | Học nhanh nhất và cho điểm CTF cao | malware-traffic-analysis.net, bộ mẫu của Wireshark | Nói được máy nào nói chuyện với C2 nào, ở giai đoạn nào |
| 5 | File, hex, stego | Thuần kỹ năng tay, một hai ngày là đủ dùng | picoCTF forensics, CyberChef, binwalk | Sửa header hỏng, carve file từ ảnh, giải một bài stego LSB |

Mỗi tuần chỉ thêm một mảng, và luôn gắn nó với một câu hỏi điều tra cụ thể. Đừng học công cụ cho biết.

## 7. Checklist cuối mỗi tuần

- [ ] K1: 25 Event ID không cần tài liệu
- [ ] K2: file lạ, bốn câu trong 60 giây
- [ ] K3: bài phân tích sâu dưới 6 phút, không mở gợi ý
- [ ] K4: thi thử từ 85%
- [ ] K5: file trên 1.000 event, timeline và bất thường trong 15 phút
- [ ] K6: kịch bản 1102, ba nguồn thay thế
- [ ] Viết được bản đồ dấu vết cho 6 chiến thuật
- [ ] Một case ngoài repo có report năm phần và `IOCs.csv`
- [ ] Giải thích được vì sao một event vắng mặt, do audit policy hay do log bị xoá hay do máy không có Sysmon
- [ ] Chỉ ra được một false positive và giải thích tại sao nó không phải tấn công

## 8. Bảng theo dõi

| Tuần | K3 (phút mỗi bài) | K4 (%) | K5 (phút) | Case ngoài | Ghi chú |
|---|---|---|---|---|---|
| 1 |  |  |  |  |  |
| 2 |  |  |  |  |  |
| 3 |  |  |  |  |  |
| 4 |  |  |  |  |  |
| 5 |  |  |  | DFIR Madness 001 |  |
| 6 |  |  |  | CyberDefenders #1 |  |
| 7 |  |  |  |  |  |
| 8 |  |  |  | mock CTF tự tạo |  |

## 9. Vài điều cần nói thẳng về repo này

Ngân hàng 1.567 câu hỏi cũ nghiêng về một số dạng. Đo trên dữ liệu thật: câu hỏi về số event chiếm 27%, Event
ID 26%, tiến trình cha 17%, channel 16%, kỹ thuật 16%. Các dạng còn lại rất ít: user 0,4%, IP 0,5%, command
line 0,4%, thời gian 0,3%, hash 0,2%. Bộ CTF ghép flag gồm 1.672 câu sinh ra để lấp khoảng trống đó, và tỉ lệ
hiện tại là file và registry 17%, host 14%, thời gian 14%, Event ID 12%, user 11%, tiến trình 11%, command
line 8%, IP 4%.

Dataset không có nhiễu thật. 278 file đều là sample cắt gọn quanh lúc tấn công. Cách bù nằm ở tuần 3 với file
lớn nhất và tuần 5, 6 với case thật. Nếu sau này thêm chế độ nhiễu tổng hợp thì dữ liệu đó sẽ được dán nhãn rõ
là giả lập và không trộn vào bài chấm điểm.

Repo không có registry hive, image ổ đĩa, RAM hay PCAP. Đó là lab EVTX thuần, ba mảng kia cần dataset riêng,
xem mục 6.

Bảng trường cần soi và tab Khi mất log trong ATT&CK Matrix là kiến thức viết tay, không suy ra từ dataset. Số
file, số event và Event ID thì đếm từ dataset thật.

Mọi lệnh trong app chạy thật trên dataset trong sandbox. Không có lệnh giả lập nào.
