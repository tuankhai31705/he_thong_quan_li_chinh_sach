# TEST_RESULTS – Kết quả kiểm thử

Cập nhật: 2026-12-16 (Phase 7). 91 ca đã thực hiện; các ca còn lại Not Run vì module tương ứng chưa được xây dựng. "Pass (một phần)" = đã chạy và đạt trên phạm vi route hiện có, phải chạy lại khi thêm module; "Pass (biến thể)" = route/quyền thay thế vì module đích chưa có, sẽ chạy lại đúng đặc tả.

Quy tắc: chỉ ghi kết quả đã thực sự chạy, kèm môi trường (SQLite/PostgreSQL CI/thủ công), lệnh hoặc tên test, minh chứng và ngày (TEST_PLAN §7). Bảng này được cập nhật bằng `scripts/test_report.py` từ JUnit XML khi có.

## Tổng hợp

| Tổng | Pass | Fail | Not Run |
|---|---|---|---|
| 133 | 91 (gồm các ca "một phần", "biến thể"; TC-AL-07, TC-VC-07 và ca dùng trigger SQLite chỉ chạy trên SQLite) | 0 | 42 |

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
| TC-WF-05 | Gửi thẩm định hợp lệ | A | SQLite (Win, Py 3.14.5) | Request + assignment + thông báo + audit `REVIEW_SUBMITTED` + transition | Pass | `apps/workflow/tests/test_workflow.py::test_submit_review_creates_request_notifies_and_audits` | 2026-12-16 |
| TC-WF-06 | Reviewer là tác giả | A | SQLite (Win, Py 3.14.5) | Tác giả và người đóng góp bị từ chối (SOD), trạng thái giữ DRAFT, không tạo assignment | Pass | `apps/workflow/tests/test_workflow.py::test_author_cannot_be_reviewer`, `::test_contributor_cannot_be_reviewer` | 2026-12-16 |
| TC-WF-07 | Sửa khi đang thẩm định | A | SQLite (Win, Py 3.14.5) | Sửa qua service bị từ chối; UPDATE trực tiếp bị trigger chặn (SQLite) | Pass | `apps/workflow/tests/test_workflow.py::test_content_locked_while_pending_review` | 2026-12-16 |
| TC-WF-08 | Yêu cầu chỉnh sửa | A | SQLite (Win, Py 3.14.5) | Lý do rỗng bị từ chối; sang REVISION_REQUIRED, thông báo tác giả, vòng 2 sau khi sửa | Pass | `apps/workflow/tests/test_workflow.py::test_request_revision_needs_reason_then_returns_to_author` | 2026-12-16 |
| TC-WF-09 | Người không được giao thẩm định | A | SQLite (Win, Py 3.14.5) | Reviewer không được giao: 404 + audit ACCESS_DENIED; engine PERMISSION_DENIED | Pass | `apps/workflow/tests/test_workflow.py::test_unassigned_reviewer_gets_404_and_audit` | 2026-12-16 |
| TC-WF-10 | Hoàn tất thẩm định | A | SQLite (Win, Py 3.14.5) | Cần đủ 2 reviewer mới sang REVIEWED, `reviewed_hash` = hash hiện tại, audit `VERSION_REVIEWED` | Pass | `apps/workflow/tests/test_workflow.py::test_two_reviewers_both_must_finish` | 2026-12-16 |
| TC-WF-11 | Bỏ qua bước thẩm định | A | SQLite (Win, Py 3.14.5) | Nhảy bước bị `INVALID_TRANSITION`, trạng thái không đổi | Pass | `apps/workflow/tests/test_workflow.py::test_cannot_skip_steps` | 2026-12-16 |
| TC-WF-12 | Approver là reviewer | A | SQLite (Win, Py 3.14.5) | Reviewer làm approver bị từ chối (SOD-03), không tạo ApprovalRequest | Pass | `apps/workflow/tests/test_workflow.py::test_reviewer_cannot_be_approver` | 2026-12-16 |
| TC-WF-13 | Phê duyệt hợp lệ | A | SQLite (Win, Py 3.14.5) | Lưu hash + chữ ký HMAC hợp lệ; sửa dữ liệu thì chữ ký không khớp | Pass | `apps/workflow/tests/test_workflow.py::test_approve_stores_hash_and_valid_signature`, `::test_tampered_signature_is_detected` | 2026-12-16 |
| TC-WF-14 | Từ chối phê duyệt | A | SQLite (Win, Py 3.14.5) | Từ chối cần lý do; sang REJECTED; thông báo | Pass | `apps/workflow/tests/test_workflow.py::test_reject_requires_reason` | 2026-12-16 |
| TC-WF-15 | Ngăn tự phê duyệt | A | SQLite (Win, Py 3.14.5) | Tác giả (đã gán quyền approver, request bị ép) vẫn bị `SOD_VIOLATION`; audit DENIED | Pass | `apps/workflow/tests/test_workflow.py::test_self_approval_blocked_even_if_request_forged` | 2026-12-16 |
| TC-WF-16 | Phê duyệt nội dung khác bản đã thẩm định | A | SQLite (Win, Py 3.14.5) | Gỡ trigger SQLite rồi sửa nội dung: `INTEGRITY_MISMATCH`, không có ApprovalDecision, audit INTEGRITY | Pass | `apps/workflow/tests/test_workflow.py::test_integrity_mismatch_blocks_approval` | 2026-12-16 |
| TC-WF-17 | Action sai trạng thái | A | SQLite (Win, Py 3.14.5) | Mọi action sai trạng thái/không tồn tại bị từ chối | Pass | `apps/workflow/tests/test_workflow.py::test_wrong_action_for_state` | 2026-12-16 |
| TC-WF-18 | Gửi kèm trường `status` | A | SQLite (Win, Py 3.14.5) | POST kèm `status` không đổi trạng thái | Pass | `apps/workflow/tests/test_workflow.py::test_status_field_in_post_is_ignored` | 2026-12-16 |
| TC-WF-19 | Gửi lặp phê duyệt | A | SQLite (Win, Py 3.14.5) | Lần 2 bị từ chối; chỉ 1 ApprovalDecision | Pass | `apps/workflow/tests/test_workflow.py::test_double_approval_creates_single_decision` | 2026-12-16 |
| TC-WF-20 | Phê duyệt đồng thời | A, PG | PostgreSQL 16.9 (Win, portable) | 2 luồng cùng phê duyệt: đúng 1 thắng, 1 bị từ chối, 1 ApprovalDecision. Bỏ `select_for_update` thì test thất bại (đã thử) | Pass | `apps/workflow/tests/concurrency/test_concurrency.py::test_concurrent_approval_has_a_single_winner` | 2026-12-16 |
| TC-WF-21 | Mở lại sau từ chối | A | SQLite (Win, Py 3.14.5) | REJECTED → DRAFT revision 1, xóa reviewed_hash, phải thẩm định lại | Pass | `apps/workflow/tests/test_workflow.py::test_reopen_after_reject_needs_full_cycle` | 2026-12-16 |
| TC-WF-22 | Lịch sử thẩm định/phê duyệt | A | SQLite (Win, Py 3.14.5) | Chuỗi transition đủ; tác giả thấy "Lịch sử quy trình"; người ngoài phạm vi 404 | Pass | `apps/workflow/tests/test_workflow.py::test_history_shows_full_chain_to_authorised_users` | 2026-12-16 |
| TC-WF-23 | Thông báo theo bước | A | SQLite (Win, Py 3.14.5) | Thông báo ở từng bước; thông báo chỉ của người nhận | Pass | `apps/workflow/tests/test_workflow.py::test_notification_for_each_step`, `::test_notifications_are_private_to_recipient` | 2026-12-16 |
| TC-WF-24 | XSS nội dung/bình luận | A | SQLite (Win, Py 3.14.5) | Phần nội dung chính sách và preview: script, onerror, onclick, javascript:, iframe, ảnh ngoài đều bị loại; tiêu đề/mục đích được escape. **Chưa có bình luận** (Module 03) | Pass (một phần – chưa có bình luận) | `apps/policies/tests/test_authoring.py::test_xss_payloads_are_neutralised` | 2026-12-16 |
| TC-WF-25 | Upload tệp hợp lệ | A | SQLite (Win, Py 3.14.5) | PDF và DOCX lưu ngoài web root dưới tên UUID `ab/cd/<uuid>.bin`, SHA-256 đúng, hash phiên bản gồm tệp; audit ATTACHMENT_UPLOADED | Pass | `apps/policies/tests/test_attachments.py::test_valid_pdf_and_docx_are_stored_privately` | 2026-12-16 |
| TC-WF-26 | Upload tệp độc hại | A | SQLite (Win, Py 3.14.5) | exe đổi tên .pdf, DOCX có vbaProject.bin, zip bomb (30 MB giải nén), đường dẫn `../` trong zip, ZIP hỏng, DOCX thiếu phần bắt buộc, .html, .pdf.exe, tệp rỗng, vượt kích thước: đều bị từ chối, không có tệp trên đĩa, audit ATTACHMENT_REJECTED. Biến thể: tên `../../x.pdf` được Django cắt về `x.pdf` và lưu an toàn (không thoát thư mục), không bị từ chối; giới hạn kích thước kiểm với ngưỡng hạ xuống 1 KB, chưa chạy tệp 11 MB thật | Pass (biến thể) | `apps/policies/tests/test_attachments.py::test_malicious_uploads_are_rejected[*]`, `::test_oversize_file_rejected`, `::test_client_path_in_filename_never_reaches_disk` | 2026-12-16 |
| TC-WF-27 | Quản lý danh mục | A | SQLite (Win, Py 3.14.5) | Tạo/sửa/ngừng dùng có audit; tên trùng bị từ chối; EMP 403; danh mục ngừng dùng không dùng được cho chính sách mới | Pass | `apps/policies/tests/test_authoring.py::test_category_management` | 2026-12-16 |
| TC-WF-28 | Tìm kiếm và lọc | A | SQLite (Win, Py 3.14.5) | 4 chính sách (spec: 10) × 4 người dùng: kết quả đúng phạm vi, tìm theo mã/tên/nội dung không lộ nội dung bản nháp của người khác, lọc danh mục/phòng ban/phân loại/trạng thái, sort ngoài whitelist bị bỏ qua. Chưa so với truy vấn đối chứng 10 chính sách | Pass (một phần) | `apps/policies/tests/test_authoring.py::test_search_filter_sort_within_scope` | 2026-12-16 |
| TC-WF-29 | Chi tiết và lịch sử hoạt động | A | SQLite (Win, Py 3.14.5) | Thông tin chung, phiên bản hiện hành, tab Hoạt động từ audit log theo thứ tự thời gian; chỉ owner/creator/Auditor/người có manage_any_policy thấy tab. Chưa có WorkflowTransition (Phase 5) | Pass (một phần) | `apps/policies/tests/test_authoring.py::test_detail_shows_overview_and_activity_only_to_authorised` | 2026-12-16 |
| TC-WF-30 | Người phụ trách và phạm vi áp dụng | A | SQLite (Win, Py 3.14.5) | Owner đổi owner/phạm vi, audit POLICY_METADATA_UPDATED có old/new; author2 (không owner, không APP) 403; APP sửa được; owner phải là tác giả hợp lệ; mã không đổi được. Người xem ngoài phạm vi: 404 (xem TC-UA-17) | Pass | `apps/policies/tests/test_authoring.py::test_metadata_owner_scope_and_permissions` | 2026-12-16 |
| TC-WF-31 | Nhận xét thẩm định | A | — | — | Not Run | — | — |
| TC-PB-01 | Ban hành hiệu lực hôm nay | A | SQLite (Win, Py 3.14.5) | EFFECTIVE ngay; policy ACTIVE + current_version; next_review_date = +12 tháng; recipients = mọi user hoạt động; audit VERSION_PUBLISHED/EFFECTIVE/DISTRIBUTION_CREATED | Pass | `apps/distribution/tests/test_distribution.py::test_publish_today_makes_effective_and_creates_recipients` | 2026-12-16 |
| TC-PB-02 | Ban hành ngày tương lai | A | SQLite (Win, Py 3.14.5) | Ngày +2: vẫn PUBLISHED; ngày +3: EFFECTIVE; chạy lại không đổi (idempotent); thông báo chỉ khi hiệu lực. Biến thể: gọi hàm `run_effective_transitions(today=...)`, chưa chạy lệnh qua scheduler/đồng hồ thật | Pass (biến thể) | `apps/distribution/tests/test_distribution.py::test_future_publication_activates_on_the_day` | 2026-12-16 |
| TC-PB-03 | Ban hành bản chưa phê duyệt | A | SQLite (Win, Py 3.14.5) | Bản REVIEWED: `INVALID_TRANSITION` | Pass | `apps/distribution/tests/test_distribution.py::test_only_approved_can_be_published` | 2026-12-16 |
| TC-PB-04 | Hash/chữ ký lệch khi ban hành | A | SQLite (Win, Py 3.14.5) | Sửa nội dung (gỡ trigger) và sửa chữ ký (gỡ trigger): đều `INTEGRITY_MISMATCH`, không có publication, audit INTEGRITY | Pass | `apps/distribution/tests/test_distribution.py::test_content_or_signature_tampering_blocks_publication`, `::test_signature_tampering_blocks_publication` | 2026-12-16 |
| TC-PB-05 | Tác giả tự ban hành | A | SQLite (Win, Py 3.14.5) | Người vừa là tác giả vừa có quyền ban hành bị `SOD_VIOLATION` | Pass | `apps/distribution/tests/test_distribution.py::test_author_cannot_publish_own_version` | 2026-12-16 |
| TC-PB-06 | Ngày hiệu lực quá khứ | A | SQLite (Win, Py 3.14.5) | Ngày quá khứ/thiếu ngày/hạn xác nhận trước ngày hiệu lực: `VALIDATION_ERROR` | Pass | `apps/distribution/tests/test_distribution.py::test_past_effective_date_rejected`, `::test_ack_due_before_effective_date_rejected` | 2026-12-16 |
| TC-PB-07 | Phân phối đúng đối tượng | A | SQLite (Win, Py 3.14.5) | Recipients = HR ∪ vai trò Reviewer ∪ cá nhân, không trùng; không có user hệ thống/vô hiệu | Pass | `apps/distribution/tests/test_distribution.py::test_distribution_union_without_duplicates`, `::test_system_and_inactive_users_never_become_recipients` | 2026-12-16 |
| TC-PB-08 | Người ngoài danh sách | A | SQLite (Win, Py 3.14.5) | Người ngoài danh sách: không thấy trong /me/policies/, GET/POST recipient của người khác = 404 + audit ACCESS_DENIED | Pass | `apps/distribution/tests/test_distribution.py::test_outsider_cannot_see_or_ack_for_others` | 2026-12-16 |
| TC-PB-09 | Xác nhận đúng phiên bản | A | SQLite (Win, Py 3.14.5) | Acknowledgement(user, version, hash, ip) + recipient ACKNOWLEDGED + audit ACK_RECORDED; thiếu checkbox bị từ chối | Pass | `apps/distribution/tests/test_distribution.py::test_acknowledge_records_user_version_hash_ip`, `::test_ack_needs_the_checkbox` | 2026-12-16 |
| TC-PB-10 | Xác nhận thay người khác | A | SQLite (Win, Py 3.14.5) | POST kèm user_id người khác: bản ghi vẫn gắn người đăng nhập | Pass | `apps/distribution/tests/test_distribution.py::test_ack_ignores_user_id_in_request` | 2026-12-16 |
| TC-PB-11 | Xác nhận lặp | A | SQLite (Win, Py 3.14.5) | Lần 2: ALREADY_PROCESSED, vẫn 1 bản ghi; bản ghi append-only (trigger) | Pass | `apps/distribution/tests/test_distribution.py::test_repeated_ack_is_idempotent`, `::test_acknowledgements_are_append_only` | 2026-12-16 |
| TC-PB-12 | Tỷ lệ xác nhận | A | SQLite (Win, Py 3.14.5) | 10 người nhận, 4 xác nhận: 40,00%, khớp truy vấn; hiển thị trên S12. Biến thể: kiểm tính toán và màn hình S12; API ack-rate (API_SPECIFICATION) chưa được xây dựng | Pass (biến thể) | `apps/distribution/tests/test_distribution.py::test_ack_rate` | 2026-12-16 |
| TC-PB-13 | Nhắc nhở | A | SQLite (Win, Py 3.14.5) | 8 người nhận, 2 đã xác nhận: nhắc 6 thông báo + 6 email (locmem), reminder_count đúng; nhắc tự động theo hạn và khoảng cách. Biến thể: gọi service thay vì lệnh `send_ack_reminders`; email kiểm bằng locmem, chưa thử SMTP thật | Pass (biến thể) | `apps/distribution/tests/test_distribution.py::test_manual_reminder_notifies_and_emails_only_pending`, `::test_automatic_reminders_respect_deadline_and_interval` | 2026-12-16 |
| TC-PB-14 | Thay thế và không chuyển xác nhận | A | SQLite (Win, Py 3.14.5) | v1 SUPERSEDED, recipient PENDING của v1 CANCELLED, ack v1 giữ nguyên, v2 có recipient PENDING mới (v2 dựng trực tiếp vì T16 ở Phase 7). Biến thể: bản v2 dựng trực tiếp vì T16 (tạo phiên bản mới) thuộc Phase 7 | Pass (biến thể) | `apps/distribution/tests/test_distribution.py::test_new_version_supersedes_and_acks_do_not_carry_over` | 2026-12-16 |
| TC-PB-15 | Lỗi gửi email | A | SQLite (Win, Py 3.14.5) | Backend email ném lỗi: ban hành vẫn thành công, audit NOTIFICATION_FAILED, `email_error` ghi tên lỗi | Pass | `apps/distribution/tests/test_distribution.py::test_email_failure_does_not_block_publication` | 2026-12-16 |
| TC-PB-16 | Lịch sử phân phối và xác nhận | A | SQLite (Win, Py 3.14.5) | S14 chỉ có bản ghi của chính mình; S12 có lịch sử đối tượng phân phối; thêm đối tượng sau ban hành, owner khác 404, nhân viên 403 | Pass | `apps/distribution/tests/test_distribution.py::test_history_screens`, `::test_add_targets_after_publication_and_scope_rules` | 2026-12-16 |
| TC-VC-01 | Tạo bản mới | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | 1.0 → 1.1 (MINOR) → 2.0 (MAJOR); nháp mới sao chép nội dung + liên kết tệp đính kèm, `based_on` trỏ bản hiện hành, hash tính lại, audit `VERSION_CREATED` | Pass | `apps/policies/tests/test_versions.py::test_minor_then_major_numbering, ::test_new_version_copies_content_and_attachments, ::test_new_version_http_flow` | 2026-12-16 |
| TC-VC-02 | Đã có bản đang soạn | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Lần tạo thứ hai → `IN_PROGRESS_EXISTS`, kể cả khi bản đang xử lý ở APPROVED | Pass | `apps/policies/tests/test_versions.py::test_only_one_in_progress_version, ::test_in_progress_blocks_even_when_approved` | 2026-12-16 |
| TC-VC-03 | Bản hiện hành giữ hiệu lực | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Trong lúc có bản nháp, `current_version` và trạng thái EFFECTIVE không đổi | Pass | `apps/policies/tests/test_versions.py::test_current_version_stays_effective_while_draft_in_progress` | 2026-12-16 |
| TC-VC-04 | Xem bản cũ | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Bản SUPERSEDED xem được, hiển thị "chỉ đọc", không sửa được | Pass | `apps/policies/tests/test_versions.py::test_superseded_version_is_readable_and_read_only` | 2026-12-16 |
| TC-VC-05 | So sánh | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Diff theo dòng (số thay đổi, thêm/xóa) và khác biệt metadata; so sánh chỉ cho 2 bản khác nhau, cùng chính sách, trong phạm vi xem (còn lại 404) | Pass | `apps/policies/tests/test_versions.py::test_diff_counts_changes_and_metadata, ::test_compare_view_rules` | 2026-12-16 |
| TC-VC-06 | Sửa bản đã ban hành | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Service từ chối, trang sửa chuyển hướng, nội dung không đổi | Pass | `apps/policies/tests/test_versions.py::test_editing_effective_version_is_rejected` | 2026-12-16 |
| TC-VC-07 | Trigger chặn UPDATE nội dung | A | SQLite (Win, Py 3.14.5) | Từ PENDING_REVIEW/REVIEWED/PENDING_APPROVAL/REJECTED mọi cột nội dung bị chặn (ORM và SQL thô); REVISION_REQUIRED sửa được; cột phê duyệt chỉ đổi khi PENDING_APPROVAL→APPROVED; reviewed_hash đúng quy tắc; tệp đính kèm bị chặn thêm/gỡ sau khi nộp. **Chỉ SQLite**; trigger PostgreSQL Not Run | Pass (SQLite) | `apps/policies/tests/test_integrity_db.py::test_content_frozen_once_submitted`, `::test_raw_sql_cannot_change_frozen_content`, `::test_approval_columns_change_only_on_approval`, `::test_reviewed_hash_rules`, `::test_attachment_changes_blocked_after_submission` | 2026-12-16 |
| TC-VC-08 | Canonical hash ổn định | A | SQLite (Win, Py 3.14.5) | NFC/NFD, CRLF/LF + khoảng trắng cuối, thứ tự tệp đính kèm cho cùng hash; đổi 1 ký tự hoặc thêm tệp thì hash khác | Pass | `apps/policies/tests/test_integrity_db.py::test_canonical_hash_is_stable_and_sensitive` | 2026-12-16 |
| TC-VC-09 | Kiểm tra sạch | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Không có finding; audit `INTEGRITY_CHECK_RUN`; không có `INTEGRITY_MISMATCH` | Pass | `apps/integrity/tests/test_integrity.py::test_clean_data_has_no_findings` | 2026-12-16 |
| TC-VC-10 | Sửa nội dung | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Phát hiện `CONTENT_HASH`, audit `INTEGRITY_MISMATCH` (FAILURE), thông báo Admin + người có quyền, banner | Pass | `apps/integrity/tests/test_integrity.py::test_tampered_content_detected, ::test_views_and_banner` | 2026-12-16 |
| TC-VC-11 | Sửa tệp | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Tệp bị sửa hoặc mất → `FILE_HASH` | Pass | `apps/integrity/tests/test_integrity.py::test_tampered_stored_file_detected` | 2026-12-16 |
| TC-VC-12 | Sửa hash + chữ ký | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Sửa đồng thời nội dung, content_hash, approved_hash → chỉ chữ ký HMAC lộ ra (`APPROVAL_SIGNATURE`); sửa bản ghi quyết định cũng bị phát hiện | Pass | `apps/integrity/tests/test_integrity.py::test_tampered_hash_and_approval_signature, ::test_tampered_decision_record_detected` | 2026-12-16 |
| TC-VC-13 | Chỉ 1 EFFECTIVE | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Ràng buộc DB `uq_one_effective_per_policy`: bản đang xử lý thứ hai và bản EFFECTIVE thứ hai của cùng chính sách bị DB từ chối | Pass | `apps/policies/tests/test_integrity_db.py::test_one_effective_and_one_in_progress_per_policy` | 2026-12-16 |
| TC-VC-14 | Sửa đồng thời bản nháp | A | SQLite (Win, Py 3.14.5) + PostgreSQL 16.9 (portable) | Khóa lạc quan: lần lưu thứ hai với `lock_version` cũ → `STALE_LOCK`. **Chỉ kiểm tuần tự**, chưa có test hai luồng thật | Pass (một phần) | `apps/policies/tests/test_versions.py::test_concurrent_save_gets_stale_lock` | 2026-12-16 |
| TC-VC-15 | Ban hành đồng thời | A, PG | PostgreSQL 16.9 (Win, portable) | 3 luồng cùng ban hành: đúng 1 thắng, 1 PolicyPublication, bản EFFECTIVE. Bỏ `select_for_update` thì test thất bại (đã thử) | Pass | `apps/workflow/tests/concurrency/test_concurrency.py::test_concurrent_publication_creates_one_publication` | 2026-12-16 |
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
| TC-AL-02 | Phân tách trách nhiệm (tổng hợp) | A | SQLite (Win, Py 3.14.5) | Không có giao nhau tác giả/reviewer/approver trên bản đã duyệt (phần Phase 5) | Pass | `apps/workflow/tests/test_workflow.py::test_sod_aggregate_no_role_overlap_in_approved_version` | 2026-12-16 |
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

