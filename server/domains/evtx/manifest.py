"""Chủ đề: Windows Event Log (EVTX)."""
from ...store import STORE


def stats():
    return {"unit": "log", "files": len(STORE.files), "events": STORE.stats["events"]}


MANIFEST = {
    "id": "evtx",
    "order": 10,
    "label": "Windows Event Log",
    "short": "EVTX",
    "icon": "i-eventvwr",
    "accent": "#0a63b0",
    "objetivo": "Event Viewer",
    "description": "278 file .evtx / 37.364 event của dataset EVTX-ATTACK-SAMPLES. "
                   "Event Viewer giống Windows thật + PowerShell mô phỏng + bash sandbox.",
    "api_prefix": "/api/evtx",
    "dataset_root": "evtx",          # thư mục mount trong shell: ./evtx
    "prompt": "lab@evtx:~/lab$",
    "windows": [
        {"id": "ev", "label": "Event Viewer", "icon": "i-eventvwr"},
        {"id": "explorer", "label": "EVTX Dataset", "icon": "i-logs"},
    ],
    "enabled": True,
    "stats": stats,
}
