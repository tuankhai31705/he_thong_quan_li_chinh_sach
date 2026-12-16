# DEPLOYMENT_GUIDE – Hướng dẫn cài đặt và triển khai

Cập nhật: 2026-12-16 · Phase 2. Mục 1 đã được chạy thực tế trên máy phát triển; mục 2 **chưa được chạy** (máy phát triển không có Docker – ADR-020) và chỉ được coi là kiểm chứng khi chạy thành công trên CI hoặc một máy có Docker.

## 1. Môi trường phát triển (Windows, SQLite) – đã kiểm chứng 2026-12-16

Yêu cầu: Python ≥ 3.12 (đã thử 3.14.5), Git.

```powershell
git clone <repo> ; cd he_thong_quan_li_chinh_sach
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python scripts\init_env.py        # tạo .env với secret ngẫu nhiên (không commit)
cd src
..\.venv\Scripts\python manage.py migrate
..\.venv\Scripts\python manage.py runserver     # http://127.0.0.1:8000/healthz
```

Kiểm thử và kiểm tra chất lượng (từ thư mục gốc):

```powershell
.venv\Scripts\python -m pytest --cov            # test trên SQLite; test postgres_only = Not Run
.venv\Scripts\ruff check src ; .venv\Scripts\ruff format --check src
$env:PYTHONIOENCODING="utf-8"; .venv\Scripts\bandit -c pyproject.toml -r src
.venv\Scripts\pip-audit -r requirements\dev.txt
```

Ghi chú: trên console Windows, bandit cần `PYTHONIOENCODING=utf-8` để in được tiếng Việt.

Chạy test trên PostgreSQL (nếu có máy chủ PostgreSQL): đặt `DATABASE_URL=postgres://user:pass@host:5432/db` trước khi chạy `pytest`.

## 2. Triển khai bằng Docker Compose (PostgreSQL 16) – CHƯA CHẠY

```bash
cp .env.example .env
# Sửa .env: DJANGO_SECRET_KEY, AUDIT_HMAC_KEY, APPROVAL_HMAC_KEY (≥50 ký tự ngẫu nhiên, khác nhau),
# POSTGRES_PASSWORD, ALLOWED_HOSTS=<tên miền>,localhost, CSRF_TRUSTED_ORIGINS=https://<tên miền>, DEBUG=false
# Đặt chứng chỉ TLS: docker/nginx/certs/server.crt, server.key
docker compose up -d --build
docker compose ps                 # web phải ở trạng thái healthy
curl -k https://localhost/healthz # {"status": "ok"}
```

- `web`: khi khởi động chạy `migrate`, `collectstatic`, rồi `gunicorn` (user không phải root, filesystem chỉ đọc).
- `scheduler`: `run_scheduler` (ADR-006) chạy định kỳ `verify_audit_chain`, `export_audit_checkpoint`, `clearsessions`.
- `db`: không publish cổng ra ngoài; mạng `backend` là internal.
- Cấu hình production từ chối khởi động nếu `DEBUG=true`, `ALLOWED_HOSTS` rỗng/`*`, hoặc secret ngắn/giữ `change-me`/trùng nhau.
- `ALLOWED_HOSTS` phải có `localhost` để healthcheck nội bộ của container hoạt động.
- Phân quyền role PostgreSQL tách `isplm_migrator`/`isplm_app` (DATABASE_DESIGN §5): chưa tự động hóa – việc tồn đọng của Phase 11.

## 3. Sao lưu và phục hồi

Chưa triển khai (Phase 13, SECURITY_DESIGN §10).
