# TEST_CASES – Đặc tả ca kiểm thử

Cập nhật: 2026-12-16 · Phase 1 (T1.08) · Trạng thái: **Đặc tả v1 – chưa thực hiện ca nào**

Mỗi ca có 13 trường theo mục XV: 9 trường đặc tả ở file này (ID, Requirement, Tên, Mục tiêu, Tiền điều kiện, Dữ liệu, Các bước, Kết quả mong đợi, Mức độ nếu thất bại); 4 trường thực thi (Kết quả thực tế, Pass/Fail/Not Run, Minh chứng, Ngày) ở `TEST_RESULTS.md` theo cùng ID.

Cột **Loại**: `A` tự động · `M` thủ công · `PG` chỉ kiểm chứng được trên PostgreSQL (CI). Mức độ: C = Critical, H = High, M = Medium, L = Low.

Người dùng mẫu (factory/seed): `author1` (AUT), `author2` (AUT+APP), `reviewer1`, `reviewer2` (REV), `approver1` (APP), `emp_hr` (EMP, Phòng Nhân sự), `emp_it` (EMP, Phòng CNTT), `auditor1` (AUD), `admin1`, `admin2` (ADM). Mật khẩu test lấy từ fixture, không ghi trong tài liệu.

## 3.3.1 Quản lý và phân quyền người dùng

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-UA-01 | FR-01.01 | Đăng nhập hợp lệ | Xác thực đúng | `emp_hr` hoạt động | MK đúng | POST /accounts/login/ | 302 → trang chủ; session có user; audit `LOGIN_SUCCESS` | C | A |
| TC-UA-02 | FR-01.01, BR-01.03 | Sai mật khẩu | Thông báo chung | như 01 | MK sai | POST login | 200, thông báo "Tên đăng nhập hoặc mật khẩu không đúng"; audit `LOGIN_FAILURE` không chứa MK | H | A |
| TC-UA-03 | BR-01.03 | Username không tồn tại | Chống liệt kê tài khoản | — | `nouser` | POST login | Thông báo y hệt TC-UA-02 | M | A |
| TC-UA-04 | FR-01.09, BR-01.02, NFR-SEC.03 | Khóa sau 5 lần sai | Chống dò MK | `emp_hr` | 5 lần MK sai, lần 6 MK đúng | POST ×6 | Lần 6 bị từ chối; audit `ACCOUNT_LOCKED`; sau 15 phút (giả lập thời gian) đăng nhập được | C | A |
| TC-UA-05 | FR-01.09, BR-01.07 | Tài khoản bị khóa thủ công | Khóa có hiệu lực ngay | `emp_hr` đang đăng nhập ở client B | — | `admin1` khóa `emp_hr`; client B truy cập trang; thử đăng nhập lại | Client B bị đăng xuất; đăng nhập bị từ chối (thông báo chung); audit `ACCOUNT_LOCKED` | C | A |
| TC-UA-06 | BR-01.01 | Lưu MK bằng Argon2id | Không plaintext | Tạo user | MK mẫu | Đọc `password` trong DB | Bắt đầu `argon2$argon2id$`; không chứa MK gốc | C | A |
| TC-UA-07 | FR-01.02 | Đổi mật khẩu | Kiểm MK cũ, độ mạnh, hủy phiên khác | `emp_hr` đăng nhập 2 client | MK cũ sai; MK mới "12345678"; MK mới hợp lệ | Gửi 3 lần | 2 lần đầu lỗi validate; lần 3 thành công, client kia bị đăng xuất; audit `PASSWORD_CHANGED` | H | A |
| TC-UA-08 | FR-01.15 | Buộc đổi MK lần đầu | | User mới `must_change_password=True` | — | Đăng nhập, truy cập /policies/ | Bị chuyển về trang đổi MK cho tới khi đổi | M | A |
| TC-UA-09 | FR-01.10, NFR-SEC.03 | Hết hạn phiên & thuộc tính cookie | | Đăng nhập | Thời gian giả lập +31' | Truy cập trang; kiểm Set-Cookie | Chuyển về login; cookie `HttpOnly`, `SameSite=Lax`, `Secure` (prod settings) | H | A |
| TC-UA-10 | FR-01.10 | Session fixation | | Có session ẩn danh | — | Ghi session key trước/sau login | Session key thay đổi | H | A |
| TC-UA-11 | FR-01.08 | Gán vai trò có hiệu lực | | `emp_it` không có AUT | — | `admin1` gán AUT; `emp_it` mở /policies/new/ | Trước: 403; sau: 200; audit `ROLE_ASSIGNED` có before/after | H | A |
| TC-UA-12 | FR-01.06, FR-01.07 | Thay đổi quyền của vai trò | | AUD không có `export_auditlog` (giả lập) | — | `admin1` cấp quyền; `auditor1` xuất | Trước 403, sau 200; audit `ROLE_PERMISSIONS_CHANGED` | H | A |
| TC-UA-13 | BR-01.04, SOD-05 | Admin tự gán vai trò | Chống tự nâng quyền | `admin1` | Gán APP cho chính mình | POST form gán vai trò | Bị từ chối; không thay đổi; audit DENIED | C | A |
| TC-UA-14 | BR-01.05 | Gỡ Admin cuối | | Chỉ `admin1` là ADM hoạt động | — | `admin1`… (qua `admin2` đã vô hiệu) gỡ vai trò ADM của admin cuối | Bị từ chối | H | A |
| TC-UA-15 | FR-01.04, TH-09, TH-24 | Mass assignment hồ sơ | | `emp_hr` | POST hồ sơ kèm `groups`, `department`, `is_superuser` | POST /accounts/profile/ | Chỉ họ tên/chức danh/SĐT đổi; trường khác giữ nguyên | C | A |
| TC-UA-16 | FR-01.11, NFR-SEC.02 | Ma trận vai trò × route | Đúng quyền / trái quyền | Seed 6 vai trò | `tests/rbac_expectations.py` | Duyệt mọi (vai trò, route, method) | Mã HTTP đúng kỳ vọng 100% | C | A |
| TC-UA-17 | FR-01.12, TH-14 | IDOR chính sách mật | | POL CONFIDENTIAL chỉ phân phối cho `emp_it` | ID chính sách | `emp_hr` GET /policies/<id>/ | 404; audit `ACCESS_DENIED` | C | A |
| TC-UA-18 | FR-01.12, TH-21 | IDOR tải tệp | | Tệp thuộc bản nháp của `author1` | attachment id | `emp_hr` GET download | 404; tệp không trả về | C | A |
| TC-UA-19 | FR-01.14, FR-07.06 | Log truy cập trái quyền | | — | — | EMP truy cập /audit/ | 403 + bản ghi `ACCESS_DENIED` có user, IP, path, request_id | H | A |
| TC-UA-20 | FR-01.10 | Đăng xuất chỉ qua POST | | Đăng nhập | — | GET /accounts/logout/; POST | GET: 405, phiên còn; POST: phiên bị hủy, audit `LOGOUT` | M | A |
| TC-UA-21 | SOD-06 | Auditor chỉ đọc | | `auditor1` | Mọi form ghi | POST tới mọi endpoint ghi | 403/404 toàn bộ; không thay đổi dữ liệu | C | A |
| TC-UA-22 | FR-01.03 | Quản lý tài khoản | Tạo/sửa/vô hiệu hóa, không xóa cứng | `admin1` | User mới, email trùng | Tạo; tạo trùng email; sửa; vô hiệu hóa; tìm nút/route xóa | Tạo/sửa đúng, trùng email lỗi; vô hiệu hóa ⇒ không đăng nhập được, phiên bị hủy; không có chức năng xóa; audit `USER_*` | H | A |
| TC-UA-23 | FR-01.05 | Quản lý phòng ban | | `admin1` | Mã `ATTT` trùng; phòng ban cha là chính nó | Tạo, sửa, ngừng hoạt động | Validate đúng; ngừng hoạt động không xóa user/chính sách liên quan; audit `DEPARTMENT_*` | M | A |