## Phase 5 – Workflow Engine + Module 03 (2026-12-16)

- Môi trường: Windows 11, Python 3.14.5, SQLite, `config.settings.test`.
- Lệnh: `python -m pytest --cov=apps` (từ `src/`) → **175 passed, 2 skipped** (2 skip = `postgres_only`, Not Run). Coverage 95%.
- `ruff check .` và `ruff format --check .` sạch; `bandit -r apps config -x "*/tests/*"`: 0 vấn đề / 6.194 dòng; `pip-audit`: không có lỗ hổng đã biết; `makemigrations --check`: không thay đổi.
- Smoke test: runserver 127.0.0.1:8765 + curl: `/accounts/login/` 200, `/healthz` 200, `/workflow/reviews/` khi chưa đăng nhập 302; `verify_audit_chain`: OK (23 bản ghi trên DB dev). Luồng gửi/duyệt đầy đủ được kiểm bằng test HTTP, chưa thao tác thủ công bằng trình duyệt.
- Test sửa kỳ vọng do seed quyền mới (không phải che lỗi): `test_role_permission_change_takes_effect` (vai trò Reviewer nay có `perform_review` nên danh sách `removed` có quyền đó), `test_menu_...` (thêm mục "Thông báo").
- Giới hạn: TC-WF-20 (đồng thời) chưa chạy; trigger append-only của bảng workflow chỉ được kiểm trên SQLite; TC-WF-24/29 chưa chạy lại đầy đủ (chỉ thêm kiểm escape bình luận thẩm định).

