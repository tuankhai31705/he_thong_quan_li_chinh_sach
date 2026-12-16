# DEPLOYMENT_GUIDE – Hướng dẫn cài đặt và triển khai

Cập nhật: 2026-12-16 · Phase 2. Mục 1 đã được chạy thực tế trên máy phát triển; mục 2 **chưa được chạy** (máy phát triển không có Docker – ADR-020) và chỉ được coi là kiểm chứng khi chạy thành công trên CI hoặc một máy có Docker.

## 1. Môi trường phát triển (Windows, SQLite) – đã kiểm chứng 2026-12-16 (Phase 2, Phase 3)

Yêu cầu: Python ≥ 3.12 (đã thử 3.14.5), Git.

```powershell
git clone <repo> ; cd he_thong_quan_li_chinh_sach
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python scripts\init_env.py        # tạo .env với secret ngẫu nhiên (không commit)
cd src
..\.venv\Scripts\python manage.py migrate      # tạo bảng + 6 vai trò + user `system`
..\.venv\Scripts\python manage.py create_admin --username admin1 --email admin1@example.org --full-name "Quản trị viên"
#   (nhập mật khẩu ≥12 ký tự khi được hỏi; hoặc --password-env TEN_BIEN để đọc từ biến môi trường)
..\.venv\Scripts\python manage.py runserver     # http://127.0.0.1:8000/  → đăng nhập, đổi mật khẩu lần đầu
```

- Tài khoản tạo bằng `create_admin` có vai trò Administrator (quản trị tài khoản, phòng ban, vai trò) – **không** có quyền nghiệp vụ chính sách và không phải superuser (ADR-022). Tài khoản người dùng khác do Administrator tạo tại `/admin-panel/users/`.
- Administrator không tự gán vai trò cho mình (SOD-05): cần ít nhất 2 Administrator nếu muốn một người kiêm vai trò khác.

Tệp đính kèm lưu tại `PRIVATE_MEDIA_ROOT` (mặc định `var/private_media`, ngoài web root, không được Nginx phục vụ trực tiếp); sao lưu thư mục này cùng cơ sở dữ liệu (tệp được xác định bằng SHA-256 trong bảng `policies_storedfile`). Trong Docker, mount một volume ghi được cho thư mục này khi dùng `read_only` (chưa chạy thử).

Kiểm thử và kiểm tra chất lượng (từ thư mục gốc):

```powershell
.venv\Scripts\python -m pytest --cov            # test trên SQLite; test postgres_only = Not Run
.venv\Scripts\ruff check src ; .venv\Scripts\ruff format --check src
$env:PYTHONIOENCODING="utf-8"; .venv\Scripts\bandit -c pyproject.toml -r src
.venv\Scripts\pip-audit -r requirements\dev.txt
```

Ghi chú: trên console Windows, bandit cần `PYTHONIOENCODING=utf-8` để in được tiếng Việt (`manage.py` tự cấu hình UTF-8 – BUG-004).

Chạy test trên PostgreSQL (nếu có máy chủ PostgreSQL): đặt `DATABASE_URL=postgres://user:pass@host:5432/db` trước khi chạy `pytest`.

### Chạy PostgreSQL cục bộ không cần cài đặt hệ thống (đã dùng để kiểm thử, 2026-12-16)
1. Tải bản zip nhị phân PostgreSQL 16 từ EDB (`postgresql-16.9-1-windows-x64-binaries.zip`), giải nén thành `var/pgsql` (thư mục `var/` nằm trong `.gitignore`).
2. Khởi tạo: ghi mật khẩu ngẫu nhiên vào `var/pg_password.txt` rồi `var/pgsql/bin/initdb -D var/pgdata -U isplm_admin --pwfile=var/pg_password.txt --auth=scram-sha-256 -E UTF8 --locale=C`.
3. Chạy: `var/pgsql/bin/pg_ctl -D var/pgdata -o "-p 5433 -c listen_addresses=127.0.0.1" -l var/pg.log start` (dừng bằng `pg_ctl ... stop`). Tạo DB: `createdb -h 127.0.0.1 -p 5433 -U isplm_admin isplm_test`.
4. Test: `DATABASE_URL=postgres://isplm_admin:<mật khẩu>@127.0.0.1:5433/isplm_test python -m pytest` (từ `src/`). Không đưa mật khẩu vào mã nguồn hay lệnh được lưu lại.
5. Gỡ bỏ: dừng máy chủ rồi xóa `var/pgsql` và `var/pgdata`.
Đây là cấu hình cho máy phát triển, **không** thay thế triển khai Docker Compose ở mục 2 (vẫn chưa chạy).

