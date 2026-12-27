#!/usr/bin/env python3
"""Regenerate every mission's CLI hints: 3 PowerShell + 3 bash commands, all pipeline-shaped.

PowerShell  : Get-WinEvent -FilterHashtable @{Path=…} + Where-Object/Group-Object/… aliases
bash        : evtx_dump (JSONL) / chainsaw / hayabusa piped into jq / grep|rg / sort|uniq -c / wc -l

The same question therefore has several valid solution paths — answers are graded on the
*value*, not on how you got it.
"""
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from server.store import STORE  # noqa: E402

MISSIONS = os.path.join(BASE, "missions.json")


def rx_of(glob):
    return re.compile("^" + ".*".join(re.escape(p) for p in glob.split("*")) + "$", re.I)


def matches(glob):
    rx = rx_of(glob)
    return [f["path"] for f in STORE.files if rx.match(f["path"])]


def best_glob(path):
    name = os.path.basename(path)
    stem = name[:-5] if name.lower().endswith(".evtx") else name
    for cand in (stem, stem[:28], stem[:22], stem[:16], stem[:12]):
        g = f"*{cand}*"
        if matches(g) == [path]:
            return g
    folder = path.split("/")[0]
    for cand in (stem[:10], stem[:7]):
        g = f"{folder}/*{cand}*"
        if matches(g) == [path]:
            return g
    return path


def main():
    data = json.load(open(MISSIONS, encoding="utf-8"))
    ms = data["missions"]
    ambiguous = []
    for m in ms:
        path = m["file"]
        g = best_glob(path)
        if matches(g) != [path]:
            ambiguous.append(path)
        ids = STORE.by_path[path]["eventIds"]
        main_id = max(ids.items(), key=lambda kv: kv[1])[0] if ids else None
        bg = "evtx/" + g
        kind = m.get("kind", "drill")

        ps = [f"gw -FilterHashtable @{{Path='{g}'}} | group Id | sort Count -desc | ft Count,Name"]
        if kind == "drill":
            ps.append(f"gw -FilterHashtable @{{Path='{g}'}} | measure")
            ps.append(f"gw -FilterHashtable @{{Path='{g}'}} | select -First 1 | fl")
        else:
            if main_id is not None:
                ps.append(f"gw -FilterHashtable @{{Path='{g}'; Id={main_id}}} | select -First 3 | fl")
            ps.append(f"gw -FilterHashtable @{{Path='{g}'}} | ? {{ $_.Message }} | select -First 1 | fl")

        bash = [f'evtx_dump "{bg}" | jq -r .EventID | sort -n | uniq -c | sort -rn',
                f'evtx_dump "{bg}" | wc -l']
        if kind == "drill":
            bash.append(f'evtx_dump "{bg}" | jq -r ".EventData // {{}} | keys[]" | sort -u | head -20')
        else:
            bash.append(f'chainsaw hunt "{bg}"')

        m["commands"] = ps
        m["commandsBash"] = bash
        m["command"] = ps[0]

    json.dump(data, open(MISSIONS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"rewrote CLI hints for {len(ms)} missions; ambiguous globs: {len(ambiguous)}")
    for a in ambiguous:
        print("  !", a)
    print("sample PS:", ms[6]["commands"])
    print("sample bash:", ms[6]["commandsBash"])


if __name__ == "__main__":
    main()
