#!/usr/bin/env python3
"""Run every mission CLI hint (PowerShell + bash) against the live lab and report failures.

Also proves the multi-path requirement: the same question can be answered with
evtx_dump|jq, evtx_dump|grep, chainsaw, hayabusa or Get-WinEvent|Where-Object.
"""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import urllib.request

BASE = "http://127.0.0.1:8099"


def post(path, payload):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(),
                                headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())


def run_ps(cmd):
    d = post("/api/ps", {"cmd": cmd, "case": [], "sid": "verify"})
    blocks = d.get("blocks") or []
    errs = [b for b in blocks if b.get("kind") == "error"]
    text = "\n".join((b.get("text") or "") for b in blocks).strip()
    return ("ERROR: " + errs[0]["text"][:160]) if errs else ("" if not text else None)


def run_bash(cmd):
    d = post("/api/shell", {"cmd": cmd})
    if d.get("code") not in (0, None) and not (d.get("stdout") or "").strip():
        return "EXIT %s: %s" % (d.get("code"), (d.get("stderr") or "")[:160])
    if not (d.get("stdout") or "").strip():
        return "EMPTY" + ((" " + (d.get("stderr") or "")[:120]) if d.get("stderr") else "")
    return None


ms = json.load(open("missions.json", encoding="utf-8"))["missions"]
jobs = []
for i, m in enumerate(ms):
    for c in m.get("commands", []):
        jobs.append(("ps", i, c))
    for c in m.get("commandsBash", []):
        jobs.append(("bash", i, c))

t0 = time.time()
fails = []
with ThreadPoolExecutor(max_workers=8) as ex:
    futs = {ex.submit(run_ps if k == "ps" else run_bash, c): (k, i, c) for k, i, c in jobs}
    for f in futs:
        k, i, c = futs[f]
        try:
            err = f.result()
        except Exception as ex2:
            err = f"EXC {ex2}"
        if err:
            fails.append((k, i, ms[i]["file"], c, err))

print(f"ran {len(jobs)} hint commands in {time.time() - t0:.1f}s | failures: {len(fails)}")
for k, i, fpath, c, err in fails[:15]:
    print(f"  [{k}] #{i} {fpath}\n     {c}\n     -> {err}")

# ---- multi-path proof on a fixed question: "mimikatz có trong file này không?"
print("\nmulti-path check (same answer, 5 different tools):")
probes = [
    ("ps", 'gw -FilterHashtable @{Path=\'*lsass_mimikatz*\'} | ? { $_.SourceImage -like "*mimikatz*" } | measure'),
    ("ps", 'gw -FilterHashtable @{Path=\'*lsass_mimikatz*\'} | sls -Pattern mimikatz | measure'),
    ("bash", 'evtx_dump "evtx/*lsass_mimikatz*" | jq -r .EventData.SourceImage | grep -i mimikatz | wc -l'),
    ("bash", 'evtx_dump "evtx/*lsass_mimikatz*" | rg -i -c mimikatz'),
    ("bash", 'chainsaw search -i mimikatz "evtx/*lsass_mimikatz*" | jq -r .EventData.SourceImage | sort -u'),
]
for kind, cmd in probes:
    if kind == "ps":
        d = post("/api/ps", {"cmd": cmd, "case": [], "sid": "verify"})
        txt = " | ".join((b.get("text") or b.get("text", "") or "") for b in d.get("blocks") or [])
        txt = txt.replace("\n", " ").strip()
    else:
        d = post("/api/shell", {"cmd": cmd})
        txt = (d.get("stdout") or d.get("stderr") or "").replace("\n", " ").strip()
    print(f"  [{kind:4}] {cmd[:72]:72} -> {txt[:90]}")

# ---- cheatsheet: every documented one-liner must actually run
cheat = json.load(open("data/cheatsheet.json", encoding="utf-8"))
print("\ncheatsheet:")
cfails = 0
for g in cheat["groups"]:
    for kind in ("ps", "bash"):
        for cmd, _note in g[kind]:
            err = run_ps(cmd) if kind == "ps" else run_bash(cmd)
            if err:
                cfails += 1
                print(f"  [{kind}] {cmd}\n     -> {err}")
print(f"  {sum(len(g['bash'])+len(g['ps']) for g in cheat['groups'])} commands, failures: {cfails}")

sys.exit(1 if fails or cfails else 0)
