#!/usr/bin/env python3
"""Shared EVTX helpers for the lab's Linux-side tools (evtx_dump, chainsaw, hayabusa).

Everything works on the real dataset files; nothing is hard-coded per mission.
"""
import glob
import json

from evtx import PyEvtxParser


def _attr(d, key):
    if isinstance(d, dict):
        a = d.get("#attributes") or {}
        if isinstance(a, dict):
            return a.get(key)
    return None


def flat(rec_json):
    """pyevtx native record -> flat analyst schema (EvtxECmd/chainsaw style)."""
    ev = (rec_json or {}).get("Event") or {}
    sysd = ev.get("System") or {}
    out = {
        "Timestamp": _attr(sysd.get("TimeCreated"), "SystemTime"),
        "Computer": sysd.get("Computer"),
        "Channel": sysd.get("Channel"),
        "Provider": _attr(sysd.get("Provider"), "Name"),
        "EventID": sysd.get("EventID"),
        "Level": sysd.get("Level"),
        "RecordID": sysd.get("EventRecordID"),
    }
    data = ev.get("EventData")
    fields = {}
    if isinstance(data, dict):
        if "#attributes" in data:
            name = _attr(data, "Name")
            if name:
                fields[name] = data.get("#text")
        else:
            for k, v in data.items():
                if k != "#attributes":
                    fields[k] = v
    elif isinstance(data, list):
        for item in data:
            name = _attr(item, "Name")
            if name:
                fields[name] = item.get("#text")
    ud = ev.get("UserData")
    if isinstance(ud, dict):
        for k, v in ud.items():
            if k != "#attributes":
                fields.setdefault(k, v)
    if fields:
        out["EventData"] = fields
    return out


def expand(paths):
    """Expand globs (recursively when needed) and return the files that exist.

    `evtx/*UACME_22*` finds files in sub-folders too — the dataset has one folder per
    tactic, and nobody wants to retype "evtx/Privilege Escalation/…".
    """
    out = []
    for spec in paths:
        spec = spec.replace("\\", "/")
        hits = sorted(glob.glob(spec, recursive=True))
        if not hits and "*" in spec:
            for alt in (spec.replace("/", "/**/", 1), "**/" + spec,
                        spec.replace("evtx/", "evtx/**/", 1)):
                hits = sorted(glob.glob(alt, recursive=True))
                if hits:
                    break
        if not hits and "*" not in spec:
            hits = sorted(glob.glob("**/" + spec, recursive=True))
        out.extend(hits)
    # de-dup, keep order
    seen, uniq = set(), []
    for h in out:
        if h not in seen:
            seen.add(h)
            uniq.append(h)
    return uniq


def iter_flat(paths, limit=0):
    """Yield flat records for every matching file."""
    n = 0
    for path in expand(paths):
        try:
            parser = PyEvtxParser(path)
        except Exception as ex:
            print(f"lab: cannot open {path}: {ex}", file=__import__("sys").stderr)
            continue
        for rec in parser.records_json():
            try:
                yield path, flat(json.loads(rec["data"]))
            except Exception:
                continue
            n += 1
            if limit and n >= limit:
                return


def searchable(rec):
    """One string per record, for keyword matching."""
    data = rec.get("EventData") or {}
    parts = [str(rec.get(k) or "") for k in ("Timestamp", "Computer", "Channel", "Provider", "EventID", "RecordID")]
    parts += [f"{k}={v}" for k, v in data.items()]
    return " ".join(parts)
