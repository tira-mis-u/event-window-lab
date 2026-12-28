"""Sinh bộ bài "CTF — ghép flag" từ chính dataset.

Vì sao có file này: trong CTF/DFIR, đề thường không hỏi "flag nằm ở đâu" mà hỏi từng
**thành phần** — tài khoản nào, IP nào, Event ID nào, tiến trình nào, lúc mấy giờ — rồi
người chơi ghép lại thành flag. Bộ bài dưới đây mô phỏng đúng kiểu đó: mỗi case có 4–6
câu hỏi "thành phần" (trả lời được bằng cách đọc log), và flag chỉ hiện khi ghép đủ.

Nguyên tắc khi sinh (để câu hỏi KHÔNG mơ hồ):
- chỉ dùng thành phần có giá trị **trội** (nhiều nhất / duy nhất) trong file,
- chỉ hỏi những trường thật sự có trong event (không bịa),
- giá trị trả lời là chuỗi ngắn, ổn định (tên máy, user, Event ID, tên tiến trình, IP…),
  không dùng đường dẫn dài / hash làm đáp án chính.

Chạy:  python3 tools/gen_ctf.py   →  data/ctf.json
"""
import json
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from server.store import STORE  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "data", "ctf.json")

USER_KEYS = ("SubjectUserName", "TargetUserName", "AccountName", "User", "ParentUser", "TargetOutboundUserName")
IMAGE_KEYS = ("Image", "NewProcessName", "ProcessName", "SourceImage", "TargetImage")
PARENT_KEYS = ("ParentImage", "ParentProcessName", "CreatorProcessName")
IP_KEYS = ("IpAddress", "DestinationIp", "SourceIp", "DestinationHostname")
DOMAIN_KEYS = ("QueryName",)
FILE_KEYS = ("TargetFilename",)
REG_KEYS = ("TargetObject",)
CMD_KEYS = ("CommandLine", "ProcessCommandLine", "Command")

NOISE = {"", "-", "?", "*", "0", "none", "null", "n/a", "unknown", "true", "false",
         "system", "local service", "network service", "127.0.0.1", "::1", "0.0.0.0"}
SID_RE = re.compile(r"^S-1-5-")


def clean(v):
    if v is None:
        return ""
    v = str(v).strip().strip('"')
    if len(v) < 2 or v.lower() in NOISE or SID_RE.match(v):
        return ""
    return v


def base(p):
    return p.replace("/", "\\").rstrip("\\").split("\\")[-1]


def top(counter):
    """Giá trị trội: nhiều nhất, và (nếu hoà) lấy cái đầu theo thứ tự alphabet để ổn định."""
    if not counter:
        return None, 0
    items = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return items[0]


def collect(fid):
    evs = STORE.events(fid)
    users, images, parents, ips, domains, files, regs, cmds = (Counter() for _ in range(8))
    eids = Counter()
    computers = Counter()
    times = []
    for e in evs:
        d = e.get("data") or {}
        if e.get("EventID"):
            eids[str(e["EventID"])] += 1
        if e.get("Computer"):
            computers[clean(e["Computer"])] += 1
        if e.get("TimeCreated"):
            times.append(e["TimeCreated"])
        for k in USER_KEYS:
            v = clean(d.get(k))
            if v:
                users[v] += 1
        for k in IMAGE_KEYS:
            v = clean(d.get(k))
            if v:
                images[base(v)] += 1
        for k in PARENT_KEYS:
            v = clean(d.get(k))
            if v:
                parents[base(v)] += 1
        for k in IP_KEYS:
            v = clean(d.get(k))
            if v and not v.startswith("127."):
                ips[v] += 1
        for k in DOMAIN_KEYS:
            v = clean(d.get(k))
            if v:
                domains[v] += 1
        for k in FILE_KEYS:
            v = clean(d.get(k))
            if v:
                files[base(v)] += 1
        for k in REG_KEYS:
            v = clean(d.get(k))
            if v:
                regs[v] += 1
        for k in CMD_KEYS:
            v = clean(d.get(k))
            if v:
                cmds[v] += 1
    return {"events": evs, "eids": eids, "computers": computers, "times": sorted(times),
            "users": users, "images": images, "parents": parents, "ips": ips,
            "domains": domains, "files": files, "regs": regs, "cmds": cmds}


