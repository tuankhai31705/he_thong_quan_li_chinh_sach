# TEST_RESULTS – Kết quả kiểm thử

Cập nhật: 2026-12-16 (Phase 4). 42 ca đã thực hiện; các ca còn lại Not Run vì module tương ứng chưa được xây dựng. "Pass (một phần)" = đã chạy và đạt trên phạm vi route hiện có, phải chạy lại khi thêm module; "Pass (biến thể)" = route/quyền thay thế vì module đích chưa có, sẽ chạy lại đúng đặc tả.

Quy tắc: chỉ ghi kết quả đã thực sự chạy, kèm môi trường (SQLite/PostgreSQL CI/thủ công), lệnh hoặc tên test, minh chứng và ngày (TEST_PLAN §7). Bảng này được cập nhật bằng `scripts/test_report.py` từ JUnit XML khi có.

## Tổng hợp

| Tổng | Pass | Fail | Not Run |
|---|---|---|---|
| 133 | 42 (gồm các ca "một phần", "biến thể"; TC-AL-07 và TC-VC-07 chỉ SQLite) | 0 | 91 |

## Sổ kết quả

| ID | Tên | Loại | Môi trường | Kết quả thực tế | Pass/Fail/Not Run | Minh chứng | Ngày |
|---|---|---|---|---|---|---|---|
| TC-UA-01 | Đăng nhập hợp lệ | A | SQLite (Win, Py 3.14.5) | 302 → `/`, session có user, audit `LOGIN_SUCCESS` có IP | Pass | `test_auth.py::test_valid_login_redirects_home_and_audits` | 2026-12-16 |
| TC-UA-02 | Sai mật khẩu | A | SQLite (Win, Py 3.14.5) | 200 + thông báo chung; audit `LOGIN_FAILURE` chỉ có username, không có MK | Pass | `test_auth.py::test_wrong_password_generic_message_and_no_password_in_audit` | 2026-12-16 |
| TC-UA-03 | Username không tồn tại | A | SQLite (Win, Py 3.14.5) | Trang trả về giống hệt TC-UA-02 (trừ CSRF token, giá trị username) | Pass | `test_auth.py::test_unknown_username_gets_identical_message` | 2026-12-16 |
| TC-UA-04 | Khóa sau 5 lần sai | A | SQLite (Win, Py 3.14.5) | Lần 6 (MK đúng) → 429 + thông báo chung; audit `ACCOUNT_LOCKED` (AUTO_LOCKOUT); làm cũ AccessAttempt 16' → đăng nhập được; Admin mở khóa xóa lockout axes | Pass | `test_auth.py::test_lockout_after_five_failures_then_cooloff`, `::test_admin_unlock_clears_auto_lockout` | 2026-12-16 |
| TC-UA-05 | Tài khoản bị khóa thủ công | A | SQLite (Win, Py 3.14.5) | Client B bị đăng xuất ngay; đăng nhập lại bị từ chối (thông báo chung); audit `ACCOUNT_LOCKED` (MANUAL) | Pass | `test_auth.py::test_manual_lock_ends_existing_session_and_blocks_login` | 2026-12-16 |
| TC-UA-06 | Lưu MK bằng Argon2id | A | SQLite (Win, Py 3.14.5) | Hash bắt đầu `argon2$argon2id$`, không chứa MK gốc | Pass | `apps/accounts/tests/test_models.py::test_password_stored_with_argon2id` | 2026-12-16 |
| TC-UA-07 | Đổi mật khẩu | A | SQLite (Win, Py 3.14.5) | MK cũ sai và MK yếu bị từ chối; lần 3 thành công, phiên hiện tại giữ, phiên kia bị hủy; audit `PASSWORD_CHANGED` | Pass | `test_auth.py::test_password_change_validates_and_ends_other_sessions` | 2026-12-16 |
| TC-UA-08 | Buộc đổi MK lần đầu | A | SQLite (Win, Py 3.14.5) | Mọi trang chuyển về `/accounts/password/` cho tới khi đổi | Pass | `test_auth.py::test_must_change_password_redirects_until_changed` | 2026-12-16 |
| TC-UA-09 | Hết hạn phiên & thuộc tính cookie | A | SQLite (Win, Py 3.14.5) | Phiên hết hạn → về login; cookie HttpOnly, SameSite=Lax; Secure kiểm gián tiếp: `check --deploy` với prod settings không còn W012 | Pass | `test_auth.py::test_expired_session_redirects_to_login`, `::test_session_cookie_attributes`; `test_http_security.py::test_check_deploy_has_no_warnings_with_prod_settings` | 2026-12-16 |
| TC-UA-10 | Session fixation | A | SQLite (Win, Py 3.14.5) | Session key đổi sau đăng nhập | Pass | `test_auth.py::test_session_key_rotates_on_login` | 2026-12-16 |
| TC-UA-11 | Gán vai trò có hiệu lực | A | SQLite (Win, Py 3.14.5) | Biến thể: route `/admin-panel/users/` thay `/policies/new/` (Module 02 chưa có). Trước 403, sau gán Auditor 200 không cần đăng nhập lại; audit `ROLE_ASSIGNED` có old/new | Pass (biến thể) | `test_admin.py::test_role_assignment_takes_effect_and_is_audited` | 2026-12-16 |
| TC-UA-12 | Thay đổi quyền của vai trò | A | SQLite (Win, Py 3.14.5) | Biến thể: cấp `accounts.view_department` cho Policy Author (thay `export_auditlog` – Module 07 UI chưa có). Trước 403, sau 200; audit `ROLE_PERMISSIONS_CHANGED` | Pass (biến thể) | `test_admin.py::test_role_permission_change_takes_effect` | 2026-12-16 |
| TC-UA-13 | Admin tự gán vai trò | A | SQLite (Win, Py 3.14.5) | Bị từ chối, vai trò không đổi, audit DENIED `SOD_VIOLATION`; tự khóa/tự mở khóa cũng bị chặn | Pass | `test_admin.py::test_admin_cannot_assign_roles_to_self`, `::test_admin_cannot_lock_or_unlock_self` | 2026-12-16 |
| TC-UA-14 | Gỡ Admin cuối | A | SQLite (Win, Py 3.14.5) | Gỡ/khóa/vô hiệu hóa Admin cuối đang hoạt động bị từ chối; còn Admin khác thì cho phép | Pass | `test_admin.py::test_cannot_lock_or_deactivate_last_active_admin`, `::test_admin_role_removable_only_while_another_admin_remains` | 2026-12-16 |
| TC-UA-15 | Mass assignment hồ sơ | A | SQLite (Win, Py 3.14.5) | Chỉ họ tên/chức danh/SĐT đổi; email, phòng ban, groups, is_superuser, is_staff, is_locked, username giữ nguyên | Pass | `test_admin.py::test_profile_mass_assignment_ignored` | 2026-12-16 |
| TC-UA-16 | Ma trận vai trò × route | A | SQLite (Win, Py 3.14.5) | 30 route (Module 01 + 02) × 6 vai trò khớp 100% kỳ vọng; ẩn danh → login. Phải chạy lại khi thêm route (test buộc mọi route có kỳ vọng) | Pass (một phần – route M01, M02) | `core/tests/test_access_control.py::test_role_route_matrix`, `rbac_expectations.py` | 2026-12-16 |
| TC-UA-17 | IDOR chính sách mật | A | SQLite (Win, Py 3.14.5) | Biến thể: chưa có phân phối nên chính sách CONFIDENTIAL không hiển thị cho ai ngoài owner/Auditor. EMP cùng/khác phòng ban GET chính sách và phiên bản CONFIDENTIAL, bản nháp, chính sách ngoài phạm vi: 404 và audit ACCESS_DENIED (OUT_OF_SCOPE, có actor/IP); id không tồn tại: 404 không audit. Phải chạy lại đúng đặc tả ở Phase 6 | Pass (biến thể) | `apps/policies/tests/test_authoring.py::test_confidential_and_unscoped_policies_are_404`, `::test_in_scope_reader_sees_only_the_effective_version` | 2026-12-16 |
| TC-UA-18 | IDOR tải tệp | A | SQLite (Win, Py 3.14.5) | Tệp thuộc bản nháp của author1: người khác 404 + audit ACCESS_DENIED; owner tải được (nosniff, attachment, no-store, audit ATTACHMENT_DOWNLOADED); khi bản EFFECTIVE và trong phạm vi: reader cùng phòng ban tải được, phòng ban khác 404; ẩn danh về login; tệp bị sửa/mất trên đĩa: 409 + INTEGRITY_MISMATCH | Pass | `apps/policies/tests/test_attachments.py::test_download_is_scoped_and_hardened`, `::test_tampered_file_is_refused_and_logged` | 2026-12-16 |
| TC-UA-19 | Log truy cập trái quyền | A | SQLite (Win, Py 3.14.5) | Biến thể: EMP GET `/admin-panel/users/` (thay `/audit/` – Phase 9). 403 + `ACCESS_DENIED` có user, IP, path, request_id khớp header | Pass (biến thể) | `test_access_control.py::test_access_denied_is_logged_with_context` | 2026-12-16 |
| TC-UA-20 | Đăng xuất chỉ qua POST | A | SQLite (Win, Py 3.14.5) | GET 405, phiên còn; POST hủy phiên, audit `LOGOUT` | Pass | `test_auth.py::test_logout_is_post_only` | 2026-12-16 |
| TC-UA-21 | Auditor chỉ đọc | A | SQLite (Win, Py 3.14.5) | 22 endpoint ghi của Module 01 + 02: tất cả 403/404; user, phòng ban, quyền vai trò, gán vai trò, danh mục, chính sách, phiên bản, tệp đính kèm không đổi | Pass (một phần – endpoint M01, M02) | `test_access_control.py::test_auditor_cannot_write_anything` | 2026-12-16 |
| TC-UA-22 | Quản lý tài khoản | A | SQLite (Win, Py 3.14.5) | Tạo (Employee, phải đổi MK), email trùng không phân biệt hoa thường bị từ chối, sửa có diff, vô hiệu hóa hủy phiên, không có route xóa; audit `USER_*` | Pass | `test_admin.py::test_admin_creates_updates_deactivates_user_without_delete` | 2026-12-16 |
| TC-UA-23 | Quản lý phòng ban | A | SQLite (Win, Py 3.14.5) | Mã trùng bị từ chối; cha là chính nó/vòng lặp bị chặn; ngừng hoạt động không xóa user; audit `DEPARTMENT_*` | Pass | `test_admin.py::test_department_management` | 2026-12-16 |
| TC-WF-01 | Tạo chính sách | A | SQLite (Win, Py 3.14.5) | Policy DRAFT + v1.0 DRAFT, content_hash 64 hex, lock_version=1, contributor = tác giả, current_version rỗng; audit POLICY_CREATED, VERSION_CREATED | Pass | `apps/policies/tests/test_authoring.py::test_create_policy_makes_draft_policy_and_v1` | 2026-12-16 |
| TC-WF-02 | Validate tạo | A | SQLite (Win, Py 3.14.5) | Mã trùng, mã sai định dạng, thiếu tên, thiếu phạm vi, chu kỳ ngoài danh sách: đều lỗi từng trường, không tạo bản ghi; trường status gửi kèm bị bỏ qua | Pass | `apps/policies/tests/test_authoring.py::test_create_validation`, `::test_status_is_not_a_form_field` | 2026-12-16 |
| TC-WF-03 | Sửa bản nháp | A | SQLite (Win, Py 3.14.5) | Lưu; lock_version +1; hash đổi; contributor; audit VERSION_UPDATED chỉ liệt kê tên trường, không chứa nội dung; sửa đồng thời bị STALE_LOCK (DENIED) và dữ liệu không đổi | Pass | `apps/policies/tests/test_authoring.py::test_save_draft_updates_hash_lock_and_contributors`, `::test_optimistic_lock_detects_concurrent_edit` | 2026-12-16 |
| TC-WF-04 | Người khác sửa bản nháp | A | SQLite (Win, Py 3.14.5) | author2 (không phải tác giả/owner): GET/POST 403, dữ liệu không đổi, service cũng từ chối; owner mới (đổi qua metadata) sửa được; bản đã nộp không sửa được | Pass | `apps/policies/tests/test_authoring.py::test_other_author_cannot_edit_draft`, `::test_owner_can_edit_even_if_not_creator`, `::test_submitted_version_cannot_be_edited_by_service_or_view` | 2026-12-16 |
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
| TC-WF-24 | XSS nội dung/bình luận | A | SQLite (Win, Py 3.14.5) | Phần nội dung chính sách và preview: script, onerror, onclick, javascript:, iframe, ảnh ngoài đều bị loại; tiêu đề/mục đích được escape. **Chưa có bình luận** (Module 03) | Pass (một phần – chưa có bình luận) | `apps/policies/tests/test_authoring.py::test_xss_payloads_are_neutralised` | 2026-12-16 |
| TC-WF-25 | Upload tệp hợp lệ | A | SQLite (Win, Py 3.14.5) | PDF và DOCX lưu ngoài web root dưới tên UUID `ab/cd/<uuid>.bin`, SHA-256 đúng, hash phiên bản gồm tệp; audit ATTACHMENT_UPLOADED | Pass | `apps/policies/tests/test_attachments.py::test_valid_pdf_and_docx_are_stored_privately` | 2026-12-16 |
| TC-WF-26 | Upload tệp độc hại | A | SQLite (Win, Py 3.14.5) | exe đổi tên .pdf, DOCX có vbaProject.bin, zip bomb (30 MB giải nén), đường dẫn `../` trong zip, ZIP hỏng, DOCX thiếu phần bắt buộc, .html, .pdf.exe, tệp rỗng, vượt kích thước: đều bị từ chối, không có tệp trên đĩa, audit ATTACHMENT_REJECTED. Biến thể: tên `../../x.pdf` được Django cắt về `x.pdf` và lưu an toàn (không thoát thư mục), không bị từ chối; giới hạn kích thước kiểm với ngưỡng hạ xuống 1 KB, chưa chạy tệp 11 MB thật | Pass (biến thể) | `apps/policies/tests/test_attachments.py::test_malicious_uploads_are_rejected[*]`, `::test_oversize_file_rejected`, `::test_client_path_in_filename_never_reaches_disk` | 2026-12-16 |
| TC-WF-27 | Quản lý danh mục | A | SQLite (Win, Py 3.14.5) | Tạo/sửa/ngừng dùng có audit; tên trùng bị từ chối; EMP 403; danh mục ngừng dùng không dùng được cho chính sách mới | Pass | `apps/policies/tests/test_authoring.py::test_category_management` | 2026-12-16 |
| TC-WF-28 | Tìm kiếm và lọc | A | SQLite (Win, Py 3.14.5) | 4 chính sách (spec: 10) × 4 người dùng: kết quả đúng phạm vi, tìm theo mã/tên/nội dung không lộ nội dung bản nháp của người khác, lọc danh mục/phòng ban/phân loại/trạng thái, sort ngoài whitelist bị bỏ qua. Chưa so với truy vấn đối chứng 10 chính sách | Pass (một phần) | `apps/policies/tests/test_authoring.py::test_search_filter_sort_within_scope` | 2026-12-16 |
| TC-WF-29 | Chi tiết và lịch sử hoạt động | A | SQLite (Win, Py 3.14.5) | Thông tin chung, phiên bản hiện hành, tab Hoạt động từ audit log theo thứ tự thời gian; chỉ owner/creator/Auditor/người có manage_any_policy thấy tab. Chưa có WorkflowTransition (Phase 5) | Pass (một phần) | `apps/policies/tests/test_authoring.py::test_detail_shows_overview_and_activity_only_to_authorised` | 2026-12-16 |
| TC-WF-30 | Người phụ trách và phạm vi áp dụng | A | SQLite (Win, Py 3.14.5) | Owner đổi owner/phạm vi, audit POLICY_METADATA_UPDATED có old/new; author2 (không owner, không APP) 403; APP sửa được; owner phải là tác giả hợp lệ; mã không đổi được. Người xem ngoài phạm vi: 404 (xem TC-UA-17) | Pass | `apps/policies/tests/test_authoring.py::test_metadata_owner_scope_and_permissions` | 2026-12-16 |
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
| TC-VC-07 | Trigger chặn UPDATE nội dung | A | SQLite (Win, Py 3.14.5) | Từ PENDING_REVIEW/REVIEWED/PENDING_APPROVAL/REJECTED mọi cột nội dung bị chặn (ORM và SQL thô); REVISION_REQUIRED sửa được; cột phê duyệt chỉ đổi khi PENDING_APPROVAL→APPROVED; reviewed_hash đúng quy tắc; tệp đính kèm bị chặn thêm/gỡ sau khi nộp. **Chỉ SQLite**; trigger PostgreSQL Not Run | Pass (SQLite) | `apps/policies/tests/test_integrity_db.py::test_content_frozen_once_submitted`, `::test_raw_sql_cannot_change_frozen_content`, `::test_approval_columns_change_only_on_approval`, `::test_reviewed_hash_rules`, `::test_attachment_changes_blocked_after_submission` | 2026-12-16 |
| TC-VC-08 | Canonical hash ổn định | A | SQLite (Win, Py 3.14.5) | NFC/NFD, CRLF/LF + khoảng trắng cuối, thứ tự tệp đính kèm cho cùng hash; đổi 1 ký tự hoặc thêm tệp thì hash khác | Pass | `apps/policies/tests/test_integrity_db.py::test_canonical_hash_is_stable_and_sensitive` | 2026-12-16 |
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
| TC-AL-03 | Kiểm soát phiên (tổng hợp) | A | SQLite (Win, Py 3.14.5) | TC-UA-05/07/09/10/20 đều Pass | Pass | Xem các TC thành phần | 2026-12-16 |
| TC-AL-04 | Tính đầy đủ nhật ký | A | — | — | Not Run | — | — |
| TC-AL-05 | Tính nhất quán nhật ký | A | — | — | Not Run | — | — |
| TC-AL-06 | Không có chức năng sửa/xóa log | A | — | — | Not Run | — | — |
| TC-AL-07 | Trigger chặn sửa log | A | SQLite; PostgreSQL: Not Run | UPDATE và DELETE thô bị trigger chặn (DatabaseError), dữ liệu và chuỗi giữ nguyên | Pass (SQLite) | `test_audit_chain.py::test_database_trigger_blocks_raw_sql[*]` | 2026-12-16 |
| TC-AL-08 | Xác minh chuỗi sạch | A | — | — | Not Run | — | — |
| TC-AL-09 | Phát hiện sửa log | A | — | — | Not Run | — | — |
| TC-AL-10 | Phát hiện xóa đuôi | A | — | — | Not Run | — | — |
| TC-AL-11 | Không có dữ liệu nhạy cảm | A | SQLite (Win, Py 3.14.5) | Đăng nhập sai/đúng, đổi MK, tạo user, đặt MK tạm: không MK, session id, CSRF token nào xuất hiện trong `changes`/`failure_reason`/`user_agent` của audit và trong log kỹ thuật (caplog mọi logger, mức DEBUG) | Pass | `test_sensitive_data.py::test_auth_flows_leave_no_secrets_in_logs` | 2026-12-16 |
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
| TC-NFR-04 | SAST/SCA | A | Win, Py 3.14.5 | bandit (mã ứng dụng, 2.639 dòng sau Phase 3): 0 vấn đề; pip-audit base+dev: "No known vulnerabilities found" | Pass | Lệnh `bandit -c pyproject.toml -r src`, `pip-audit -r requirements/dev.txt` | 2026-12-16 |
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