## 3.3.2 Soạn thảo, thẩm định, phê duyệt

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-WF-01 | FR-02.01 | Tạo chính sách | | `author1` | POL-101, đủ trường | POST /policies/new/ | Policy DRAFT + v1.0 DRAFT, `content_hash` 64 hex; audit `POLICY_CREATED`, `VERSION_CREATED` | H | A |
| TC-WF-02 | FR-02.01, BR-02.04 | Validate tạo | | POL-101 đã có | Mã trùng; `ABC`; thiếu tên | POST ×3 | Lỗi validate từng trường; không tạo bản ghi | M | A |
| TC-WF-03 | FR-02.03 | Sửa bản nháp | | v1.0 DRAFT | Nội dung mới | POST edit | Lưu; `lock_version`+1; hash thay đổi; contributor có `author1`; audit `VERSION_UPDATED` không chứa nội dung | H | A |
| TC-WF-04 | FR-02.03 | Người khác sửa bản nháp | | v1.0 của `author1` | — | `author2` (không phải owner) POST edit | 403; không đổi | C | A |
| TC-WF-05 | FR-03.01 | Gửi thẩm định hợp lệ | | v1.0 DRAFT | reviewer1, reviewer2 | POST submit-review | PENDING_REVIEW; ReviewRequest round 1 OPEN; 2 assignment PENDING; `submitted_hash` = hash; thông báo 2 reviewer | H | A |
| TC-WF-06 | SOD-01 | Reviewer là tác giả | | `author2` có cả REV (giả lập) là contributor | reviewer = author2 | submit-review | `SOD_VIOLATION`; vẫn DRAFT; audit DENIED | C | A |
| TC-WF-07 | BR-02.02 | Sửa khi đang thẩm định | | PENDING_REVIEW | — | POST edit; UPDATE trực tiếp bằng ORM `save()` | Service từ chối; trigger chặn UPDATE nội dung | C | A |
| TC-WF-08 | FR-03.04 | Yêu cầu chỉnh sửa | | PENDING_REVIEW | Lý do rỗng; lý do hợp lệ | reviewer1 POST ×2 | Lần 1 lỗi; lần 2 → REVISION_REQUIRED, assignment reviewer2 CANCELLED, request CHANGES_REQUESTED; thông báo tác giả | H | A |
| TC-WF-09 | FR-03.02 | Người không được giao thẩm định | | Assignment của reviewer1 | — | reviewer2 (không trong lượt này) POST complete trên assignment của reviewer1 | 404 | C | A |
| TC-WF-10 | FR-03.05 | Hoàn tất thẩm định | | Round 2 với 2 reviewer | — | reviewer1 complete; reviewer2 complete | Sau người 1: vẫn PENDING_REVIEW; sau người 2: REVIEWED, `reviewed_hash` | H | A |
| TC-WF-11 | BR-03.03 | Bỏ qua bước thẩm định | | v DRAFT | — | POST submit-approval; POST approve | `INVALID_TRANSITION`; trạng thái không đổi | C | A |
| TC-WF-12 | FR-03.06, SOD-03 | Approver là reviewer | | REVIEWED, reviewer1 có APP (giả lập) | approver = reviewer1 | submit-approval | `SOD_VIOLATION` | C | A |
| TC-WF-13 | FR-03.07 | Phê duyệt hợp lệ | | PENDING_APPROVAL, approver1 | Ý kiến | POST approve | APPROVED; ApprovalDecision có `content_hash`, `signature` hợp lệ; `approved_hash` = `reviewed_hash` | C | A |
| TC-WF-14 | FR-03.08 | Từ chối phê duyệt | | PENDING_APPROVAL | Lý do rỗng; hợp lệ | POST reject ×2 | Lần 1 lỗi; lần 2 REJECTED, lý do lưu; thông báo tác giả | H | A |
| TC-WF-15 | BR-03.01, SOD-02 | Ngăn tự phê duyệt | | `author2` (AUT+APP) là tác giả; request được giao cho `author2` bằng dữ liệu cài trực tiếp | — | `author2` POST approve | `SOD_VIOLATION`; vẫn PENDING_APPROVAL; audit DENIED | C | A |
| TC-WF-16 | BR-03.04 | Phê duyệt nội dung khác bản đã thẩm định | | PENDING_APPROVAL | SQL đổi `content` (bỏ qua trigger trong DB test) | approver1 POST approve | `INTEGRITY_MISMATCH`; không có ApprovalDecision; audit INTEGRITY | C | A |
| TC-WF-17 | BR-03.07 | Action sai trạng thái | | v DRAFT/APPROVED | Mọi action không hợp lệ | POST lần lượt | Tất cả `INVALID_TRANSITION`/403 | C | A |
| TC-WF-18 | TH-09 | Gửi kèm trường `status` | | v DRAFT | `status=APPROVED` trong POST edit | POST edit | `status` vẫn DRAFT | C | A |
| TC-WF-19 | BR-03.08 | Gửi lặp phê duyệt | | PENDING_APPROVAL | — | POST approve 2 lần tuần tự | Lần 2 `ALREADY_PROCESSED`/`INVALID_TRANSITION`; đúng 1 ApprovalDecision | H | A |
| TC-WF-20 | BR-03.08, NFR-REL.01 | Phê duyệt đồng thời | | PENDING_APPROVAL | 20 thread | 20 approve song song | Đúng 1 thành công; 1 ApprovalDecision | C | A, PG |
| TC-WF-21 | BR-03.06 | Mở lại sau từ chối | | REJECTED | — | Tác giả reopen; thử submit-approval | DRAFT, `revision`=1; submit-approval bị chặn tới khi thẩm định lượt mới | H | A |
| TC-WF-22 | FR-03.09 | Lịch sử thẩm định/phê duyệt | | Đã qua 2 lượt thẩm định + 1 từ chối + 1 phê duyệt | — | Mở tab Quy trình | Hiển thị đủ lượt, người, thời điểm, ý kiến, kết quả, hash | M | A |
| TC-WF-23 | FR-03.10 | Thông báo theo bước | | — | — | Chạy luồng T03→T08 | Mỗi bước tạo thông báo đúng người nhận | M | A |
| TC-WF-24 | FR-02.02, TH-19 | XSS nội dung/bình luận | | v DRAFT | `<script>`, `<img onerror>`, `[x](javascript:…)` | Lưu, xem chi tiết, preview, bình luận | HTML đầu ra không có script/thuộc tính `on*`/`javascript:` | C | A |
| TC-WF-25 | FR-02.05 | Upload tệp hợp lệ | | v DRAFT | PDF 1MB, DOCX 200KB | Upload | Lưu với tên UUID ngoài web root; SHA-256 đúng; audit `ATTACHMENT_UPLOADED` | H | A |
| TC-WF-26 | FR-02.05, TH-22, TH-27 | Upload tệp độc hại | | v DRAFT | `.exe` đổi tên `.pdf`; `.docx` có `vbaProject.bin`; zip bomb; 11MB; tên `../../x.pdf`; `.html` | Upload từng tệp | Tất cả bị từ chối; không có tệp trên đĩa; audit `ATTACHMENT_REJECTED` | C | A |
| TC-WF-27 | FR-02.04 | Quản lý danh mục | | `author1` (có `manage_category`), `emp_hr` | Tên trùng | Tạo, sửa, ngừng dùng; `emp_hr` thử tạo | Đúng; trùng ⇒ lỗi; `emp_hr` 403 | M | A |
| TC-WF-28 | FR-02.06–07 | Tìm kiếm và lọc | Kết quả đúng phạm vi | Seed 10 chính sách | Từ khóa "mật khẩu"; lọc danh mục/trạng thái/phòng ban/phân loại; `sort=__x` | Tìm, lọc, sắp xếp | Kết quả khớp truy vấn đối chứng và chỉ trong phạm vi người dùng; sort ngoài whitelist bị bỏ qua | M | A |
| TC-WF-29 | FR-02.08, FR-02.11 | Chi tiết và lịch sử hoạt động | | Chính sách đã qua nhiều bước | — | Mở S06, tab Hoạt động | Đủ thông tin chung, phiên bản hiện hành; lịch sử khớp audit/transition theo thời gian | M | A |
| TC-WF-30 | FR-02.09–10 | Người phụ trách và phạm vi áp dụng | | Policy owner `author1` | Đổi owner; phạm vi = Phòng Nhân sự | owner sửa metadata; `author2` (không owner, không APP) sửa; `emp_it` xem | Owner sửa được, audit `POLICY_METADATA_UPDATED`; `author2` 403; `emp_it` ngoài phạm vi ⇒ 404 | H | A |
| TC-WF-31 | FR-03.03 | Nhận xét thẩm định | | PENDING_REVIEW | Nhận xét có tham chiếu mục; nhận xét 4001 ký tự | reviewer1 thêm nhận xét; sửa/xóa qua ORM | Lưu, hiển thị cho tác giả; quá dài ⇒ lỗi; sửa/xóa bị chặn (bất biến) | M | A |

