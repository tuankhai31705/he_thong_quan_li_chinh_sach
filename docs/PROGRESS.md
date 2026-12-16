# PROGRESS – Tiến độ dự án

## Phiên 16 – Sửa CI lint-and-security (2026-12-16)
- Sửa Ruff `I001` trong `src/apps/core/middleware.py`: bỏ dòng trống trong nhóm import chuẩn thư viện. Run `49767871808`, job `153328800383` đã dừng ở bước Ruff trước Bandit/pip-audit.
- Kiểm tra cục bộ: Ruff check/format đạt (193 tệp), Bandit không phát hiện vấn đề, pip-audit không có lỗ hổng đã biết; `pytest -q src/apps/core/tests/test_http_security.py`: 18 passed.

## Phiên 10 – Phase 10: Module 08 Thống kê và báo cáo (2026-12-16)

### Đã hoàn thành
- **Phase 10: Đạt có điều kiện.** T10.01 (dashboard + biểu đồ + API), T10.02 (báo cáo phiên bản/rà soát/bằng chứng, xuất CSV/PDF, test phạm vi).
- Kiểm thử thực tế: SQLite 289 passed + 4 skipped, coverage 95%; PostgreSQL 293 passed; ruff, bandit sạch. TC: 122/133 Pass (TC-RPT-01..09 đều Pass).

### Điều kiện còn mở
- Chưa xem giao diện bằng trình duyệt thật (biểu đồ là `<progress>`/SVG phía máy chủ); PDF chưa kiểm trong Docker; CI run #6 (Phase 7–10) 5/5 `success` (xem TEST_RESULTS); PDF trong container chưa kiểm.
- Còn mở từ trước: F-11, T3.09/T3.10, T4.09, tách vai trò DB, luồng chức năng trong Docker, Q-01, TC-AL-01.

### Công việc tiếp theo – Phase 11 (hardening theo checklist SECURITY_DESIGN)

## Phiên 9 – Phase 9: Module 07 Nhật ký kiểm toán (2026-12-16)

### Đã hoàn thành
- **Phase 9: Đạt có điều kiện.** T9.01 (tìm/lọc, phân quyền đọc), T9.02 (xuất CSV/PDF an toàn), T9.03 (xác minh chuỗi qua giao diện và lệnh, checkpoint).
- Kiểm thử thực tế: SQLite 277 passed + 4 skipped, coverage 95%; PostgreSQL 281 passed; ruff, bandit sạch. TC: 113/133 Pass (TC-AL-04..06, 08..10, 12..14 Pass).

### Điều kiện còn mở
- Chưa duyệt giao diện bằng trình duyệt thật; chuỗi 500 sự kiện theo đặc tả chưa chạy; bước cài font trong Docker image chưa được build thử (cần push để CI chạy); pip-audit chưa chạy lại.
- Còn mở từ trước: F-11, T3.09/T3.10, T4.09, tách vai trò DB, luồng chức năng trong Docker, Q-01, TC-AL-01 (tổng hợp).

### Công việc tiếp theo – Phase 10 (Module 08 Dashboard và báo cáo)

## Phiên 8 – Phase 8: Module 06 Rà soát định kỳ, thu hồi, lưu trữ (2026-12-16)

### Đã hoàn thành
- **Phase 8: Đạt có điều kiện.** T8.01 (chu kỳ, danh sách, nhắc hạn), T8.02 (nhiệm vụ và kết quả), T8.03 (T14 thu hồi, T15 lưu trữ, thay thế qua bản cập nhật).
- Kiểm thử thực tế: SQLite 265 passed + 4 skipped, coverage 95%; PostgreSQL 269 passed; ruff, bandit sạch. TC: 104/133 Pass (TC-RV-01..13 đều Pass).
- Lỗi: BUG-018 (migration OneToOne làm mất trigger trên SQLite), BUG-019 (style nội tuyến bị CSP chặn); đã sửa.

### Điều kiện còn mở
- Chưa duyệt giao diện bằng trình duyệt thật; chưa test hai luồng cho giao rà soát/thu hồi; T15 tự động bởi hệ thống chưa làm; chưa push nên CI/docker-smoke chưa chạy cho Phase 7–8; pip-audit chưa chạy lại.
- Còn mở từ trước: F-11, T3.09/T3.10, T4.09, tách vai trò DB, luồng chức năng trong Docker, Q-01.

