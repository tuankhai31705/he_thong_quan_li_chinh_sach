# RBAC_MATRIX – Ma trận phân quyền

Cập nhật: 2026-12-16 · Phase 3 · Trạng thái: **Đã triển khai cho Module 01** (seed `accounts/0002_seed_roles`; quyền các app sau được cấp trong migration của từng app). Màn hình vai trò: xem cần `accounts.manage_role` hoặc `audit.view_auditlog` (Auditor chỉ đọc); sửa cần `manage_role` và không giữ vai trò đó (ADR-023).

## 1. Mô hình

- **Vai trò** = Django `Group`: `Administrator`, `Policy Author`, `Policy Reviewer`, `Policy Approver`, `Employee`, `Auditor`. Seed bằng data migration; Admin có thể chỉnh quyền của vai trò qua giao diện (FR-01.07) – mọi thay đổi được audit.
- **Quyền** = Django `Permission` (codename dưới đây). Ứng dụng **chỉ kiểm tra quyền** (codename), không kiểm tra tên vai trò ⇒ cấu hình được.
- **Kiểm tra theo đối tượng** (object-level) và **phạm vi dữ liệu** thực hiện trong `permissions.py` / `selectors.py`, luôn chạy **sau** kiểm quyền RBAC (cả hai phải đạt).
- **SoD** kiểm tra theo phiên bản (WORKFLOW_DESIGN §4), độc lập với vai trò.
- **Deny by default**: view không khai báo quyền ⇒ test `test_all_urls_declare_permission` thất bại.
- Mọi người dùng đang hoạt động đều thuộc `Employee`.
- `is_superuser` **không** dùng trong vận hành (chỉ tạo bằng `createsuperuser` cho khôi phục khẩn cấp; Django admin site **không** được mở ở production – ADR-017).

## 2. Danh mục quyền (codename)

| App | Codename | Mô tả |
|---|---|---|
| accounts | `view_user`, `add_user`, `change_user` | Xem / tạo / sửa tài khoản |
| accounts | `lock_user` | Khóa, mở khóa, buộc đổi mật khẩu |
| accounts | `assign_role` | Gán/thu hồi vai trò |
| accounts | `view_department`, `manage_department` | Phòng ban |
| accounts | `manage_role` | Sửa quyền của vai trò |
| core | `manage_settings` | Cấu hình hệ thống (ngưỡng nhắc hạn, email bật/tắt…) |
| policies | `view_all_policies` | Xem mọi chính sách/phiên bản ở mọi trạng thái (chỉ đọc) |
| policies | `add_policy` | Tạo chính sách (T01) |
| policies | `add_policyversion` | Tạo phiên bản mới (T16) |
| policies | `change_policyversion` | Soạn/sửa bản nháp (T02, T10) – kèm điều kiện tác giả/owner |
| policies | `manage_category` | Danh mục chính sách |
| policies | `change_policy_metadata` | Đổi owner, phòng ban, phạm vi, chu kỳ rà soát của chính sách do mình phụ trách |
| policies | `manage_any_policy` | Như trên nhưng cho mọi chính sách (ADR-026; cấp cho Policy Approver) |
| policies | `verify_integrity` | Chạy kiểm tra toàn vẹn |
| workflow | `submit_for_review`, `perform_review`, `submit_for_approval`, `approve_version`, `publish_version`, `withdraw_policy`, `archive_policy` | Hành động workflow |
| distribution | `manage_distribution` | Thêm người nhận, gửi nhắc nhở |
| distribution | `view_ack_status` | Xem danh sách đã/chưa xác nhận |
| distribution | `acknowledge_policy` | Xác nhận tiếp nhận (của chính mình) |
| reviews | `add_policyreviewtask`, `view_review_schedule` | Giao nhiệm vụ / xem lịch rà soát |
| audit | `view_auditlog` | Xem mọi nhật ký |
| audit | `view_security_log` | Chỉ xem nhật ký nhóm xác thực/phân quyền |
| audit | `export_auditlog`, `verify_audit_chain` | Xuất / xác minh chuỗi |
| reports | `view_dashboard`, `view_reports`, `export_reports` | Dashboard / báo cáo / xuất |

Không tồn tại quyền `change_auditlog`/`delete_auditlog` (đã tắt `default_permissions` cho model AuditLog), không có quyền xóa chính sách/phiên bản/xác nhận.

## 3. Gán quyền mặc định cho vai trò

✔ = có · — = không · (đk) = có kèm điều kiện đối tượng