## Phase 6 – Module 04 Ban hành, phân phối, xác nhận (2026-12-16)

- Môi trường: Windows 11, Python 3.14.5, SQLite, `config.settings.test`.
- Lệnh: `python -m pytest --cov=apps` (từ `src/`) → **201 passed, 2 skipped** (2 skip = `postgres_only`, Not Run). Coverage 95%.
- `ruff check .` / `ruff format` sạch; `bandit -r apps config -x "*/tests/*"`: 0 vấn đề / 7.367 dòng; `pip-audit`: không có lỗ hổng đã biết; `makemigrations --check`: không thay đổi.
- Smoke (runserver 127.0.0.1:8766 + curl): `/accounts/login/` 200, `/healthz` 200, `/me/policies/`, `/distribution/publish/`, `/me/acknowledgements/` khi chưa đăng nhập 302; `run_effective_transitions` và `send_ack_reminders` chạy được (0 việc); `verify_audit_chain` OK (24 bản ghi). Email thật (SMTP) **chưa thử**: chỉ kiểm bằng backend locmem và backend giả lập lỗi.
- Test cũ sửa kỳ vọng do seed quyền mới: `test_role_permission_change_takes_effect` (Reviewer nay có `acknowledge_policy`), `test_menu_...` (mục "Cần xác nhận").
- Giới hạn: TC-VC-15 (ban hành đồng thời) chưa viết/chạy trên PostgreSQL; trigger của bảng distribution chỉ kiểm trên SQLite; TC-NFR-09 (≤ 3 thao tác) chưa đo.

