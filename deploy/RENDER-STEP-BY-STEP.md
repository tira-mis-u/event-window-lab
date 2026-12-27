# Deploy EVTX Lab lên Render — hướng dẫn từng bước

> **Có deploy tốt không?** Có. Lab là FastAPI (Python) + cần `bash`, Render hỗ trợ cả hai qua Docker.
> Đã đo trên máy dev: server dùng **107 MB RAM** kể cả khi quét text toàn bộ 37.364 event → gói Free 512 MB đủ;
> `evtx`/`python-evtx` có wheel manylinux sẵn nên build không cần Rust.
>
> **3 điều kiện đi kèm gói Free** (không phải lỗi, là giới hạn): ngủ sau 15 phút rảnh (lần vào sau đó chậm ~30–60 s) ·
> 0.1 CPU (query quét cả dataset ~1–3 s) · ổ đĩa ephemeral (dataset đã bake trong image nên không sao).
>
> **Điểm hay cho trường hợp của bạn:** dataset `.evtx` được clone **trên máy build của Render**, không bao giờ nằm
> trên PC của bạn → AV không có gì để báo. Và `/api/shell` chạy trong **container dùng-một-lần** của Render,
> không phải máy bạn.

---

## 0. Chuẩn bị (2 phút)

| Cần | Ghi chú |
|---|---|
| Tài khoản GitHub | repo để **Private** |
| Tài khoản Render | đăng nhập bằng GitHub cho nhanh (Sign in with GitHub) |
| `evtx-lab-code-only.zip` | 190 KB, **0 file `.evtx`** — bản mình đã đóng gói |
| Git (tuỳ chọn) | nếu không muốn dùng git CLI thì upload bằng web GitHub (bước 2B) |

⚠️ **Đừng chạy `./start.sh` trên máy bạn để "test trước"**: nó sẽ clone 50 MB dataset `.evtx` về máy → AV lại gào.
Mọi thứ cần test đã test sẵn; cứ deploy thẳng lên Render.

---

## 1. Giải nén bản code

```bash
unzip evtx-lab-code-only.zip
cd evtx-lab
ls        # phải thấy: server/ static/ bin/ tools/ deploy/ data/ missions.json start.sh requirements.txt render.yaml .dockerignore
```

Kiểm tra nhanh "không có gì nguy hiểm":

```bash
find . -name "*.evtx" | wc -l      # → 0
find . -name "*.exe" -o -name "*.dll" | wc -l   # → 0
```

---

## 2A. Tạo repo GitHub và push bằng git

```bash
# tạo repo rỗng trên web trước: github.com/new → Repository name: evtx-lab → Private → KHÔNG tick "Add a README"
git init
git add .
git commit -m "evtx lab: code only (dataset cloned at build time)"
git branch -M main
git remote add origin https://github.com/<ten-ban>/evtx-lab.git
git push -u origin main
```

## 2B. Hoặc upload bằng web (không cần cài git)

1. `github.com/new` → name `evtx-lab` → **Private** → Create repository.
2. Trang repo → **Add file → Upload files**.
3. Mở thư mục `evtx-lab` trên máy, **kéo toàn bộ nội dung bên trong** (server, static, bin, tools, deploy, data, render.yaml, …) vào khung upload → **Commit changes**.

> Kéo cả *nội dung* chứ không kéo cả thư mục `evtx-lab`, để `render.yaml` nằm ở **root repo**.
> Kiểm tra: trang repo phải thấy `render.yaml`, `Dockerfile` nằm trong `deploy/`, và `missions.json` ở root.

---

## 3. Tạo service trên Render

### Cách A — Blueprint (khuyến nghị, ~1 phút, 3 lần bấm)

1. Render Dashboard → **New +** → **Blueprint**.
2. Chọn repo `evtx-lab` → **Connect**.
3. Render đọc `render.yaml` và hiện service `evtx-lab` (Docker, plan Free, region Singapore, health check `/api/health`, `LAB_PASSWORD` được **tự sinh**) → bấm **Apply**.

### Cách B — Thủ công (nếu muốn tự kiểm soát từng field)

1. **New +** → **Web Service** → chọn repo `evtx-lab` → **Connect**.
2. Điền đúng như bảng:

| Field | Giá trị |
|---|---|
| Name | `evtx-lab` (URL sẽ là `https://evtx-lab.onrender.com`) |
| Region | **Singapore** |
| Branch | `main` |
| Runtime / Language | **Docker** |
| Dockerfile Path | `./deploy/Dockerfile` |
| Docker Build Context Directory | `.` (mặc định) |
| Instance Type | **Free** |
| Health Check Path | `/api/health` |
| Auto-Deploy | **Yes** (push là tự deploy lại) |

3. Mục **Environment Variables** → thêm 2 biến:

| Key | Value |
|---|---|
| `LAB_USER` | `lab` |
| `LAB_PASSWORD` | *mật khẩu bạn chọn* — **bắt buộc**, đây là lớp chặn duy nhất vì URL công khai và app chạy được shell |

4. **Create Web Service**.

---

## 4. Theo dõi build (~2–4 phút)

Vào tab **Logs**, bạn sẽ thấy lần lượt:

```
Cloning from https://github.com/<ban>/evtx-lab ...
===> COPY requirements.txt ./
===> RUN pip install -r requirements.txt
===> RUN bash deploy/fetch_dataset.sh
[lab] chưa có dataset → clone (--depth 1) từ GitHub…
[lab] đã clone 278 file .evtx (50M)
[lab] parse dataset → data/ (1–3 phút)…
TOTAL 278 files, 37364 events
…
INFO:     Uvicorn running on http://0.0.0.0:10000
===> Your service is live 🎉
```