### Công việc tiếp theo – Phase 9 (xem TASKS.md)

## Phiên 7 – Phase 7: Module 05 Quản lý phiên bản (2026-12-16)

### Đã hoàn thành
- **Phase 7: Đạt có điều kiện.** T7.01 (tạo phiên bản mới), T7.02 (xem/so sánh), T7.03 (kiểm tra toàn vẹn UI + lệnh + cảnh báo), T7.04 (trigger bất biến đã có từ Phase 4, test bổ sung).
- Kiểm thử thực tế: SQLite 239 passed + 4 skipped, coverage 95%; PostgreSQL 243 passed (hai nhóm thư mục); ruff, bandit, pip-audit sạch. TC: 91/133 Pass.
- Lỗi: BUG-017 (chỉ lộ trên PostgreSQL, đã sửa).

### Điều kiện còn mở
- Chưa duyệt giao diện bằng trình duyệt thật; TC-VC-14 mới kiểm tuần tự; docker-smoke chưa chạy cho code Phase 7 (cần push).
- T14 (thu hồi) và T15 (lưu trữ) thuộc Phase 8 (T8.03), không thuộc Phase 7 như đã nói nhầm trước đó.
- Còn mở từ trước: F-11, T3.09/T3.10, T4.09, tách vai trò DB, luồng chức năng trong Docker.

### Công việc tiếp theo – Phase 8 (Module 06 Rà soát định kỳ)
Chu kỳ/ngày rà soát, danh sách đến hạn/quá hạn, nhiệm vụ & kết quả rà soát, T14 thu hồi, T15 lưu trữ, TC-RV-01..13.

## Cập nhật 2026-12-16 – Phiên 4 (Phase 4 – Module 02)

### Đã hoàn thành
- **Phase 4 – Soạn thảo & lưu trữ chính sách: Đạt có điều kiện** (điều kiện: trigger PostgreSQL chưa chạy; một số TC chỉ đạt một phần/biến thể vì phụ thuộc Phase 5–6).
  - App `policies`: models + ràng buộc + trigger SQLite; hash chuẩn hóa; Markdown nh3; upload/download an toàn; services (tạo, sửa nháp có khóa lạc quan, thông tin chung, danh mục, tệp đính kèm); selectors phạm vi; 8 màn hình.
  - Phạm vi xem deny-by-default (ADR-027): ngoài phạm vi 404 + audit `ACCESS_DENIED`.
- Kiểm thử thực tế (Windows, Python 3.14.5, SQLite): **145 passed, 1 skipped (postgres_only)**; coverage 94%; ruff sạch; bandit 0 (4.649 dòng); pip-audit 0; smoke test HTTP đạt (TEST_RESULTS). TC: 42/133 Pass (gồm một phần/biến thể), 91 Not Run.
- Lỗi phát hiện và đã sửa: BUG-007 (SQL PostgreSQL có comment trong chuỗi), BUG-008 (thiếu audit 404 ngoài phạm vi), BUG-009 (500 khi sửa thông tin chung).

### Đang thực hiện
- Không có.

### Chưa thực hiện / điều kiện còn mở
- **Trigger PL/pgSQL của `policies/0002` chưa từng chạy trên PostgreSQL**; cần CI (push – chỉ khi người dùng yêu cầu) hoặc PostgreSQL cục bộ. Cùng điều kiện cũ: CI/Docker chưa chạy, `postgres_only` Not Run.
- T4.07–T4.10 (xem TASKS): hủy bản nháp, WorkflowTransition cho T01, CONFIDENTIAL theo người nhận, full-text PostgreSQL, chạy lại TC theo đặc tả.
- T3.09/T3.10 (từ Phase 3). Phase 5–14.

### Vấn đề tồn tại
- Q-01: không có file đề cương gốc.
- Tệp có thể mồ côi trên đĩa nếu transaction rollback sau khi ghi tệp (ADR-028) – cần thủ tục dọn trong Phase 11.
- `FileScanner` mặc định không quét virus (điểm mở rộng ClamAV chưa nối).
- Trong Docker, filesystem `read_only` cần volume ghi cho `PRIVATE_MEDIA_ROOT` (chưa chạy thử).
- DB dev có dữ liệu smoke test (`smoke_adm3`, `smoke_auth`, phòng ban ATTT, danh mục SMK, POL-777, 1 tệp trong `var/private_media`) và tài khoản Phase 3; mật khẩu đã hủy. Có thể xóa `var/` để làm lại.
- Mục tiêu coverage ≥95% cho services quyền: `policies/services.py` 96% đạt, `accounts/services.py` 94% chưa đạt.

