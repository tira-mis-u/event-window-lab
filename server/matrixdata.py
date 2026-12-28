"""Dữ liệu cho cửa sổ ATT&CK Matrix.

Hai phần, tách bạch rõ:

1. ``build(index, missions)`` — **số liệu thật** lấy từ dataset: mỗi tactic gồm
   những file nào, mỗi file có Event ID gì, channel nào, bao nhiêu event.
2. ``FIELDS`` / ``FALLBACK`` — **kiến thức tĩnh, do người viết curate**: với mỗi
   Event ID cốt lõi thì soi trường XML nào, và khi channel bị xoá/tắt thì tìm
   manh mối ở đâu. Phần này không sinh ra từ dataset, không được coi là "dữ liệu".

Mục đích: ép đúng công thức học — Kỹ thuật → Event ID → Trường cần soi → Lệnh lọc.
"""
import re
from collections import defaultdict

# ---------------------------------------------------------------- 1. field map
# event id -> [(field, vì sao phải soi)]
FIELDS = {
    "4624": [("LogonType", "2 là đăng nhập tại máy, 3 là qua mạng, 10 là RDP. Gặp 3 và 10 là có dấu hiệu di chuyển ngang"),
             ("TargetUserName", "tài khoản được đăng nhập vào, kể cả tài khoản máy của domain"),
             ("IpAddress", "đăng nhập từ đâu. 127.0.0.1 là tại máy, địa chỉ trong LAN thường là di chuyển ngang"),
             ("AuthenticationPackageName", "NTLM hay Kerberos. NTLM xuất hiện bất thường là dấu pass-the-hash"),
             ("LogonProcessName", "NtLmSsp, User32 hay Kerberos")],
    "4625": [("SubStatus", "0xC000006A là sai mật khẩu, 0xC0000064 là tài khoản không tồn tại, kiểu brute force"),
             ("IpAddress", "nguồn gửi yêu cầu đăng nhập"),
             ("TargetUserName", "tài khoản bị dò")],
    "4648": [("TargetUserName", "tài khoản bị mạo danh bằng explicit credentials"),
             ("TargetServerName", "máy đích, thường là dấu di chuyển ngang"),
             ("ProcessName", "tiến trình gọi runas hoặc net use")],
    "4672": [("SubjectUserName", "tài khoản được cấp đặc quyền. SeDebugPrivilege là mồi của vụ dump LSASS"),
             ("PrivilegeList", "danh sách đặc quyền được bật")],
    "4688": [("NewProcessName", "đường dẫn file thực thi. Sai thư mục là dấu hiệu"),
             ("CommandLine", "trường quan trọng nhất, nhưng chỉ có khi đã bật Audit Process Creation kèm command line"),
             ("ParentProcessName", "quan hệ cha con. winword gọi cmd hay services.exe gọi cmd đều bất thường"),
             ("SubjectUserName", "ai chạy tiến trình")],
    "4697": [("ServiceName", "tên service attacker cài"),
             ("ServiceFileName", "file binary của service, thường nằm trong %TEMP% hoặc ProgramData"),
             ("ServiceStartType", "2 là auto start, tức persistence")],
    "4698": [("TaskName", "tên scheduled task"),
             ("TaskContent", "XML của task, trong đó có Command, Arguments, Author và Trigger")],
    "4720": [("TargetUserName", "tài khoản mới bị tạo"),
             ("SubjectUserName", "ai tạo tài khoản đó")],
    "4728": [("MemberName", "tài khoản được thêm vào nhóm đặc quyền"),
             ("TargetUserName", "nhóm đích, thường là Administrators hoặc Domain Admins")],
    "4768": [("TargetUserName", "yêu cầu cấp TGT, chỗ để dò kerberoast và AS-REP"),
             ("TicketEncryptionType", "0x17 là RC4, kiểu hạ cấp để crack")],
    "4769": [("ServiceName", "SPN bị yêu cầu, dấu kerberoasting"),
             ("TicketEncryptionType", "RC4 trong domain hiện đại là bất thường")],
    "4662": [("Properties", "quyền truy cập object. DCSync hiện ra thành Replicating Directory Changes"),
             ("ObjectName", "domain NC hoặc object user")],
    "1102": [("SubjectUserName", "ai xoá log, thường là attacker dọn dấu vết"),
             ("SubjectDomainName", "ngữ cảnh domain của tài khoản đó")],
    "104":  [("Channel", "System log bị clear, đi kèm 1102 ở Security")],
    "4104": [("ScriptBlockText", "toàn bộ script PowerShell, nơi thấy payload bị mã hoá và cách giải"),
             ("Path", "script chạy từ file hay từ -EncodedCommand. Rỗng nghĩa là chạy inline")],
    "1":    [("Image", "tiến trình được tạo"),
             ("CommandLine", "tham số thật sự chạy"),
             ("ParentImage", "tiến trình cha, dùng để dựng chuỗi"),
             ("User", "ngữ cảnh chạy"),
             ("Hashes", "đối chiếu với IOC")],
    "3":    [("DestinationIp", "kết nối ra ngoài, chỗ bắt C2"),
             ("DestinationPort", "443, 80, 8080 hay 4444"),
             ("Image", "tiến trình tạo kết nối")],
    "7":    [("ImageLoaded", "DLL được nạp, chỗ bắt sideloading và DLL không ký trong %TEMP%"),
             ("Signed", "false là cờ đỏ"),
             ("Signature", "nhà ký")],
    "8":    [("SourceImage", "tiến trình inject"),
             ("TargetImage", "tiến trình bị inject"),
             ("StartAddress", "địa chỉ của thread mới")],
    "10":   [("SourceImage", "tiến trình đọc bộ nhớ"),
             ("TargetImage", "lsass.exe là dấu hiệu dump credential"),
             ("GrantedAccess", "0x1010 hoặc 0x1410 là quyền đọc bộ nhớ LSASS")],
    "11":   [("TargetFilename", "file được ghi ra, thường là payload hoặc dropper"),
             ("Image", "tiến trình ghi file")],
    "12":   [("EventType", "CreateKey hay DeleteKey"),
             ("TargetObject", "đường dẫn registry, chỗ hay gặp là Run key, Services, IFEO")],
    "13":   [("TargetObject", "key hoặc value bị sửa"),
             ("Details", "giá trị mới, thường là command line persistence")],
    "14":   [("TargetObject", "key hoặc value bị xoá, kiểu dọn dấu vết")],
    "22":   [("QueryName", "tên miền bị truy vấn, DNS của C2 hoặc của DGA"),
             ("Image", "tiến trình hỏi DNS")],
    "25":   [("Image", "tiến trình bị can thiệp, thường là để tắt logging"),
             ("Type", "loại can thiệp")],
    "7045": [("ServiceName", "service mới xuất hiện trên System log"),
             ("ImagePath", "file binary của service"),
             ("ServiceType", "kernel driver thì nên nghĩ tới rootkit")],
    "5145": [("ShareName", "share bị truy cập"),
             ("RelativeTargetName", "đường dẫn con, chỗ thấy payload copy qua mạng khi di chuyển ngang"),
             ("IpAddress", "nguồn kết nối SMB"),
             ("SubjectUserName", "tài khoản dùng để truy cập share")],
    "4663": [("ObjectName", "đối tượng bị truy cập, có thể là file, key hoặc service"),
             ("AccessMask", "0x1 là đọc, 0x2 là ghi, 0x10000 là xoá. Đọc LSASS là 0x1010"),
             ("ProcessName", "tiến trình thực hiện"),
             ("SubjectUserName", "ngữ cảnh tài khoản")],
    "4656": [("ObjectName", "handle được yêu cầu, thường là bước trước của 4663"),
             ("AccessMask", "quyền xin cấp"),
             ("ProcessName", "tiến trình xin")],
    "4657": [("ObjectName", "registry value bị sửa"),
             ("ObjectValueName", "tên value"),
             ("NewValue", "giá trị mới, chỗ hay thấy command line persistence"),
             ("OperationType", "%%1904 là tạo mới, %%1905 là sửa, %%1906 là xoá")],
    "4732": [("MemberName", "tài khoản được thêm vào nhóm"),
             ("TargetUserName", "nhóm đích, thường là Administrators hoặc Remote Desktop Users")],
    "4771": [("TargetUserName", "Kerberos pre-auth thất bại, dấu dò mật khẩu"),
             ("IpAddress", "nguồn gửi")],
    "4798": [("TargetUserName", "tài khoản bị liệt kê nhóm"),
             ("CallerComputerName", "máy thực hiện việc liệt kê")],
    "4799": [("TargetUserName", "nhóm bị liệt kê thành viên"),
             ("CallerComputerName", "máy thực hiện, BloodHound và SharpHound hay để lại dấu ở đây")],
    "4661": [("ObjectName", "object AD bị liệt kê"),
             ("Properties", "quyền đọc, hành vi do thám")],
    "4765": [("TargetUserName", "SID History bị thêm, kỹ thuật SID history injection")],
    "4658": [("SubjectUserName", "handle bị đóng, phần lớn là nhiễu nhưng dùng để dựng chuỗi")],
    "1155": [("SessionID", "phiên RDP, nối với 1149 để thấy tunnelling"),
             ("ProcessId", "tiến trình khởi tạo phiên")],
    "1149": [("SessionID", "phiên RDP"),
             ("Param1", "thông tin xác thực mạng của phiên, chỗ thấy RDP tunnelling")],
    "1136": [("Channel", "kênh RDP được tạo")],
    "258":  [("Channel", "sự kiện RDP Core TS, nối với 1149 và 1136")],
    "261":  [("Channel", "sự kiện RDP Core TS")],
    "2":    [("TargetFilename", "file bị đổi CreationTime, tức timestomping (T1070.006)"),
             ("PreviousCreationUtcTime", "thời gian cũ bị ghi đè"),
             ("CreationUtcTime", "thời gian mới")],
    "4":    [("State", "Sysmon đổi trạng thái, có thể là dấu hiệu gỡ Sysmon")],
    "5":    [("Image", "tiến trình thoát, dùng để chốt lúc kết thúc")],
    "16":   [("Configuration", "Sysmon đổi cấu hình, attacker hay nới lỏng logging ở bước này")],
    "19":   [("EventType", "WMI filter được tạo, kiểu persistence"),
             ("Query", "câu WQL, thường chứa payload")],
    "20":   [("Destination", "consumer WMI trỏ tới câu lệnh sẽ chạy")],
    "21":   [("Consumer", "consumer bị xoá, kiểu dọn dấu vết")],
    "5156": [("Application", "tiến trình tạo kết nối mạng qua WFP"),
             ("DestAddress", "địa chỉ đích"),
             ("DestPort", "cổng đích")],
    "1116": [("ThreatName", "Defender phát hiện malware"),
             ("Path", "đường dẫn file bị cách ly")],
}

