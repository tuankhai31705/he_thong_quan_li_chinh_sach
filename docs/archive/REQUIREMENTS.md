# REQUIREMENTS – Đặc tả yêu cầu

Cập nhật: 2026-12-16 · Phase 0 · Trạng thái: **Bản đầu – chờ rà soát**

Quy ước mã: `FR-MM.NN` (chức năng), `BR-MM.NN` (quy tắc nghiệp vụ), `NFR-XX.NN` (phi chức năng), `US-MM.NN` (user story), `AC-MM.NN.k` (tiêu chí nghiệm thu). Độ ưu tiên MoSCoW: **M**ust / **S**hould / **C**ould.

---

## 1. Phân tích mức độ đầy đủ của yêu cầu

| Khía cạnh | Đánh giá | Xử lý |
|---|---|---|
| 8 module chức năng | Đầy đủ, chi tiết đến chức năng | Chuẩn hóa thành FR có mã |
| Quy tắc nghiệp vụ M03–M06 | Đầy đủ ở mức nguyên tắc | Chi tiết hóa thành BR; FSM ở `WORKFLOW_DESIGN.md` (Phase 1) |
| Số lượng thẩm định/phê duyệt | **Chưa rõ** (1 hay nhiều người, tuần tự hay song song) | Giả định A-03, A-04 |
| Ai ban hành/thu hồi | Mở ("thực hiện hoặc cấp quyền … theo quy trình được thiết kế") | Giả định A-05 |
| Phạm vi dữ liệu theo vai trò | Chưa định nghĩa cụ thể | Giả định A-06 |
| Ngưỡng định lượng NFR | Chưa có | Đề xuất mục tiêu ở §6 (xác định **trước** kiểm thử) |
| "Phạm vi áp dụng" của phiên bản hiệu lực duy nhất | Chưa rõ | Giả định A-07 |
| Email | "nếu được cấu hình" | SMTP tùy chọn; mặc định console backend ở dev |
| File đề cương gốc | Không có trong repo | Q-01 |
| Hạ tầng PostgreSQL/Docker cục bộ | Không có | Q-02 |

## 2. Tác nhân

| Vai trò | Mô tả ngắn | Ghi chú SoD |
|---|---|---|
| Administrator (ADM) | Quản trị tài khoản, phòng ban, vai trò, quyền, cấu hình, khóa/mở khóa | Không có quyền nghiệp vụ chính sách theo mặc định; không tự gán vai trò cho chính mình |
| Policy Author (AUT) | Tạo, soạn thảo, gửi thẩm định, xử lý phản hồi, tạo phiên bản cập nhật | Không thẩm định/phê duyệt/ban hành phiên bản do mình soạn |
| Policy Reviewer (REV) | Thẩm định, góp ý, yêu cầu chỉnh sửa, xác nhận hoàn thành | Không thẩm định phiên bản do mình soạn |
| Policy Approver (APP) | Phê duyệt/từ chối; ban hành; thu hồi (giả định A-05) | Không phê duyệt phiên bản mình soạn hoặc mình đã thẩm định |
| Employee (EMP) | Đọc, tải, xác nhận tiếp nhận chính sách được phân phối | Mọi người dùng đều có quyền EMP cơ bản |
| Auditor (AUD) | Chỉ đọc: chính sách, phiên bản, quy trình, phổ biến, nhật ký, báo cáo | Không có bất kỳ quyền ghi dữ liệu nghiệp vụ nào |
| System (SYS) | Tác vụ lập lịch: chuyển PUBLISHED→EFFECTIVE theo ngày hiệu lực, nhắc hạn | Hành động được ghi log với actor = `system` |

Một người dùng có thể giữ nhiều vai trò; SoD được kiểm tra **theo từng phiên bản** (không chỉ theo vai trò).

## 3. Giả định (cần người dùng xác nhận nếu không phù hợp)

