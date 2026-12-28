#!/usr/bin/env python3
"""Soát chữ hiển thị trong app và trong tài liệu.

Luật cứng (phải bằng 0):
  - gạch ngang dài U+2014, gạch ngang vừa U+2013, mũi tên U+2192, số khoanh ①..⑳
  - dấu " -- " dùng thay gạch ngang

Dấu hiệu mềm (chỉ báo, ngưỡng thấp): những cụm mà hai bộ luật tiếng Việt
(anhnx000/viet-nhu-nguoi và longhang2004/vietnamese-humanizer) đều xếp vào
nhóm văn theo khuôn: "dưới đây là", "hãy cùng tìm hiểu", "điều quan trọng là",
"không chỉ ... mà còn", "bức tranh", "hành trình", "nâng tầm", "tóm lại"...

Chạy: python3 tools/audit_text.py            (dùng bản dump sẵn trong tools/textdump)
      python3 tools/audit_text.py --dump     (dump lại rồi soát)
Mã thoát 1 nếu có lỗi cứng hoặc quá nhiều dấu hiệu mềm.
"""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DUMP = os.path.join(HERE, "textdump")

HARD = {
    "gạch ngang dài": "\u2014",
    "gạch ngang vừa": "\u2013",
    "mũi tên": "\u2192",
    "gạch ngang đôi": " -- ",
}
for i, ch in enumerate("①②③④⑤⑥⑦⑧⑨⑩"):
    HARD["số khoanh %d" % (i + 1)] = ch

SOFT = [
    r"dưới đây là", r"hãy cùng (tìm hiểu|khám phá)", r"điều quan trọng là",
    r"không chỉ[^.!?\n]{0,60}mà còn", r"không phải (là )?[^.!?\n]{0,50}mà (là|chính)",
    r"\bbức tranh\b", r"\bhành trình\b", r"\bnâng tầm\b", r"\bkhám phá\b",
    r"đáng chú ý là", r"\bbên cạnh đó\b", r"^\s*ngoài ra,", r"^\s*tóm lại",
    r"^\s*nhìn chung", r"\bchìa kh(oá|óa)\b", r"\bđồng hành\b", r"\bhệ sinh thái\b",
    r"giá trị cốt lõi", r"mang lại giá trị", r"góp phần", r"không thể phủ nhận",
    r"\bminh chứng\b", r"\bbước ngoặt\b", r"hơn bao giờ hết", r"\bđòn bẩy\b",
    r"\bbệ phóng\b", r"kiến tạo", r"lan toả|lan tỏa", r"\bvô vàn\b",
    r"một cách (hiệu quả|rõ ràng|nhanh chóng|đơn giản)", r"việc (thực hiện|sử dụng)",
    r"được (thực hiện|tiến hành) bởi", r"nhằm mục đích",
]

DOCS = ["README.md", "PLAN-ctf-evtx.md", "ARCHITECTURE-multi-domain.md"]
WORDS_PER_SOFT_FAIL = 120.0        # cho phép 1 dấu hiệu mềm mỗi 120 chữ


def words(text):
    return max(1, len(re.findall(r"\w+", text)))


def scan_text(text):
    hard, soft = [], []
    for name, ch in HARD.items():
        n = text.count(ch)
        if n:
            hard.append((name, n))
    for pat in SOFT:
        m = re.findall(pat, text, flags=re.I | re.M)
        if m:
            soft.append((pat, len(m)))
    return hard, soft


def targets():
    out = []
    if os.path.isdir(DUMP):
        for f in sorted(os.listdir(DUMP)):
            if f.endswith(".txt"):
                out.append(os.path.join(DUMP, f))
    for d in DOCS:
        p = os.path.join(ROOT, d)
        if os.path.exists(p):
            out.append(p)
    return out


def main():
    if "--dump" in sys.argv:
        subprocess.run([sys.executable, os.path.join(HERE, "dump_text.py")], check=False)
    total_words, total_soft, fails = 0, 0, []
    for path in targets():
        text = open(path, encoding="utf-8").read()
        if not text.strip():
            fails.append(f"{os.path.basename(path)}: rỗng, chưa dump được chữ")
            continue
        hard, soft = scan_text(text)
        w = words(text)
        total_words += w
        n_soft = sum(n for _, n in soft)
        total_soft += n_soft
        label = os.path.relpath(path, ROOT)
        if hard:
            fails.append(f"{label}: " + ", ".join(f"{k} x{v}" for k, v in hard))
        if n_soft and n_soft > w / WORDS_PER_SOFT_FAIL:
            fails.append(f"{label}: {n_soft} dấu hiệu mềm trong {w} chữ")
        elif n_soft:
            print(f"  ghi chú {label}: {n_soft} dấu hiệu mềm, dưới ngưỡng")
    print(f"\nsoát {len(targets())} tệp, {total_words} chữ, {total_soft} dấu hiệu mềm")
    if fails:
        print("\n--- lỗi ---")
        for f in fails:
            print("  " + f)
        print("\nRESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