# ---------------------------------------------------------------- 2. khi mất log
# Mất/tắt channel thì manh mối còn ở đâu. Đây là kiến thức nghề, không phải dữ liệu dataset.
FALLBACK = [
    {"lost": "Security bị xoá (1102 / 104)",
     "what": "Dấu vết tạo tiến trình, dịch vụ, đăng nhập vẫn còn ở nguồn khác",
     "where": ["Sysmon 1 (process create) nếu Sysmon còn log",
               "System 7045 / 7036 (service install / start)",
               "Microsoft-Windows-PowerShell/Operational 4104",
               "Application / TaskScheduler 106/200 (task tạo & chạy)",
               "WMI-Activity/Operational 5857-5861"]},
    {"lost": "Sysmon không được cài / bị gỡ",
     "what": "Quay về Security audit + hành vi ở tầng OS",
     "where": ["Security 4688 (cần bật command line) + 4672 + 4624",
               "System 7045 (service), 4697",
               "PowerShell 4103/4104 (script block, module logging)",
               "Defender 1116/1117 (phát hiện) + 5007 (thay đổi cấu hình)"]},
    {"lost": "Không có log trên máy nạn nhân (bị xoá sạch / máy tắt)",
     "what": "Chuyển sang artifact ngoài EVTX. Đây là chỗ mà chỉ học EVTX sẽ bị cụt.",
     "where": ["Registry: Amcache.hve / ShimCache / UserAssist / ShellBags / USBSTOR / RunMRU",
               "File system: $MFT, $UsnJrnl, Prefetch (.pf), LNK, JumpLists",
               "Browser/App: history, Downloads, RecentDocs",
               "Network: PCAP, firewall/proxy/syslog, EDR telemetry",
               "Memory: RAM dump (process, injected code, credential)"]},
]