### Dữ liệu demo và cài lại từ môi trường sạch (đã chạy 2026-12-16, Phase 14)
- Đặt `DEMO_DATA_ENABLED=true` trong `.env` **chỉ cho demo**, rồi `manage.py seed_demo` (in mật khẩu chung `demo_*`). Kịch bản trình diễn: DEMO_SCENARIO.
- Đã thử cài lại từ thư mục trống (bản sao cây làm việc hiện tại, không có `.venv`/`var`/`.git`): tạo venv mới → `pip install -r requirements/dev.txt` (≈ 70 s) → `init_env.py` → `migrate` (≈ 3,5 s) → `create_admin` → `seed_demo` → `check`, `makemigrations --check`, `verify_audit_chain`, `verify_integrity` đều sạch → chạy `runserver`, đăng nhập thật qua HTTP bằng 5 vai trò, các trang chính trả 200, header bảo mật có mặt → `pytest` 334 passed, 4 skipped; ruff sạch. Python 3.14.5 trên Windows 11.
- Chưa kiểm chứng: cài từ `git clone` của commit, Linux, Python 3.12/3.13 cục bộ (CI dùng 3.13), PostgreSQL trong cài mới, Docker.

## 2. Triển khai bằng Docker Compose (PostgreSQL 16) – CHƯA CHẠY

```bash
cp .env.example .env
# Sửa .env: DJANGO_SECRET_KEY, AUDIT_HMAC_KEY, APPROVAL_HMAC_KEY (≥50 ký tự ngẫu nhiên, khác nhau),
# POSTGRES_PASSWORD, ALLOWED_HOSTS=<tên miền>,localhost, CSRF_TRUSTED_ORIGINS=https://<tên miền>, DEBUG=false
# Đặt chứng chỉ TLS: docker/nginx/certs/server.crt, server.key
docker compose up -d --build
docker compose ps                 # web phải ở trạng thái healthy
curl -k https://localhost/healthz # {"status": "ok"}
docker compose exec web python manage.py create_admin --username <tên> --email <email> --full-name "<họ tên>"
```

- `web`: khi khởi động chạy `migrate`, `collectstatic`, rồi `gunicorn` (user không phải root, filesystem chỉ đọc).
- `scheduler`: `run_scheduler` (ADR-006) chạy định kỳ `verify_audit_chain`, `export_audit_checkpoint`, `clearsessions`, `run_effective_transitions` (15 phút/lần, chuyển PUBLISHED → EFFECTIVE) `send_ack_reminders` và `verify_integrity` (kiểm tra toàn vẹn, hằng ngày; kết quả xem ở menu "Toàn vẹn") và `send_review_reminders` (nhắc hạn rà soát, hằng ngày; ngưỡng `REVIEW_WARNING_DAYS`). Biến môi trường liên quan: `ACK_REMINDER_DAYS_BEFORE`, `ACK_REMINDER_INTERVAL_HOURS`, `ACK_MANUAL_REMINDER_COOLDOWN_MINUTES`, `EMAIL_*`, `SITE_BASE_URL`.
- `db`: không publish cổng ra ngoài; mạng `backend` là internal.
- Cấu hình production từ chối khởi động nếu `DEBUG=true`, `ALLOWED_HOSTS` rỗng/`*`, hoặc secret ngắn/giữ `change-me`/trùng nhau.
- `ALLOWED_HOSTS` phải có `localhost` để healthcheck nội bộ của container hoạt động.
- Phân quyền role PostgreSQL tách `isplm_migrator`/`isplm_app` (DATABASE_DESIGN §5): chưa tự động hóa – việc tồn đọng của Phase 11.

## 3. Sao lưu và phục hồi

Hai script ở `scripts/` (ADR-043):

- `DATABASE_URL=postgres://... scripts/backup.sh [thư_mục_sao_lưu]` – `pg_dump -Fc`, nén `PRIVATE_MEDIA_ROOT` và `AUDIT_CHECKPOINT_DIR`, ghi `SHA256SUMS`; giữ 7 bản hằng ngày + 4 bản tuần (Chủ nhật). Nên dùng `PGPASSWORD`/`~/.pgpass` thay vì để mật khẩu trong lịch cron.
- `DATABASE_URL=postgres://.../csdl_trong scripts/restore.sh <thư_mục_bản_sao> [media_dir] [checkpoint_dir]` – kiểm `SHA256SUMS`, từ chối nếu CSDL đích không trống, `pg_restore`, giải nén media/checkpoint, rồi chạy `verify_integrity` và `verify_audit_chain`; thất bại ở bất kỳ bước nào ⇒ thoát mã khác 0.
- Biến tuỳ chọn: `PG_BIN` (thư mục chứa `pg_dump`/`pg_restore`/`psql`), `PYTHON`, `MANAGE`.
- Đã diễn tập một lần trên PostgreSQL 16.9 cục bộ (xem TEST_RESULTS, Phase 11); chưa diễn tập trong Docker Compose.
