# Deploy EVTX Lab — không cần file `.evtx` trên máy bạn

> Vì sao AV báo "trojan": file `.evtx` trong dataset là **bản ghi log của các cuộc tấn công thật**.
> Bên trong chúng có chuỗi như `mimikatz.exe`, `Backdoor:ASP/Ace.T`, PowerShell mã hoá base64, URL C2,
> và cả **mảnh byte của file PE** nằm trong payload event. Đó là *nội dung dữ liệu*, không phải file chạy được —
> nhưng AV quét theo mẫu nên báo hàng loạt. Bản code dưới đây **không chứa file `.evtx` nào**:
> dataset được clone từ GitHub **trên server**, máy bạn chỉ giữ ~1 MB code Python/JS.

---

## Cách A — Chạy trong cloud, máy bạn không lưu gì (dễ nhất)

```bash
# 1. Tạo repo PRIVATE trên GitHub rồi upload evtx-lab-code-only.zip đã giải nén (chỉ ~1MB)
# 2. Mở repo đó bằng GitHub Codespaces (hoặc Gitpod)
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
bash deploy/fetch_dataset.sh          # clone dataset + parse, chạy trong cloud
python3 -m uvicorn server.app:app --host 0.0.0.0 --port 8099
# Codespaces tự mở port 8099 → có link https://<codespace>-8099.app.github.dev
```

Máy bạn **không tải và không giữ** file `.evtx` nào. Codespaces free ~60h/tháng.

## Cách B — VPS riêng + Docker + Caddy (khuyến nghị nếu dùng lâu)

```bash
# trên VPS Ubuntu 22.04/24.04 (Hetzner/Vultr/DO, ~5$/tháng)
sudo apt install -y docker.io docker-compose-v2 git
git clone <repo-private-cua-ban> evtx-lab && cd evtx-lab

# mật khẩu cho Caddy
docker run --rm caddy caddy hash-password --plaintext 'matkhau-cua-ban'
cat > .env <<EOF
LAB_DOMAIN=lab.tenmien.com
LAB_USER=lab
LAB_HASH=<dán hash ở trên>
EOF

docker compose up -d --build     # image tự clone dataset + parse (~2 phút)
```

