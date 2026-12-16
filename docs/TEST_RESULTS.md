# TEST_RESULTS – Kết quả kiểm thử

Cập nhật: 2026-12-16 (Phase 2). 5 ca đã thực hiện; các ca còn lại Not Run vì module tương ứng chưa được xây dựng.

Quy tắc: chỉ ghi kết quả đã thực sự chạy, kèm môi trường (SQLite/PostgreSQL CI/thủ công), lệnh hoặc tên test, minh chứng và ngày (TEST_PLAN §7). Bảng này được cập nhật bằng `scripts/test_report.py` từ JUnit XML khi có.

## Tổng hợp

| Tổng | Pass | Fail | Not Run |
|---|---|---|---|
| 133 | 5 (TC-AL-07 chỉ trên SQLite) | 0 | 128 |

## Sổ kết quả

| ID | Tên | Loại | Môi trường | Kết quả thực tế | Pass/Fail/Not Run | Minh chứng | Ngày |
|---|---|---|---|---|---|---|---|
| TC-UA-01 | Đăng nhập hợp lệ | A | — | — | Not Run | — | — |
| TC-UA-02 | Sai mật khẩu | A | — | — | Not Run | — | — |
| TC-UA-03 | Username không tồn tại | A | — | — | Not Run | — | — |
| TC-UA-04 | Khóa sau 5 lần sai | A | — | — | Not Run | — | — |
| TC-UA-05 | Tài khoản bị khóa thủ công | A | — | — | Not Run | — | — |
| TC-UA-06 | Lưu MK bằng Argon2id | A | SQLite (Win, Py 3.14.5) | Hash bắt đầu `argon2$argon2id$`, không chứa MK gốc | Pass | `apps/accounts/tests/test_models.py::test_password_stored_with_argon2id` | 2026-12-16 |
| TC-UA-07 | Đổi mật khẩu | A | — | — | Not Run | — | — |
| TC-UA-08 | Buộc đổi MK lần đầu | A | — | — | Not Run | — | — |
| TC-UA-09 | Hết hạn phiên & thuộc tính cookie | A | — | — | Not Run | — | — |
| TC-UA-10 | Session fixation | A | — | — | Not Run | — | — |
| TC-UA-11 | Gán vai trò có hiệu lực | A | — | — | Not Run | — | — |
| TC-UA-12 | Thay đổi quyền của vai trò | A | — | — | Not Run | — | — |
| TC-UA-13 | Admin tự gán vai trò | A | — | — | Not Run | — | — |
| TC-UA-14 | Gỡ Admin cuối | A | — | — | Not Run | — | — |
| TC-UA-15 | Mass assignment hồ sơ | A | — | — | Not Run | — | — |
| TC-UA-16 | Ma trận vai trò × route | A | — | — | Not Run | — | — |
| TC-UA-17 | IDOR chính sách mật | A | — | — | Not Run | — | — |
| TC-UA-18 | IDOR tải tệp | A | — | — | Not Run | — | — |
| TC-UA-19 | Log truy cập trái quyền | A | — | — | Not Run | — | — |
| TC-UA-20 | Đăng xuất chỉ qua POST | A | — | — | Not Run | — | — |
| TC-UA-21 | Auditor chỉ đọc | A | — | — | Not Run | — | — |
| TC-UA-22 | Quản lý tài khoản | A | — | — | Not Run | — | — |
| TC-UA-23 | Quản lý phòng ban | A | — | — | Not Run | — | — |
| TC-WF-01 | Tạo chính sách | A | — | — | Not Run | — | — |
| TC-WF-02 | Validate tạo | A | — | — | Not Run | — | — |
| TC-WF-03 | Sửa bản nháp | A | — | — | Not Run | — | — |
| TC-WF-04 | Người khác sửa bản nháp | A | — | — | Not Run | — | — |
| TC-WF-05 | Gửi thẩm định hợp lệ | A | — | — | Not Run | — | — |
| TC-WF-06 | Reviewer là tác giả | A | — | — | Not Run | — | — |
| TC-WF-07 | Sửa khi đang thẩm định | A | — | — | Not Run | — | — |
| TC-WF-08 | Yêu cầu chỉnh sửa | A | — | — | Not Run | — | — |
| TC-WF-09 | Người không được giao thẩm định | A | — | — | Not Run | — | — |
| TC-WF-10 | Hoàn tất thẩm định | A | — | — | Not Run | — | — |
| TC-WF-11 | Bỏ qua bước thẩm định | A | — | — | Not Run | — | — |
| TC-WF-12 | Approver là reviewer | A | — | — | Not Run | — | — |
| TC-WF-13 | Phê duyệt hợp lệ | A | — | — | Not Run | — | — |
| TC-WF-14 | Từ chối phê duyệt | A | — | — | Not Run | — | — |
| TC-WF-15 | Ngăn tự phê duyệt | A | — | — | Not Run | — | — |
| TC-WF-16 | Phê duyệt nội dung khác bản đã thẩm định | A | — | — | Not Run | — | — |
| TC-WF-17 | Action sai trạng thái | A | — | — | Not Run | — | — |
| TC-WF-18 | Gửi kèm trường `status` | A | — | — | Not Run | — | — |
| TC-WF-19 | Gửi lặp phê duyệt | A | — | — | Not Run | — | — |
| TC-WF-20 | Phê duyệt đồng thời | A, PG | — | — | Not Run | — | — |
| TC-WF-21 | Mở lại sau từ chối | A | — | — | Not Run | — | — |
| TC-WF-22 | Lịch sử thẩm định/phê duyệt | A | — | — | Not Run | — | — |
| TC-WF-23 | Thông báo theo bước | A | — | — | Not Run | — | — |
| TC-WF-24 | XSS nội dung/bình luận | A | — | — | Not Run | — | — |
| TC-WF-25 | Upload tệp hợp lệ | A | — | — | Not Run | — | — |
| TC-WF-26 | Upload tệp độc hại | A | — | — | Not Run | — | — |
| TC-WF-27 | Quản lý danh mục | A | — | — | Not Run | — | — |
| TC-WF-28 | Tìm kiếm và lọc | A | — | — | Not Run | — | — |
| TC-WF-29 | Chi tiết và lịch sử hoạt động | A | — | — | Not Run | — | — |
| TC-WF-30 | Người phụ trách và phạm vi áp dụng | A | — | — | Not Run | — | — |
| TC-WF-31 | Nhận xét thẩm định | A | — | — | Not Run | — | — |
| TC-PB-01 | Ban hành hiệu lực hôm nay | A | — | — | Not Run | — | — |
| TC-PB-02 | Ban hành ngày tương lai | A | — | — | Not Run | — | — |
| TC-PB-03 | Ban hành bản chưa phê duyệt | A | — | — | Not Run | — | — |
| TC-PB-04 | Hash/chữ ký lệch khi ban hành | A | — | — | Not Run | — | — |
| TC-PB-05 | Tác giả tự ban hành | A | — | — | Not Run | — | — |
| TC-PB-06 | Ngày hiệu lực quá khứ | A | — | — | Not Run | — | — |
| TC-PB-07 | Phân phối đúng đối tượng | A | — | — | Not Run | — | — |
| TC-PB-08 | Người ngoài danh sách | A | — | — | Not Run | — | — |
| TC-PB-09 | Xác nhận đúng phiên bản | A | — | — | Not Run | — | — |
| TC-PB-10 | Xác nhận thay người khác | A | — | — | Not Run | — | — |
| TC-PB-11 | Xác nhận lặp | A | — | — | Not Run | — | — |
| TC-PB-12 | Tỷ lệ xác nhận | A | — | — | Not Run | — | — |
| TC-PB-13 | Nhắc nhở | A | — | — | Not Run | — | — |
| TC-PB-14 | Thay thế và không chuyển xác nhận | A | — | — | Not Run | — | — |
| TC-PB-15 | Lỗi gửi email | A | — | — | Not Run | — | — |
| TC-PB-16 | Lịch sử phân phối và xác nhận | A | — | — | Not Run | — | — |
| TC-VC-01 | Tạo phiên bản mới | A | — | — | Not Run | — | — |
| TC-VC-02 | Đã có bản đang soạn | A | — | — | Not Run | — | — |
| TC-VC-03 | Bản hiện hành giữ hiệu lực | A | — | — | Not Run | — | — |
| TC-VC-04 | Xem bản cũ | A | — | — | Not Run | — | — |
| TC-VC-05 | So sánh phiên bản | A | — | — | Not Run | — | — |
| TC-VC-06 | Sửa bản đã ban hành qua chức năng | A | — | — | Not Run | — | — |
| TC-VC-07 | Trigger chặn UPDATE nội dung | A | — | — | Not Run | — | — |
| TC-VC-08 | Canonical hash ổn định | A | — | — | Not Run | — | — |
| TC-VC-09 | Kiểm tra toàn vẹn sạch | A | — | — | Not Run | — | — |
| TC-VC-10 | Phát hiện sửa nội dung | A | — | — | Not Run | — | — |
| TC-VC-11 | Phát hiện sửa tệp | A | — | — | Not Run | — | — |
| TC-VC-12 | Phát hiện sửa hash + chữ ký | A | — | — | Not Run | — | — |
| TC-VC-13 | Chỉ 1 EFFECTIVE | A | — | — | Not Run | — | — |
| TC-VC-14 | Sửa đồng thời bản nháp | A | — | — | Not Run | — | — |
| TC-VC-15 | Ban hành đồng thời | A, PG | — | — | Not Run | — | — |
| TC-RV-01 | Chu kỳ và ngày rà soát | A | — | — | Not Run | — | — |
| TC-RV-02 | Sắp đến hạn (biên) | A | — | — | Not Run | — | — |
| TC-RV-03 | Quá hạn | A | — | — | Not Run | — | — |
| TC-RV-04 | Nhắc hạn tự động | A | — | — | Not Run | — | — |
| TC-RV-05 | Giao nhiệm vụ | A | — | — | Not Run | — | — |
| TC-RV-06 | Kết quả giữ nguyên | A | — | — | Not Run | — | — |
| TC-RV-07 | Kết quả cần cập nhật | A | — | — | Not Run | — | — |
| TC-RV-08 | Thay thế | A | — | — | Not Run | — | — |
| TC-RV-09 | Thu hồi hợp lệ | A | — | — | Not Run | — | — |
| TC-RV-10 | Thu hồi trái quyền | A | — | — | Not Run | — | — |
| TC-RV-11 | Lịch sử sau thu hồi | A | — | — | Not Run | — | — |
| TC-RV-12 | Lưu trữ | A | — | — | Not Run | — | — |
| TC-RV-13 | Biên múi giờ | A | — | — | Not Run | — | — |
| TC-AL-01 | Kiểm soát truy cập trái quyền (tổng hợp) | A | — | — | Not Run | — | — |
| TC-AL-02 | Phân tách trách nhiệm (tổng hợp) | A | — | — | Not Run | — | — |
| TC-AL-03 | Kiểm soát phiên (tổng hợp) | A | — | — | Not Run | — | — |
| TC-AL-04 | Tính đầy đủ nhật ký | A | — | — | Not Run | — | — |
| TC-AL-05 | Tính nhất quán nhật ký | A | — | — | Not Run | — | — |
| TC-AL-06 | Không có chức năng sửa/xóa log | A | — | — | Not Run | — | — |
| TC-AL-07 | Trigger chặn sửa log | A | SQLite; PostgreSQL: Not Run | UPDATE và DELETE thô bị trigger chặn (DatabaseError), dữ liệu và chuỗi giữ nguyên | Pass (SQLite) | `test_audit_chain.py::test_database_trigger_blocks_raw_sql[*]` | 2026-12-16 |
| TC-AL-08 | Xác minh chuỗi sạch | A | — | — | Not Run | — | — |
| TC-AL-09 | Phát hiện sửa log | A | — | — | Not Run | — | — |
| TC-AL-10 | Phát hiện xóa đuôi | A | — | — | Not Run | — | — |
| TC-AL-11 | Không có dữ liệu nhạy cảm | A | — | — | Not Run | — | — |
| TC-AL-12 | Lọc/tìm kiếm | A | — | — | Not Run | — | — |
| TC-AL-13 | Xuất CSV an toàn | A | — | — | Not Run | — | — |
| TC-AL-14 | Admin chỉ xem log bảo mật | A | — | — | Not Run | — | — |
| TC-RPT-01 | Số liệu dashboard đúng | A | — | — | Not Run | — | — |
| TC-RPT-02 | Phạm vi dashboard | A | — | — | Not Run | — | — |
| TC-RPT-03 | Báo cáo lịch sử phiên bản | A | — | — | Not Run | — | — |
| TC-RPT-04 | Báo cáo rà soát | A | — | — | Not Run | — | — |
| TC-RPT-05 | Báo cáo bằng chứng kiểm toán | A | — | — | Not Run | — | — |
| TC-RPT-06 | Xuất CSV/PDF tiếng Việt | A, M | — | — | Not Run | — | — |
| TC-RPT-07 | EMP truy cập báo cáo | A | — | — | Not Run | — | — |
| TC-RPT-08 | Tham số ngoài whitelist | A | — | — | Not Run | — | — |
| TC-RPT-09 | Biểu đồ thống kê | A | — | — | Not Run | — | — |
| TC-NFR-01 | Phản hồi trang danh sách/chi tiết | M, PG | — | — | Not Run | — | — |
| TC-NFR-02 | Dashboard, xuất CSV | M, PG | — | — | Not Run | — | — |
| TC-NFR-03 | Headers và cấu hình triển khai | A | SQLite, `config.settings.prod` | `check --deploy --fail-level WARNING` exit 0 (W021 bỏ qua có chủ đích – ADR-021); header CSP, XFO DENY, nosniff, Referrer-Policy, COOP, Permissions-Policy có mặt; kiểm tra thêm bằng curl với runserver | Pass | `test_http_security.py::test_security_headers_present`, `::test_check_deploy_has_no_warnings_with_prod_settings`; curl /healthz | 2026-12-16 |
| TC-NFR-04 | SAST/SCA | A | Win, Py 3.14.5 | bandit (mã ứng dụng): 0 vấn đề; pip-audit `requirements/dev.txt`: "No known vulnerabilities found" | Pass | Lệnh `bandit -c pyproject.toml -r src`, `pip-audit -r requirements/dev.txt` | 2026-12-16 |
| TC-NFR-05 | Accessibility | M | — | — | Not Run | — | — |
| TC-NFR-06 | Coverage, lint | A | — | — | Not Run | — | — |
| TC-NFR-07 | Rollback khi lỗi giữa chừng | A | — | — | Not Run | — | — |
| TC-NFR-08 | Healthz | A | SQLite | 200 `{"status":"ok"}`; lỗi CSDL giả lập → 503 `{"status":"unavailable"}` không lộ chi tiết | Pass | `test_http_security.py::test_healthz_ok`, `::test_healthz_reports_unavailable_without_details` | 2026-12-16 |
| TC-NFR-09 | Xác nhận ≤ 3 thao tác | M | — | — | Not Run | — | — |
| TC-BCK-01 | Tạo bản sao lưu | M, PG | — | — | Not Run | — | — |
| TC-BCK-02 | Khôi phục + xác minh | M, PG | — | — | Not Run | — | — |
| TC-BCK-03 | Bản sao lưu bị sửa | M, PG | — | — | Not Run | — | — |

