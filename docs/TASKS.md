# TASKS – Product Backlog

Cập nhật: 2026-12-16. Trạng thái: `[ ]` chưa làm · `[~]` đang làm · `[x]` xong (đạt DoD) · `[!]` bị chặn.

## Bảo trì CI
- [x] Sửa Ruff `I001` khiến job `lint-and-security` thất bại (run `49767871808`); xác minh lại Ruff, Bandit và pip-audit.

## Phase 0 – Khởi tạo và phân tích
- [x] T0.01 Đọc master prompt (nguồn yêu cầu)
- [!] T0.02 Đọc file đề cương gốc – **không có trong repo** (Q-01)
- [x] T0.03 Kiểm tra môi trường, repo, phiên bản thư viện
- [x] T0.04 Phân tích độ đầy đủ yêu cầu, giả định, câu hỏi mở
- [x] T0.05 FR (8 module) / BR / NFR có mục tiêu định lượng
- [x] T0.06 User story + AC cấp module; AC tổng thể / DoD
- [x] T0.07 Kiến trúc & công nghệ đề xuất; ADR
- [x] T0.08 Phụ thuộc module, WBS, roadmap, chi tiết phase, deliverables, rủi ro
- [x] T0.09 Đối chiếu tiêu chuẩn bản đầu (kiểm chứng nguồn)
- [x] T0.10 Khung RTM và tài liệu Phase 1+
- [x] T0.11 Chốt cách chạy CSDL cục bộ (Q-02 → SQLite cho dev, PostgreSQL ở CI/triển khai – ADR-020)

## Phase 1 – Thiết kế
- [x] T1.01 WORKFLOW_DESIGN: FSM phiên bản + trạng thái chính sách, review request, approval request, review task, acknowledgement; State Transition Matrix đầy đủ 9 cột
- [x] T1.02 RBAC_MATRIX: vai trò × tài nguyên × hành động; quy tắc SoD; phạm vi dữ liệu
- [x] T1.03 DATABASE_DESIGN: ERD, data dictionary, PK/FK/unique/check/index, retention
- [x] T1.04 ARCHITECTURE: hoàn thiện Use Case, Activity, Sequence (phê duyệt, ban hành, xác nhận), DFD, Deployment, Trust Boundary
- [x] T1.05 SECURITY_DESIGN + THREAT_MODEL (STRIDE: tài sản, actor, attack surface, kịch bản, rủi ro, kiểm soát, rủi ro còn lại, test xác minh)
- [x] T1.06 UI: sitemap + wireframe 25 màn hình, quy ước component
- [x] T1.07 API_SPECIFICATION (endpoint JSON giới hạn)
- [x] T1.08 TEST_PLAN + TEST_CASES khung cho 3.3.1–3.3.6 + bổ sung; RTM đầy đủ

## Phase 2 – Nền tảng
- [x] T2.01 Cấu trúc `src/config`, `src/apps/*`, settings base/dev/test/prod, django-environ
- [x] T2.02 `requirements/base.txt`, `dev.txt` ghim phiên bản (sau khi cài thử)
- [x] T2.03 `.gitignore`, `.env.example`, kiểm tra secret khi khởi động prod
- [~] T2.04 Dockerfile (non-root user), docker-compose (web, db, nginx, scheduler), healthcheck – **đã viết, chưa build/chạy** (không có Docker; job `docker-build` trong CI sẽ kiểm chứng)
- [x] T2.05 Logging JSON + middleware Request ID
- [x] T2.06 App `audit`: model, `record_event`, hash chain + HMAC, trigger chặn UPDATE/DELETE, test
- [x] T2.07 Security baseline: headers, CSP, cookie, session timeout
- [x] T2.08 pytest, factory-boy, coverage, ruff, bandit, pip-audit
- [~] T2.09 GitHub Actions CI với PostgreSQL service – **đã viết `.github/workflows/ci.yml`, chưa chạy** (cần push lên GitHub)
- [x] T2.11 Settings DB theo `DATABASE_URL` (mặc định SQLite cho dev); migration trigger có bản PostgreSQL và SQLite; marker pytest `postgres_only`
- [x] T2.10 Base template Bootstrap 5 vendored, layout, menu theo quyền

