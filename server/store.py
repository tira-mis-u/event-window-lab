"""Dataset access layer: index, events, messages, virtual file system for the shells."""
import json
import os
import re
import threading

from . import messages
from .tasks import task_category

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")
REPO = os.path.join(BASE, "evtx-repo")
WORK = os.path.join(BASE, "work")

LEVEL_NAMES = messages.LEVEL_NAMES


class Event(dict):
    """A single event. `Message` is rendered lazily so wide scans stay cheap."""
    __slots__ = ("_msgbuf",)

    def message(self):
        try:
            return self._msgbuf
        except AttributeError:
            pass
        data = self.get("data") or {}
        msg = messages.build(self.get("Id"), self.get("ProviderName"), self.get("LogName"), data, {})
        self._msgbuf = msg
        return msg

    def __contains__(self, k):
        if k in ("Message", "message"):
            return True
        return dict.__contains__(self, k)

    def __getitem__(self, k):
        if k in ("Message", "message"):
            return self.message()
        return dict.__getitem__(self, k)

    def get(self, k, default=None):
        if k in ("Message", "message"):
            return self.message()
        return dict.get(self, k, default)


class Store:
    def __init__(self):
        self.lock = threading.Lock()
        with open(os.path.join(DATA, "index.json"), encoding="utf-8") as f:
            raw = json.load(f)
        self.stats = raw["stats"]
        self.index = raw
        self.files = raw["files"]
        self.by_id = {f["id"]: f for f in self.files}
        self.by_path = {f["path"]: f for f in self.files}
        self.by_base = {}
        for f in self.files:
            self.by_base.setdefault(f["name"].lower(), []).append(f)
        self._cache = {}
        for f in self.files:
            if "" in f["channels"]:
                f["channels"]["(no channel)"] = f["channels"].pop("")
        os.makedirs(WORK, exist_ok=True)

    # ---------------------------------------------------- raw + expand
    def raw(self, fid):
        with open(os.path.join(DATA, "files", f"{fid}.json"), encoding="utf-8") as fh:
            return json.load(fh)["events"]

    def expand(self, fid, i, tup):
        f = self.by_id[fid]
        t, eid, lvl, prov, chan, rid, task, kw, data, pid, tid, uid, ver = tup[:13]
        comp = (tup[13] if len(tup) > 13 else "") or (f.get("computers") or [""])[0] or ""
        chan = chan or "(no channel)"
        return Event({
            "i": i,
            "Id": eid, "EventID": eid,
            "TimeCreated": t,
            "ProviderName": prov,
            "LogName": chan, "Channel": chan,
            "RecordId": rid, "EventRecordID": rid,
            "Level": lvl, "LevelDisplayName": LEVEL_NAMES.get(lvl, "Information"),
            "Task": task, "Keywords": kw,
            "Computer": comp,
            "ProcessId": pid, "ThreadId": tid, "UserId": uid, "Version": ver,
            "data": messages.norm_eventdata(data),
        })

    def events(self, fid):
        with self.lock:
            if fid not in self._cache:
                self._cache[fid] = [self.expand(fid, i, tup) for i, tup in enumerate(self.raw(fid))]
            return self._cache[fid]

    def scan(self, fids, pred=None, cap=None):
        """Filter over the compact tuples of many files; only matching events are expanded."""
        out = []
        for fid in fids:
            for i, tup in enumerate(self.raw(fid)):
                if pred is not None and not pred(tup):
                    continue
                out.append(self.expand(fid, i, tup))
                if cap and len(out) >= cap:
                    return out
        return out

    def events_view(self, fid):
        f = self.by_id[fid]
        evs = self.events(fid)
        return {
            "meta": {k: f[k] for k in ("id", "path", "name", "folder", "size", "sha256", "md5", "count",
                                       "channels", "eventIds", "computers", "first", "last")},
            "events": [
                {
                    "i": e["i"], "t": e["TimeCreated"], "eid": e["Id"], "lvl": e["Level"],
                    "lvlName": e["LevelDisplayName"], "prov": e["ProviderName"], "chan": e["LogName"],
                    "rid": e["RecordId"], "task": e["Task"], "kw": e["Keywords"],
                    "pid": e.get("ProcessId") or "", "tid": e.get("ThreadId") or "",
                    "uid": e.get("UserId") or "", "ver": e.get("Version") or "",
                    "computer": e["Computer"], "msg": e.message(), "data": e["data"],
                    "xml": self.xml_of(e),
                } for e in evs
            ],
        }


    def xml_of(self, e):
        return messages.xml_for({
            "eid": e["Id"], "prov": e["ProviderName"], "lvl": e["Level"], "kw": e["Keywords"],
            "t": e["TimeCreated"], "rid": e["RecordId"], "chan": e["LogName"],
            "computer": e["Computer"], "data": e["data"],
            "sys": {"pid": e.get("ProcessId") or "", "tid": e.get("ThreadId") or "",
                    "uid": e.get("UserId") or "", "task": e["Task"], "opcode": 0,
                    "version": e.get("Version") or ""},
        })

    # ---------------------------------------------------- paged query (Event Viewer)
    def query(self, files=None, channel=None, provider=None, eids=None, levels=None, q=None,
              sort="asc", offset=0, limit=500, sortby="time", tsince=None, tuntil=None):
        offset = max(0, int(offset or 0))          # negative offset used to return the tail of the list
        limit = max(1, int(limit or 500))
        fids = files if files else [f["id"] for f in self.files]
        chl = channel.lower() if channel else None
        provl = provider.lower() if provider else None
        ql = q.strip().lower() if q else None
        matched = []
        for fid in fids:
            if fid not in self.by_id:
                continue
            f = self.by_id[fid]
            if chl and not any(c.lower() == chl for c in f["channels"]):
                continue
            for i, tup in enumerate(self.raw(fid)):
                t, eid, lvl, prov, chan, rid = tup[0], tup[1], tup[2], tup[3], tup[4], tup[5]
                if chl and str(chan).lower() != chl:
                    continue
                if provl and provl not in str(prov).lower():
                    continue
                if eids and eid not in eids:
                    continue
                if levels and lvl not in levels:
                    continue
                if tsince and str(t) < str(tsince):
                    continue
                if tuntil and str(t) > str(tuntil):
                    continue
                if ql:
                    if ql not in json.dumps(tup[8], ensure_ascii=False).lower():
                        if ql not in messages.build(eid, prov, chan, tup[8], {}).lower():
                            continue
                matched.append((str(t), rid or 0, fid, i, lvl, str(prov or "").lower(),
                                str(chan or "").lower(), eid))
        rev = sort == "desc"
        if sortby == "id":
            matched.sort(key=lambda x: (x[7], x[0], x[1]), reverse=rev)
        elif sortby == "level":
            matched.sort(key=lambda x: (x[4] or 0, x[0], x[1]), reverse=rev)
        elif sortby == "source":
            matched.sort(key=lambda x: (x[5], x[0], x[1]), reverse=rev)
        elif sortby == "channel":
            matched.sort(key=lambda x: (x[6], x[0], x[1]), reverse=rev)
        elif sortby == "task":
            def _task(m):
                ev = self.events(m[2])[m[3]]
                return (task_category(ev), m[0], m[1])
            matched.sort(key=_task, reverse=rev)
        else:
            matched.sort(key=lambda x: (x[0], x[1]), reverse=rev)
        total = len(matched)
        page = matched[offset: offset + limit]
        out = []
        for row in page:
            t, rid, fid, i = row[0], row[1], row[2], row[3]
            ev = self.events(fid)[i]
            out.append({
                "i": i, "fileId": fid, "file": self.by_id[fid]["name"],
                "t": ev["TimeCreated"], "eid": ev["Id"], "lvl": ev["Level"],
                "lvlName": ev["LevelDisplayName"], "prov": ev["ProviderName"], "chan": ev["LogName"],
                "rid": ev["RecordId"], "task": ev["Task"], "kw": ev["Keywords"],
                "pid": ev.get("ProcessId") or "", "tid": ev.get("ThreadId") or "",
                "uid": ev.get("UserId") or "", "ver": ev.get("Version") or "",
                "computer": ev["Computer"], "msg": ev.message(), "data": ev["data"],
                "taskCat": task_category(ev), "xml": self.xml_of(ev),
            })
        return {"total": total, "offset": offset, "limit": limit, "events": out}

    def count_channels(self, fids=None):
        fids = fids if fids else [f["id"] for f in self.files]
        agg = {}
        for fid in fids:
            for c, n in self.by_id[fid]["channels"].items():
                agg[c] = agg.get(c, 0) + n
        return agg

    # ---------------------------------------------------- lookups
    def resolve(self, spec):
        spec = str(spec).strip().strip("'\"")
        spec = spec.replace("\\", "/")
        while spec.startswith("./"):
            spec = spec[2:]
        # accept the same path strings the bash side uses ("evtx/…", "C:/lab/evtx/…")
        for pre in ("C:/lab/evtx/", "evtx/"):
            if spec.lower().startswith(pre.lower()) and len(spec) > len(pre):
                spec = spec[len(pre):]
        if spec in ("*", ".", "", "C:/lab/evtx", "evtx"):
            return [f["id"] for f in self.files]
        if spec in self.by_path:
            return [self.by_path[spec]["id"]]
        base = os.path.basename(spec).lower()
        if base in self.by_base:
            return [f["id"] for f in self.by_base[base]]
        folder = spec.rstrip("/")
        hit = [f["id"] for f in self.files if f["folder"].lower() == folder.lower()]
        if hit:
            return hit
        rx = "^" + ".*".join(re.escape(p) for p in spec.split("*")) + "$"
        hit = [f["id"] for f in self.files if re.match(rx, f["path"], re.I)]
        if hit:
            return hit
        return [f["id"] for f in self.files if spec.lower() in f["path"].lower()]

    def ids_for_channel(self, chan):
        chan = chan.lower()
        return [f["id"] for f in self.files if any(c.lower() == chan for c in f["channels"])]

    def channels(self):
        return sorted(self.stats.get("channels", {}).keys())

    def ls(self, path, recurse=False):
        p = (path or "").replace("\\", "/").strip("/")
        if p.lower() in ("c:", "c:/lab", "c:/lab/evtx", "evtx", "."):
            p = ""
        items = []
        if not p:
            folders = {}
            for f in self.files:
                folder = f["folder"]
                entry = folders.setdefault(folder, {"Name": folder, "Mode": "d-----", "Count": 0, "Length": 0,
                                                    "Directory": folder})
                entry["Count"] += 1
                entry["Length"] += f["size"]
            items = list(folders.values())
            if recurse:
                items += [self._file_obj(f) for f in self.files]
            return items
        if "*" in p:
            rx = "^" + ".*".join(re.escape(x) for x in p.split("*")) + "$"
            for f in self.files:
                if re.match(rx, f["path"], re.I) or re.match(rx, f["name"], re.I):
                    items.append(self._file_obj(f))
            return items
        for f in self.files:
            fp = f["path"].lower()
            if fp.startswith(p.lower() + "/") and (recurse or "/" not in fp[len(p) + 1:]):
                items.append(self._file_obj(f))
        return items

    def _file_obj(self, f):
        return {"Name": f["name"], "Mode": "-a----", "Length": f["size"], "Path": f["path"],
                "Directory": f["folder"], "Count": f["count"], "Sha256": f["sha256"][:16],
                "FullName": "C:\\lab\\evtx\\" + f["path"].replace("/", "\\")}

    # ---------------------------------------------------- work dir
    def _work_path(self, name):
        name = os.path.basename(str(name).replace("\\", "/"))
        return os.path.join(WORK, name)

    def write_text(self, name, text):
        p = self._work_path(name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return "work/" + os.path.basename(p)

    def read_text(self, name):
        p = self._work_path(name)
        if os.path.exists(p):
            with open(p, encoding="utf-8", errors="replace") as f:
                return f.read()
        return None

    # ---------------------------------------------------- global search
    def search(self, q, limit=300):
        q = (q or "").strip()
        if not q:
            return []
        rx = re.compile(re.escape(q), re.I)
        num = int(q) if q.isdigit() else None
        hits = []
        for f in self.files:
            for i, tup in enumerate(self.raw(f["id"])):
                t, eid, lvl, prov, chan, rid, task, kw, data = tup[:9]
                ok = False
                if num is not None and eid == num:
                    ok = True
                elif rx.search(json.dumps(data, ensure_ascii=False)):
                    ok = True
                else:
                    ok = bool(rx.search(messages.build(eid, prov, chan, data, {})))
                if ok:
                    hits.append({"fileId": f["id"], "path": f["path"], "name": f["name"],
                                 "folder": f["folder"], "i": i, "t": t, "eid": eid, "lvl": lvl,
                                 "prov": prov, "chan": chan, "rid": rid})
                    if len(hits) >= limit:
                        return hits
        return hits


STORE = Store()
