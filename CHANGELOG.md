# CHANGELOG

Định dạng theo [Keep a Changelog](https://keepachangelog.com/). Phiên bản theo SemVer khi bắt đầu có mã nguồn.

## [Unreleased]

### Added (Phase 4 – Module 02 Soạn thảo chính sách, 2026-12-16)
- App `policies`: Policy, PolicyVersion (13 trạng thái, ràng buộc 1 EFFECTIVE / 1 đang soạn, CHECK hash/ngày/lý do), PolicyCategory, PolicyVersionContributor, StoredFile, PolicyAttachment; migration trigger bất biến nội dung sau khi nộp, cột phê duyệt/`reviewed_hash` chỉ đổi đúng chuyển trạng thái, không xóa, tệp đính kèm chỉ đổi khi bản nháp (SQLite chạy thử; PostgreSQL chưa chạy); migration cấp quyền cho vai trò.
- Canonical content hash SHA-256 (NFC, LF, sắp xếp tệp); `rendering.render_markdown` (Markdown + nh3 allow-list); `markdown_safe` filter.
- Upload an toàn: đuôi + chữ ký + cấu trúc DOCX (zip bomb, macro, đường dẫn), UUID ngoài web root, kiểm SHA-256 khi tải, 409 + `INTEGRITY_MISMATCH` khi tệp bị sửa; tối đa 5 tệp/10 MB.
- Màn hình: danh sách (tìm kiếm, lọc, sắp xếp whitelist), tạo, chi tiết (tab Tổng quan/Phiên bản/Hoạt động), soạn bản nháp có xem trước, thông tin chung, danh mục, tải tệp lên/xuống/gỡ.
- Phạm vi xem theo `selectors.py`; 404 + `ACCESS_DENIED` khi ngoài phạm vi; ma trận RBAC mở rộng 30 route.
- Quyền mới: `view_all_policies`, `change_policy_metadata`, `manage_any_policy`, `verify_integrity`, `manage_category`, `add_policy`, `add_policyversion`, `change_policyversion`.
- Test: 146 (145 pass, 1 postgres_only skip); ADR-025…028.

### Fixed (Phase 4)
- BUG-007…009 (TEST_RESULTS).

### Added (Phase 3 – Module 01 Tài khoản & phân quyền, 2026-12-16)
- Data migration seed 6 vai trò + quyền Module 01/07 theo RBAC_MATRIX §3, user `system` (không đăng nhập được); lệnh `create_admin` (ADR-022).
- Xác thực: `AccountStatusBackend` (chặn tài khoản khóa/không hoạt động/hệ thống ở mọi request), trang đăng nhập với thông báo chung, lockout django-axes trả 429, đăng xuất chỉ POST, đổi mật khẩu (hủy phiên khác), middleware buộc đổi mật khẩu.
- `/admin-panel/`: người dùng (lọc, tạo, sửa, khóa/mở khóa, vô hiệu hóa/kích hoạt, buộc đổi MK, đặt MK tạm, gán vai trò), phòng ban (tạo, sửa, chống vòng lặp, ngừng/kích hoạt), vai trò và quyền (Auditor chỉ đọc); hồ sơ cá nhân; trang chủ.
- `apps.core.permissions` (mixin/decorator deny-by-default, `require_perm`), `BusinessRuleViolation`, `record_denied`, filter template `bs_field`.
- Audit: `LOGIN_SUCCESS/FAILURE`, `LOGOUT`, `ACCOUNT_LOCKED/UNLOCKED`, `PASSWORD_CHANGED/CHANGE_FORCED/RESET_BY_ADMIN`, `USER_*`, `ROLE_ASSIGNED`, `ROLE_PERMISSIONS_CHANGED`, `DEPARTMENT_*`, `PROFILE_UPDATED`; vi phạm quy tắc ghi DENIED.
- Biến môi trường `SOD_BLOCK_AUDITOR_COMBINATION` (mặc định true).
- Test: 101 (100 pass, 1 postgres_only skip); ma trận vai trò × route; test mọi URL khai báo quyền; ADR-022…024.

### Fixed (Phase 3)
- BUG-004…006 (TEST_RESULTS).

### Added (Phase 2 – nền tảng, 2026-12-16)
- Khung Django 5.2.20: `src/config` (settings base/dev/test/prod, kiểm tra cấu hình production), `requirements/` ghim phiên bản, `pyproject.toml` (pytest, coverage, ruff, bandit), `.env.example`, `scripts/init_env.py`.
- `apps.core`: Request ID, IP client an toàn sau proxy, header bảo mật (CSP, Permissions-Policy, no-store), log JSON, canonical JSON/SHA-256/HMAC, `/healthz`, trang lỗi 403/404/500, audit mọi 403 (kể cả CSRF), menu theo quyền, `run_scheduler`.
- `apps.audit`: AuditLog append-only (model + trigger SQLite/PostgreSQL), hash chain + HMAC, xác minh chuỗi, checkpoint ký HMAC xuất ra file; lệnh `verify_audit_chain`, `export_audit_checkpoint`.
- `apps.accounts`: model User (Argon2id), Department.
- Bootstrap 5.3.9 + Bootstrap Icons 1.13.2 tự lưu trữ (integrity npm đã kiểm), template nền.
- Dockerfile, docker-compose (db, web, scheduler, nginx), cấu hình Nginx, GitHub Actions CI – **chưa chạy**.
- 52 test (51 pass, 1 postgres_only skip); ADR-021.

### Fixed
- BUG-001…003 (TEST_RESULTS).

### Added (Phase 1 hoàn tất)
- 2026-12-16 – ARCHITECTURE v1 (Use Case, Activity, Sequence ban hành/xác nhận/đăng nhập, DFD mức 0–1, Deployment), UI_DESIGN (25 màn hình, URL map, wireframe), API_SPECIFICATION, TEST_PLAN, TEST_CASES (133 ca), TEST_RESULTS (sổ Not Run), RTM chi tiết sinh tự động.

### Changed
- 2026-12-16 – ADR-020: CSDL máy phát triển đổi sang SQLite; PostgreSQL 16 dùng trong CI và Docker Compose (thay ADR-016).

### Added
- 2026-12-16 – Phase 1: WORKFLOW_DESIGN (FSM + State Transition Matrix T01–T18), RBAC_MATRIX, DATABASE_DESIGN (ERD, data dictionary, ràng buộc, trigger, retention), THREAT_MODEL (32 kịch bản STRIDE), SECURITY_DESIGN; ADR-016…ADR-019.
- 2026-12-16 – Phase 0: bộ tài liệu quản lý dự án ban đầu (README, AGENTS, PROJECT_CONTEXT, REQUIREMENTS, PROJECT_PLAN, TASKS, ARCHITECTURE (đề xuất), DECISIONS, PROGRESS, REQUIREMENTS_TRACEABILITY (khung), STANDARDS_MAPPING (bản đầu)) và khung các tài liệu Phase 1+.