## Lần chạy 2026-12-16 – Phase 4 (Module 02)

- Môi trường: Windows 11, Python 3.14.5, SQLite 3.50.4, `config.settings.test`.
- Lệnh: `.venv\Scripts\python -m pytest --cov=src/apps` → **145 passed, 1 skipped** (skip: `postgres_only`). Coverage tổng 94%; `policies/services.py` 96%, `selectors.py` 97%, `views.py` 89%.
- `ruff check .` / `ruff format --check .` sạch; `bandit -c pyproject.toml -r src` (4.649 dòng): 0 vấn đề; `pip-audit` base+dev: không có lỗ hổng; `makemigrations --check`, `manage.py check`: sạch.
- Smoke test thủ công (runserver 127.0.0.1:8766 + curl, DB dev SQLite): admin đổi MK lần đầu → tạo phòng ban, tạo người dùng, gán vai trò Policy Author → tác giả đổi MK, tạo danh mục, tạo chính sách (nội dung có `<script>`) → danh sách thấy POL-777 → tải PDF hợp lệ (302) và tệp giả PDF (bị từ chối) → trang phiên bản: không còn `<script>`, `**đậm**` thành `<strong>` → tải xuống: đúng `Content-Type`, `attachment`, `nosniff`, nội dung giống tệp gốc (cmp) → Administrator (không có quyền chính sách) GET chính sách: 404, GET /policies/new/: 403 → `verify_audit_chain`: OK 22 entries.
- **Chưa kiểm chứng:** trigger/hàm PL/pgSQL của `policies/0002_integrity_triggers` (chỉ bản SQLite đã chạy; bản PostgreSQL chưa từng được thực thi – CI chưa chạy). Rủi ro cú pháp PostgreSQL còn mở cho tới khi CI chạy.