| ID | Giả định |
|---|---|
| A-01 | Một tổ chức duy nhất (single-tenant), ~30 người dùng thực nghiệm, thiết kế đủ cho ~1.000 người dùng. |
| A-02 | Nội dung chính sách soạn dạng Markdown (kèm xem trước), lưu văn bản thô; HTML hiển thị được sanitize. Tệp PDF/DOCX là tài liệu đính kèm, không chỉnh sửa trong hệ thống. |
| A-03 | Mỗi lượt thẩm định có ≥1 người thẩm định do tác giả chỉ định (từ danh sách có vai trò REV); thẩm định **song song**, phiên bản chỉ đạt REVIEWED khi **tất cả** người thẩm định xác nhận hoàn thành. Một người yêu cầu chỉnh sửa ⇒ cả lượt kết thúc ở REVISION_REQUIRED. |
| A-04 | Mỗi lượt phê duyệt có đúng 1 người phê duyệt. |
| A-05 | Quyền ban hành (`publish`) và thu hồi (`withdraw`) thuộc vai trò Approver; người ban hành không được là tác giả phiên bản. Admin có thể cấu hình gán quyền này cho vai trò khác qua quản lý quyền. |
| A-06 | Phạm vi dữ liệu: EMP xem chính sách được phân phối tới mình/phòng ban mình hoặc có phạm vi "toàn tổ chức" và đang hiệu lực; AUT xem chính sách mình soạn/phụ trách và mọi bản đã ban hành; REV/APP xem phiên bản được giao + bản đã ban hành; AUD xem toàn bộ (chỉ đọc); ADM xem danh mục chính sách đã ban hành như EMP. Mức phân loại `CONFIDENTIAL` giới hạn tiếp cận theo danh sách phân phối. |
| A-07 | "Phạm vi áp dụng" xác định ở cấp **chính sách**; mỗi chính sách có tối đa 1 phiên bản EFFECTIVE tại mọi thời điểm (ràng buộc DB). |
| A-08 | Số phiên bản dạng `MAJOR.MINOR` (ví dụ 1.0, 1.1, 2.0); tác giả chọn loại thay đổi (minor/major) khi tạo phiên bản mới. |
| A-09 | Thông báo trong hệ thống là bắt buộc; email gửi khi `EMAIL_ENABLED=true` (SMTP cấu hình qua biến môi trường). |
| A-10 | Lưu giữ nhật ký kiểm toán tối thiểu 3 năm (cấu hình được); hệ thống không cung cấp chức năng xóa nhật ký – việc lưu trữ/archive ngoài hệ thống là thủ tục vận hành. |
| A-11 | Giao diện tiếng Việt; múi giờ `Asia/Ho_Chi_Minh`; lưu thời gian UTC trong DB. |

## 4. Câu hỏi mở

| ID | Câu hỏi | Ảnh hưởng | Mặc định nếu không trả lời |
|---|---|---|---|
| Q-01 | Có file đề cương gốc để đối chiếu mục 2.4/3.2/3.3/3.4? | Truy vết yêu cầu | Dùng master prompt làm nguồn |
| Q-02 | Cách chạy PostgreSQL ở máy phát triển: (a) cài Docker Desktop, (b) cài PostgreSQL bản Windows, (c) tạm dùng SQLite cho dev và chỉ chạy PostgreSQL trong CI | Phase 2 trở đi; một số cơ chế (trigger append-only, khóa hàng) chỉ kiểm chứng được trên PostgreSQL | **Đã trả lời 2026-12-16: (c) SQLite cho dev, PostgreSQL trong CI/triển khai** – ADR-020 (thay ADR-016) |

---

## 5. Yêu cầu chức năng

### MODULE 01 – Quản lý người dùng và phân quyền (FR-01)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-01.01 | Đăng nhập/đăng xuất bằng tên đăng nhập + mật khẩu (Django session) | M |
| FR-01.02 | Đổi mật khẩu (yêu cầu mật khẩu cũ; validator độ dài ≥12, không phổ biến, không giống thông tin cá nhân) | M |
| FR-01.03 | Quản lý tài khoản: tạo, sửa, vô hiệu hóa (không xóa cứng tài khoản đã có hoạt động) | M |
| FR-01.04 | Hồ sơ cá nhân: xem/sửa họ tên, chức danh, liên hệ (không sửa vai trò/phòng ban) | M |
| FR-01.05 | Quản lý phòng ban (CRUD mềm, cây phân cấp 1 cấp cha) | M |
| FR-01.06 | Quản lý vai trò (Django Group) | M |
| FR-01.07 | Quản lý quyền hạn: gán permission cho vai trò từ danh mục quyền định nghĩa sẵn | M |
| FR-01.08 | Gán/thu hồi vai trò cho người dùng | M |
| FR-01.09 | Khóa/mở khóa tài khoản (thủ công) + tự khóa tạm thời khi đăng nhập sai | M |
| FR-01.10 | Kiểm soát phiên: hết hạn khi không hoạt động (30 phút), xoay session id khi đăng nhập, hủy phiên khi đổi mật khẩu/bị khóa, cookie Secure/HttpOnly/SameSite | M |
| FR-01.11 | RBAC tại backend cho mọi view/API | M |
| FR-01.12 | Kiểm soát theo đối tượng và phạm vi dữ liệu (A-06) | M |
| FR-01.13 | Phân tách trách nhiệm (SoD) theo vai trò và theo phiên bản | M |
| FR-01.14 | Ghi nhật ký xác thực và phân quyền | M |
| FR-01.15 | Admin buộc người dùng đổi mật khẩu ở lần đăng nhập đầu | S |

