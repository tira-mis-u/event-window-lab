"""Chủ đề: Khai phá ổ đĩa (Disk Forensics) — KHUNG, chưa có dataset.

Bật lên bằng cách: import dataset vào data/disk/, chạy tools/build_disk_index.py
(Sleuth Kit: mmls/fls) rồi đổi enabled = True. Desktop shell sẽ tự hiện module này.
"""

MANIFEST = {
    "id": "disk",
    "order": 20,
    "label": "Khai phá ổ đĩa",
    "short": "DISK",
    "icon": "i-disk",
    "accent": "#b8860b",
    "description": "Ảnh ổ đĩa (raw/E01): phân vùng → filesystem → $MFT → file đã xoá → timeline. "
                   "Chưa import dataset nên module đang tắt.",
    "api_prefix": "/api/disk",
    "dataset_root": "disk",          # data/disk (không commit ảnh ổ đĩa)
    "prompt": "lab@disk:~/disk$",
    "windows": [
        {"id": "disk.browser", "label": "Disk Image", "icon": "i-disk"},
    ],
    "enabled": False,                # ← bật khi dataset có mặt
    "stats": None,
}
