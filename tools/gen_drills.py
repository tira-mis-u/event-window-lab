#!/usr/bin/env python3
"""Generate 'drill' missions for every EVTX file that has no curated mission yet.

Every question is derived straight from data/index.json, so all answers are
auto-verified and exactly checkable. Idempotent: skips files already covered.
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from server.store import STORE  # noqa: E402

MISSIONS = os.path.join(BASE, "missions.json")


def ids_sorted(d):
    return sorted(int(k) for k in d)


def norm_txt(s):
    return str(s)


def build_questions(f):
    n = int(f["count"])
    eids = ids_sorted(f["eventIds"])
    chan = list(f["channels"].keys())
    comps = list(f["computers"]) if f["computers"] else []
    top = max(f["eventIds"].items(), key=lambda kv: kv[1]) if f["eventIds"] else (0, 0)
    folder = f["folder"]
    qs = []

    qs.append({
        "q": f"File này có bao nhiêu event?",
        "place": "số nguyên",
        "accept": [[str(n)]],
        "answer": f"{n} event. Đây là con số đầu tiên phải xác định trước khi kết luận bất cứ điều gì — "
                  f"một file 1 event và một file 800 event cần cách đọc rất khác nhau.",
    })

    if n <= 4:
        qs.append({
            "q": "File chứa những Event ID nào? (kể hết, cách nhau dấu phẩy)",
            "place": "ví dụ 1, 11",
            "accept": [[str(e) for e in eids]],
            "answer": "Event ID trong file: " + ", ".join(str(e) for e in eids) +
                      ". Với file ít event, bạn phải đọc được từng event một chứ không thống kê.",
        })
    else:
        qs.append({
            "q": "Có bao nhiêu Event ID khác nhau trong file?",
            "place": "số nguyên",
            "accept": [[str(len(eids))]],
            "answer": f"{len(eids)} Event ID khác nhau: " + ", ".join(str(e) for e in eids) +
                      ". Số lượng ID cho biết file là 'một kỹ thuật duy nhất' hay 'một phiên làm việc hỗn hợp'.",
        })
        qs.append({
            "q": f"Event ID nào xuất hiện nhiều nhất và bao nhiêu lần? (nhập cả ID và số lần)",
            "place": "ví dụ 4624 112",
            "accept": [[str(top[0]), str(top[1])]],
            "answer": f"{top[0]} xuất hiện {top[1]} lần — cũng là phần lớn file. Đây thường là 'nhiễu vận hành' "
                      f"cần gạt ra trước khi tìm dấu vết tấn công.",
        })

    qs.append({
        "q": "File ghi vào log channel nào?",
        "place": "tên channel, ví dụ Security",
        "accept": [[norm_txt(c)] for c in chan],
        "answer": "Channel: " + ", ".join(chan) + ". Channel quyết định bạn mở nó ở đâu trong Event Viewer "
                  "và phải dùng quyền gì để đọc.",
    })

    if len(comps) == 1:
        qs.append({
            "q": "Event trong file do máy nào ghi (trường Computer)?",
            "place": "tên máy",
            "accept": [[comps[0]]],
            "answer": f"{comps[0]}. Trường Computer là máy đã ghi log — chưa chắc là máy bị tấn công, "
                      f"nên luôn đọc kèm các trường user/SID/IP.",
        })
    elif len(comps) > 1:
        qs.append({
            "q": "File có bao nhiêu tên máy (Computer) khác nhau?",
            "place": "số nguyên",
            "accept": [[str(len(comps))]],
            "answer": ", ".join(comps) + f" — {len(comps)} máy. Có nhiều tên máy nghĩa là một file có thể "
                                         f"chứa cả hoạt động ngang (lateral movement).",
        })
    else:
        qs.append({
            "q": "File có trường Computer không? (có/không)",
            "place": "có / không",
            "accept": [["co"], ["khong"]],
            "answer": "File này không có giá trị Computer rõ ràng — gặp ở một số log ứng dụng hoặc file bị lỗi parse.",
        })

    qs.append({
        "q": "File nằm trong nhóm kỹ thuật (folder) nào của dataset?",
        "place": "tên folder",
        "accept": [[folder]],
        "answer": f"{folder}. Dataset chia theo nhóm kỹ thuật ATT&CK; biết file thuộc nhóm nào giúp bạn đoán "
                  f"dấu vết cần tìm trước khi mở nó.",
    })
    return qs


def main():
    data = json.load(open(MISSIONS, encoding="utf-8"))
    ms = data["missions"]
    used = {m["file"] for m in ms}
    titles = {m["title"] for m in ms}

    added = 0
    for f in sorted(STORE.files, key=lambda x: x["path"]):
        if f["path"] in used or not f["count"]:
            continue
        stem = f["name"][:-5] if f["name"].lower().endswith(".evtx") else f["name"]
        title = f"Drill · {stem}"
        while title in titles:
            title += " ›"
        titles.add(title)
        ms.append({
            "title": title,
            "kind": "drill",
            "tactic": f["folder"],
            "file": f["path"],
            "hint": (f"Bài drill tự động: chỉ cần đọc đúng số liệu của file ({f['count']} event). "
                     f"Mở file trong Event Viewer để xem, hoặc chạy lệnh gợi ý để đếm bằng PowerShell."),
            "command": f'Get-WinEvent -Path "{f["path"]}" -Oldest | Group-Object Id | '
                       f'Sort-Object Count -Descending | Format-Table Count,Name',
            "questions": build_questions(f),
        })
        added += 1

    json.dump(data, open(MISSIONS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    tot_q = sum(len(m["questions"]) for m in ms)
    deep = sum(1 for m in ms if m.get("kind") != "drill")
    print(f"added {added} drill missions -> {len(ms)} missions ({deep} phân tích + {len(ms) - deep} drill), {tot_q} questions")


if __name__ == "__main__":
    main()