## 3.3.3 Ban hành, phổ biến, xác nhận

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-PB-01 | FR-04.01–02, FR-04.05 | Ban hành hiệu lực hôm nay | | v APPROVED | effective=today, ALL | approver1 publish | EFFECTIVE; policy ACTIVE, `current_version`; `next_review_date` đúng; recipients = mọi user hoạt động | C | A |
| TC-PB-02 | FR-04.02 | Ban hành ngày tương lai | | v APPROVED | effective=today+3 | publish; chạy `run_effective_transitions` ở ngày +2, +3 | +2: PUBLISHED; +3: EFFECTIVE | H | A |
| TC-PB-03 | BR-04.01 | Ban hành bản chưa phê duyệt | | v REVIEWED | — | POST publish | `INVALID_TRANSITION` | C | A |
| TC-PB-04 | BR-04.02 | Hash/chữ ký lệch khi ban hành | | v APPROVED | Sửa `content` (bỏ qua trigger); trường hợp 2: sửa `signature` | POST publish | `INTEGRITY_MISMATCH` cả 2 trường hợp | C | A |
| TC-PB-05 | SOD-04 | Tác giả tự ban hành | | `author2` (AUT+APP) là tác giả của v APPROVED | — | `author2` publish | `SOD_VIOLATION` | C | A |
| TC-PB-06 | FR-04.02 | Ngày hiệu lực quá khứ | | APPROVED | today−1 | publish | Lỗi validate | M | A |
| TC-PB-07 | FR-04.03–04 | Phân phối đúng đối tượng | | APPROVED | Phòng Nhân sự + vai trò REV + cá nhân `emp_it` (cũng là REV) | publish | Recipients = HR ∪ REV ∪ {emp_it}, không trùng | H | A |
| TC-PB-08 | BR-04.04 | Người ngoài danh sách | | TC-PB-07 | `emp_fin` | Xem /me/policies/; POST acknowledge với recipient id của người khác | Không thấy; 404 | C | A |
| TC-PB-09 | FR-04.07–08, BR-04.03, BR-04.08 | Xác nhận đúng phiên bản | | `emp_hr` là recipient | — | Mở, tick, xác nhận | Acknowledgement(user, version, hash, ip); recipient ACKNOWLEDGED; audit `ACK_RECORDED` | H | A |
| TC-PB-10 | SOD-07, TH-04 | Xác nhận thay người khác | | — | POST kèm `user_id` của `emp_it` | `emp_hr` POST | Bản ghi gắn `emp_hr` (hoặc 404 nếu recipient không phải của mình); không có bản ghi cho `emp_it` | C | A |
| TC-PB-11 | BR-04.03 | Xác nhận lặp | | Đã xác nhận | — | POST lần 2 | Thông báo đã xác nhận; vẫn 1 bản ghi | M | A |
| TC-PB-12 | FR-04.09, FR-04.11 | Tỷ lệ xác nhận | | 10 recipient, 4 xác nhận | — | Xem S12 + API ack-rate | 40,00%; khớp truy vấn đối chứng | M | A |
| TC-PB-13 | FR-04.10, FR-04.06 | Nhắc nhở | | 6 chưa xác nhận, email bật (backend locmem) | — | Bấm Nhắc; chạy `send_ack_reminders` | 6 thông báo + 6 email; `reminder_count`; người đã xác nhận không nhận | M | A |
| TC-PB-14 | BR-04.05–06 | Thay thế và không chuyển xác nhận | | v1 EFFECTIVE, `emp_hr` đã xác nhận v1; v2 APPROVED | — | Publish v2 hiệu lực hôm nay | v1 SUPERSEDED; recipients PENDING của v1 CANCELLED; `emp_hr` có recipient v2 PENDING; ack v1 giữ nguyên | C | A |
| TC-PB-15 | FR-04.06, NFR-REL.02 | Lỗi gửi email | | Email backend ném lỗi | — | publish | Ban hành thành công; audit `NOTIFICATION_FAILED` | M | A |
| TC-PB-16 | FR-04.12 | Lịch sử phân phối và xác nhận | | `emp_hr` xác nhận 2 phiên bản | — | Mở S14; APP mở S12 | S14 chỉ có bản ghi của `emp_hr`; S12 hiển thị lịch sử đối tượng phân phối, người thêm, thời điểm | M | A |