# ---------------------------------------------------------------- 3. builder
TECH_RE = re.compile(r"T\d{4}(?:\.\d{3})?")


def _tech_of(tactic):
    m = TECH_RE.search(tactic or "")
    return m.group(0) if m else ""


def build(index, missions):
    files = {f.get("path") or f.get("name"): f for f in index}
    tactics = defaultdict(lambda: {"files": [], "eventIds": defaultdict(int), "channels": defaultdict(int)})
    techs = []

    for m in missions:
        if m.get("kind") == "drill":
            continue
        tac = (m.get("tactic") or "").split("(")[0].strip() or "Other"
        f = files.get(m.get("file")) or {}
        eids = f.get("eventIds") or {}
        chans = f.get("channels") or {}
        tech = _tech_of(m.get("tactic")) or _tech_of(m.get("title"))
        rec = {
            "tactic": tac,
            "tech": tech,
            "title": m.get("title") or "",
            "file": m.get("file") or "",
            "fid": f.get("id"),
            "count": f.get("count") or 0,
            "eventIds": dict(sorted(((str(k), v) for k, v in eids.items()), key=lambda kv: -kv[1])),
            "channels": sorted(chans.keys()),
            "computer": (f.get("computers") or [""])[0] if f.get("computers") else "",
            "first": f.get("first"),
            "last": f.get("last"),
            "commands": (m.get("commands") or ([m["command"]] if m.get("command") else []))[:3],
            "commandsBash": (m.get("commandsBash") or [])[:3],
        }
        techs.append(rec)
        t = tactics[tac]
        if rec["file"] not in [x["file"] for x in t["files"]]:
            t["files"].append({"file": rec["file"], "fid": rec["fid"], "count": rec["count"]})
        for k, v in eids.items():
            t["eventIds"][str(k)] += v
        for c, n in chans.items():
            t["channels"][c] += n

    out_tactics = []
    for name, t in tactics.items():
        out_tactics.append({
            "id": name,
            "files": sorted(t["files"], key=lambda x: x["file"]),
            "nFiles": len(t["files"]),
            "nEvents": sum(x["count"] for x in t["files"]),
            "eventIds": dict(sorted(t["eventIds"].items(), key=lambda kv: -kv[1])),
            "channels": dict(sorted(t["channels"].items(), key=lambda kv: -kv[1])),
        })
    out_tactics.sort(key=lambda x: -x["nFiles"])

    return {
        "tactics": out_tactics,
        "techniques": sorted(techs, key=lambda r: (r["tactic"], r["tech"], r["title"])),
        "fields": FIELDS,
        "fallback": FALLBACK,
        "note": ("Số file, số event và Event ID đếm từ dataset. Bảng trường cần soi và tab Khi mất log "
                 "do mình viết tay, không lấy từ dataset."),
    }