## Lần chạy 2026-12-16 – Phase 3 (Module 01)

- Môi trường: Windows 11, Python 3.14.5, SQLite 3.50.4, `config.settings.test`.
- Lệnh: `.venv\Scripts\python -m pytest --cov=src/apps` → **100 passed, 1 skipped** (skip: `postgres_only` = Not Run trên SQLite). Coverage tổng 94%; `accounts/services.py` 94%, `core/permissions.py` 100%.
- `ruff check .` sạch; `ruff format --check .` sạch; `bandit -c pyproject.toml -r src` (PYTHONIOENCODING=utf-8): 0 vấn đề; `pip-audit -r requirements/base.txt -r requirements/dev.txt`: không có lỗ hổng đã biết; `manage.py makemigrations --check`: không thiếu migration; `manage.py check`: 0 vấn đề.
- Smoke test thủ công (runserver 127.0.0.1:8765 + curl, DB dev SQLite): `create_admin` (mật khẩu qua biến môi trường) → đăng nhập 302 → truy cập `/admin-panel/users/` bị chuyển tới đổi MK → đổi MK 302 → `/admin-panel/users/`, `/departments/`, `/roles/`, `/users/new/`, `/` đều 200, menu hiện đúng 3 mục quản trị → GET logout 405, POST logout 302 → truy cập lại bị chuyển về login; `verify_audit_chain`: OK 5 entries.
- PostgreSQL / CI: **chưa chạy**.