## 3.3.4 Phiên bản và kiểm soát thay đổi

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-VC-01 | FR-05.01–02, FR-05.05 | Tạo phiên bản mới | Đánh số | v1.0 EFFECTIVE | MINOR + lý do; sau đó MAJOR | new-version | 1.1 DRAFT (`based_on`=1.0, nội dung sao chép); lần sau (sau khi 1.1 xong) 2.0; thiếu lý do ⇒ lỗi | H | A |
| TC-VC-02 | BR-02.03 | Đã có bản đang soạn | | 1.1 DRAFT | — | new-version lần nữa | `IN_PROGRESS_EXISTS` | H | A |
| TC-VC-03 | FR-05.06, BR-06.02 | Bản hiện hành giữ hiệu lực | | 1.1 PENDING_REVIEW | — | Xem chính sách | `current_version` = 1.0 EFFECTIVE | H | A |
| TC-VC-04 | FR-05.03 | Xem bản cũ | | 1.0 SUPERSEDED | — | Mở phiên bản 1.0 | Hiển thị chỉ đọc, không có nút sửa | M | A |
| TC-VC-05 | FR-05.04 | So sánh phiên bản | | 1.0 và 1.1 khác 3 dòng | — | /compare | Đúng 3 thay đổi; metadata khác được đánh dấu | M | A |
| TC-VC-06 | BR-05.01 | Sửa bản đã ban hành qua chức năng | | 1.0 EFFECTIVE | — | GET/POST /versions/<1.0>/edit/ | 403/`INVALID_TRANSITION`; không đổi | C | A |
| TC-VC-07 | BR-05.01 | Trigger chặn UPDATE nội dung | | 1.0 EFFECTIVE | SQL UPDATE content bằng user ứng dụng | Thực thi | Lỗi từ DB; nội dung giữ nguyên | C | A |
| TC-VC-08 | FR-05.07 | Canonical hash ổn định | | — | Chuỗi NFC/NFD, CRLF/LF, thứ tự tệp khác nhau | Tính hash | Hash bằng nhau với dữ liệu tương đương; khác khi 1 ký tự đổi | H | A |
| TC-VC-09 | FR-05.07 | Kiểm tra toàn vẹn sạch | | Dữ liệu seed | — | Chạy kiểm tra | `mismatch_count`=0; audit `INTEGRITY_CHECK_RUN` | H | A |
| TC-VC-10 | FR-05.08, NFR-INT.01 | Phát hiện sửa nội dung | | 1.0 EFFECTIVE | Bỏ qua trigger, sửa content | Chạy kiểm tra | Finding `CONTENT_HASH`; audit `INTEGRITY_MISMATCH`; thông báo AUD/APP; banner trên S06 | C | A |
| TC-VC-11 | FR-05.08 | Phát hiện sửa tệp | | Tệp của 1.0 | Ghi đè byte trên đĩa | Kiểm tra; tải tệp | Finding `FILE_HASH`; tải xuống bị chặn | C | A |
| TC-VC-12 | FR-05.08 | Phát hiện sửa hash + chữ ký | | 1.0 EFFECTIVE | Sửa content + `content_hash` + `approved_hash` cho khớp nhau | Kiểm tra | Finding `APPROVAL_SIGNATURE` (HMAC không khớp) | C | A |
| TC-VC-13 | BR-05.02 | Chỉ 1 EFFECTIVE | | 1.0 EFFECTIVE | INSERT/UPDATE bản thứ 2 EFFECTIVE bằng ORM | Thực thi | `IntegrityError` | C | A |
| TC-VC-14 | FR-05.09 | Sửa đồng thời bản nháp | | 1.1 DRAFT, 2 phiên cùng mở (lock 5) | — | Phiên A lưu; phiên B lưu với lock 5 | B nhận `STALE_LOCK`, nội dung A giữ nguyên | H | A |
| TC-VC-15 | BR-05.02, NFR-REL.01 | Ban hành đồng thời | | 2 thread publish cùng 1 bản APPROVED | — | Song song | Đúng 1 thành công, 1 EFFECTIVE | C | A, PG |