**Quy tắc:** BR-01.01 Mật khẩu băm Argon2id (`Argon2PasswordHasher` đứng đầu `PASSWORD_HASHERS`). BR-01.02 Khóa tạm 15 phút sau 5 lần đăng nhập sai liên tiếp (theo username+IP). BR-01.03 Thông báo lỗi đăng nhập chung, không tiết lộ tài khoản tồn tại. BR-01.04 Không người dùng nào tự gán/gỡ vai trò của chính mình, kể cả Admin. BR-01.05 Không được gỡ vai trò Admin cuối cùng đang hoạt động. BR-01.06 Truy cập trái quyền trả 403 (hoặc 404 với tài nguyên ngoài phạm vi để tránh dò ID) và ghi log `ACCESS_DENIED`. BR-01.07 Tài khoản bị khóa/vô hiệu hóa không đăng nhập được và phiên hiện có bị hủy.

### MODULE 02 – Soạn thảo, quản lý và lưu trữ chính sách (FR-02)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-02.01 | Tạo chính sách mới (tạo đồng thời phiên bản 1.0 ở DRAFT) | M |
| FR-02.02 | Soạn thảo nội dung trực tiếp (Markdown + xem trước sanitize) | M |
| FR-02.03 | Chỉnh sửa và lưu bản nháp (chỉ ở DRAFT/REVISION_REQUIRED; khóa lạc quan theo `lock_version`) | M |
| FR-02.04 | Quản lý danh mục chính sách | M |
| FR-02.05 | Tải lên tệp PDF/DOCX đính kèm phiên bản (≤10 MB/tệp, ≤5 tệp/phiên bản) | M |
| FR-02.06 | Tìm kiếm theo mã, tên, nội dung (full-text PostgreSQL hoặc `icontains`) | M |
| FR-02.07 | Lọc theo danh mục, trạng thái, phòng ban, mức phân loại | M |
| FR-02.08 | Xem chi tiết chính sách (thông tin chung, phiên bản hiện hành, lịch sử) | M |
| FR-02.09 | Quản lý người phụ trách (owner) và phòng ban phụ trách | M |
| FR-02.10 | Quản lý phạm vi áp dụng (toàn tổ chức / danh sách phòng ban) | M |
| FR-02.11 | Lịch sử hoạt động của chính sách (từ audit log + workflow transitions) | M |

Trường dữ liệu: mã (duy nhất, định dạng `POL-XXX`), tên, danh mục, mô tả, mục đích, phạm vi áp dụng, nội dung, người soạn, người phụ trách, phòng ban phụ trách, phiên bản, trạng thái, ngày tạo, ngày phê duyệt, ngày ban hành, ngày hiệu lực, chu kỳ rà soát (tháng), ngày rà soát tiếp theo, mức phân loại (`PUBLIC`/`INTERNAL`/`CONFIDENTIAL`), tệp đính kèm.

**Phân tách thực thể:** `Policy` (định danh ổn định: mã, danh mục, owner, phòng ban, phạm vi, chu kỳ rà soát, trạng thái chính sách) ↔ `PolicyVersion` (nội dung, số phiên bản, trạng thái phiên bản, hash, ngày phê duyệt/ban hành/hiệu lực, tệp đính kèm).

**Quy tắc:** BR-02.01 Không xóa vĩnh viễn chính sách/phiên bản qua chức năng nghiệp vụ; bản nháp chưa từng nộp có thể "hủy bỏ" (trạng thái `DISCARDED`, vẫn lưu). BR-02.02 Phiên bản từ PENDING_REVIEW trở đi không thể sửa nội dung. BR-02.03 Mỗi chính sách chỉ có tối đa 1 phiên bản đang soạn (DRAFT/PENDING_REVIEW/REVISION_REQUIRED/REVIEWED/PENDING_APPROVAL/APPROVED/PUBLISHED-chưa-hiệu-lực). BR-02.04 Mã chính sách bất biến sau khi tạo.

