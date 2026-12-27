#!/usr/bin/env bash
# Tải dataset EVTX-ATTACK-SAMPLES (278 file .evtx) vào ./evtx-repo rồi parse sang ./data.
# Nhờ vậy bản code tải về máy KHÔNG chứa file .evtx nào — AV không có gì để báo.
set -euo pipefail
cd "$(dirname "$0")/.."

REPO_DIR="${REPO_DIR:-evtx-repo}"
DATASET_URL="${DATASET_URL:-https://github.com/sbousseaden/EVTX-ATTACK-SAMPLES.git}"

have_evtx=0
if [ -d "$REPO_DIR" ]; then
  have_evtx=$(find "$REPO_DIR" -name '*.evtx' 2>/dev/null | wc -l)
fi

if [ "$have_evtx" -lt 100 ]; then
  echo "[lab] chưa có dataset → clone (--depth 1) từ GitHub…"
  rm -rf "$REPO_DIR"
  git clone --depth 1 --quiet "$DATASET_URL" "$REPO_DIR"
  echo "[lab] đã clone $(find "$REPO_DIR" -name '*.evtx' | wc -l) file .evtx ($(du -sh "$REPO_DIR" | cut -f1))"
else
  echo "[lab] dataset đã có ($have_evtx file .evtx) — bỏ qua clone"
fi

if [ ! -f data/index.json ]; then
  echo "[lab] parse dataset → data/ (1–3 phút)…"
  python3 tools/parse.py
else
  echo "[lab] data/index.json đã có — bỏ qua parse"
fi
echo "[lab] xong. Chạy: ./start.sh"
