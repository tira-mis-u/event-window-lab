#!/usr/bin/env python3
"""Sanity-check every mission question: sending its own `answer` back must score correct."""
import json, sys, urllib.request

BASE = "http://127.0.0.1:8099"
data = json.load(open("missions.json", encoding="utf-8"))
missions = data["missions"] if isinstance(data, dict) else data

def post(path, payload):
    req = urllib.request.Request(BASE + path, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode())

fails, checked, opens = [], 0, 0
for mi, m in enumerate(missions):
    for qi, q in enumerate(m["questions"]):
        if q.get("type") == "open":
            opens += 1
            continue
        ans = q.get("answer", "")
        # use the first line of the explanation as the submitted text when it is prose
        for cand in (ans, ans.split("\n")[0], ans.split(" — ")[0], ans.split(" (")[0]):
            d = post("/api/missions/check", {"mission": mi, "question": qi, "input": cand})
            checked += 1
            if d.get("correct"):
                break
        else:
            fails.append((mi, qi, m["title"], q["q"][:60], ans[:60], d.get("feedback")))

print(f"checked {checked} submissions over {len(missions)} missions, {opens} open questions")
print(f"failures: {len(fails)}")
for f in fails:
    print(" mi=%d q=%d | %s | Q: %s | A: %r | fb=%s" % f)
sys.exit(1 if fails else 0)