### MODULE 03 – Thẩm định và phê duyệt (FR-03)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-03.01 | Gửi yêu cầu thẩm định, chỉ định ≥1 người thẩm định | M |
| FR-03.02 | Người thẩm định tiếp nhận (danh sách chờ thẩm định) | M |
| FR-03.03 | Nhận xét nội dung (bình luận chung; có thể gắn tham chiếu mục) | M |
| FR-03.04 | Yêu cầu chỉnh sửa (bắt buộc lý do) | M |
| FR-03.05 | Xác nhận hoàn thành thẩm định (ghi nhận `content_hash` đã thẩm định) | M |
| FR-03.06 | Gửi yêu cầu phê duyệt, chỉ định người phê duyệt | M |
| FR-03.07 | Phê duyệt (ghi `approved_content_hash`, người, thời điểm, ý kiến) | M |
| FR-03.08 | Từ chối phê duyệt (bắt buộc lý do) | M |
| FR-03.09 | Theo dõi trạng thái xử lý; lịch sử thẩm định, phê duyệt | M |
| FR-03.10 | Thông báo cho các bên ở mỗi bước | M |

**Quy tắc:** BR-03.01 Tác giả (người tạo phiên bản và mọi người đã sửa nội dung phiên bản) không được là người thẩm định/phê duyệt/ban hành phiên bản đó. BR-03.02 Người đã thẩm định phiên bản không được là người phê duyệt phiên bản đó. BR-03.03 Không thể gửi phê duyệt nếu chưa REVIEWED. BR-03.04 Khi phê duyệt, hệ thống tính lại SHA-256 nội dung hiện tại; nếu khác `reviewed_content_hash` ⇒ từ chối thao tác, ghi log `INTEGRITY_MISMATCH`. BR-03.05 Phê duyệt gắn với `policy_version_id` + `content_hash`. BR-03.06 REJECTED ⇒ tác giả có thể mở lại thành bản nháp (revision mới của cùng số phiên bản, phải thẩm định lại từ đầu). BR-03.07 Mọi chuyển trạng thái qua Workflow Engine, kiểm tra trạng thái nguồn + quyền + SoD + điều kiện trong một transaction có khóa hàng. BR-03.08 Thao tác lặp lại (double submit) không tạo bản ghi trùng (khóa + kiểm tra trạng thái + ràng buộc duy nhất).

### MODULE 04 – Ban hành, phổ biến, xác nhận tiếp nhận (FR-04)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-04.01 | Ban hành phiên bản APPROVED (kiểm hash trùng với `approved_content_hash`) | M |
| FR-04.02 | Thiết lập ngày hiệu lực (≥ ngày ban hành); nếu là hôm nay ⇒ EFFECTIVE ngay; nếu tương lai ⇒ PUBLISHED, tác vụ lập lịch chuyển EFFECTIVE | M |
| FR-04.03 | Phân phối tới phòng ban | M |
| FR-04.04 | Phân phối tới cá nhân hoặc nhóm (vai trò) | M |
| FR-04.05 | Thông báo trong hệ thống | M |
| FR-04.06 | Gửi email nếu cấu hình | S |
| FR-04.07 | Trang "Chính sách cần đọc" cho nhân viên | M |
| FR-04.08 | Xác nhận đã đọc và tiếp nhận (checkbox cam kết + nút xác nhận, sau khi mở nội dung) | M |
| FR-04.09 | Danh sách đã/chưa xác nhận theo phiên bản, phòng ban | M |
| FR-04.10 | Nhắc nhở xác nhận (thủ công + tự động theo hạn xác nhận) | M |
| FR-04.11 | Thống kê tỷ lệ xác nhận | M |
| FR-04.12 | Lịch sử phân phối và xác nhận; "Lịch sử xác nhận của tôi" | M |

**Quy tắc:** BR-04.01 Chỉ APPROVED mới ban hành được. BR-04.02 Hash nội dung tại thời điểm ban hành phải bằng hash đã phê duyệt. BR-04.03 Xác nhận gắn `(user, policy_version)`, duy nhất (ràng buộc DB); `user` luôn lấy từ phiên đăng nhập, không nhận từ request. BR-04.04 Chỉ người được phân phối mới xác nhận được. BR-04.05 Xác nhận phiên bản cũ không chuyển sang phiên bản mới. BR-04.06 Khi phiên bản mới EFFECTIVE, phiên bản EFFECTIVE cũ chuyển SUPERSEDED **trong cùng transaction**; phân phối/nhắc nhở của bản cũ dừng. BR-04.07 Giao diện ghi rõ: "Xác nhận tiếp nhận không chứng minh người dùng đã hiểu hoặc tuân thủ chính sách". BR-04.08 Lưu `content_hash` phiên bản tại thời điểm xác nhận.

