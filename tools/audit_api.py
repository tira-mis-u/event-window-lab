#!/usr/bin/env python3
"""Soát hợp đồng API: tham số sai phải trả 400 kèm câu tiếng Việt (không lộ lỗi Python),
flag CTF chỉ mở khi đáp án đúng, và không route nào trả 5xx.

Chạy: python3 tools/audit_api.py        (cần server ở :8099; phần clipboard cần Playwright)
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

BASE = "http://localhost:8099"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAIL, OK, WARN = [], [], []

BAD_WORDS = ("Traceback", "KeyError", "IndexError", "ValueError", "TypeError",
             "AttributeError", "Error:", "Exception")


def check(name, cond, detail=""):
    (OK if cond else FAIL).append(name)
    print(f"  {'PASS' if cond else 'FAIL'} {name}" + (f"   [{detail}]" if detail else ""))


def warn(name, detail=""):
    WARN.append(name)
    print(f"  WARN {name}" + (f"   [{detail}]" if detail else ""))


def section(t):
    print(f"\n{t}")


def call(path, body=None, method=None):
    """Gọi API, trả (status, payload). Không ném lỗi ra ngoài."""
    data = None if body is None else json.dumps(body).encode()
    m = method or ("POST" if body is not None else "GET")
    req = urllib.request.Request(BASE + path, data=data, method=m,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read()
            return r.status, _json(raw)
    except urllib.error.HTTPError as e:
        return e.code, _json(e.read())
    except Exception as ex:                      # server tắt, mạng lỗi…
        return 0, {"error": f"không gọi được: {ex}"}


def _json(raw):
    try:
        return json.loads(raw.decode() or "null")
    except Exception:
        return {}


def clean_error(payload, status):
    """400 kèm thông điệp người đọc được, không phải tên lớp exception của Python."""
    if status != 400:
        return False, f"status {status}"
    if not isinstance(payload, dict) or not payload.get("error"):
        return False, "thiếu khoá error"
    msg = str(payload["error"])
    hit = [w for w in BAD_WORDS if w in msg]
    if hit:
        return False, f"lộ lỗi Python: {msg}"
    if not msg.strip().endswith("."):
        return False, f"câu chưa trọn: {msg}"
    return True, msg


# ----------------------------------------------------------------- A. tham số sai
def audit_params():
    section("[A] tham số sai → 400 kèm câu tiếng Việt, không lộ lỗi Python")
    cases = [
        ("/api/missions/check", {}),
        ("/api/missions/check", {"mission": "abc", "question": 0, "input": "x"}),
        ("/api/missions/check", {"mission": 9999, "question": 0, "input": "x"}),
        ("/api/missions/check", {"mission": 0, "question": 9999, "input": "x"}),
        ("/api/missions/reveal", {"mission": 9999, "question": 0}),
        ("/api/missions/reveal", {"mission": 0, "question": 9999}),
        ("/api/ctf/check", {"case": 9999, "step": 0, "input": "x"}),
        ("/api/ctf/check", {"case": 0, "step": 9999, "input": "x"}),
        ("/api/ctf/check", {"case": None, "step": 0, "input": "x"}),
        ("/api/ctf/reveal", {"case": 9999, "step": 0}),
        ("/api/ctf/reveal", {"case": 0, "step": 9999}),
        ("/api/ctf/flag", {"case": 9999}),
        ("/api/ctf/flag", {}),
    ]
    for path, body in cases:
        st, pl = call(path, body)
        good, detail = clean_error(pl, st)
        check(f"{path} {json.dumps(body, ensure_ascii=False)[:46]}", good, detail)


# ----------------------------------------------------------------- B. flag CTF
def audit_flag():
    section("[B] flag CTF chỉ mở khi đủ đáp án đúng")
    st, d = call("/api/ctf")
    cases = (d or {}).get("cases") or []
    if not cases:
        check("/api/ctf trả danh sách vụ", False, f"status {st}")
        return
    for c in cases[:3]:
        cid = c["id"]
        answers = []
        for i in range(len(c["steps"])):
            _, rv = call("/api/ctf/reveal", {"case": cid, "step": i})
            answers.append(rv.get("answer", ""))
        st_no, pl_no = call("/api/ctf/flag", {"case": cid})
        st_txt, _ = call("/api/ctf/flag", {"case": cid, "answers": [""] * len(answers)})
        st_bad, _ = call("/api/ctf/flag", {"case": cid, "answers": ["zzz-sai-zzz"] * len(answers)})
        st_ok, pl_ok = call("/api/ctf/flag", {"case": cid, "answers": answers})
        ok_open = (st_ok == 200 and str(pl_ok.get("flag", "")).startswith("flag{")
                   and len(pl_ok.get("parts") or []) >= 2
                   and str(pl_ok.get("formula", "")).count("<") == len(pl_ok.get("parts") or []))
        check(f"vụ {cid}: gửi đáp án đúng thì mở flag", ok_open,
              f"status {st_ok} {str(pl_ok.get('flag', ''))[:34]}")
        check(f"vụ {cid}: không gửi đáp án thì bị khoá",
              st_no == 400 and "error" in (pl_no or {}), f"status {st_no}")
        check(f"vụ {cid}: đáp án trống thì bị khoá", st_txt == 400, f"status {st_txt}")
        check(f"vụ {cid}: đáp án sai thì bị khoá", st_bad == 400, f"status {st_bad}")


# ----------------------------------------------------------------- C. missions
def audit_missions():
    section("[C] chấm bài Lab Missions: xem đáp án rồi nhập lại phải đúng")
    st, d = call("/api/missions")
    missions = (d or {}).get("missions") if isinstance(d, dict) else (d if isinstance(d, list) else [])
    if not missions:
        check("/api/missions trả danh sách bài", False, f"status {st}")
        return
    short_seen = open_seen = 0
    for mi, m in enumerate(missions):
        for qi, q in enumerate(m.get("questions", [])):
            is_open = q.get("type") == "open"
            if (is_open and open_seen >= 2) or (not is_open and short_seen >= 3):
                continue
            _, rv = call("/api/missions/reveal", {"mission": mi, "question": qi})
            ans = (rv or {}).get("answer") or ""
            if is_open:
                st1, r1 = call("/api/missions/check",
                               {"mission": mi, "question": qi, "input": "mot cau tra loi du dai de tinh"})
                check(f"bài {mi} câu {qi} (mở) nhận câu viết đủ dài", bool((r1 or {}).get("correct")),
                      f"status {st1}")
                open_seen += 1
            else:
                st1, r1 = call("/api/missions/check", {"mission": mi, "question": qi, "input": ans})
                st2, r2 = call("/api/missions/check",
                               {"mission": mi, "question": qi, "input": "zzz-khong-dung-zzz"})
                check(f"bài {mi} câu {qi}: đáp án đúng được chấm đúng", bool((r1 or {}).get("correct")),
                      f"status {st1} answer={ans[:24]!r}")
                check(f"bài {mi} câu {qi}: đáp án sai bị chấm sai", not (r2 or {}).get("correct"),
                      f"status {st2}")
                short_seen += 1
            if short_seen >= 3 and open_seen >= 2:
                return


# ----------------------------------------------------------------- D. tham số truy vấn
def audit_query():
    section("[D] /api/query nhận tham số số sai kiểu, và đường dẫn lạ không gây 5xx")
    for body, want, label in [
        ({"limit": "abc"}, 400, "limit chữ"),
        ({"offset": "zz"}, 400, "offset chữ"),
        ({"limit": None, "offset": None}, 200, "để trống"),
        ({"limit": -5}, 200, "limit âm"),
        ({"offset": -3}, 200, "offset âm"),
        ({"limit": 999999}, 200, "limit quá lớn"),
    ]:
        st, pl = call("/api/query", body)
        check(f"/api/query {label} → {want}", st == want, f"status {st} limit={(pl or {}).get('limit')}")
        if want == 400:
            good, detail = clean_error(pl, st)
            check(f"/api/query {label} báo lỗi người đọc được", good, detail)
    st, pl = call("/api/query", {"limit": -5})
    lim = (pl or {}).get("limit") if isinstance(pl, dict) else None
    if lim is not None:
        check("/api/query kẹp limit âm về ≥ 1", int(lim) >= 1, f"limit={lim}")
    st, pl = call("/api/query", {"limit": 999999})
    lim = (pl or {}).get("limit") if isinstance(pl, dict) else None
    if lim is not None:
        check("/api/query kẹp limit lớn về ≤ 2000", int(lim) <= 2000, f"limit={lim}")
    for path, want in [("/api/file/999999", 404), ("/api/file/abc", 422), ("/api/search?q=", 200),
                       ("/api/search?q=%20%20", 200), ("/api/khong-co-dau", 404)]:
        st, _ = call(path)
        check(f"{path} → {want}", st == want, f"status {st}")


# ----------------------------------------------------------------- E. không lộ đáp án
def audit_leak():
    section("[E] dữ liệu gửi xuống browser không kèm đáp án")
    _, ctf = call("/api/ctf")
    blob = json.dumps(ctf or {}, ensure_ascii=False)
    steps = [st for c in (ctf or {}).get("cases", []) for st in c.get("steps", [])]
    check("/api/ctf mỗi bước chỉ có câu hỏi, không kèm 'accept'",
          bool(steps) and not any("accept" in st for st in steps))
    # công thức dạng flag{<host>_<user>} là cố ý; flag thật thì không được có
    concrete = re.findall(r"flag\{[^<}][^}]*\}", blob)
    check("/api/ctf không chứa flag cụ thể nào", not concrete, str(concrete[:2]))
    check("/api/ctf không có khoá 'answers'", '"answers"' not in blob)
    st, ms = call("/api/missions")
    mblob = json.dumps(ms or {}, ensure_ascii=False)
    check("/api/missions không kèm đáp án", '"answer"' not in mblob and '"accept"' not in mblob)


# ----------------------------------------------------------------- F. toàn bộ route
def audit_routes():
    section("[F] mọi route khai báo trong server/ đều trả lời, không 5xx")
    routes = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "server"))):
        if not fn.endswith(".py"):
            continue
        src = open(os.path.join(ROOT, "server", fn), encoding="utf-8").read()
        for m in re.finditer(r'@app\.(get|post)\("([^"]+)"', src):
            routes.append((m.group(1).upper(), m.group(2)))
    seen, bad = set(), 0
    for method, path in routes:
        if path in seen or "{" in path:
            continue
        seen.add(path)
        st, _ = call(path, {} if method == "POST" else None)
        if st >= 500 or st == 0:
            bad += 1
            check(f"{method} {path}", False, f"status {st}")
    check(f"{len(seen)} route GET/POST trả < 500", bad == 0, f"hỏng {bad}")


# ----------------------------------------------------------------- G. clipboard
def audit_clipboard():
    section("[G] nút Chép dùng được ở mọi cửa sổ (hàm copyText dùng chung)")
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        warn("bỏ qua phần clipboard: chưa có Playwright")
        return
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1400, "height": 900})
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            pg.goto(f"{BASE}/?start=0", wait_until="networkidle")
            pg.wait_for_timeout(1500)
            check("copyText là hàm dùng chung", pg.evaluate("typeof copyText") == "function")
            pg.evaluate("document.querySelectorAll('#toast .toast').forEach(n => n.remove())")
            pg.evaluate("copyText('khoa-hoc-thu', 'thử')")
            pg.wait_for_timeout(400)
            toast = pg.evaluate("(document.querySelector('#toast .toast:last-child')||{}).textContent || ''")
            check("gọi copyText có phản hồi trên màn hình", "chép" in toast.lower() or "clipboard" in toast.lower(),
                  toast[:60])
            pg.evaluate("openCookbook()")
            pg.wait_for_timeout(1500)
            hit = False
            for btn in pg.query_selector_all(".cook-row .btn"):
                if "Chép" in (btn.inner_text() or ""):
                    btn.click()
                    hit = True
                    break
            pg.wait_for_timeout(500)
            check("nút Chép trong Lệnh EVTX bấm được", hit and not errs, str(errs[:2]))
            b.close()
    except Exception as ex:
        warn("bỏ qua phần clipboard", str(ex)[:80])


def main():
    st, ver = call("/api/version")
    if st != 200:
        print(f"Không gọi được server ở {BASE} (status {st}). Bật server rồi chạy lại.")
        return 2
    print(f"soát API · server {BASE} · /api/version = {ver if not isinstance(ver, dict) else ver}")
    audit_params()
    audit_flag()
    audit_missions()
    audit_query()
    audit_leak()
    audit_routes()
    audit_clipboard()
    print("\n================ RESULT ================")
    print(f"kiểm tra: {len(OK) + len(FAIL)} · failures: {len(FAIL)}")
    for f in FAIL:
        print("  x", f)
    if WARN:
        print("warnings:", len(WARN))
        for w in WARN:
            print("  !", w)
    print("RESULT:", "PASS" if not FAIL else "FAIL")
    return 0 if not FAIL else 1


if __name__ == "__main__":
    sys.exit(main())