Test hạ tầng đã Pass nhưng **chưa đủ để đóng TC** (ghi để truy vết, TC vẫn Not Run):

| TC | Phần đã kiểm | Phần còn thiếu |
|---|---|---|
| TC-AL-06 | Model/QuerySet từ chối save/delete/update/bulk_update | Kiểm tra không có route sửa/xóa log (Phase 9) |
| TC-AL-08 | Chuỗi 5 sự kiện xác minh OK | Đặc tả dùng 500 sự kiện; chạy lại ở Phase 9 |
| TC-AL-09 | Sửa `action` bản ghi #3 → phát hiện đúng vị trí; viết lại chuỗi SHA-256 không có khóa → HMAC_MISMATCH | Đặc tả dùng 500 sự kiện, bản ghi #250 |
| TC-AL-10 | Xóa đuôi + xóa checkpoint trong DB → phát hiện nhờ checkpoint file ngoài; giới hạn khi không có checkpoint được kiểm chứng | Chạy trên PostgreSQL |
| TC-VC-08 | Canonical JSON: NFC/NFD, thứ tự khóa, CRLF, 1 ký tự khác | Thứ tự tệp đính kèm trong hash phiên bản (Phase 4) |

## Lỗi phát hiện

| Bug ID | TC | Mô tả | Mức độ | Trạng thái |
|---|---|---|---|---|
| BUG-001 | (dev) | `services.verify_chain`: dùng biểu thức gán trong comprehension → SyntaxError | Medium | Đã sửa 2026-12-16 |
| BUG-002 | test_scheduler | `run_due_jobs` coi job chưa chạy như đã chạy ở thời điểm 0 → không chạy lần đầu khi đồng hồ nhỏ hơn chu kỳ | Medium | Đã sửa 2026-12-16 (sửa code, không sửa test) |
| BUG-003 | smoke test | Log `django.request` có `request_id: null` vì ghi sau khi middleware trả contextvar | Low | Đã sửa 2026-12-16 + test |
| BUG-004 | smoke test Phase 3 | Lệnh quản trị in tiếng Việt trên console Windows cp1252 → `UnicodeEncodeError` (dữ liệu đã ghi, chỉ lỗi in) | Low | Đã sửa 2026-12-16: `manage.py` cấu hình stdout/stderr UTF-8 |
| BUG-005 | TC-UA-07 | Khóa audit `other_sessions_ended` bị redaction che thành `[REDACTED]` (khóa chứa "session") → mất thông tin số phiên bị hủy | Low | Đã sửa 2026-12-16: đổi tên khóa thành `*_logins_ended` (giữ nguyên quy tắc redaction) |
| BUG-006 | test_admin | Trang chi tiết vai trò đặt biến context `perms` ghi đè biến `perms` của Django ⇒ thông báo SOD-05 và kiểm tra quyền trong template sai | Medium | Đã sửa 2026-12-16: đổi tên thành `role_perms` |
| BUG-007 | tự phát hiện khi viết migration Phase 4 | Dòng `# nosec` đặt *trong* chuỗi SQL PostgreSQL sẽ thành cú pháp sai ở PostgreSQL (SQLite không dùng chuỗi này nên test không bắt được) | High (tiềm ẩn) | Đã sửa trước khi phát hành: viết lại SQL thuần, không nội suy; **vẫn cần CI PostgreSQL xác nhận** |
| BUG-008 | review đối chiếu TC-UA-17/18 | Tài nguyên ngoài phạm vi trả 404 nhưng không ghi `ACCESS_DENIED` (trái BR-01.06) | Medium | Đã sửa 2026-12-16: `record_out_of_scope` + test |
| BUG-009 | test_metadata | `eligible_owners() \| User.objects.filter(...)` → `TypeError: Cannot combine a unique query with a non-unique query` (HTTP 500 ở trang sửa thông tin chung) | Medium | Đã sửa 2026-12-16: truy vấn một lần với `Q` |