| Quyền | ADM | AUT | REV | APP | EMP | AUD |
|---|---|---|---|---|---|---|
| view_user / view_department | ✔ | — | — | — | — | ✔ |
| add_user / change_user / lock_user | ✔ | — | — | — | — | — |
| assign_role / manage_role / manage_department | ✔ (đk: không cho chính mình) | — | — | — | — | — |
| manage_settings | ✔ | — | — | — | — | — |
| view_all_policies | — | — | — | — | — | ✔ |
| add_policy / add_policyversion | — | ✔ | — | — | — | — |
| change_policyversion | — | ✔ (đk) | — | — | — | — |
| manage_category | — | ✔ | — | ✔ | — | — |
| change_policy_metadata | — | ✔ (đk owner) | — | ✔ | — | — |
| manage_any_policy | — | — | — | ✔ | — | — |
| submit_for_review / submit_for_approval | — | ✔ (đk) | — | — | — | — |
| perform_review | — | — | ✔ (đk được giao) | — | — | — |
| approve_version | — | — | — | ✔ (đk được giao) | — | — |
| publish_version / withdraw_policy / archive_policy | — | — | — | ✔ (đk ∉ tác giả) | — | — |
| manage_distribution | — | ✔ (đk owner) | — | ✔ | — | — |
| view_ack_status | — | ✔ (đk owner) | — | ✔ | — | ✔ |
| acknowledge_policy | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| add_policyreviewtask | — | ✔ (đk owner) | — | ✔ | — | — |
| view_review_schedule | — | ✔ | ✔ | ✔ | — | ✔ |
| verify_integrity | — | — | — | ✔ | — | ✔ |
| view_auditlog / export_auditlog / verify_audit_chain | — | — | — | — | — | ✔ |
| view_security_log | ✔ | — | — | — | — | ✔ |
| view_dashboard | ✔ (phạm vi tổng quan) | ✔ | ✔ | ✔ | — | ✔ |
| view_reports / export_reports | — | — | — | ✔ | — | ✔ |

Ghi chú: Administrator **không** có quyền nghiệp vụ chính sách (A-05, mục V master prompt). Nếu tổ chức cần một người vừa là Admin vừa là Approver, gán 2 vai trò – SoD theo phiên bản vẫn áp dụng, và việc tự gán vai trò bị chặn (BR-01.04) nên cần Admin khác thực hiện.

## 4. Ma trận Tài nguyên × Hành động × Vai trò (kèm phạm vi)

