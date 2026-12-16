# PROGRESS – Tiến độ dự án

## Cập nhật 2026-12-16 – Phiên 1 (Phase 0 → hết Phase 1)

### Đã hoàn thành
- **Phase 0**: tài liệu khởi tạo, yêu cầu (87 FR, 16 NFR), kế hoạch, backlog, đối chiếu tiêu chuẩn bản đầu.
- **Q-02**: ban đầu chọn Docker Desktop (ADR-016), người dùng đổi sang **SQLite cho dev, PostgreSQL 16 trong CI và khi triển khai** (ADR-020).
- **Phase 1 – thiết kế v1 (T1.01–T1.08)**:
  - WORKFLOW_DESIGN: 7 máy trạng thái, FSM phiên bản 13 trạng thái, ma trận T01–T18, quy tắc khóa/idempotency, mã lỗi.
  - RBAC_MATRIX: danh mục quyền, ma trận tài nguyên × hành động × vai trò, SOD-01…07.
  - DATABASE_DESIGN: ERD, data dictionary, ràng buộc/trigger, tính di động PostgreSQL–SQLite, retention.
  - THREAT_MODEL (32 kịch bản STRIDE) + SECURITY_DESIGN.
  - ARCHITECTURE: context, thành phần, use case, activity, sequence (phê duyệt, ban hành, xác nhận, đăng nhập), DFD mức 0–1, deployment.
  - UI_DESIGN: 25 màn hình + màn hình phụ, URL map, wireframe 4 màn hình then chốt.
  - API_SPECIFICATION: 5 endpoint JSON giới hạn + quy ước form POST.
  - TEST_PLAN, TEST_CASES (133 ca), TEST_RESULTS (toàn bộ Not Run), RTM chi tiết sinh tự động: 87/87 FR và 16/16 NFR có ≥1 TC.

### Đang thực hiện
- Không có. Phase 1 chờ người dùng rà soát.

### Chưa thực hiện
- Phase 2–14. **Chưa có mã nguồn; chưa có ca kiểm thử nào được chạy; chưa có module nào được nghiệm thu.**

### Vấn đề tồn tại
- Q-01: không có file đề cương gốc.
- Test `postgres_only` (đồng thời, khóa hàng) sẽ là Not Run trên máy tới khi CI chạy – cần push lên GitHub (chỉ khi người dùng yêu cầu).
- STANDARDS_MAPPING: một số mã ISO/IEC 27001/27002 còn mức kiểm chứng "K"; 7 mục OWASP Top 10:2025 chưa liệt kê đầy đủ.
- THREAT_MODEL: cột "Test xác minh" mô tả bằng lời; chưa gắn đủ mã TC cho mọi TH-xx (một phần đã gắn qua cột Req của TEST_CASES).

### Quyết định kỹ thuật
- ADR-001…ADR-020 (DECISIONS.md).

### Kết quả kiểm thử gần nhất
- Chưa có.

### Công việc tiếp theo (Phase 2 – nền tảng)
1. T2.01/T2.11: cấu trúc `src/config`, `src/apps/*`, settings base/dev/test/prod, `DATABASE_URL` (mặc định SQLite).
2. T2.02: tạo venv, cài thử và ghim dependency (Django 5.2.x, psycopg, argon2-cffi, django-axes, django-environ, django-csp, nh3, Markdown, DRF, pytest-django…).
3. T2.03, T2.07: `.gitignore`, `.env.example`, security baseline.
4. T2.05, T2.06: logging + Request ID; app `audit` (hash chain, HMAC, trigger 2 DBMS) + test.
5. T2.08, T2.09: pytest/ruff/bandit/pip-audit; GitHub Actions với PostgreSQL.
6. T2.04, T2.10: Dockerfile, Compose (chưa kiểm chứng chạy cục bộ), base template.
