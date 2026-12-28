"""EVTX Lab — FastAPI backend."""
import asyncio
import base64
import json
import os
import random
import threading

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from . import missions as missionlib
from . import shell as lshell
from . import powershell as ps
from .domains import DOMAINS, DOMAIN_BY_ID, public as domains_public
from .store import STORE

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATIC = os.path.join(BASE, "static")

app = FastAPI(title="EVTX Lab", docs_url="/api/docs", openapi_url="/api/openapi.json")


@app.middleware("http")
async def no_stale_assets(request: Request, call_next):
    """Never let the browser keep an old missions.js / app.css (this bit us once)."""
    resp = await call_next(request)
    path = request.url.path
    if not path.startswith("/api/docs") and not path.startswith("/api/openapi"):
        resp.headers["Cache-Control"] = "no-store, max-age=0, must-revalidate"
        resp.headers["Pragma"] = "no-cache"
    return resp

# ---------------------------------------------------------------- public host guard
# Đặt LAB_PASSWORD (+ tuỳ chọn LAB_USER) khi deploy lên host công khai: mọi route sẽ
# yêu cầu HTTP Basic, trừ /api/health để health-check của PaaS vẫn chạy được.
LAB_USER = os.environ.get("LAB_USER", "lab")
LAB_PASSWORD = os.environ.get("LAB_PASSWORD", "")
_OPEN_PATHS = {"/api/health"}


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    if not LAB_PASSWORD or request.url.path in _OPEN_PATHS:
        return await call_next(request)
    hdr = request.headers.get("authorization", "")
    if hdr[:6].lower() == "basic ":
        try:
            user, _, pwd = base64.b64decode(hdr[6:]).decode("utf-8").partition(":")
            if user == LAB_USER and pwd == LAB_PASSWORD:
                return await call_next(request)
        except Exception:
            pass
    return PlainTextResponse("EVTX Lab — cần đăng nhập (HTTP Basic).", status_code=401,
                             headers={"WWW-Authenticate": 'Basic realm="EVTX Lab"'})

_sessions = {}
_sess_lock = threading.Lock()


MAX_SESSIONS = 64


def get_ctx(sid, case, domain="evtx"):
    sid = f"{sid}:{domain}"
    with _sess_lock:
        ctx = _sessions.get(sid)
        if ctx is None or [c.get("id") for c in case] != ctx.case_ids:
            ctx = ps.PSContext(STORE, [c.get("id") for c in case])
            if len(_sessions) >= MAX_SESSIONS:      # a client churning sids must not grow the map forever
                _sessions.pop(next(iter(_sessions)), None)
            _sessions[sid] = ctx
        return ctx


@app.get("/api/index")
def api_index():
    return {"stats": STORE.stats, "files": STORE.files}


@app.get("/api/file/{fid}")
def api_file(fid: int, offset: int = 0, limit: int = 500, q: str = "", eids: str = "",
             levels: str = "", sort: str = "asc", sortby: str = "time", tsince: str = "", tuntil: str = "",
             provider: str = ""):
    if fid not in STORE.by_id:
        return JSONResponse({"error": "not found"}, status_code=404)
    try:
        ids = [int(x) for x in eids.split(",") if x.strip()] if eids else None
        lv = [int(x) for x in levels.split(",") if x.strip()] if levels else None
        offset, limit = int(offset), int(limit)
    except ValueError:
        return JSONResponse({"error": "eids, levels, offset and limit must be numbers"}, status_code=400)
    res = STORE.query(files=[fid], eids=ids, levels=lv, q=q or None, provider=provider or None, offset=offset,
                      limit=min(limit, 2000), sort=sort, sortby=sortby,
                      tsince=tsince or None, tuntil=tuntil or None)
    res["meta"] = {k: STORE.by_id[fid][k] for k in ("id", "path", "name", "folder", "size", "sha256",
                                                    "md5", "count", "channels", "eventIds", "computers",
                                                    "first", "last")}
    return res


@app.post("/api/query")
async def api_query(req: Request):
    try:
        b = await req.json()
    except Exception:
        return JSONResponse({"error": "body must be JSON"}, status_code=400)
    if not isinstance(b, dict):
        return JSONResponse({"error": "body must be a JSON object"}, status_code=400)
    try:
        return await asyncio.to_thread(lambda: STORE.query(
            files=b.get("files") or None,
            channel=b.get("channel") or None,
            provider=b.get("provider") or None,
            eids=b.get("eids") or None,
            levels=b.get("levels") or None,
            q=b.get("q") or None,
            sort=b.get("sort") or "asc",
            sortby=b.get("sortby") or "time",
            tsince=b.get("tsince") or None,
            tuntil=b.get("tuntil") or None,
            offset=int(b.get("offset") or 0),
            limit=min(int(b.get("limit") or 500), 2000),
        ))
    except (TypeError, ValueError) as ex:
        return JSONResponse({"error": f"bad parameter: {ex}"}, status_code=400)


@app.get("/api/file/{fid}/download")
def api_download(fid: int):
    f = STORE.by_id.get(fid)
    if not f:
        return JSONResponse({"error": "not found"}, status_code=404)
    path = os.path.join(BASE, "evtx-repo", f["path"])
    return FileResponse(path, media_type="application/octet-stream", filename=f["name"])


