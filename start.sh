#!/bin/bash
# EVTX Lab — one-shot launcher. Installs python deps if they are missing, then serves on :8099
set -e
cd "$(dirname "$0")"
python3 - <<'PY'
import importlib, subprocess, sys
need = []
for mod, pkg in [("fastapi", "fastapi"), ("uvicorn", "uvicorn"), ("evtx", "evtx"), ("Evtx", "python-evtx")]:
    try:
        importlib.import_module(mod)
    except Exception:
        need.append(pkg)
if need:
    print("[evtx-lab] installing:", " ".join(need), flush=True)
    subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", *need])
PY
# Bản code tải về không chứa file .evtx nào → tự clone dataset + parse khi thiếu.
if [ ! -f data/index.json ] || [ ! -d evtx-repo ]; then
  bash deploy/fetch_dataset.sh
fi
exec python3 -m uvicorn server.app:app --host 0.0.0.0 --port "${PORT:-8099}"