## 3.3.5 Rà soát, cập nhật, thu hồi

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-RV-01 | FR-06.01–02 | Chu kỳ và ngày rà soát | | — | Hiệu lực 2026-01-31, chu kỳ 3 tháng | Publish | `next_review_date` = 2026-04-30 (cuối tháng) | H | A |
| TC-RV-02 | FR-06.03 | Sắp đến hạn (biên) | | Ngưỡng 30 ngày | Hạn = today+30, today+31 | Xem danh sách | +30 có; +31 không | M | A |
| TC-RV-03 | FR-06.04 | Quá hạn | | Hạn = today−1, today | — | Xem | today−1 quá hạn; today là sắp đến hạn | M | A |
| TC-RV-04 | FR-06.05 | Nhắc hạn tự động | | 2 chính sách sắp hạn | — | Chạy `send_review_reminders` 2 lần cùng ngày | Owner nhận 1 thông báo/chính sách/ngày | M | A |
| TC-RV-05 | FR-06.06 | Giao nhiệm vụ | | Policy ACTIVE | assignee `emp_hr` (không AUT/REV); `reviewer1` | Giao ×2; giao lần 3 | Lần 1 lỗi; lần 2 OPEN; lần 3 lỗi đã có task OPEN | M | A |
| TC-RV-06 | FR-06.07–08 | Kết quả giữ nguyên | | Task OPEN | NO_CHANGE + nhận xét | reviewer1 ghi kết quả | COMPLETED; `next_review_date` = today + chu kỳ; audit | H | A |
| TC-RV-07 | FR-06.09, BR-06.01 | Kết quả cần cập nhật | | Task OPEN | UPDATE_REQUIRED | Ghi; tạo phiên bản mới; publish không qua thẩm định | Phiên bản mới liên kết `review_result`; publish bị chặn tới khi đủ quy trình | H | A |
| TC-RV-08 | FR-06.10 | Thay thế | | Bản cập nhật APPROVED | — | Publish | Bản cũ SUPERSEDED, bản mới EFFECTIVE, ngày rà soát tính lại | H | A |
| TC-RV-09 | FR-06.11, BR-06.03 | Thu hồi hợp lệ | | Policy ACTIVE, có bản nháp + task OPEN | Lý do, QĐ số 12/QĐ-ATTT, ngày | approver1 withdraw (nhập lại mã) | WITHDRAWN; policy WITHDRAWN; nháp DISCARDED; task CANCELLED; recipients PENDING CANCELLED; audit | C | A |
| TC-RV-10 | BR-06.03 | Thu hồi trái quyền | | Policy ACTIVE | `emp_hr`, `author1`, `author2` (APP nhưng là tác giả) | POST withdraw | 403/`SOD_VIOLATION`; không đổi | C | A |
| TC-RV-11 | BR-06.04 | Lịch sử sau thu hồi | | TC-RV-09 | — | `auditor1` xem chi tiết, phiên bản, log | Đầy đủ lịch sử; không có bản ghi bị xóa | H | A |
| TC-RV-12 | FR-06.12 | Lưu trữ | | WITHDRAWN | — | archive | ARCHIVED; chỉ đọc | M | A |
| TC-RV-13 | R-10 | Biên múi giờ | | Hiệu lực = ngày D theo giờ VN | Thời điểm 2026-12-16T17:30Z (00:30 giờ VN ngày 17) | Chạy `run_effective_transitions` | Chuyển EFFECTIVE đúng theo ngày VN | M | A |