### Quyết định kỹ thuật
- ADR-025…028 (T01/T02 trong policies.services, `manage_any_policy`, phạm vi xem + 404 audit, lưu tệp theo SHA-256).

### Công việc tiếp theo – Phase 5 (Workflow Engine + Module 03)
1. `apps/workflow`: bảng transition T01–T18, `perform_transition` (khóa Policy → Version, RBAC + SoD + guard hash, audit cùng transaction), WorkflowTransition.
2. Review request/assignment/comment; approval request/decision có chữ ký HMAC; idempotency; test race (PostgreSQL).
3. Thông báo trong ứng dụng; màn hình chờ thẩm định/phê duyệt; mở rộng `selectors` cho reviewer/approver được giao.
4. Test TC-WF-05…23, TC-AL-02; chạy lại TC-WF-24/29, TC-UA-16/21.

## Cập nhật 2026-12-16 – Phiên 3 (Phase 3 – Module 01)

### Đã hoàn thành
- **Phase 3 – Module 01 Tài khoản & phân quyền: Đạt có điều kiện** (điều kiện: TC-UA-17/18 cần Module 02; TC-UA-11/12/16/19/21 đang Pass biến thể/một phần; chưa chạy trên PostgreSQL).
  - Seed 6 vai trò + quyền (migration `accounts/0002_seed_roles`), user `system`; lệnh `create_admin` (ADR-022).
  - Đăng nhập/đăng xuất (POST)/đổi MK/buộc đổi MK; lockout axes 5 lần/15' (429, thông báo chung); backend chặn tài khoản khóa/không hoạt động/hệ thống ở mọi request.
  - `/admin-panel/` người dùng, phòng ban, vai trò & quyền; hồ sơ cá nhân; trang chủ.
  - Quy tắc: SOD-05 (không tự gán vai trò/tự khóa/tự mở khóa/sửa quyền vai trò mình giữ), SOD-06 (Auditor không kiêm AUT/REV/APP), BR-01.04/05/07, Employee luôn được giữ, không xóa cứng.
  - Deny-by-default: mọi URL phải khai báo quyền (test), ma trận vai trò × route (16 route × 6 vai trò).
  - Audit đầy đủ cho mọi hành động thành công và bị từ chối.
- Kiểm thử thực tế (Windows, Python 3.14.5, SQLite): **100 passed, 1 skipped (postgres_only)**; coverage 94%; ruff sạch; bandit 0; pip-audit 0; smoke test runserver + curl đạt (chi tiết TEST_RESULTS). TC: 27/133 Pass, 106 Not Run.
- Lỗi phát hiện và đã sửa: BUG-004 (console Windows), BUG-005 (khóa audit bị redaction), BUG-006 (biến template `perms` bị ghi đè).

### Đang thực hiện
- Không có.

### Chưa thực hiện / điều kiện còn mở
- Phase 2: CI GitHub Actions và Docker chưa chạy (cần push – chỉ khi người dùng yêu cầu) ⇒ mọi test trên PostgreSQL = Not Run.
- T3.09 Cài đặt hệ thống (S25) chuyển sang Phase 6/8; T3.10 chạy lại TC biến thể khi có Module 02/07.
- NFR-06: mục tiêu ≥95% cho services quyền chưa đạt (`accounts/services.py` 94%).
- Phase 4–14.

### Vấn đề tồn tại
- Q-01: không có file đề cương gốc.
- Hủy phiên quét toàn bộ bảng session (ADR-024) – đủ cho quy mô tổ chức, cần xem lại nếu số phiên lớn.
- Quyền của vai trò Administrator chỉ đổi được qua migration (hệ quả có chủ đích của ADR-023).
- DB dev (`var/db.sqlite3`) có 2 tài khoản smoke test `smoke_admin`, `smoke_admin2` (mật khẩu ngẫu nhiên đã hủy) – chỉ môi trường dev; có thể xóa file DB dev để tạo lại.
- Tách role PostgreSQL `isplm_migrator`/`isplm_app` chưa tự động hóa (Phase 11).

### Quyết định kỹ thuật
- ADR-022 (`create_admin`), ADR-023 (SoD khi sửa quyền vai trò, loại quyền `delete_*`), ADR-024 (hủy phiên).