Nếu thấy `278 file .evtx` + `37364 events` là dataset đã vào image đúng.

---

## 5. Vào lab lần đầu

1. Mở `https://evtx-lab.onrender.com`.
2. Browser hiện hộp thoại **"Sign in"** (HTTP Basic) → user `lab`, password lấy ở **Dashboard → service → Environment → LAB_PASSWORD** (nếu dùng Blueprint thì đây là giá trị Render tự sinh).
3. Vào app: desktop có 6 icon — Event Viewer, EVTX Dataset, Windows PowerShell, Linux shell, Lab Missions, CLI Cheatsheet.

**Checklist 60 giây để biết deploy thành công:**

- [ ] Event Viewer mở lên: status bar ghi `278 saved logs · 37.364 events` (góc phải desktop / tray).
- [ ] Click 1 event → khung Preview hiện message đầy đủ.
- [ ] Mở **Lab Missions** → thấy `278 bài · 1567 câu hỏi`.
- [ ] Mở **Linux shell** → gõ `evtx_dump "evtx/*UACME_22*" -n 2` → ra JSON.
- [ ] Mở **CLI Cheatsheet** → 4 nhóm lệnh, bấm *Chạy bash* được.

Bằng curl (thay mật khẩu):

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://evtx-lab.onrender.com/api/health    # 200
curl -s -o /dev/null -w "%{http_code}\n" https://evtx-lab.onrender.com/              # 401 (đúng: chưa login)
curl -s -u lab:MATKHAU https://evtx-lab.onrender.com/api/version                     # {"version":"19"}
curl -s -u lab:MATKHAU https://evtx-lab.onrender.com/api/index | head -c 60          # {"stats": ...
```

---

## 6. Sửa code / cập nhật về sau

```bash
# sửa file trong evtx-lab/ rồi:
git add -A && git commit -m "update" && git push
```
Render tự build lại (Auto-Deploy). Mất ~3 phút vì phải clone + parse dataset lại.
Muốn nhanh hơn: đổi `Dockerfile` để `RUN` parse chỉ khi chưa có `data/index.json`, hoặc dùng **cache** của Render (`--mount=type=cache`) — không cần thiết cho lab.

Đổi mật khẩu: Dashboard → **Environment** → sửa `LAB_PASSWORD` → Save (service restart ~30 s).

---

## 7. Lỗi thường gặp & cách xử lý

| Triệu chứng | Nguyên nhân | Cách sửa |
|---|---|---|
| Service "live" nhưng mở link **502** | App không nghe đúng `$PORT` | Không sửa `CMD` trong `deploy/Dockerfile`; nó đã là `--port ${PORT:-8099}` |
| Build fail ở `git clone` | Render builder không ra được GitHub, hoặc repo dataset đổi tên | Thêm env `DATASET_URL=<mirror>` rồi deploy lại |
| Build chạm 15 phút | Hiếm (đo được ~2–4 phút) | Build image sẵn ở máy có Docker rồi push lên GHCR, Render chọn *Deploy an existing image* |
| Trang trắng, console toàn **401** | Chưa đăng nhập Basic / curl thiếu `-u` | Đăng nhập lại; hoặc `curl -u lab:matkhau` |
| `/api/cheatsheet` **404** | `.dockerignore` bị sửa làm mất `data/cheatsheet.json` | Khôi phục `.dockerignore` như bản gốc (chỉ loại `data/files/`, `data/index.json`) |
| Lần đầu vào chậm 30–60 s | Free tier sleep | Bình thường; gói Starter $7/tháng thì không ngủ |
| Query/terminal ì ạch | 0.1 CPU của Free | Chấp nhận được cho lab; nâng plan nếu demo đông người |
| `Out of memory` trong log | Rất khó xảy ra (đo 107 MB) nhưng nếu bạn tự sửa code nạp thêm dữ liệu | Giữ `plan: free` + không preload toàn bộ event vào RAM |

---

## 8. Bảo mật & chi phí

- **Luôn đặt `LAB_PASSWORD`.** Ai có link + mật khẩu là chạy được lệnh trong container. Hậu quả giới hạn trong
  container ephemeral (xoá/restart là sạch), **không đụng máy bạn** — nhưng vẫn nên đổi mật khẩu định kỳ.
- Chia sẻ cho lớp học: gửi `user`/`pass` riêng, không dán lên group công khai; dùng xong có thể **Suspend** service.
- Free tier: 750 giờ instance/tháng cho web service (1 service chạy 24/7 là ~730 giờ → vừa đủ), build không tính giờ.
  Hết quota thì service bị treo tới tháng sau — với lab thì bật/tắt theo nhu cầu là hợp lý.
- Muốn chắc chắn sống dai: Render Starter ($7/tháng) hoặc VPS + Docker + Caddy (xem `DEPLOY.md` mục B/C).

---

## 9. Tóm tắt 1 khối lệnh (nếu bạn đã quen git)

```bash
unzip evtx-lab-code-only.zip && cd evtx-lab
git init && git add . && git commit -m "evtx lab" && git branch -M main
git remote add origin https://github.com/<ban>/evtx-lab.git && git push -u origin main
# → Render: New + → Blueprint → chọn repo → Apply → chờ ~3 phút → mở link, nhập lab / <mật khẩu>
```