@app.post("/api/ps")
async def api_ps(req: Request):
    body = await req.json()
    sid = body.get("sid") or "anon"
    case = body.get("case") or []
    cmd = body.get("cmd") or ""
    ctx = get_ctx(sid, case)

    def run_all():
        got = []
        for raw in cmd.split("\n"):
            try:
                got.extend(ps.run_line(ctx, raw))
            except Exception as ex:
                got.append({"__error__": f"{type(ex).__name__}: {ex}"})
        return got

    blocks = await asyncio.to_thread(run_all)     # keep the event loop free
    out = []
    for b in blocks:
        if b is None:
            continue
        if isinstance(b, dict) and "__text__" in b:
            out.append({"kind": "text", "text": b["__text__"]})
        elif isinstance(b, dict) and "__error__" in b:
            out.append({"kind": "error", "text": b["__error__"]})
        elif isinstance(b, dict) and "__clear__" in b:
            out.append({"kind": "clear", "text": ""})
        elif isinstance(b, list):
            if not b:
                out.append({"kind": "text", "text": ""})
            elif isinstance(b[0], dict) and not isinstance(b[0], str):
                out.append({"kind": "table", "text": ps.render_table(b, max_rows=2000),
                            "objects": len(b), "preview": _preview(b)})
            else:
                out.append({"kind": "text", "text": "\n".join(str(x) for x in b[:2000])})
        elif isinstance(b, dict):
            out.append({"kind": "text", "text": str(b)})
        else:
            out.append({"kind": "text", "text": str(b)})
    return {"blocks": out, "case": ctx.case_ids}


def _preview(items):
    """Small slice of the first objects so the UI can offer 'open in Event Viewer'."""
    if not items or not isinstance(items[0], dict):
        return None
    if "EventID" not in items[0]:
        return None
    return [{"Id": it.get("Id"), "TimeCreated": it.get("TimeCreated"), "ProviderName": it.get("ProviderName"),
             "LogName": it.get("LogName"), "RecordId": it.get("RecordId"), "Channel": it.get("Channel")}
            for it in items[:5]]


@app.post("/api/shell")
async def api_shell(req: Request):
    try:
        body = await req.json()
    except Exception:
        return JSONResponse({"error": "body must be JSON"}, status_code=400)
    # bash blocks for up to 30s; run it off the event loop or every other request stalls
    return await asyncio.to_thread(lshell.run, body.get("cmd") or "")


@app.get("/api/search")
def api_search(q: str = "", limit: int = 300):
    return {"hits": STORE.search(q, limit=min(limit, 600)), "query": q}


@app.get("/api/missions")
def api_missions(domain: str = ""):
    data = missionlib.public()
    for m in data["missions"]:
        m["domain"] = "evtx"          # cột mốc: khi có mission của domain khác, lấy từ manifest
    if domain:
        data["missions"] = [m for m in data["missions"] if m["domain"] == domain]
    data["domains"] = [{"id": d["id"], "label": d["label"], "short": d["short"], "accent": d.get("accent")}
                       for d in DOMAINS if d.get("enabled")]
    return data


@app.post("/api/missions/check")
async def api_mission_check(req: Request):
    b = await req.json()
    try:
        return missionlib.check(int(b.get("mission")), int(b.get("question")), b.get("input") or "")
    except Exception as ex:
        return JSONResponse({"error": f"{type(ex).__name__}: {ex}"}, status_code=400)


@app.post("/api/missions/reveal")
async def api_mission_reveal(req: Request):
    b = await req.json()
    try:
        return missionlib.reveal(int(b.get("mission")), int(b.get("question")))
    except Exception as ex:
        return JSONResponse({"error": f"{type(ex).__name__}: {ex}"}, status_code=400)


VERSION = "37"


@app.get("/api/cheatsheet")
def api_cheatsheet():
    """CLI cheatsheet, grouped by the 4 thinking-modes (dump -> filter -> count -> decode)."""
    path = os.path.join(BASE, "data", "cheatsheet.json")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@app.get("/api/domains")
def api_domains():
    """Desktop shell dựng icon / launcher / nhãn domain từ đây."""
    return domains_public()


@app.get("/api/version")
def api_version():
    return {"version": VERSION}


@app.get("/api/health")
def health():
    return {"ok": True, "files": len(STORE.files), "events": STORE.stats["events"]}


# ---- namespaced aliases: /api/<domain>/… (client mới dùng; đường phẳng cũ giữ nguyên
#      để tools/audit_*.py và bookmark cũ không vỡ) ----
for _d in DOMAINS:
    _p = _d["api_prefix"]
    app.add_api_route(f"{_p}/index", api_index, methods=["GET"])
    app.add_api_route(f"{_p}/file/{{fid}}", api_file, methods=["GET"])
    app.add_api_route(f"{_p}/file/{{fid}}/download", api_download, methods=["GET"])
    app.add_api_route(f"{_p}/query", api_query, methods=["POST"])
    app.add_api_route(f"{_p}/search", api_search, methods=["GET"])
    app.add_api_route(f"{_p}/missions", api_missions, methods=["GET"])
    app.add_api_route(f"{_p}/cheatsheet", api_cheatsheet, methods=["GET"])

app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