### MODULE 05 – Quản lý phiên bản và kiểm soát thay đổi (FR-05)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-05.01 | Tạo phiên bản mới từ phiên bản hiện hành (sao chép nội dung, chọn minor/major, bắt buộc lý do thay đổi) | M |
| FR-05.02 | Quản lý số phiên bản tự động (A-08), duy nhất trong chính sách | M |
| FR-05.03 | Lưu trữ và xem nội dung phiên bản cũ (chỉ đọc) | M |
| FR-05.04 | So sánh 2 phiên bản (diff theo dòng, hiển thị thêm/xóa; so sánh metadata) | M |
| FR-05.05 | Ghi nhận lý do, người, thời điểm thay đổi | M |
| FR-05.06 | Xác định phiên bản hiện hành (EFFECTIVE) | M |
| FR-05.07 | Kiểm tra tính toàn vẹn theo yêu cầu (1 phiên bản / toàn bộ) và định kỳ | M |
| FR-05.08 | Cảnh báo + log `INTEGRITY_MISMATCH` + thông báo cho AUD/ADM khi phát hiện sai lệch | M |
| FR-05.09 | Kiểm soát chỉnh sửa đồng thời (optimistic locking) | M |

**Kỹ thuật:** SHA-256 trên **biểu diễn chuẩn hóa** (canonical JSON, UTF-8, Unicode NFC, xuống dòng `\n`, khóa sắp xếp) gồm: `policy_code`, `version_number`, `title`, `purpose`, `scope_text`, `content`, `classification`, danh sách `(attachment_sha256, original_name)` sắp xếp. Tệp đính kèm băm SHA-256 trên byte gốc khi tải lên. Bản ghi phê duyệt lưu hash và được bảo vệ bằng HMAC-SHA256 (khóa bí mật ngoài DB) ⇒ kẻ chỉ sửa được DB không tự tính lại được chữ ký. Ghi rõ giới hạn: người kiểm soát cả DB lẫn khóa HMAC/mã nguồn có thể giả mạo. BR-05.01 Không ghi đè phiên bản lịch sử (DB trigger chặn UPDATE các cột nội dung khi trạng thái ≠ DRAFT/REVISION_REQUIRED – phòng thủ chiều sâu). BR-05.02 Tối đa 1 EFFECTIVE/chính sách (unique partial index).

### MODULE 06 – Rà soát, cập nhật, thay thế và thu hồi (FR-06)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-06.01 | Thiết lập chu kỳ rà soát (3/6/12/24 tháng) | M |
| FR-06.02 | Tính ngày rà soát tiếp theo = ngày hiệu lực (hoặc ngày hoàn thành rà soát gần nhất) + chu kỳ | M |
| FR-06.03 | Danh sách sắp đến hạn (≤30 ngày, cấu hình được) | M |
| FR-06.04 | Danh sách quá hạn | M |
| FR-06.05 | Thông báo nhắc hạn tự động (owner, người được giao) | M |
| FR-06.06 | Giao nhiệm vụ rà soát (người được giao có vai trò AUT hoặc REV) | M |
| FR-06.07 | Ghi nhận kết quả rà soát: `NO_CHANGE` / `UPDATE_REQUIRED` / `WITHDRAW_RECOMMENDED` + nhận xét | M |
| FR-06.08 | Xác nhận vẫn phù hợp ⇒ cập nhật ngày rà soát tiếp theo | M |
| FR-06.09 | Tạo phiên bản cập nhật từ kết quả rà soát | M |
| FR-06.10 | Thay thế chính sách (bản mới EFFECTIVE ⇒ bản cũ SUPERSEDED) | M |
| FR-06.11 | Thu hồi chính sách (bắt buộc lý do, quyết định số/ngày) | M |
| FR-06.12 | Lưu trữ chính sách hết hiệu lực (ARCHIVED, chỉ đọc) | M |