### Công việc tiếp theo – Phase 4 (Module 02 – Soạn thảo chính sách)
1. Models Policy, PolicyVersion, PolicyCategory, PolicyAttachment, StoredFile + ràng buộc/trigger bất biến (DATABASE_DESIGN).
2. Canonical content hash; Markdown + nh3 sanitize; optimistic lock bản nháp.
3. Upload/download an toàn (kích thước, phần mở rộng, magic bytes, tên hệ thống sinh, view kiểm quyền).
4. Selectors phạm vi (CONFIDENTIAL, phòng ban, owner) – 404 ngoài phạm vi; seed quyền policies cho vai trò.
5. Test TC-WF-01..04, 24..30, TC-UA-17/18, chạy lại TC-UA-11/16/21 với route mới.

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

### Công việc tiếp theo – Phase 3 (Module 01) (đã thực hiện ở Phiên 3)
1. Data migration seed 6 vai trò + quyền theo RBAC_MATRIX §3; user `system`.
2. Backend xác thực kiểm `is_locked`/`is_system`; login/logout (POST), đổi mật khẩu, buộc đổi MK lần đầu; tích hợp axes + audit (`LOGIN_*`, `ACCOUNT_LOCKED`).
3. Session control: hủy phiên khi khóa/đổi MK/vô hiệu hóa.
4. Services + views `/admin-panel/`: người dùng, phòng ban, vai trò/quyền, gán vai trò (SOD-05, BR-01.04/05), hồ sơ cá nhân.
5. Mixin quyền deny-by-default + test "mọi URL khai báo quyền"; test ma trận vai trò × route.
6. Test TC-UA-01…23, TC-AL-03 (phần phiên).

## Phiên 5 – Phase 5: Workflow Engine + Module 03 (2026-12-16)

### Đã làm
- T5.01–T5.05 hoàn thành trên SQLite: engine + bảng transition, thẩm định (nhiều reviewer, nhiều vòng), phê duyệt có chữ ký HMAC, guards SoD/hash, thông báo trong ứng dụng, màn hình thẩm định/phê duyệt, lịch sử quy trình.
- Test: 175 passed, 2 skipped; coverage 95%; ruff, bandit (0), pip-audit sạch.

### Còn mở
- PostgreSQL/CI/Docker chưa chạy (người dùng hoãn); TC-WF-20 (đồng thời) và trigger append-only của bảng workflow chưa kiểm trên PostgreSQL.
- T11–T16 (ban hành, hiệu lực, thay thế, thu hồi, lưu trữ, phiên bản mới) thuộc Phase 6–8; thông báo qua email chưa có (chỉ trong ứng dụng).
- TC-WF-24/29 mới kiểm thêm phần bình luận; luồng thao tác bằng trình duyệt thật chưa thực hiện thủ công.

### Tiếp theo – Phase 6 (Module 04: ban hành, phân phối, xác nhận)

## Phiên 6 – Phase 6: Module 04 Ban hành, phân phối, xác nhận (2026-12-16)

### Đã làm
- T6.01–T6.05 và T4.08 hoàn thành trên SQLite: ban hành (hiệu lực ngay/tương lai), kích hoạt tự động, thay thế bản cũ, phân phối đa đối tượng, xác nhận tiếp nhận, nhắc nhở thủ công/tự động, email tùy chọn, thống kê.
- Test: 201 passed, 2 skipped; coverage 95%; ruff, bandit (0), pip-audit sạch.

### Còn mở
- PostgreSQL/CI/Docker chưa chạy (người dùng hoãn); TC-WF-20 và TC-VC-15 (đồng thời) chưa chạy; trigger distribution chưa kiểm trên PostgreSQL.
- Email qua SMTP thật chưa thử. Chưa thao tác thủ công bằng trình duyệt.
- T3.09 (cài đặt hệ thống) vẫn chưa làm: ngưỡng nhắc hạn hiện đọc từ biến môi trường.
- T14–T16 (thu hồi, lưu trữ, phiên bản mới) thuộc Phase 7.

### Review độc lập Phase 6
- Kết luận **CONDITIONAL PASS** (`docs/REVIEW_PHASE6.md`): 3 lỗi Medium/Low đã sửa và có test hồi quy; còn mở F-8 (PostgreSQL chưa chạy – bắt buộc trước khi vận hành) và F-11. Test: 212 passed, 2 skipped.

