"""Domain registry — mỗi chủ đề (EVTX, Disk, …) là 1 package con có manifest.py.

Thêm chủ đề mới = thêm thư mục server/domains/<id>/manifest.py + static/domains/<id>/…,
KHÔNG sửa app.py, KHÔNG đụng domain khác.
"""
import importlib
import os


def _load():
    here = os.path.dirname(os.path.abspath(__file__))
    out = []
    for name in sorted(os.listdir(here)):
        d = os.path.join(here, name)
        if not os.path.isdir(d) or name.startswith("_") or not os.path.isfile(os.path.join(d, "manifest.py")):
            continue
        mod = importlib.import_module("." + name + ".manifest", __name__)
        out.append(mod.MANIFEST)
    return out


DOMAINS = _load()
DOMAIN_BY_ID = {d["id"]: d for d in DOMAINS}

_PUBLIC = ("id", "label", "short", "icon", "accent", "enabled", "description",
           "api_prefix", "dataset_root", "prompt", "windows", "order")


def public():
    """What the desktop shell needs to draw itself — no internals, no callables."""
    out = []
    for d in DOMAINS:
        item = {k: d[k] for k in _PUBLIC if k in d}
        fn = d.get("stats")
        try:
            item["stats"] = fn() if callable(fn) else None
        except Exception:
            item["stats"] = None
        out.append(item)
    return {"domains": out, "multi": sum(1 for d in DOMAINS if d.get("enabled")) > 1}


def enabled():
    return [d for d in DOMAINS if d.get("enabled")]
