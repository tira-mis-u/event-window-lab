"""Tự kiểm bộ bài CTF: mọi đáp án được sinh ra phải tự chấm ĐÚNG, và flag phải khớp công thức.

Chạy: python3 tools/verify_ctf.py     (không cần bật server — dùng thẳng server/ctf.py)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from server import ctf  # noqa: E402


def main():
    fails = []
    n_steps = 0
    for c in ctf.CASES:
        cid = c["id"]
        for si, s in enumerate(c["steps"]):
            n_steps += 1
            if s.get("type") == "open":
                r = ctf.check(cid, si, "mot cau tra loi du dai de tinh la da viet")
                if not r.get("correct"):
                    fails.append(f"case {cid} step {si}: open question rejected")
                continue
            grp = s["accept"][0][0]
            for variant in grp.split("|"):
                r = ctf.check(cid, si, variant)
                if not r.get("correct"):
                    fails.append(f"case {cid} step {si}: variant {variant!r} not accepted")
                    break
            # một đáp án sai điển hình phải KHÔNG được chấp nhận
            bogus = ctf.check(cid, si, "zzz-khong-dung-zzz")
            if bogus.get("correct"):
                fails.append(f"case {cid} step {si}: bogus answer accepted")
        # flag chỉ mở khi đáp án đúng hết: gửi đáp án chuẩn thì phải mở được
        good = [s.get("answer", "") for s in c["steps"]]
        try:
            fl = ctf.flag(cid, good)
        except ValueError as ex:
            fails.append(f"case {cid}: flag refused correct answers ({ex})")
            continue
        # và gửi thiếu / sai thì phải bị khoá
        for label, bad in (("no answers", None), ("short", good[:-1]),
                           ("wrong", ["zzz-khong-dung-zzz"] * len(good))):
            try:
                ctf.flag(cid, bad)
                fails.append(f"case {cid}: flag opened with {label}")
            except ValueError:
                pass
        if len(fl["parts"]) < 2:
            fails.append(f"case {cid}: flag has {len(fl['parts'])} parts")
        if not fl["flag"].startswith("flag{") or not fl["flag"].endswith("}"):
            fails.append(f"case {cid}: flag format {fl['flag']}")
        if fl["formula"].count("<") != len(fl["parts"]):
            fails.append(f"case {cid}: formula/parts mismatch {fl['formula']} vs {fl['parts']}")
        pub = ctf.public()["cases"]
        leaked = [x for x in pub if "flag" in x or any("accept" in st for st in x["steps"])]
        if leaked:
            fails.append(f"public payload leaks answers for {len(leaked)} case(s)")
            break
    print(f"checked {len(ctf.CASES)} case · {n_steps} câu")
    print("failures:", len(fails))
    for f in fails[:12]:
        print("  ✗", f)
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