## 3.3.6 Kiểm soát truy cập và nhật ký kiểm toán

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-AL-01 | FR-01.11–12 | Kiểm soát truy cập trái quyền (tổng hợp) | | — | TC-UA-16..19 | Chạy bộ | Tất cả Pass | C | A |
| TC-AL-02 | FR-01.13 | Phân tách trách nhiệm (tổng hợp) | | — | SOD-01..07 | Chạy TC-WF-06/12/15, PB-05, RV-10, UA-13, PB-10 | Tất cả bị chặn đúng mã | C | A |
| TC-AL-03 | FR-01.10 | Kiểm soát phiên (tổng hợp) | | — | — | TC-UA-05/07/09/10/20 | Tất cả Pass | H | A |
| TC-AL-04 | FR-07.01–06, NFR-AUD.01 | Tính đầy đủ nhật ký | | — | Luồng T01→T15 + quản trị | Chạy luồng; đối chiếu danh mục sự kiện SECURITY_DESIGN §7 | Mỗi hành động có đúng 1 sự kiện SUCCESS với actor, resource, version, request_id | H | A |
| TC-AL-05 | FR-07.04, FR-03.09 | Tính nhất quán nhật ký | | Sau TC-AL-04 | — | So `WorkflowTransition` với audit và trạng thái cuối | Khớp 1–1 về hành động, thời điểm (±1s), before/after | H | A |
| TC-AL-06 | BR-07.01–02 | Không có chức năng sửa/xóa log | | — | — | Tìm route; gọi `AuditLog.save()` trên bản ghi cũ, `delete()`, `QuerySet.update/delete` | Không có route; mọi lời gọi ném lỗi | C | A |
| TC-AL-07 | BR-07.01 | Trigger chặn sửa log | | — | SQL UPDATE/DELETE | Thực thi bằng user ứng dụng | Lỗi từ DB | C | A |
| TC-AL-08 | FR-07.09 | Xác minh chuỗi sạch | | 500 sự kiện | — | verify | OK, đếm đúng | H | A |
| TC-AL-09 | FR-07.09 | Phát hiện sửa log | | 500 sự kiện | Bỏ qua trigger, sửa `action` của bản ghi #250 | verify | Báo sai lệch tại sequence 250 | C | A |
| TC-AL-10 | BR-07.07 | Phát hiện xóa đuôi | | Checkpoint tại #500 | Xóa #480–#500 | verify | Báo thiếu so với checkpoint | H | A |
| TC-AL-11 | BR-07.04, NFR-AUD.01 | Không có dữ liệu nhạy cảm | | — | Login sai, đổi MK, tạo user với MK | Quét toàn bộ `changes`, log kỹ thuật | Không chứa MK, session id, csrf token | C | A |
| TC-AL-12 | FR-07.07 | Lọc/tìm kiếm | | Dữ liệu log mẫu | Bộ lọc thời gian, actor, action, kết quả | Lọc | Kết quả khớp truy vấn đối chứng | M | A |
| TC-AL-13 | FR-07.08, TH-20 | Xuất CSV an toàn | | Log có giá trị `=HYPERLINK(...)` | — | Xuất | Ô được thoát `'=`; audit `AUDIT_EXPORTED` | M | A |
| TC-AL-14 | BR-07.03 | Admin chỉ xem log bảo mật | | — | — | `admin1` xem /audit/ | Chỉ category AUTH/ACCESS; không xuất được | H | A |