**Quy tắc:** BR-06.01 Phiên bản cập nhật đi lại đủ quy trình thẩm định–phê duyệt. BR-06.02 Bản hiện hành giữ hiệu lực trong khi soạn bản mới. BR-06.03 Thu hồi chỉ bởi người có quyền `withdraw_policy`, không phải tác giả phiên bản hiện hành; hủy các nhiệm vụ rà soát, bản nháp đang mở chuyển `DISCARDED`. BR-06.04 Không xóa lịch sử chính sách thu hồi. BR-06.05 Mọi hành động có audit log.

### MODULE 07 – Nhật ký kiểm toán và truy vết (FR-07)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-07.01 | Log đăng nhập thành công/thất bại, đăng xuất, khóa tài khoản | M |
| FR-07.02 | Log thay đổi tài khoản, vai trò, quyền | M |
| FR-07.03 | Log tạo/sửa chính sách, phiên bản | M |
| FR-07.04 | Log thẩm định, phê duyệt, ban hành, phân phối, xác nhận | M |
| FR-07.05 | Log rà soát, thay thế, thu hồi | M |
| FR-07.06 | Log truy cập trái quyền và vi phạm SoD/FSM | M |
| FR-07.07 | Tìm kiếm, lọc nhật ký (thời gian, người, hành động, tài nguyên, kết quả) | M |
| FR-07.08 | Xuất báo cáo nhật ký CSV (và PDF) | M |
| FR-07.09 | Kiểm tra toàn vẹn nhật ký (xác minh hash chain + HMAC) | M |

Trường: `event_id` (UUID), `sequence` (bigint tăng dần), `timestamp`, `actor_id`, `actor_username` (snapshot), `action`, `resource_type`, `resource_id`, `policy_version_id`, `result` (SUCCESS/FAILURE/DENIED), `ip_address`, `user_agent` (rút gọn), `request_id`, `before_state`, `after_state`, `changes` (JSON đã loại dữ liệu nhạy cảm), `failure_reason`, `prev_hash`, `entry_hash`, `hmac`.

**Bảo mật:** BR-07.01 Append-only ở ứng dụng (model chặn save khi update, chặn delete) **và** ở DB (trigger PostgreSQL chặn UPDATE/DELETE; user ứng dụng không có quyền TRUNCATE nếu triển khai tách user). BR-07.02 Không có UI/API sửa/xóa log. BR-07.03 Chỉ AUD (và ADM với log bảo mật xác thực/phân quyền) đọc log. BR-07.04 Redaction danh sách trường nhạy cảm (`password`, `token`, `session`, `secret`, `csrf`…). BR-07.05 Hash chain: `entry_hash = SHA256(prev_hash || canonical(entry))`, `hmac = HMAC-SHA256(AUDIT_HMAC_KEY, entry_hash)`; ghi tuần tự bằng advisory lock. BR-07.06 Chính sách lưu giữ: A-10. BR-07.07 Giới hạn được nêu rõ: DBA có quyền superuser có thể vô hiệu hóa trigger, sửa dữ liệu; hash chain + HMAC chỉ giúp **phát hiện** (khi khóa HMAC không bị lộ) chứ không ngăn chặn; xóa phần đuôi chuỗi chỉ phát hiện được nếu có điểm neo (checkpoint) xuất ra ngoài – thiết kế xuất checkpoint định kỳ.

### MODULE 08 – Thống kê và báo cáo (FR-08)

| ID | Chức năng | Ưu tiên |
|---|---|---|
| FR-08.01 | Thẻ số liệu: tổng chính sách, đang hiệu lực, bản nháp, chờ thẩm định, chờ phê duyệt, sắp đến hạn, quá hạn, đã thu hồi | M |
| FR-08.02 | Thống kê theo danh mục, theo phòng ban | M |
| FR-08.03 | Tỷ lệ xác nhận tiếp nhận (tổng thể, theo chính sách, theo phòng ban) | M |
| FR-08.04 | Hoạt động theo thời gian (số sự kiện theo ngày/tuần) | M |
| FR-08.05 | Báo cáo lịch sử phiên bản | M |
| FR-08.06 | Báo cáo tình trạng rà soát | M |
| FR-08.07 | Báo cáo phục vụ kiểm toán (chuỗi bằng chứng của một chính sách) | M |
| FR-08.08 | Xuất CSV (bắt buộc), PDF (S) | M/S |
| FR-08.09 | Phạm vi dữ liệu báo cáo theo vai trò | M |

Dữ liệu từ truy vấn DB thực; cấm số liệu hardcode. CSV chống CSV/formula injection (tiền tố `'` cho ô bắt đầu bằng `= + - @`).

