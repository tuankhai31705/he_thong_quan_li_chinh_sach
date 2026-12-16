# PROGRESS – Tiến độ dự án

## Cập nhật 2026-12-16 – Phiên 2 (Phase 2)

### Đã hoàn thành
- **Phase 0, Phase 1**: hoàn thành (tài liệu yêu cầu, thiết kế v1, 133 test case).
- **Phase 2 – nền tảng: Đạt có điều kiện.**
  - Venv + ghim dependency đã cài thử (Django 5.2.20, DRF 3.18.3, psycopg 3.3.10, argon2-cffi, django-axes 9.1.0, django-csp 4.0, nh3, Markdown, gunicorn, reportlab; dev: pytest 9.2, pytest-django, ruff 0.17.7, bandit 1.9.4, pip-audit 2.10.1).
  - Settings tách môi trường, `DATABASE_URL` (SQLite dev / PostgreSQL CI), guard production, header bảo mật, session/cookie, Argon2id, axes.
  - `apps.core`, `apps.audit` (hash chain + HMAC + trigger 2 DBMS + checkpoint), `apps.accounts` (model User/Department).
  - Template nền + Bootstrap tự lưu trữ; trang lỗi; audit 403.
  - Dockerfile, Compose, Nginx, CI workflow (đã viết).
- Kiểm thử thực tế (Windows, Python 3.14.5, SQLite): **51 passed, 1 skipped (postgres_only)**, coverage 92%; ruff sạch; bandit 0; pip-audit 0; smoke test runserver OK.
- 3 lỗi phát hiện và đã sửa (BUG-001…003).

### Đang thực hiện
- Không có.

### Chưa thực hiện / điều kiện còn mở của Phase 2
- CI GitHub Actions chưa chạy ⇒ test `postgres_only` và toàn bộ test trên PostgreSQL 16 = **Not Run**; Docker image và Compose **chưa build/chạy**. Cần push lên GitHub (chỉ khi người dùng yêu cầu).
- Phase 3–14.

### Vấn đề tồn tại
- Q-01: không có file đề cương gốc.
- Model User/Department được tạo sớm ở Phase 2 (bắt buộc vì `AUTH_USER_MODEL`); chức năng Module 01 chưa có.
- Tách role PostgreSQL `isplm_migrator`/`isplm_app` chưa tự động hóa (Phase 11).
- Các mục còn mở từ Phase 1: mức kiểm chứng tiêu chuẩn "K", OWASP Top 10:2025 chưa đủ, THREAT_MODEL chưa gắn đủ mã TC.

### Quyết định kỹ thuật
- ADR-001…ADR-021 (ADR-021: HSTS preload cấu hình được, chỉ bỏ qua W021 khi tắt).

### Kết quả kiểm thử gần nhất
- 2026-12-16: 51 passed, 1 skipped (SQLite). TEST_RESULTS: 5/133 TC Pass, 128 Not Run.

### Công việc tiếp theo – Phase 3 (Module 01)
1. Data migration seed 6 vai trò + quyền theo RBAC_MATRIX §3; user `system`.
2. Backend xác thực kiểm `is_locked`/`is_system`; login/logout (POST), đổi mật khẩu, buộc đổi MK lần đầu; tích hợp axes + audit (`LOGIN_*`, `ACCOUNT_LOCKED`).
3. Session control: hủy phiên khi khóa/đổi MK/vô hiệu hóa.
4. Services + views `/admin-panel/`: người dùng, phòng ban, vai trò/quyền, gán vai trò (SOD-05, BR-01.04/05), hồ sơ cá nhân.
5. Mixin quyền deny-by-default + test "mọi URL khai báo quyền"; test ma trận vai trò × route.
6. Test TC-UA-01…23, TC-AL-03 (phần phiên).