| Tài nguyên | Hành động | ADM | AUT | REV | APP | EMP | AUD |
|---|---|---|---|---|---|---|---|
| Tài khoản | Xem danh sách/chi tiết | Tất cả | — | — | — | — | Tất cả (chỉ đọc) |
| Tài khoản | Tạo/sửa/khóa/mở/buộc đổi MK | Tất cả trừ tự khóa chính mình | — | — | — | — | — |
| Tài khoản | Gán vai trò | Người khác (không phải mình); không gỡ Admin cuối | — | — | — | — | — |
| Hồ sơ cá nhân | Xem/sửa (họ tên, chức danh, SĐT) | Của mình | Của mình | Của mình | Của mình | Của mình | Của mình |
| Mật khẩu | Đổi | Của mình | Của mình | Của mình | Của mình | Của mình | Của mình |
| Phòng ban / Vai trò & quyền | Quản lý | ✔ | — | — | — | — | Xem |
| Cấu hình hệ thống | Sửa | ✔ | — | — | — | — | — |
| Chính sách (danh sách) | Xem | Bản EFFECTIVE trong phạm vi | Bản EFFECTIVE trong phạm vi + chính sách mình tạo/phụ trách (mọi trạng thái) | EFFECTIVE trong phạm vi + phiên bản được giao thẩm định | EFFECTIVE trong phạm vi + phiên bản chờ mình duyệt + mọi bản APPROVED/PUBLISHED | EFFECTIVE trong phạm vi | Tất cả (chỉ đọc) |
| Chính sách | Tạo | — | ✔ | — | — | — | — |
| Metadata chính sách | Sửa | — | Owner | — | ✔ | — | — |
| Phiên bản | Sửa nội dung (DRAFT/REVISION_REQUIRED) | — | Tác giả / owner | — | — | — | — |
| Phiên bản | Xem bản cũ, so sánh | — | Chính sách mình phụ trách + bản đã ban hành trong phạm vi | Phiên bản được giao | Chính sách liên quan | Không (chỉ bản hiện hành) | Tất cả |
| Phiên bản | Thẩm định (T04/T05) | — | — | Assignment của mình | — | — | — |
| Phiên bản | Phê duyệt/từ chối | — | — | — | Request giao cho mình, ∉ tác giả/reviewer | — | — |
| Phiên bản | Ban hành, thu hồi, lưu trữ | — | — | — | ∉ tác giả | — | — |
| Tệp đính kèm | Tải lên | — | Tác giả (bản nháp) | — | — | — | — |
| Tệp đính kèm | Tải xuống | — | Như quyền xem phiên bản | Như quyền xem phiên bản | Như quyền xem phiên bản | Như quyền xem phiên bản | Tất cả |
| Phân phối | Tạo/thêm người nhận, nhắc | — | Owner | — | ✔ | — | — |
| Xác nhận tiếp nhận | Thực hiện | Của mình, nếu là người nhận | (như ADM) | (như ADM) | (như ADM) | (như ADM) | (như ADM) |
| Trạng thái xác nhận | Xem | — | Chính sách mình phụ trách | — | ✔ | Lịch sử của mình | Tất cả |
| Nhiệm vụ rà soát | Giao | — | Owner | — | ✔ | — | — |
| Nhiệm vụ rà soát | Ghi kết quả | — | Nếu được giao | Nếu được giao | — | — | — |
| Kiểm tra toàn vẹn | Chạy | — | — | — | ✔ | — | ✔ |
| Nhật ký kiểm toán | Xem/lọc | Chỉ nhóm AUTH/ACCESS | — | — | — | — | Tất cả |
| Nhật ký kiểm toán | Xuất, xác minh chuỗi | — | — | — | — | — | ✔ |
| Nhật ký kiểm toán | Sửa/xóa | **Không ai** | | | | | |
| Dashboard | Xem | Số liệu tài khoản + tổng quan | Chính sách mình phụ trách | Việc được giao | Toàn tổ chức | — (trang "Cần đọc") | Toàn tổ chức |
| Báo cáo | Xem/xuất | — | — | — | ✔ | — | ✔ |
| Thông báo | Xem/đánh dấu đã đọc | Của mình | Của mình | Của mình | Của mình | Của mình | Của mình |

**Phạm vi (scope) của một chính sách đối với nhân viên U:** `policy.applies_to_all = True` **hoặc** `U.department ∈ policy.scope_departments` **hoặc** U là `PolicyRecipient` của phiên bản đó. Chính sách `CONFIDENTIAL`: chỉ người nhận phân phối (không áp quy tắc phạm vi phòng ban).

**Hành vi khi vi phạm:** tài nguyên tồn tại nhưng nằm ngoài phạm vi xem ⇒ **404** (không tiết lộ sự tồn tại); trong phạm vi xem nhưng không có quyền hành động ⇒ **403**. Cả hai ghi audit `ACCESS_DENIED`.

## 5. Quy tắc phân tách trách nhiệm (SoD)

| Mã | Quy tắc | Thực thi |
|---|---|---|
| SOD-01 | Tác giả phiên bản không thẩm định phiên bản đó | T03 (chọn reviewer), T04/T05 (kiểm lại) |
| SOD-02 | Tác giả phiên bản không phê duyệt phiên bản đó | T07, T08, T09 |
| SOD-03 | Người thẩm định phiên bản không phê duyệt phiên bản đó | T07, T08 |
| SOD-04 | Tác giả phiên bản không ban hành / thu hồi phiên bản đó | T11, T14 |
| SOD-05 | Không ai tự gán/gỡ vai trò, tự sửa quyền vai trò mình đang giữ, tự mở khóa chính mình | accounts services |
| SOD-06 | Auditor không có quyền ghi nghiệp vụ; không được đồng thời là AUT/REV/APP (cảnh báo khi gán, chặn mặc định – cấu hình `SOD_BLOCK_AUDITOR_COMBINATION=true`) | assign_role |
| SOD-07 | Người dùng không thể xác nhận tiếp nhận thay người khác | user lấy từ session |

Vi phạm SoD ⇒ `SOD_VIOLATION`, audit `result=DENIED`.

## 6. Kiểm thử ma trận

- Test tham số hóa: mỗi (vai trò × route) ⇒ mã HTTP mong đợi (200/302/403/404), sinh từ bảng `tests/rbac_expectations.py`.
- Test IDOR: người dùng A truy cập ID của tài nguyên thuộc phạm vi B ⇒ 404.
- Test SoD: SOD-01 … SOD-07, mỗi quy tắc ≥1 ca Pass và ≥1 ca bị chặn.
