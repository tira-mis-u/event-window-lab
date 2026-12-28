#!/usr/bin/env python3
"""Làm sạch dấu câu trong phần chữ của dữ liệu bài học.

Chỉ đụng vào chữ hiển thị (câu hỏi, đáp án mẫu, ghi chú), không đụng vào lệnh,
đường dẫn hay danh sách đáp án dùng để chấm.

    python3 tools/humanize_text.py --check
    python3 tools/humanize_text.py --write
"""
import json
import re
import sys

# key chứa lệnh / đường dẫn / đáp án chấm điểm: giữ nguyên từng ký tự
KEEP = {'command', 'commands', 'commandsBash', 'cmd', 'file', 'path', 'accept',
        'tactic_file', 'sha256', 'formula', 'id'}

DASH = '\u2014'      # em dash
ARROW = '\u2192'     # mũi tên


def tidy(s: str) -> str:
    if DASH not in s and ARROW not in s:
        return s
    # " — " hoặc " – " dài: đổi thành dấu phẩy, hoặc chấm nếu vế sau là câu mới
    out = []
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == ARROW:
            # bỏ luôn khoảng trắng hai bên nếu có
            while out and out[-1] == ' ':
                out.pop()
            out.append(', ')
            i += 1
            while i < len(s) and s[i] == ' ':
                i += 1
            continue
        if ch == DASH:
            while out and out[-1] == ' ':
                out.pop()
            j = i + 1
            while j < len(s) and s[j] == ' ':
                j += 1
            nxt = s[j] if j < len(s) else ''
            if nxt and nxt.isupper():
                out.append('. ')
                i = j
            else:
                out.append(', ')
                i = j
            continue
        out.append(ch)
        i += 1
    s2 = ''.join(out)
    s2 = re.sub(r'[ \t]{2,}', ' ', s2)
    s2 = re.sub(r',\s*,', ',', s2)
    return s2


def walk(o, key=''):
    if isinstance(o, dict):
        return {k: (v if k in KEEP else walk(v, k)) for k, v in o.items()}
    if isinstance(o, list):
        return [walk(v, key) for v in o]
    if isinstance(o, str) and key not in KEEP:
        return tidy(o)
    return o


def count(o):
    if isinstance(o, dict):
        return sum(count(v) for k, v in o.items() if k not in KEEP)
    if isinstance(o, list):
        return sum(count(v) for v in o)
    if isinstance(o, str):
        return o.count(DASH) + o.count(ARROW)
    return 0


def main():
    write = '--write' in sys.argv
    total = 0
    for path in ('missions.json', 'data/ctf.json'):
        raw = open(path, encoding='utf-8').read()
        data = json.loads(raw)
        before = count(data)
        if not before:
            print(f'{path}: sạch')
            continue
        if write:
            out = walk(data)
            open(path, 'w', encoding='utf-8').write(
                json.dumps(out, ensure_ascii=False, indent=1) + '\n')
            left = count(json.loads(open(path, encoding='utf-8').read()))
            print(f'{path}: sửa {before - left} chỗ, còn {left}')
        else:
            print(f'{path}: {before} chỗ cần sửa')
        total += before
    return 0 if not write or total else 0


if __name__ == '__main__':
    sys.exit(main())