---

## 6. Yêu cầu phi chức năng (mục tiêu xác định trước kiểm thử)

Môi trường đo chuẩn: Docker Compose trên máy phát triển, dữ liệu seed mở rộng (1.000 người dùng, 200 chính sách, 1.000 phiên bản, 100.000 audit log). Kết quả đo thực tế ghi riêng trong `TEST_RESULTS.md`.

| ID | Thuộc tính | Mục tiêu định lượng | Cách đo |
|---|---|---|---|
| NFR-SEC.01 | Security | 0 lỗ hổng High/Critical từ bandit, pip-audit tại thời điểm nghiệm thu | Công cụ trong CI |
| NFR-SEC.02 | Security | 100% view/endpoint nghiệp vụ có test truy cập trái quyền (403/404) | Test tự động + checklist route |
| NFR-SEC.03 | Security | Khóa tạm sau 5 lần sai/15 phút; phiên hết hạn 30 phút không hoạt động | Test tự động |
| NFR-SEC.04 | Security | Security headers: CSP, HSTS (prod), X-Content-Type-Options, X-Frame-Options DENY, Referrer-Policy | `manage.py check --deploy` + kiểm tra header |
| NFR-PERF.01 | Performance | p95 thời gian phản hồi trang danh sách/chi tiết ≤ 500 ms với 30 người dùng đồng thời | Locust |
| NFR-PERF.02 | Performance | p95 dashboard ≤ 1 s; xuất CSV 10.000 dòng log ≤ 5 s | Locust / đo thời gian |
| NFR-REL.01 | Reliability | 0 trạng thái không nhất quán khi 20 yêu cầu đồng thời cùng phê duyệt/ban hành một phiên bản (đúng 1 thành công) | Test đồng thời |
| NFR-REL.02 | Reliability | Lỗi giữa chừng không để lại dữ liệu dở dang (rollback) | Test fault injection |
| NFR-AVL.01 | Availability | Mục tiêu 99% trong thời gian thực nghiệm; endpoint `/healthz`; container restart `unless-stopped` | Theo dõi khi demo |
| NFR-USA.01 | Usability | Xác nhận tiếp nhận ≤ 3 thao tác từ trang chủ; mọi thao tác quan trọng có hộp xác nhận + thông báo kết quả | UAT checklist |
| NFR-MNT.01 | Maintainability | Coverage ≥ 80% toàn bộ, ≥ 95% cho `workflow` và các `services` quyền; ruff không lỗi | pytest-cov, ruff |
| NFR-SCL.01 | Scalability | Đạt NFR-PERF với tập dữ liệu mở rộng; kiến trúc stateless web cho phép nhân bản container | Locust |
| NFR-INT.01 | Data Integrity | 100% thay đổi nội dung trái phép trong kịch bản tamper (sửa trực tiếp DB) bị phát hiện bởi chức năng kiểm tra | Test tamper |
| NFR-AUD.01 | Auditability | 100% chuyển trạng thái và hành động quản trị sinh audit event; 0 trường nhạy cảm trong log | Test tự động |
| NFR-BCK.01 | Backup/Recovery | RPO ≤ 24 h, RTO ≤ 1 h; diễn tập khôi phục thành công ít nhất 1 lần, có xác minh toàn vẹn sau khôi phục | Script backup/restore |
| NFR-ACC.01 | Accessibility | Các màn hình chính đạt Lighthouse Accessibility ≥ 90; nhãn form, tương phản, điều hướng bàn phím (định hướng WCAG 2.1 AA) | Lighthouse |

---

## 7. User Story và Acceptance Criteria (cấp module)

Chi tiết US/AC theo từng chức năng được bổ sung ở bước 3–4 của quy trình từng module (Phase 3+). Dưới đây là story chính và AC nghiệm thu module.

**M01**
- US-01.01 Là nhân viên, tôi đăng nhập để dùng hệ thống. AC: đúng mật khẩu ⇒ vào dashboard; sai ⇒ thông báo chung; sai 5 lần ⇒ khóa 15 phút; tài khoản khóa ⇒ không đăng nhập được; mọi trường hợp được log.
- US-01.02 Là Admin, tôi gán vai trò cho người dùng. AC: thay đổi có hiệu lực ngay ở backend; không tự gán cho mình; log có trạng thái trước/sau.
- US-01.03 Là người dùng bất kỳ, tôi không thể truy cập chức năng ngoài quyền. AC: truy cập URL trực tiếp ⇒ 403/404 + log `ACCESS_DENIED`; sửa ID trong URL không xem được đối tượng ngoài phạm vi.