## Thống kê và báo cáo

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-RPT-01 | FR-08.01 | Số liệu dashboard đúng | Không hardcode | Seed đủ trạng thái | — | Gọi API summary; so truy vấn SQL đối chứng | 8 chỉ số khớp; thay đổi dữ liệu ⇒ số liệu đổi | H | A |
| TC-RPT-02 | FR-08.09 | Phạm vi dashboard | | — | AUT, REV, APP, ADM | Gọi summary | `scope` và số liệu đúng phạm vi | H | A |
| TC-RPT-03 | FR-08.05 | Báo cáo lịch sử phiên bản | | — | — | Xem/xuất | Đủ phiên bản, trạng thái, mốc ngày, hash | M | A |
| TC-RPT-04 | FR-08.06 | Báo cáo rà soát | | — | — | Xem | Đúng sắp hạn/quá hạn/đã rà soát | M | A |
| TC-RPT-05 | FR-08.07 | Báo cáo bằng chứng kiểm toán | | Chính sách đã qua đủ vòng đời | — | Xuất | Chuỗi đủ bước, khớp audit | M | A |
| TC-RPT-06 | FR-08.08 | Xuất CSV/PDF tiếng Việt | | — | Tên có dấu | Xuất | CSV UTF-8 BOM mở đúng trong Excel; PDF hiển thị đúng dấu | L | A, M |
| TC-RPT-07 | FR-08.09 | EMP truy cập báo cáo | | — | — | GET /reports/ | 403 | H | A |
| TC-RPT-08 | FR-08.09, TH-28 | Tham số ngoài whitelist | | — | chart=`../x`, days=1000 | GET | 400 | M | A |
| TC-RPT-09 | FR-08.02–04 | Biểu đồ thống kê | Dữ liệu biểu đồ đúng | Seed | — | Gọi 4 chart API | `by-category`, `by-department`, `ack-rate`, `activity` khớp truy vấn đối chứng | M | A |

