#!/usr/bin/env python3
"""Parse all EVTX files in the lab into compact JSON + index metadata."""
import json, os, re, hashlib, sys, collections
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from server.messages import norm_eventdata  # single source of truth for EventData shape
from evtx import PyEvtxParser

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../lab
ROOT = os.environ.get("LAB_REPO") or os.path.join(HERE, "evtx-repo")
OUT = os.environ.get("LAB_DATA") or os.path.join(HERE, "data")
FILES_OUT = os.path.join(OUT, "files")
os.makedirs(FILES_OUT, exist_ok=True)

LEVEL_MAP = {1: "Critical", 2: "Error", 3: "Warning", 4: "Information", 5: "Verbose", 0: "Information"}

def slugify(s):
    s = re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()
    return s[:60]

def attrs(x):
    if isinstance(x, dict):
        return x.get("#attributes", {})
    return {}

def main():
    paths = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        if ".git" in dirpath:
            continue
        for fn in sorted(filenames):
            if fn.lower().endswith(".evtx"):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, ROOT)
                paths.append((rel, full))
    paths.sort()

    index = []
    total_events = 0
    for i, (rel, full) in enumerate(paths):
        folder = rel.split(os.sep)[0] if os.sep in rel else "(root)"
        name = os.path.basename(rel)
        size = os.path.getsize(full)
        sha256 = hashlib.sha256(open(full, "rb").read()).hexdigest()
        md5 = hashlib.md5(open(full, "rb").read()).hexdigest()
        events = []
        err = None
        try:
            parser = PyEvtxParser(full)
            for rec in parser.records_json():
                try:
                    ev = json.loads(rec["data"])
                except Exception:
                    continue
                e = ev.get("Event", {})
                sysd = e.get("System", {}) or {}
                eventdata = e.get("EventData", {}) or {}
                if isinstance(eventdata, list):
                    eventdata = {"Data": eventdata}
                # normalise EventData: drop #attributes, keep values as strings
                clean = {}
                for k, v in eventdata.items():
                    if k == "#attributes":
                        continue
                    if isinstance(v, dict):
                        v = v.get("#attributes", {}).get("Name") or json.dumps(v, ensure_ascii=False)
                    clean[k] = "" if v is None else str(v)
                if "Data" in clean and len(clean) <= 3:  # unnamed <Data> array
                    clean = {"Data": clean["Data"]}
                clean = norm_eventdata(clean)  # -> Data, Data2, ... (never raw JSON strings)
                prov = sysd.get("Provider") or {}
                pname = attrs(prov).get("Name") or attrs(prov).get("EventSourceName") or ""
                t = attrs(sysd.get("TimeCreated")).get("SystemTime", "")
                eid = sysd.get("EventID")
                if isinstance(eid, dict):
                    eid = eid.get("#text") or attrs(eid).get("Qualifiers")
                try:
                    eid = int(eid)
                except Exception:
                    eid = -1
                lvl = sysd.get("Level")
                try:
                    lvl = int(lvl)
                except Exception:
                    lvl = 4
                task = sysd.get("Task")
                try:
                    task = int(task)
                except Exception:
                    task = 0
                kw = sysd.get("Keywords") or ""
                if isinstance(kw, dict):
                    kw = kw.get("#text", "")
                events.append([
                    t, eid, lvl, pname, sysd.get("Channel") or "",
                    sysd.get("EventRecordID"), task, str(kw), clean,
                    attrs(sysd.get("Execution")).get("ProcessID"),
                    attrs(sysd.get("Execution")).get("ThreadID"),
                    attrs(sysd.get("Security")).get("UserID"),
                    sysd.get("Version"),
                    sysd.get("Computer") or "",
                ])
        except Exception as ex:
            err = f"{type(ex).__name__}: {ex}"

        total_events += len(events)
        chans = collections.Counter(e[4] for e in events)
        eids = collections.Counter(e[1] for e in events)
        comps = sorted({str(e[13]) for e in events if len(e) > 13 and e[13]})
        times = sorted([e[0] for e in events if e[0]])
        payload = {"id": i, "path": rel, "meta": [], "events": events}
        with open(os.path.join(FILES_OUT, f"{i}.json"), "w", encoding="utf-8") as f:
            json.dump({"events": events}, f, ensure_ascii=False, separators=(",", ":"))
        index.append({
            "id": i,
            "path": rel.replace(os.sep, "/"),
            "name": name,
            "folder": folder,
            "size": size,
            "sha256": sha256,
            "md5": md5,
            "count": len(events),
            "channels": {k: v for k, v in chans.most_common(24)},
            "eventIds": {str(k): v for k, v in eids.most_common(40)},
            "computers": comps[:6],
            "first": times[0] if times else "",
            "last": times[-1] if times else "",
            "error": err,
        })
        print(f"[{i:3d}] {rel}  events={len(events)} {('ERR ' + err) if err else ''}", flush=True)

    # aggregate stats
    stats = {
        "files": len(index),
        "events": total_events,
        "folders": dict(collections.Counter(x["folder"] for x in index)),
        "channels": dict(collections.Counter({c: 1 for x in index for c in x["channels"]}).most_common()),
    }
    chans = collections.Counter()
    for x in index:
        for c, n in x["channels"].items():
            chans[c] += n
    stats["channels"] = dict(chans.most_common())
    with open(os.path.join(OUT, "index.json"), "w", encoding="utf-8") as f:
        json.dump({"stats": stats, "files": index}, f, ensure_ascii=False, separators=(",", ":"))
    print("TOTAL", len(index), "files,", total_events, "events")

if __name__ == "__main__":
    main()
