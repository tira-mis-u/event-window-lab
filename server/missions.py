"""Mission content + answer checking (answers never leave the server unless asked)."""
import json
import os
import re
import unicodedata

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PATH = os.path.join(BASE, "missions.json")

with open(PATH, encoding="utf-8") as f:
    MISSIONS = json.load(f)["missions"]


def norm(s):
    s = unicodedata.normalize("NFD", str(s))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    s = s.lower()
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " " + s.strip() + " "


def _match_token(opt, text):
    n = norm(opt).strip()
    if not n:
        return False
    if re.fullmatch(r"\d+", n):
        return f" {int(n)} " in text
    if re.fullmatch(r"0x[0-9a-f]+", n):
        return n in text or n[2:] in text or f" {int(n, 16)} " in text
    return n in text


def _match_group(group, text):
    return any(_match_token(o, text) for o in group.split("|"))


def _pick(mi, qi):
    """Lấy đúng bài và đúng câu hỏi, sai số thì báo bằng câu tiếng Việt chứ không để Python ném lỗi."""
    try:
        m = MISSIONS[int(mi)]
    except (IndexError, TypeError, ValueError):
        raise ValueError("Không có bài nào mang số này.")
    try:
        q = m["questions"][int(qi)]
    except (IndexError, TypeError, ValueError):
        raise ValueError("Bài này không có câu hỏi mang số đó.")
    return m, q


def check(mi, qi, raw):
    m, q = _pick(mi, qi)
    raw = (raw or "").strip()
    if q.get("type") == "open":
        ok = len(raw) >= 12
        return {
            "correct": ok,
            "open": True,
            "feedback": ("Đã ghi nhận câu trả lời. Bạn đối chiếu với đáp án mẫu bên dưới rồi tự đánh giá, vì đây là câu hỏi mở."
                         if ok else "Câu hỏi mở: hãy viết ít nhất một câu (≥ 12 ký tự) rồi bấm Kiểm tra."),
            "answer": q.get("answer", ""),
        }
    text = norm(raw)
    if not text.strip():
        return {"correct": False, "feedback": "Chưa nhập gì.", "missing": []}
    drill = m.get("kind") == "drill"
    alts = q.get("accept") or []
    for alt in alts:
        if all(_match_group(grp, text) for grp in alt):
            return {"correct": True, "feedback": "Chính xác!", "answer": q.get("answer", "")}
    # closest alternative -> what is missing
    best, best_missing = None, None
    for alt in alts:
        miss = [grp for grp in alt if not _match_group(grp, text)]
        if best_missing is None or len(miss) < len(best_missing):
            best, best_missing = alt, miss
    if drill:
        return {"correct": False,
                "feedback": "Chưa khớp. Mở file trong Event Viewer hoặc chạy lệnh gợi ý rồi đếm lại số liệu."}
    hint = ""
    if best_missing:
        hint = "Còn thiếu: " + ", ".join(g.split("|")[0] for g in best_missing)
    return {"correct": False, "feedback": ("Chưa khớp. " + hint) if hint else "Chưa khớp.", "missing": best_missing or []}


def public():
    """Mission list with answers/accept stripped out."""
    out = []
    for i, m in enumerate(MISSIONS):
        out.append({
            "id": i,
            "title": m["title"],
            "tactic": m.get("tactic", ""),
            "kind": m.get("kind", "deep"),
            "file": m["file"],
            "hint": m.get("hint", ""),
            "command": m.get("command", ""),
            "commands": m.get("commands") or ([m["command"]] if m.get("command") else []),
            "commandsBash": m.get("commandsBash") or [],
            "questions": [
                {"id": j, "q": q["q"], "place": q.get("place", ""), "type": q.get("type", "exact")}
                for j, q in enumerate(m["questions"])
            ],
        })
    return {"missions": out}


def reveal(mi, qi):
    m, q = _pick(mi, qi)
    return {"answer": q.get("answer", ""), "accept": q.get("accept", [])}
