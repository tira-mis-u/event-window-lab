#!/usr/bin/env bash
# Deploy KHÔNG cần Docker (VPS Ubuntu/Debian sạch): venv + systemd + Caddy basic auth.
# Chạy trên VPS, trong thư mục code:  sudo bash deploy/deploy.sh lab.tenmien.com
set -euo pipefail
cd "$(dirname "$0")/.."
DOMAIN="${1:-}"
PORT="${PORT:-8099}"

echo "[1/5] cài gói hệ thống"
apt-get update -qq
apt-get install -y -qq python3 python3-venv python3-pip git bash curl ca-certificates debian-keyring debian-archive-keyring apt-transport-https

echo "[2/5] python venv + deps"
python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt

echo "[3/5] dataset + parse (clone từ GitHub, không cần file .evtx trên máy bạn)"
bash deploy/fetch_dataset.sh
chmod +x bin/*

echo "[4/5] systemd service"
cat >/etc/systemd/system/evtx-lab.service <<UNIT
[Unit]
Description=EVTX Lab
After=network.target

[Service]
Type=simple
WorkingDirectory=$(pwd)
Environment=PORT=$PORT
ExecStart=$(pwd)/.venv/bin/python3 -m uvicorn server.app:app --host 127.0.0.1 --port $PORT
Restart=always
RestartSec=3
# giảm thiệt hại nếu app bị lợi dụng: chạy user riêng, chặn ghi ngoài thư mục lab
User=$(id -un)
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now evtx-lab

if [ -n "$DOMAIN" ]; then
  echo "[5/5] Caddy (HTTPS + basic auth) cho $DOMAIN"
  apt-get install -y -qq caddy
  HASH=$(caddy hash-password --plaintext "${LAB_PASS:-doimatkhau}")
  cat >/etc/caddy/Caddyfile <<CADDY
$DOMAIN {
	basic_auth {
		${LAB_USER:-lab} $HASH
	}
	reverse_proxy 127.0.0.1:$PORT
}
CADDY
  systemctl reload caddy || systemctl restart caddy
  echo "→ https://$DOMAIN  (user: ${LAB_USER:-lab} / pass: ${LAB_PASS:-doimatkhau})"
else
  echo "[5/5] bỏ qua Caddy (không truyền domain). App chỉ nghe 127.0.0.1:$PORT — dùng SSH tunnel:"
  echo "     ssh -L $PORT:127.0.0.1:$PORT user@vps   rồi mở http://localhost:$PORT"
fi
systemctl --no-pager --lines=5 status evtx-lab || true