## Phi chức năng

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-NFR-01 | NFR-PERF.01, NFR-SCL.01 | Phản hồi trang danh sách/chi tiết | p95 ≤ 500 ms | PostgreSQL, `seed_load` | 30 user Locust, 10 phút | Chạy Locust | p95 ≤ 500 ms; 0 lỗi 5xx | M | M, PG |
| TC-NFR-02 | NFR-PERF.02 | Dashboard, xuất CSV | p95 ≤ 1 s; CSV 10k ≤ 5 s | như trên | — | Đo | Đạt ngưỡng | M | M, PG |
| TC-NFR-03 | NFR-SEC.04 | Headers và cấu hình triển khai | | prod settings | — | `check --deploy`; kiểm header | 0 cảnh báo; đủ header | H | A |
| TC-NFR-04 | NFR-SEC.01 | SAST/SCA | | — | — | bandit, pip-audit | 0 High/Critical | H | A |
| TC-NFR-05 | NFR-ACC.01 | Accessibility | ≥ 90 | Demo | S01, S02, S03, S06, S13 | Lighthouse | ≥ 90 mỗi trang | L | M |
| TC-NFR-06 | NFR-MNT.01 | Coverage, lint | | — | — | pytest-cov, ruff | ≥ 80% tổng, ≥ 95% workflow/services quyền; ruff sạch | M | A |
| TC-NFR-07 | NFR-REL.02 | Rollback khi lỗi giữa chừng | | — | Ném lỗi giả lập sau khi ghi Publication | publish | Không có Publication/Recipient/đổi trạng thái; audit FAILURE | H | A |
| TC-NFR-08 | NFR-AVL.01 | Healthz | | — | CSDL tắt/bật | GET /healthz | 200 khi bình thường, 503 khi CSDL lỗi; không lộ chi tiết | L | A |
| TC-NFR-09 | NFR-USA.01 | Xác nhận ≤ 3 thao tác | | EMP có chính sách cần đọc | — | Đếm thao tác từ trang chủ | ≤ 3 | L | M |

## Sao lưu và phục hồi

| ID | Req | Tên | Mục tiêu | Tiền điều kiện | Dữ liệu | Các bước | Kết quả mong đợi | Mức độ | Loại |
|---|---|---|---|---|---|---|---|---|---|
| TC-BCK-01 | NFR-BCK.01 | Tạo bản sao lưu | | Demo PostgreSQL | — | `scripts/backup.sh` | Có dump, tar media, checkpoint, `SHA256SUMS` hợp lệ | H | M, PG |
| TC-BCK-02 | NFR-BCK.01 | Khôi phục + xác minh | RTO ≤ 1 h | Môi trường trống | Bản TC-BCK-01 | `scripts/restore.sh`; `verify_integrity`; `verify_audit_chain` | Dữ liệu khớp; 2 kiểm tra sạch; ghi thời gian khôi phục | H | M, PG |
| TC-BCK-03 | NFR-BCK.01 | Bản sao lưu bị sửa | | Bản TC-BCK-01 | Sửa 1 byte dump | Kiểm `SHA256SUMS` trước restore | Phát hiện, dừng khôi phục | M | M, PG |