def norm_answer(s):
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def build_case(fid, meta):
    c = collect(fid)
    n = len(c["events"])
    if n < 2:
        return None
    steps, comps = [], []      # comps: [(label, value)] cho flag

    def add(q, place, value, others=(), why="", comp=None, qtype=None):
        """Một alternative duy nhất, gồm mọi biến thể dễ gõ của CÙNG một đáp án.
        `others` chỉ để nhắc trong phần giải thích, KHÔNG được tính là đáp án đúng."""
        note = why or value
        others = [o for o in others if o and norm_answer(o) != norm_answer(value)]
        if others:
            note += " (Giá trị khác cũng có trong file — không tính: " + ", ".join(others[:3]) + ".)"
        item = {
            "q": q, "place": place, "accept": [[normalize_group(value)]],
            "answer": note, "comp": comp,
        }
        if qtype:
            item["type"] = qtype
        steps.append(item)
        if comp:
            comps.append((comp, value))

    eid, eid_n = top(c["eids"])
    eid_tie = sum(1 for _, v in c["eids"].items() if v == eid_n) > 1 if eid else True
    comp, _ = top(c["computers"])
    user, user_n = top(c["users"])
    img, img_n = top(c["images"])
    par, _ = top(c["parents"])
    ip, _ = top(c["ips"])
    dom, _ = top(c["domains"])
    fil, _ = top(c["files"])
    reg, _ = top(c["regs"])
    cmd, _ = top(c["cmds"])

    # 1. số event — câu khởi động, luôn có
    add("File này có bao nhiêu event?", "số nguyên, ví dụ 12", str(n),
        why=f"{n} event.", comp=None)

    # 2. máy tạo log
    if comp:
        others = [k for k, _ in c["computers"].most_common(3) if k != comp]
        add("Tên máy (Computer) đã ghi ra log này là gì?", "tên máy, ví dụ IEWIN7",
            comp, others, why=f"Computer = {comp}.", comp="host")

    # 3. Event ID trội (bỏ nếu có nhiều ID cùng số lần → câu hỏi sẽ mơ hồ)
    if eid and not eid_tie:
        others = [f"ID {k}" for k, _ in c["eids"].most_common(3) if k != eid]
        add(f"Event ID nào xuất hiện nhiều nhất trong file? (ghi số)",
            "số, ví dụ 1", eid, others,
            why=f"Event ID {eid} xuất hiện {eid_n} lần — nhiều nhất trong file.", comp="eid")

    # 4. tài khoản
    if user and user_n >= 1:
        add("Tài khoản (user) xuất hiện nhiều nhất trong các event là gì? (ghi cả phần sau dấu \\ cũng được)",
            "tên tài khoản, ví dụ Administrator", user,
            [k for k, _ in c["users"].most_common(3) if k != user],
            why=f"{user} xuất hiện {user_n} lần.", comp="user")

    # 5. tiến trình
    if img:
        add("Tiến trình (image) xuất hiện nhiều nhất là gì? Chỉ cần tên file .exe",
            "tên file, ví dụ powershell.exe", img,
            [k for k, _ in c["images"].most_common(3) if k != img],
            why=f"{img} xuất hiện {img_n} lần trong trường Image/NewProcessName.", comp="proc")

    # 6. tiến trình cha
    if par and par != img:
        add("Tiến trình cha (parent) của các tiến trình đó là gì?",
            "tên file, ví dụ explorer.exe", par,
            [k for k, _ in c["parents"].most_common(3) if k != par],
            why=f"ParentImage/ParentProcessName = {par}.")

    # 7. IP / domain
    if ip:
        add("Địa chỉ IP liên quan trong log là gì?", "IPv4, ví dụ 10.0.2.15", ip,
            [k for k, _ in c["ips"].most_common(3) if k != ip],
            why=f"IpAddress = {ip}.", comp="ip")
    elif dom:
        add("Tên miền (DNS query) xuất hiện trong log là gì?", "domain, ví dụ evil.example",
            dom, [k for k, _ in c["domains"].most_common(3) if k != dom],
            why=f"QueryName = {dom}.", comp="domain")

    # 8. file / registry
    if fil:
        add("Tên file xuất hiện nhiều nhất trong TargetFilename (file bị ghi/tác động) là gì?",
            "tên file, ví dụ payload.exe", fil,
            [k for k, _ in c["files"].most_common(3) if k != fil],
            why=f"TargetFilename = {fil}.")
    elif reg:
        add("Đường dẫn Registry bị tác động (hoặc một phần cuối của nó) là gì?",
            "ví dụ CurrentVersion\\Run", reg,
            why=f"TargetObject = {reg}.")

    # 9. thời gian
    if c["times"]:
        first = c["times"][0]
        hm = re.sub(r"^.*T(\d\d):(\d\d).*$", r"\1:\2", first)
        add("Event đầu tiên xảy ra lúc mấy giờ (UTC, ghi HH:MM)?", "giờ:phút, ví dụ 08:41",
            hm, why=f"TimeCreated đầu tiên = {first} (UTC).")

    # 10. lệnh
    if cmd and len(cmd) <= 400:
        add("Viết lại command line đáng chú ý nhất trong file (tự luận — đối chiếu với đáp án mẫu).",
            "copy command line bạn thấy trong log", cmd,
            why=f"CommandLine đầy đủ: {cmd}", qtype="open")

    if len(steps) < 4:
        return None

    # flag = ghép 2-3 thành phần ngắn; hiển thị công thức ngay từ đầu
    short = {"user": lambda v: v.replace("/", "\\").split("\\")[-1], "eid": lambda v: v,
             "host": lambda v: v, "proc": lambda v: v, "ip": lambda v: v, "domain": lambda v: v}
    picked, seen = [], set()
    for lbl, v in comps:
        if lbl not in short:
            continue
        val = short[lbl](v)
        key = norm_answer(val)
        if len(key) < 2 or key in seen:
            continue
        seen.add(key)
        picked.append((lbl, val))
        if len(picked) == 3:
            break
    if len(picked) < 2:
        return None
    flag_parts = picked
    flag = "flag{" + "_".join(norm_answer(v) for _, v in flag_parts) + "}"
    formula = "flag{" + "_".join("<" + lbl + ">" for lbl, _ in flag_parts) + "}"

    return {
        "id": fid,
        "title": meta.get("name") or meta.get("path"),
        "file": meta.get("path") or meta.get("name"),
        "folder": meta.get("folder") or "",
        "tactic": "",
        "count": n,
        "steps": steps,
        "flag": flag,
        "formula": formula,
        "flagParts": [{"label": lbl, "value": v} for lbl, v in flag_parts],
        "hint": ("Đọc log bằng Event Viewer (double-click 1 event để xem toàn bộ field ở tab Details), "
                 "hoặc chạy: evtx_dump file | jq -r '.EventData' | sort | uniq -c | sort -rn | head"),
        "commands": [],
    }