**M02**
- US-02.01 Là tác giả, tôi tạo chính sách và soạn bản nháp. AC: tạo ⇒ Policy + Version 1.0 DRAFT; validate trường bắt buộc; nội dung hiển thị không thực thi script; lưu lại khi người khác đã sửa ⇒ báo xung đột.
- US-02.02 Là tác giả, tôi đính kèm PDF/DOCX. AC: tệp > 10 MB, sai phần mở rộng, sai chữ ký nội dung ⇒ từ chối; tệp lưu ngoài web root với tên UUID; chỉ người có quyền xem phiên bản mới tải được.

**M03**
- US-03.01 Là tác giả, tôi gửi thẩm định. AC: chỉ từ DRAFT/REVISION_REQUIRED; phải chọn ≥1 REV ≠ tác giả; trạng thái ⇒ PENDING_REVIEW; nội dung khóa.
- US-03.02 Là người thẩm định, tôi yêu cầu chỉnh sửa hoặc xác nhận. AC: lý do bắt buộc khi yêu cầu chỉnh sửa; hoàn tất khi tất cả REV xác nhận ⇒ REVIEWED với `reviewed_content_hash`.
- US-03.03 Là người phê duyệt, tôi phê duyệt/từ chối. AC: không thể nếu là tác giả/người thẩm định; hash khác ⇒ chặn; từ chối bắt buộc lý do.

**M04**
- US-04.01 Là người phê duyệt, tôi ban hành và phân phối. AC: chỉ APPROVED; hash khớp; ngày hiệu lực ≥ hôm nay; đối tượng nhận nhận thông báo.
- US-04.02 Là nhân viên, tôi xác nhận tiếp nhận. AC: chỉ khi được phân phối; một lần/phiên bản; gửi `user_id` khác trong request bị bỏ qua.

**M05**
- US-05.01 Là tác giả, tôi tạo phiên bản mới và so sánh. AC: số phiên bản tăng đúng; bản hiện hành giữ EFFECTIVE; diff hiển thị đúng thay đổi.
- US-05.02 Là kiểm toán viên, tôi kiểm tra toàn vẹn. AC: sửa nội dung trực tiếp trong DB test ⇒ báo sai lệch + log + thông báo.

**M06**
- US-06.01 Là owner, tôi nhận nhắc hạn rà soát và ghi kết quả. AC: danh sách sắp đến hạn/quá hạn đúng ngày; `NO_CHANGE` ⇒ cập nhật ngày rà soát tiếp theo.
- US-06.02 Là người phê duyệt, tôi thu hồi chính sách. AC: lý do bắt buộc; người không có quyền ⇒ 403; lịch sử còn nguyên.

**M07**
- US-07.01 Là kiểm toán viên, tôi tìm, lọc, xuất và xác minh nhật ký. AC: lọc đúng; xuất CSV an toàn; sửa 1 dòng log trong DB test ⇒ xác minh chỉ ra vị trí đứt chuỗi.

**M08**
- US-08.01 Là quản lý ATTT, tôi xem dashboard và xuất báo cáo. AC: số liệu khớp truy vấn DB kiểm chứng; dữ liệu giới hạn theo vai trò.

---

## 8. Acceptance Criteria tổng thể của sản phẩm / Definition of Done

Sản phẩm được nghiệm thu khi:

1. 100% yêu cầu ưu tiên **M** được triển khai và có ít nhất 1 test case Pass; yêu cầu **S/C** chưa làm được liệt kê minh bạch.
2. Toàn bộ bộ test tự động Pass trên PostgreSQL trong CI.
3. Các nhóm kiểm thử 3.3.1–3.3.6 + báo cáo/NFR/backup có Test Case, kết quả thực tế, minh chứng.
4. Không còn lỗi mức Critical/High mở.
5. Triển khai lại được trên môi trường sạch theo `DEPLOYMENT_GUIDE.md` (kiểm chứng bằng chạy thực tế).
6. Kịch bản demo chạy trọn vẹn với dữ liệu seed.
7. Tài liệu trong `docs/` đầy đủ, nhất quán với mã nguồn.

Definition of Done cho từng chức năng: như mục XXII master prompt (yêu cầu, quy tắc, backend+frontend, quyền, validate, lỗi, audit, migration, test, không lỗi nghiêm trọng, tài liệu, thao tác thực tế).