## Review độc lập Phase 6 (2026-12-16)

Kết quả và phát hiện: `docs/REVIEW_PHASE6.md`. Sau khắc phục: **212 passed, 2 skipped**, coverage 95%, ruff/bandit sạch. Bổ sung `test_views_http.py` (màn hình ban hành/phân phối qua HTTP) và `test_review_findings.py` (F-2…F-5).

## Chạy trên PostgreSQL (2026-12-16)

- Môi trường: PostgreSQL **16.9** bản zip của EDB chạy cục bộ trên Windows 11 (`var/pgsql`, cổng 5433, không phải service), `DATABASE_URL=postgres://…@127.0.0.1:5433/isplm_test`, Python 3.14.5, psycopg 3. **Chưa chạy CI GitHub Actions và Docker.**
- Lệnh: `python -m pytest --cov=apps` (từ `src/`) → **216 passed, 0 skipped** trên PostgreSQL; **212 passed, 4 skipped** trên SQLite (4 skip = `postgres_only`). Coverage 95% cả hai.
- Lần chạy đầu tiên **thất bại ở bước migrate** (BUG-015, xem dưới): đúng loại lỗi mà SQLite không thể phát hiện. Sau khi sửa, 5 test thất bại do mã test dùng cú pháp riêng của SQLite (xem BUG-016) và đã được chuyển thành helper theo DBMS.
- Kiểm thủ công bằng `psql` trên DB `isplm_dev` sau khi chạy một luồng thật (tạo → thẩm định → phê duyệt → ban hành → xác nhận): UPDATE/DELETE trực tiếp bị trigger chặn trên `audit_auditlog`, `policies_policyversion` (nội dung, cột phê duyệt), `policies_policy`, `distribution_acknowledgement`, `distribution_distributiontarget`, `distribution_policypublication`, `distribution_policyrecipient`, `workflow_approvaldecision`, `workflow_workflowtransition`; `verify_audit_chain`: OK (13 bản ghi). `workflow_reviewcomment` chưa kiểm bằng psql vì chưa có bản ghi.
- Bảo đảm khóa dòng: bỏ `select_for_update` khỏi engine thì test phê duyệt/ban hành đồng thời thất bại, khôi phục thì pass (đã thử, mã đã được khôi phục).
- Chưa làm: tách role PostgreSQL `isplm_migrator`/`isplm_app` (test chạy bằng role sở hữu bảng), full-text search PostgreSQL (T4.09), sao lưu/khôi phục, đo hiệu năng.