def normalize_group(v):
    """Nhóm accept: giá trị gốc + biến thể dễ gõ (bỏ đường dẫn, bỏ đuôi .exe, lowercase)."""
    v = str(v).strip()
    forms = {v, v.lower()}
    tail = v.replace("/", "\\").rstrip("\\").split("\\")[-1]
    if tail != v:
        forms.add(tail)
        forms.add(tail.lower())
    if v.lower().endswith(".exe"):
        forms.add(v[:-4])
        forms.add(tail[:-4] if tail.lower().endswith(".exe") else v[:-4])
    return "|".join(sorted(forms, key=len, reverse=True))


def main():
    cases = []
    for f in STORE.files:
        try:
            case = build_case(f["id"], f)
        except Exception as ex:
            print("skip", f.get("path"), type(ex).__name__, ex)
            continue
        if case:
            cases.append(case)
    # gắn lệnh gợi ý (dùng lại đúng 3 lệnh ngắn như missions)
    for c in cases:
        name = c["file"].split("/")[-1]
        c["commands"] = [
            f"gw -FilterHashtable @{{Path='*{name[:40]}*'}} | group Id | sort Count -desc | ft Count,Name",
            f"gw -FilterHashtable @{{Path='*{name[:40]}*'}} | select -First 3 | fl",
        ]
        c["commandsBash"] = [
            f'evtx_dump "evtx/**/{name[:40]}*" | jq -r .EventID | sort | uniq -c | sort -rn',
        ]
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"cases": cases, "generatedFrom": "data/index.json + evtx (read-only)"},
                  fh, ensure_ascii=False, indent=1)
    print(f"{len(cases)} case · {sum(len(c['steps']) for c in cases)} câu · → {OUT}")


if __name__ == "__main__":
    main()