## Phase 3 – M01
- [x] T3.01 Custom User (`AUTH_USER_MODEL`), Department, profile (`/accounts/profile/`, chỉ họ tên/chức danh/SĐT)
- [x] T3.02 Seed roles/permissions qua data migration (`accounts/0002_seed_roles`, user `system`) + lệnh `create_admin` (ADR-022)
- [x] T3.03 Login/logout (POST)/đổi MK, Argon2id, password validators, axes lockout (429, thông báo chung), buộc đổi MK
- [x] T3.04 Quản lý user: tạo/sửa/vô hiệu hóa/kích hoạt, khóa/mở khóa (xóa lockout axes), buộc đổi MK, đặt MK tạm
- [x] T3.05 Quản lý phòng ban, vai trò, quyền, gán vai trò (SOD-05, SOD-06, BR-01.04/05; ADR-023)
- [x] T3.06 Session control (timeout 30', rotate khi login, hủy phiên khi khóa/vô hiệu hóa/đổi MK/đặt MK tạm; ADR-024)
- [x] T3.07 Mixin/decorator quyền deny-by-default + test mọi URL khai báo quyền + ma trận vai trò × route; log ACCESS_DENIED; trang 403/404
- [x] T3.08 Audit tích hợp (`LOGIN_*`, `LOGOUT`, `ACCOUNT_*`, `PASSWORD_*`, `USER_*`, `ROLE_*`, `DEPARTMENT_*`, `PROFILE_UPDATED`, DENIED); test 3.3.1 (TC-UA-17/18 chờ Module 02)
- [ ] T3.09 (chuyển) S25 Cài đặt hệ thống (`core.manage_settings`) – làm cùng Phase 6/8 khi có tham số tiêu thụ (ngưỡng nhắc hạn, email)
- [ ] T3.10 (chuyển) Chạy lại TC-UA-11/12/16/19/21 đúng đặc tả khi có route Module 02/07 (đang Pass biến thể/một phần)

## Phase 4 – M02
- [x] T4.01 Models Policy, PolicyVersion, PolicyCategory, PolicyAttachment, StoredFile, Contributor + constraints; trigger bất biến/không xóa (SQLite đã chạy; PostgreSQL **chưa chạy**)
- [x] T4.02 Canonical content hash (`policies/integrity.py`, gồm tệp đính kèm)
- [x] T4.03 Tạo/sửa bản nháp, Markdown preview sanitize (nh3), optimistic lock
- [x] T4.04 Upload/download an toàn (kích thước, đuôi, chữ ký, zip bomb, macro; UUID ngoài web root; kiểm SHA-256 khi tải)
- [x] T4.05 Danh sách, tìm kiếm (icontains), lọc, chi tiết, hoạt động (từ audit log); selectors phạm vi, 404 + audit ngoài phạm vi
- [x] T4.06 Danh mục, owner, phạm vi áp dụng; test IDOR/XSS/upload
- [ ] T4.07 (chuyển Phase 5) Hủy bản nháp (`DISCARDED`), WorkflowTransition cho T01, gộp lịch sử transition vào tab Hoạt động
- [x] T4.08 Chính sách CONFIDENTIAL cho người nhận phân phối; Reviewer/Approver được giao thấy phiên bản chờ xử lý (cập nhật `selectors.py`)
- [ ] T4.09 Full-text PostgreSQL (GIN/`to_tsvector`) – hiện dùng `icontains` trên cả hai DBMS; làm khi có PostgreSQL để đo (NFR-PERF)
- [ ] T4.10 Chạy lại TC-UA-17 đúng đặc tả, TC-WF-24 (bình luận), TC-WF-28 (10 chính sách), TC-WF-29 (transition) khi có Phase 5/6

## Phase 5 – Workflow + M03
- [x] T5.01 Engine `perform_transition` + bảng transition
- [x] T5.02 Review request/comment, approval request/decision
- [x] T5.03 Guards SoD, hash, đủ thẩm định; idempotency (race test đã viết, `postgres_only`, **Not Run**)
- [x] T5.04 Notifications in-app
- [x] T5.05 Màn hình chờ thẩm định/phê duyệt, thẩm định, phê duyệt; test 3.3.2

## Phase 6 – M04
- [x] T6.01 Publication, ngày hiệu lực, EFFECTIVE/SUPERSEDED atomically
- [x] T6.02 Assignment (phòng ban/cá nhân/vai trò) → danh sách người nhận
- [x] T6.03 Acknowledgement + "cần đọc" + lịch sử của tôi
- [x] T6.04 Theo dõi đã/chưa xác nhận, nhắc nhở, email
- [x] T6.05 Command `run_effective_transitions`; test 3.3.3

## Phase 7 – M05
- [x] T7.01 Tạo phiên bản mới, đánh số, lý do thay đổi
- [x] T7.02 Xem bản cũ, diff
- [x] T7.03 HMAC approval, verify integrity (UI + command), cảnh báo
- [x] T7.04 Trigger DB bất biến nội dung; test 3.3.4

## Phase 8 – M06
- [x] T8.01 Chu kỳ, ngày rà soát, danh sách sắp đến hạn/quá hạn, nhắc hạn
- [x] T8.02 Nhiệm vụ & kết quả rà soát
- [x] T8.03 Thay thế, thu hồi, lưu trữ; test 3.3.5

## Phase 9 – M07
- [x] T9.01 UI tìm/lọc log, phân quyền đọc
- [x] T9.02 Xuất CSV/PDF an toàn
- [x] T9.03 Verify chain UI + command; checkpoint; test 3.3.6

## Phase 10 – M08
- [x] T10.01 Dashboard thẻ số liệu + biểu đồ
- [x] T10.02 Báo cáo phiên bản, rà soát, kiểm toán; xuất CSV/PDF; test phạm vi

## Phase 11–14
- [x] T11.* Hardening theo checklist SECURITY_DESIGN (2026-12-16, xem TEST_RESULTS §Phase 11; còn mở: quét bí mật bằng gitleaks, kiểm header bằng curl trên container, tách vai trò DB)
- [x] T12.* Thực thi TEST_CASES, đo NFR, ghi TEST_RESULTS (2026-12-16: 129/133 Pass; NFR-PERF Fail trong môi trường thay thế – cần đo lại bằng Locust trên Docker; NFR-05/09 Not Run – cần trình duyệt)
- [x] T13.01 Seed tổ chức giả lập (5 phòng ban, 30 tài khoản, 11 chính sách, đủ trạng thái) – chỉ chạy khi `DEMO_DATA_ENABLED=true` (2026-12-16)
- [x] T13.02 Thực nghiệm, EVALUATION_REPORT, STANDARDS_MAPPING cuối (2026-12-16; còn: triển khai Compose cục bộ, đo lại hiệu năng, đối chiếu ASVS từng yêu cầu)
- [x] T14.01 DEPLOYMENT_GUIDE, USER_GUIDE, DEMO_SCENARIO (chính sách mật khẩu, 16 bước + 6 tình huống an toàn + phương án dự phòng) – kịch bản chạy tự động qua HTTP (2026-12-16); chưa thao tác trên trình duyệt thật
- [x] T14.02 Cài lại từ môi trường sạch, ghi kết quả (2026-12-16, thư mục trống + venv mới, dev/SQLite; chưa Docker/clone commit)