### PostgreSQL (2026-12-16)
- Đã cài PostgreSQL 16.9 cục bộ (`var/pgsql`) và chạy toàn bộ test: **216 passed trên PostgreSQL**, 212 passed + 4 skipped trên SQLite. Tìm ra và sửa BUG-015 (migration không chạy được trên PostgreSQL). TC-WF-20, TC-VC-15 đã Pass. CI GitHub Actions đã chạy: run #3 (295918d) 4/4 job success; run #4 (12f8717) 5/5 job success, gồm `docker-smoke` chạy thật cả stack Docker Compose (kiểm tra khói; chưa kiểm luồng nghiệp vụ trong container).

### Tiếp theo – Phase 7 (phiên bản, so sánh, thu hồi, lưu trữ)

## Phiên 11 – Phase 11 Hardening (2026-12-16)
- Đã chạy: check --deploy (prod), bandit, pip-audit (đều sạch); thêm 16 mẫu upload độc hại; viết và diễn tập `backup.sh`/`restore.sh` trên PostgreSQL cục bộ; rà soát grep `mark_safe`/SQL thô/bí mật. Chi tiết ở TEST_RESULTS §Phase 11. Suite: 306 passed, 4 skipped (SQLite).
- Còn mở: gitleaks, kiểm header bằng curl trên container, tách vai trò DB, diễn tập trong Docker Compose. Tiếp theo: Phase 12 (thực thi TEST_CASES, đo NFR).

## Phiên 12 – Phase 12 Thực thi kiểm thử, đo NFR (2026-12-16)
- Đóng TC-WF-31, TC-AL-01, TC-NFR-06/07, TC-BCK-01..03; thêm `seed_load`, `loadtest.py`; audit FAILURE cho lỗi nội bộ (ADR-044). Suite: SQLite 315 passed/4 skipped (coverage 94%), PostgreSQL 319 passed.
- Hiệu năng: p95 ở 30 người dùng vượt ngưỡng trên `runserver`/Windows (1,8–4,4 s) – chưa kết luận, cần Locust + Docker Compose. Backup 5,4 s, restore + verify 29,6 s.
- Còn mở: TC-NFR-05 (Lighthouse), TC-NFR-09, đo lại NFR-PERF, các mục Phase 11 còn mở. Tiếp theo: Phase 13 (seed demo, đánh giá).

## Phiên 13 – Phase 13 Seed demo, thực nghiệm, đánh giá (2026-12-16)
- `seed_demo` + test; thực nghiệm E1–E6 trên bản sao dữ liệu demo (sửa DB, sửa/xóa đuôi audit, SoD, IDOR, tiêm trạng thái); EVALUATION_REPORT; STANDARDS_MAPPING cột TC/minh chứng.
- Phát hiện khi thực nghiệm: xóa đuôi chuỗi audit chỉ bị phát hiện khi đã có checkpoint ⇒ job checkpoint phải chạy đều và lưu ngoài máy chủ.
- Chưa làm: triển khai Docker Compose cục bộ (Docker chưa cài), đo lại hiệu năng bằng Locust, đối chiếu ASVS từng yêu cầu. Tiếp theo: Phase 14 (USER_GUIDE, DEMO_SCENARIO 16 bước, cài lại từ môi trường sạch).

## Phiên 14 – Phase 14 Hoàn thiện (2026-12-16)
- USER_GUIDE, DEMO_SCENARIO (16 bước + 6 tình huống, có test tự động), DEPLOYMENT_GUIDE (demo + cài sạch), README cập nhật. Cài lại từ thư mục trống: pass (334 passed trên SQLite; 338 passed trên PostgreSQL ở cây làm việc).
- Mọi phase 0–14 đã thực hiện; còn mở: đo lại NFR-PERF (Locust/Docker), TC-NFR-05/09, chạy Docker Compose cục bộ, thao tác bằng trình duyệt thật, F-11, ASVS từng yêu cầu, tách vai trò DB, gitleaks.

## Phiên 15 – Review độc lập Phase 7–14 (2026-12-16)
- Kết luận CONDITIONAL PASS (docs/REVIEW_PHASE7_14.md): 1 High + 2 Medium + 3 Low đã sửa và có test hồi quy; còn mở R-06 (checkpoint ngoài máy chủ), R-07 (NFR-PERF), kiểm thử trình duyệt, F-11. SQLite 354 passed/4 skipped, PostgreSQL 358 passed.
