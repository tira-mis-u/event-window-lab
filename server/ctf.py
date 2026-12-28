"""Bộ bài "CTF — ghép flag": 231 case, mỗi case nhiều câu hỏi *thành phần*.

Dữ liệu do `tools/gen_ctf.py` sinh từ dataset thật (không bịa). Trả lời từng thành phần
(tài khoản, IP, Event ID, tiến trình…) rồi ghép lại thành flag — đúng kiểu đề CTF/DFIR.

Như missions: đáp án KHÔNG gửi xuống browser. Chỉ khi gọi /api/ctf/check hoặc
/api/ctf/reveal mới trả về nội dung giải thích.
"""
import json
import os

from .missions import _match_group, norm   # dùng lại đúng bộ chấm của missions

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(BASE, "data", "ctf.json")

with open(PATH, encoding="utf-8") as fh:
    CASES = json.load(fh)["cases"]

BY_ID = {c["id"]: c for c in CASES}


def public():
    """Bản gửi xuống UI: chỉ câu hỏi, KHÔNG kèm accept / answer / flag."""
    out = []
    for c in CASES:
        out.append({
            "id": c["id"],
            "title": c["title"],
            "file": c["file"],
            "folder": c["folder"],
            "count": c["count"],
            "formula": c["formula"],
            "nSteps": len(c["steps"]),
            "hint": c.get("hint", ""),
            "commands": c.get("commands", []),
            "commandsBash": c.get("commandsBash", []),
            "steps": [{"q": s["q"], "place": s.get("place", ""), "type": s.get("type") or "short"}
                      for s in c["steps"]],
        })
    n_q = sum(len(c["steps"]) for c in CASES)
    return {"cases": out, "stats": {"cases": len(CASES), "questions": n_q}}


def _case(cid):
    try:
        c = BY_ID.get(int(cid))
    except (TypeError, ValueError):
        c = None
    if not c:
        raise ValueError("Không có vụ nào mang số này.")
    return c


def _step(c, si):
    try:
        return c["steps"][int(si)]
    except (IndexError, TypeError, ValueError):
        raise ValueError("Vụ này không có câu hỏi mang số đó.")


def check(cid, si, raw):
    c = _case(cid)
    s = _step(c, si)
    raw = (raw or "").strip()
    if s.get("type") == "open":
        ok = len(raw) >= 10
        return {"correct": ok, "open": True, "answer": s.get("answer", ""),
                "feedback": ("Đã ghi nhận. Bạn đối chiếu với command line mẫu bên dưới rồi tự chấm câu này."
                             if ok else "Viết ít nhất 10 ký tự rồi bấm Kiểm tra.")}
    text = norm(raw)
    if not text.strip():
        return {"correct": False, "feedback": "Chưa nhập gì."}
    grp = s["accept"][0]
    if all(_match_group(g, text) for g in grp):
        return {"correct": True, "feedback": "Chính xác.", "answer": s.get("answer", "")}
    return {"correct": False,
            "feedback": "Chưa khớp. Đọc lại event trong file hoặc chạy lệnh gợi ý rồi thử lại, "
                        "chú ý đúng thành phần được hỏi (tài khoản / tiến trình / ID…)."}


def reveal(cid, si):
    c = _case(cid)
    s = _step(c, si)
    return {"answer": s.get("answer", ""), "type": s.get("type") or "short"}


def flag(cid, answers=None):
    """Trả flag, nhưng chỉ khi đáp án của mọi thành phần đều đúng.

    Server không giữ phiên nên client gửi kèm danh sách đáp án đã nhập; server chấm lại
    từng câu bằng đúng bộ so khớp của /api/ctf/check. Nhờ vậy gọi thẳng API với mỗi id
    không lấy được flag, và đáp án vẫn không nằm trong dữ liệu gửi xuống browser.
    """
    c = _case(cid)
    steps = c["steps"]
    got = answers if isinstance(answers, list) else []
    if len(got) < len(steps):
        raise ValueError("Chưa trả lời đủ các thành phần nên flag còn khoá.")
    for i, s in enumerate(steps):
        text = norm(str(got[i] if got[i] is not None else ""))
        if not text.strip():
            raise ValueError(f"Thành phần {i + 1} còn trống.")
        if s.get("type") == "open":
            if len(text) < 10:
                raise ValueError(f"Thành phần {i + 1} chưa viết đủ câu trả lời.")
            continue
        grp = (s.get("accept") or [[]])[0]
        if not grp or not all(_match_group(g, text) for g in grp):
            raise ValueError(f"Thành phần {i + 1} chưa đúng.")
    return {"flag": c["flag"], "formula": c["formula"], "parts": c["flagParts"]}