- `lab` container chỉ nghe nội bộ; **Caddy** lo HTTPS (Let's Encrypt) + **basic auth**.
- Muốn không bake dataset vào image (image nhỏ, dataset nằm ở volume):
  `docker compose build --build-arg SKIP_DATASET=1`, rồi mount `./evtx-repo:/app/evtx-repo:ro` + `./data:/app/data`.
- Domain phải trỏ A record về IP VPS trước khi chạy.

## Cách C — VPS không Docker

```bash
sudo bash deploy/deploy.sh lab.tenmien.com
# → systemd service evtx-lab + Caddy (HTTPS + basic auth), app chỉ nghe 127.0.0.1:8099
```

Không có domain thì bỏ tham số: app chỉ nghe `127.0.0.1` và bạn vào bằng SSH tunnel:

```bash
ssh -L 8099:127.0.0.1:8099 user@vps     # rồi mở http://localhost:8099
```

## Cách D — Render / Railway / Fly.io (PaaS, có Dockerfile sẵn) — chi tiết Render ở mục riêng bên dưới

1. Push code-only repo (private) lên GitHub.
2. Render → *New Web Service* → chọn repo → **Docker** → Dockerfile path `deploy/Dockerfile`.
3. RAM ≥ 1 GB (server nạp 37k event vào RAM). Nhớ đặt biến/portal auth **trước** service:
   PaaS không có Caddy → thêm `HTTP Basic` ở tầng proxy của họ, hoặc dùng Cloudflare Access phía trước.

---

## Render (onrender.com) — các bước cụ thể

> Hướng dẫn chi tiết từng bấm chuột + checklist kiểm tra + bảng lỗi: **`deploy/RENDER-STEP-BY-STEP.md`**

**Có chạy được không: CÓ.** Lab là Python (FastAPI) + cần `bash` để chạy shell → Render hỗ trợ cả hai qua Docker.
Mình đã đo trên chính máy này: server dùng **~107 MB RAM** kể cả sau khi quét text toàn bộ 37.364 event
→ gói **Free 512 MB là đủ**; `evtx` và `python-evtx` đều có **wheel manylinux** sẵn nên build không cần Rust.

Cần biết trước (để không bất ngờ):

| Điểm | Thực tế trên Render Free |
|---|---|
| RAM / CPU | 512 MB / 0.1 CPU — đủ chạy, nhưng query quét cả dataset sẽ chậm hơn local (~1–3 s) |
| Ngủ đông | 15 phút không ai vào → service sleep; request đầu tiên sau đó **~30–60 s** mới lên |
| Ổ đĩa | ephemeral — không sao, vì dataset được **clone + parse lúc build** và nằm trong image |
| URL | công khai → **bắt buộc** bật `LAB_PASSWORD` (đã tích hợp sẵn HTTP Basic) |
| Build | ~2–4 phút (clone 50 MB dataset + parse 37k event + pip) |

### 1. Đưa code lên GitHub (repo private)

```bash
# trên máy bạn, sau khi giải nén evtx-lab-code-only.zip
cd evtx-lab
git init && git add . && git commit -m "evtx lab"
git branch -M main
git remote add origin git@github.com:<ban>/evtx-lab.git
git push -u origin main
```
(Không cần đẩy `evtx-repo/` hay `data/` — `.dockerignore` đã loại, image tự clone.)

### 2. Tạo service trên Render

**Cách A — dùng blueprint (1 nút, có sẵn `render.yaml`):**
Render Dashboard → **New → Blueprint** → chọn repo → Apply. Render đọc `render.yaml`, tự tạo web service
Docker, tự **sinh `LAB_PASSWORD`** (xem ở tab *Environment*), health check `/api/health`.

**Cách B — thủ công:**
1. **New → Web Service** → connect repo `evtx-lab`.
2. Language/Runtime: **Docker**.
3. Dockerfile Path: `./deploy/Dockerfile` · Docker Context: `.` (mặc định).
4. Instance Type: **Free** · Region: **Singapore**.
5. **Environment Variables**:
   - `LAB_USER` = `lab`
   - `LAB_PASSWORD` = (mật khẩu bạn chọn — **bắt buộc**, vì URL là công khai và app có endpoint chạy shell)
6. Health Check Path: `/api/health` · Auto-Deploy: Yes → **Create Web Service**.

### 3. Kiểm tra sau khi deploy

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://evtx-lab.onrender.com/api/health   # 200
curl -s -o /dev/null -w "%{http_code}\n" https://evtx-lab.onrender.com/             # 401 (chưa login = đúng)
curl -s -u lab:matkhau https://evtx-lab.onrender.com/api/version                     # {"version":"19"}
```
Mở link bằng browser → hộp thoại đăng nhập của browser hiện ra → nhập `lab` / mật khẩu → vào lab bình thường
(event viewer, missions, terminal đều chạy; mọi `fetch()` tự gửi kèm credential vì cùng origin).

### 4. Lỗi thường gặp trên Render

| Triệu chứng | Nguyên nhân / cách sửa |
|---|---|
| Deploy "live" nhưng mở link **502** | App không nghe `$PORT`. Dockerfile đã dùng `${PORT:-8099}` — kiểm tra bạn không sửa CMD thành port cứng |
| Build fail ở bước `git clone` | Repo dataset bị chặn/đổi tên → set `DATASET_URL` env hoặc mount dataset có sẵn |
| Build chạm giới hạn 15 phút | Hiếm; kiểm tra mạng build. Có thể build sẵn image rồi push lên GHCR |
| Vào trang thấy trắng, console 401 | Bạn chưa đăng nhập basic auth (hoặc dùng `curl` không `-u`) |
| Chậm 30–60 s lần đầu | Free tier sleep — bình thường; gói Starter $7/tháng thì không ngủ |
| Tải file `.evtx` (Open Saved Log → download) chậm | 0.1 CPU free; dùng gói trả phí nếu hay demo |


---

## ⚠️ Bắt buộc đọc: app này chạy được lệnh shell

`POST /api/shell` chạy `bash -c` **trên server**. `server/shell.py` chỉ có blacklist, **không phải sandbox**.
Vì vậy khi public:

1. **Luôn có lớp mật khẩu** (Caddy basic auth / Cloudflare Access / proxy auth của PaaS) — không bao giờ để trần.
2. Chạy trong container/user riêng, `NoNewPrivileges`, chỉ mount thư mục lab.
3. VPS sạch, không chứa SSH key/dữ liệu thật. Xong demo thì `docker compose down` / `systemctl stop evtx-lab`.
4. Nếu chỉ muốn người khác **xem** mà không cho chạy lệnh → dùng bản static (Event Viewer + missions chấm
   client-side, không có endpoint shell) host trên GitHub Pages/Cloudflare Pages.

## Kiểm tra nhanh sau khi deploy

```bash
curl -s https://lab.tenmien.com/api/health      # {"ok":true,...}
curl -s https://lab.tenmien.com/api/version     # {"version":"18"}
curl -s -o /dev/null -w "%{http_code}\n" https://lab.tenmien.com/api/index   # 200 (hoặc 401 nếu chưa login)
```
