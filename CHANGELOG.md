# CHANGELOG

Định dạng theo [Keep a Changelog](https://keepachangelog.com/). Phiên bản theo SemVer khi bắt đầu có mã nguồn.

## [Unreleased]

### Fixed
- Sửa import ordering trong `apps.core.middleware` làm Ruff dừng job CI `lint-and-security`.

### Security / Fixed (Review độc lập Phase 7–14, 2026-12-16 – docs/REVIEW_PHASE7_14.md)
- R-02 (High): Markdown quadratic DoS – giới hạn liên kết/dấu ngoặc, hiển thị thô khi vượt, service từ chối lưu. R-01: giới hạn difflib. R-03: production từ chối `DEMO_DATA_ENABLED`. R-04: NUL byte → 400. R-05: backup/restore không đưa mật khẩu lên dòng lệnh. R-08/R-09: test `seed_load`, cập nhật PROJECT_PLAN/README.

### Added (Phase 14 – Hoàn thiện, 2026-12-16)
- USER_GUIDE theo 6 vai trò; DEMO_SCENARIO 16 bước + 6 tình huống an toàn + dự phòng; test tự động `test_demo_scenario.py`, `test_demo_safety.py`.
- DEPLOYMENT_GUIDE: dữ liệu demo và kết quả cài lại từ môi trường sạch; README cập nhật trạng thái.

### Added (Phase 13 – Seed demo và đánh giá, 2026-12-16)
- `manage.py seed_demo` (chỉ khi `DEMO_DATA_ENABLED=true`): 5 phòng ban, 30 tài khoản, 11 chính sách ở đủ trạng thái, tạo qua service/Workflow Engine; 12 test.
- EVALUATION_REPORT (số liệu thực + thực nghiệm E1–E6), STANDARDS_MAPPING điền cột TC/minh chứng, DEMO_SCENARIO (mục dữ liệu seed).

### Added (Phase 12 – Thực thi kiểm thử và đo NFR, 2026-12-16)
- `manage.py seed_load` (chỉ khi DEBUG/DEMO_DATA_ENABLED) và `scripts/loadtest.py` (stdlib) để đo hiệu năng; 8 test mới (TC-WF-31, TC-NFR-07, nhánh lỗi Workflow Engine).
- Workflow Engine ghi audit FAILURE `INTERNAL_ERROR` khi gặp lỗi không lường trước (sau rollback); ADR-044.
- TEST_RESULTS: 129 Pass, 2 Fail (TC-NFR-01/02, môi trường đo thay thế), 2 Not Run (TC-NFR-05/09).

### Added (Phase 11 – Hardening, 2026-12-16)
- `scripts/backup.sh` và `scripts/restore.sh` (pg_dump -Fc + media + checkpoint + SHA256SUMS; restore vào DB trống rồi chạy verify_integrity/verify_audit_chain); ADR-043.
- Test `test_upload_hardening.py` (16 mẫu tệp độc hại). Kết quả rà soát: check --deploy sạch, bandit 0, pip-audit 0.

### Added (Phase 10 – Module 08 Thống kê và báo cáo, 2026-12-16)
- App `reports`: dashboard `/dashboard/` (8 thẻ số liệu, theo danh mục/phòng ban, tỷ lệ xác nhận, hoạt động theo ngày) với phạm vi theo quyền; API `/api/v1/dashboard/summary` và `/charts/<chart>` (whitelist, 400 khi sai tham số).
- Báo cáo lịch sử phiên bản, tình trạng rà soát, bằng chứng kiểm toán của một chính sách (kiểm lại chữ ký phê duyệt); xuất CSV (chống công thức) và PDF; ghi `REPORT_EXPORTED`.
- Test: 289 passed + 4 skipped (SQLite, coverage 95%), 293 passed (PostgreSQL); ADR-042.

### Added (Phase 9 – Module 07 Nhật ký kiểm toán, 2026-12-16)
- Giao diện `/audit/`: tìm/lọc (thời gian, người, nhóm, hành động, tài nguyên, kết quả), chi tiết sự kiện (JSON đã che dữ liệu nhạy cảm), phân quyền Auditor (tất cả) / Administrator (chỉ xác thực và truy cập).
- Xuất CSV (chống công thức) và PDF, ghi `AUDIT_EXPORTED`; trang xác minh chuỗi (hash + HMAC + checkpoint) ghi `AUDIT_CHAIN_VERIFIED`; lệnh `verify_audit_chain` dùng chung hàm. Dockerfile cài font DejaVu cho PDF; biến `AUDIT_PDF_FONT`.
- Test: 277 passed + 4 skipped (SQLite, coverage 95%), 281 passed (PostgreSQL); ADR-041.

### Added (Phase 8 – Module 06 Rà soát, thu hồi, lưu trữ, 2026-12-16)
- App `reviews`: nhiệm vụ rà soát (giao, hủy, ghi kết quả NO_CHANGE/UPDATE_REQUIRED/WITHDRAW_RECOMMENDED), lịch rà soát (quá hạn, sắp đến hạn, nhiệm vụ của tôi), nhắc hạn `send_review_reminders` (đã thêm vào scheduler, biến `REVIEW_WARNING_DAYS`), phiên bản cập nhật liên kết kết quả rà soát, danh sách thu hồi.
- Engine: T14 thu hồi (SoD, quyết định số/ngày, nhập lại mã, hủy nháp/task/recipient) và T15 lưu trữ; kết quả rà soát và quyết định thu hồi append-only.
- Test: 265 passed + 4 skipped (SQLite, coverage 95%), 269 passed (PostgreSQL); ADR-039, ADR-040; BUG-018, BUG-019.

### Added (Phase 7 – Module 05 Quản lý phiên bản, 2026-12-16)
- Tạo phiên bản mới (T16) từ bản hiện hành: đánh số MINOR/MAJOR, lý do bắt buộc, sao chép nội dung + tệp, chặn khi đang có bản xử lý; danh sách phiên bản với loại/lý do/"hiện hành"; so sánh hai phiên bản (diff theo dòng + metadata).
- App `integrity`: kiểm tra toàn vẹn theo yêu cầu (toàn bộ/một phiên bản) và hằng ngày (`verify_integrity`, đã thêm vào scheduler): hash nội dung, hash tệp, chữ ký phê duyệt; kết quả append-only (trigger), banner cảnh báo, thông báo (khử trùng 24 giờ), audit `INTEGRITY_CHECK_RUN`/`INTEGRITY_MISMATCH`; menu "Toàn vẹn".
- Test: 239 passed + 4 skipped (SQLite), 243 passed (PostgreSQL); ADR-036…038; BUG-017 (chỉ lộ trên PostgreSQL).

### Fixed (chạy PostgreSQL lần đầu, 2026-12-16)
- Migration audit/policies không chạy được trên PostgreSQL do `%` trong hàm PL/pgSQL (BUG-015). Thêm test đồng thời thật (phê duyệt, ban hành, xác nhận) trên PostgreSQL; helper bỏ qua trigger theo DBMS cho test.

### Fixed (review độc lập Phase 6, 2026-12-16)
- Email không còn chứa tiêu đề chính sách CONFIDENTIAL; kích hoạt hiệu lực không bị một phiên bản lỗi chặn; nhắc thủ công có thời gian chờ; chỉ mục xác nhận theo người dùng; bỏ khai báo trùng `SITE_BASE_URL`; bổ sung biến môi trường và job scheduler vào tài liệu. Chi tiết: `docs/REVIEW_PHASE6.md` (BUG-012…014).

### Added (Phase 6 – Module 04 Ban hành, phân phối, xác nhận, 2026-12-16)
- App `distribution`: PolicyPublication, DistributionTarget, PolicyRecipient, Acknowledgement (append-only, trigger SQLite/PostgreSQL – PostgreSQL chưa chạy), quyền `manage_distribution`, `view_ack_status`, `acknowledge_policy`.
- Engine: T11 `publish` (kiểm hash + chữ ký phê duyệt, SoD, ngày hiệu lực, đối tượng), T12 `activate` do hệ thống chạy, T13 thay thế bản cũ cùng transaction; lệnh `run_effective_transitions`, `send_ack_reminders` (đã thêm vào scheduler).
- Màn hình: quản lý ban hành, chọn đối tượng (toàn tổ chức/phòng ban/vai trò/cá nhân), theo dõi đã/chưa xác nhận + tỷ lệ theo phòng ban, thêm người nhận, nhắc nhở; "Chính sách cần xác nhận", chi tiết + xác nhận, "Lịch sử xác nhận của tôi".
- Email tùy chọn sau commit (`EMAIL_ENABLED`), lỗi gửi được ghi audit; CONFIDENTIAL hiển thị cho người nhận (T4.08); `core.dates.add_months`.
- Test: 201 passed, 2 skipped; ADR-032…034.

### Added (Phase 5 – Workflow Engine + Module 03 Thẩm định/Phê duyệt, 2026-12-16)
- App `workflow`: Workflow Engine (T03–T10, T17, T18; T11–T16 để Phase 6/7), `WorkflowTransition`, `ReviewRequest/Assignment/Comment`, `ApprovalRequest/Decision` (chữ ký HMAC), trigger append-only, migration cấp quyền cho vai trò.
- Guards: SoD (tác giả/đóng góp ≠ reviewer ≠ approver, kiểm lại lúc quyết định), hash đã thẩm định = hash hiện tại, đủ reviewer, chống xử lý lặp.
- App `notifications`: thông báo trong ứng dụng, chuông + số chưa đọc, danh sách, đánh dấu đã đọc.
- Màn hình: chờ thẩm định/chi tiết/nhận xét, chờ phê duyệt/chi tiết, panel "Quy trình" và "Lịch sử quy trình" trên trang phiên bản.
- Quyền mới: `submit_for_review`, `perform_review`, `submit_for_approval`, `approve_version`, `publish_version`, `withdraw_policy`, `archive_policy`.
- Test: 175 passed, 2 skipped (postgres_only); ADR-029…031; BUG-010, BUG-011.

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