## Chạy CI trên GitHub Actions (2026-12-16)

- Nguồn: GitHub API công khai của repository (không đăng nhập), run #3, commit `295918d` "task commit" (chính là mã đã được review ở Phase 6 + sửa BUG-015): **cả 4 job `success`** – `lint-and-security` (ruff, bandit, pip-audit), `test-sqlite`, `test-postgres` (PostgreSQL 16 service, gồm các test `postgres_only` và test đồng thời), `docker-build` (build image + `docker compose config`).
- Hai run trước (#1 `070180b`, #2 `0ec26b2`): `test-postgres` **thất bại**, các job còn lại thành công. Phù hợp với BUG-015 (migration không chạy được trên PostgreSQL) đã được tìm thấy độc lập ở máy phát triển; CI trước đây có bắt lỗi này nhưng chưa ai xem.
- Giới hạn: số lượng test, độ bao phủ và log chi tiết **không đọc được** (tệp artifact/log cần đăng nhập GitHub) nên chỉ biết kết luận `success`, không có số liệu từ CI. CI dùng Python 3.13, máy phát triển dùng 3.14.5.
- Docker: chỉ **build image** và **kiểm tra cú pháp compose** đã chạy. Chưa có bằng chứng `compose up`, migrate trong container, gunicorn, nginx/TLS, scheduler, volume. Máy phát triển không có Docker.
- **Run #4, commit `12f8717` "push docker": cả 5 job `success`**, gồm job mới `docker-smoke` chạy thật stack Docker Compose trên runner Ubuntu (db PostgreSQL 16, web/gunicorn với `config.settings.prod`, scheduler, nginx/TLS) bằng khóa ngẫu nhiên dùng một lần và chứng chỉ tự ký. Các bước đều đạt: build + khởi động; web healthy (migrate + collectstatic trong entrypoint chạy được); `http://` → 301; `https://…/healthz` 200; trang đăng nhập 200 kèm HSTS, CSP, `X-Content-Type-Options: nosniff`; tệp CSS tĩnh phục vụ được qua nginx; `/media/…` không truy cập được; `check --deploy --fail-level WARNING` sạch; `makemigrations --check` không thay đổi; `create_admin`; `verify_audit_chain`; `run_effective_transitions`; scheduler chạy 30 giây không có `traceback`/`failed` trong log.
- Giới hạn của `docker-smoke`: là kiểm tra khói, không phải kiểm thử chức năng trong container. **Chưa kiểm:** đăng nhập và luồng nghiệp vụ qua nginx, giới hạn tần suất đăng nhập của nginx, tải tệp lên volume chỉ-ghi-cho-isplm, khởi động lại/giữ dữ liệu qua `down`/`up` (volume), sao lưu/khôi phục, SMTP thật, hiệu năng. Số lượng test trong CI vẫn không đọc được (cần đăng nhập GitHub).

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
| BUG-010 | test_workflow (Phase 5) | Partial `_history.html` lặp trên `history` như danh sách trong khi selector trả dict ⇒ lịch sử không hiển thị | Medium | Đã sửa 2026-12-16: render `transitions`/`rounds`/`approvals` + test TC-WF-22 |
| BUG-011 | migrate (Phase 5) | `CheckConstraint(Q(body__length__lte=...))` không hợp lệ ⇒ lỗi khi sinh migration | Low | Đã sửa 2026-12-16: dùng `Length` + `LessThanOrEqual` |
| BUG-012 | review Phase 6 (F-2) | Tiêu đề chính sách CONFIDENTIAL nằm trong nội dung email thông báo/nhắc nhở | Medium | Đã sửa 2026-12-16 + test |
| BUG-013 | review Phase 6 (F-3) | `run_effective_transitions`: một phiên bản lỗi không phải `BusinessRuleViolation` làm dừng cả lượt kích hoạt | Medium | Đã sửa 2026-12-16 + test |
| BUG-014 | review Phase 6 (F-4) | Nhắc nhở thủ công không giới hạn tần suất (có thể spam người nhận) | Low | Đã sửa 2026-12-16 + test |
| BUG-015 | chạy PostgreSQL lần đầu | Migration `audit/0002` và `policies/0002`: `RAISE EXCEPTION 'table % …'` trong hàm PL/pgSQL có ký tự `%` chưa nhân đôi ⇒ psycopg 3 báo `incomplete placeholder`, **không thể migrate trên PostgreSQL** (SQLite không chạy nhánh này) | High | Đã sửa 2026-12-16 (`%%`), kiểm bằng migrate từ DB trống + toàn bộ suite trên PostgreSQL |
| BUG-016 | chạy PostgreSQL lần đầu | Test dùng `DROP TRIGGER` kiểu SQLite; test scheduler đóng kết nối của transaction test | Low (mã test) | Đã sửa: helper `core/tests/triggers.py` theo DBMS; scheduler test vô hiệu hóa `close_old_connections` |
| BUG-017 | Phase 7 trên PostgreSQL | `create_new_version`: `select_for_update` + `select_related("current_version")` (FK nullable ⇒ outer join) → `NotSupportedError` trên PostgreSQL, SQLite không phát hiện | High (trên PostgreSQL) | Đã sửa 2026-12-16 (`of=("self",)`) + 10 test đạt trên PostgreSQL |


## Phase 7 – Module 05 Quản lý phiên bản (2026-12-16)

- Môi trường: Windows 11, Python 3.14.5. Lệnh: `pytest -q` (SQLite) và `DATABASE_URL=postgres://…@127.0.0.1:5433/isplm_test pytest -q` (PostgreSQL 16.9 portable).
- Kết quả: **SQLite 239 passed, 4 skipped (postgres_only)**; coverage 95% (đo trước khi tách một test, 238 passed lúc đó). **PostgreSQL: 243 passed, 0 skipped**, chạy thành hai nhóm thư mục do giới hạn thời gian lệnh: `apps/policies apps/integrity apps/core` = 112 passed (chạy sau khi tách test, cuối cùng) và `apps/workflow apps/distribution apps/audit apps/accounts apps/notifications` = 131 passed. `pip-audit -r requirements/base.txt`: không có lỗ hổng. ruff sạch, bandit 0 vấn đề, `makemigrations --check` không đổi.
- Lỗi chỉ lộ trên PostgreSQL (BUG-017): `select_for_update()` kết hợp `select_related("current_version")` (khóa ngoại cho phép NULL ⇒ outer join) gây `FOR UPDATE cannot be applied to the nullable side of an outer join`; SQLite không khóa hàng nên không thấy. Đã sửa bằng `of=("self",)`; 10 test thất bại trên PostgreSQL trước khi sửa, đạt sau khi sửa.
- Chưa kiểm: duyệt giao diện diff/banner bằng trình duyệt thật, test hai luồng cho TC-VC-14, trigger append-only của `integrity_*` trên PostgreSQL chỉ được kiểm qua suite PostgreSQL ở trên (test `test_runs_and_findings_are_append_only`).