## Lần chạy 2026-12-16 – Phase 2 (hạ tầng)

- Môi trường: Windows 11, Python 3.14.5, SQLite 3.50.4, `config.settings.test`.
- Lệnh: `.venv\Scripts\python -m pytest --cov` → **51 passed, 1 skipped** (skip: `test_concurrent_writers_keep_chain_linear`, `postgres_only` = Not Run trên SQLite). Coverage tổng 92%.
- `ruff check src`: sạch; `ruff format --check src`: sạch; bandit: 0 vấn đề; pip-audit: không có lỗ hổng đã biết.
- Smoke test thủ công: `runserver` + curl `/healthz` (200 + header), trang 404, file tĩnh vendored (200).
- CI GitHub Actions (SQLite, PostgreSQL 16, docker build): **chưa chạy** (chưa push).

Test hạ tầng đã Pass nhưng **chưa đủ để đóng TC** (ghi để truy vết, TC vẫn Not Run):

| TC | Phần đã kiểm | Phần còn thiếu |
|---|---|---|
| TC-AL-06 | Model/QuerySet từ chối save/delete/update/bulk_update | Kiểm tra không có route sửa/xóa log (Phase 9) |
| TC-AL-08 | Chuỗi 5 sự kiện xác minh OK | Đặc tả dùng 500 sự kiện; chạy lại ở Phase 9 |
| TC-AL-09 | Sửa `action` bản ghi #3 → phát hiện đúng vị trí; viết lại chuỗi SHA-256 không có khóa → HMAC_MISMATCH | Đặc tả dùng 500 sự kiện, bản ghi #250 |
| TC-AL-10 | Xóa đuôi + xóa checkpoint trong DB → phát hiện nhờ checkpoint file ngoài; giới hạn khi không có checkpoint được kiểm chứng | Chạy trên PostgreSQL |
| TC-AL-11 | Redaction khóa nhạy cảm trong `changes` | Quét log của luồng đăng nhập/đổi MK thật (Phase 3) |
| TC-UA-19 | 403 (PermissionDenied, CSRF) ghi `ACCESS_DENIED` với IP, path, request_id | Kịch bản EMP truy cập /audit/ (Phase 3, 9) |
| TC-VC-08 | Canonical JSON: NFC/NFD, thứ tự khóa, CRLF, 1 ký tự khác | Thứ tự tệp đính kèm trong hash phiên bản (Phase 4) |

## Lỗi phát hiện

| Bug ID | TC | Mô tả | Mức độ | Trạng thái |
|---|---|---|---|---|
| BUG-001 | (dev) | `services.verify_chain`: dùng biểu thức gán trong comprehension → SyntaxError | Medium | Đã sửa 2026-12-16 |
| BUG-002 | test_scheduler | `run_due_jobs` coi job chưa chạy như đã chạy ở thời điểm 0 → không chạy lần đầu khi đồng hồ nhỏ hơn chu kỳ | Medium | Đã sửa 2026-12-16 (sửa code, không sửa test) |
| BUG-003 | smoke test | Log `django.request` có `request_id: null` vì ghi sau khi middleware trả contextvar | Low | Đã sửa 2026-12-16 + test |
