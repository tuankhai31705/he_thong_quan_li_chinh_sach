# REVIEW_PHASE6 – Review độc lập Phase 6 (Module 04) và phần engine Phase 5 liên quan

Ngày: 2026-12-16. Người review: agent độc lập với phiên viết mã (cùng repository, không có người review con người).
Phương pháp: đọc mã, chạy thăm dò thực tế, viết test thất bại trước rồi sửa. **"Đã xác minh"** = có test/lệnh tái hiện; **"Suy luận"** = rút ra từ mã, chưa chạy được.

## Phạm vi và giới hạn của review
- Đã xem: `apps/distribution`, T11–T13 trong `apps/workflow/engine.py`, thông báo/email, selectors phạm vi xem, migration, ma trận RBAC, tài liệu liên quan.
- **Không có đề cương gốc (Q-01)** nên không đối chiếu được với đề cương; đối chiếu với REQUIREMENTS FR-04, WORKFLOW_DESIGN §5, RBAC_MATRIX, SECURITY_DESIGN.
- **PostgreSQL, CI, Docker chưa từng chạy**; không có kết luận nào bên dưới được xác nhận trên PostgreSQL.
- Chưa thao tác thủ công bằng trình duyệt; chưa thử SMTP thật; chưa kiểm thử tải.
- Chưa review lại toàn bộ Phase 1–5 từ đầu (chỉ phần tích hợp với Phase 6).

## Kiểm tra đã thực hiện (đã xác minh)
| Nội dung | Kết quả |
|---|---|
| Triển khai lại từ DB trống (`migrate` 2 lần) | Chạy được; lần 2 "No migrations to apply" |
| Quyền được seed theo vai trò | Khớp RBAC_MATRIX (Admin chỉ có `acknowledge_policy`; chỉ Approver có `publish_version`) |
| Màn hình ban hành/phân phối qua HTTP (trước đây chỉ test engine) | Hoạt động; thêm 7 test |
| SoD: tác giả tự ban hành, hash/chữ ký bị sửa, ngày quá khứ | Bị chặn (TC-PB-04/05/06) |
| Xác nhận thay người khác, ngoài danh sách, lặp | Bị chặn / idempotent (TC-PB-08/10/11) |
| IDOR trên `/distribution/<id>/*`, `/me/policies/<id>/*` | 404 + audit ngoài phạm vi, 403 khi thiếu quyền (ma trận RBAC) |
| Acknowledgement append-only | UPDATE/DELETE bị trigger chặn (SQLite) |
| `bandit` / `pip-audit` / `ruff` / `makemigrations --check` | 0 vấn đề / sạch / sạch / không thay đổi |

## Phát hiện

| ID | Mức | Trạng thái | Loại |
|---|---|---|---|
| F-1 | Low | Đã sửa | Đã xác minh |
| F-2 | Medium | Đã sửa | Đã xác minh |
| F-3 | Medium | Đã sửa | Đã xác minh |
| F-4 | Low | Đã sửa | Đã xác minh |
| F-5 | Low | Đã sửa | Đã xác minh (cấu trúc), hiệu năng chưa đo |
| F-6 | Low | Đã sửa | Đã xác minh |
| F-7 | Medium | Đã sửa | Đã xác minh (quy trình báo cáo) |
| F-8 | High | **Đã xử lý một phần** (PostgreSQL cục bộ đã chạy; CI/Docker chưa) | Đã xác minh sau cập nhật |
| F-9 | Low | Còn mở (chấp nhận) | Suy luận |
| F-10 | Informational | Còn mở | Đã xác minh |
| F-11 | Informational | Cần quyết định | — |
| F-12 | Informational | Còn mở | — |

### F-1 (Low) Cấu hình `SITE_BASE_URL` khai báo hai lần
- Vị trí: `config/settings/base.py` (dòng 32 gốc và dòng thêm ở Phase 6).
- Nguyên nhân: khi thêm biến cho email không kiểm tra biến đã tồn tại. Giá trị sau ghi đè giá trị đầu và đổi mặc định từ `http://localhost:8000` thành rỗng.
- Ảnh hưởng: nơi dùng giá trị gốc nhận mặc định khác dự kiến; dễ gây lỗi cấu hình âm thầm.
- Bằng chứng: `grep SITE_BASE_URL config/settings/base.py` ra 2 dòng.
- Khắc phục: xóa khai báo trùng, chuẩn hóa dấu `/` ở nơi dùng (`notifications/services.py`). Kiểm lại: `grep` còn 1 dòng, toàn bộ test pass.

### F-2 (Medium) Tiêu đề chính sách CONFIDENTIAL bị gửi trong email
- Vị trí: `apps/distribution/services.py` (`notify_new_effective`, `send_reminders`), `notifications/services.py::send_emails`.
- Nguyên nhân: nội dung thông báo dùng `version.title`, và nội dung này được đưa nguyên vào email.
- Ảnh hưởng: tiêu đề tài liệu mật đi qua kênh SMTP (có thể không mã hóa đầu cuối, lưu trong hộp thư) – trái nguyên tắc tiết lộ tối thiểu.
- Bằng chứng: `test_review_findings.py::test_f2_confidential_title_is_not_sent_by_email` thất bại trước khi sửa (tiêu đề "…tuyệt mật" nằm trong email).
- Khắc phục: với CONFIDENTIAL, nội dung thông báo là câu chung "Đăng nhập hệ thống để xem". Kiểm lại: test trên pass.

### F-3 (Medium) Một phiên bản lỗi làm dừng toàn bộ lượt kích hoạt hiệu lực
- Vị trí: `engine.run_effective_transitions`.
- Nguyên nhân: chỉ bắt `BusinessRuleViolation`; lỗi khác (ví dụ lỗi DB) thoát khỏi vòng lặp.
- Ảnh hưởng: các chính sách đến hạn khác không có hiệu lực đúng ngày; lặp lại mỗi lần scheduler chạy nếu phiên bản lỗi vẫn ở đầu danh sách.
- Bằng chứng: `test_f3_one_failing_activation_does_not_block_the_others` thất bại trước khi sửa (`RuntimeError` lan ra).
- Khắc phục: bắt mọi ngoại lệ theo từng phiên bản, ghi log, tiếp tục. Lưu ý: giao dịch của phiên bản lỗi đã rollback nên không để dữ liệu nửa chừng. Kiểm lại: test pass.

### F-4 (Low) Nhắc nhở thủ công không giới hạn tần suất
- Vị trí: `distribution/services.py::send_reminders`.
- Ảnh hưởng: người phụ trách (hoặc tài khoản bị chiếm) có thể gửi liên tiếp nhiều thông báo/email cho cùng người nhận.
- Bằng chứng: `test_f4_manual_reminder_has_a_cooldown` thất bại trước khi sửa (lần 2 gửi lại 3 người).
- Khắc phục: thời gian chờ `ACK_MANUAL_REMINDER_COOLDOWN_MINUTES` (mặc định 60) áp dụng cho nhắc thủ công; nhắc tự động vẫn theo `ACK_REMINDER_INTERVAL_HOURS`.

### F-5 (Low) Thiếu chỉ mục tra cứu xác nhận theo người dùng
- Vị trí: `distribution/models.py::Acknowledgement` – ràng buộc duy nhất `(version, user)` không phục vụ truy vấn theo `user` của "Lịch sử xác nhận của tôi".
- Khắc phục: chỉ mục `ix_ack_user_time` (migration 0003). Chưa đo hiệu năng; chỉ kiểm bằng test cấu trúc.

### F-6 (Low) Tài liệu/cấu hình triển khai chưa cập nhật
- `.env.example` thiếu `ACK_REMINDER_*`; `DEPLOYMENT_GUIDE.md` liệt kê thiếu job của scheduler. Đã bổ sung. Hậu quả nếu bỏ sót: vận hành không biết cần job kích hoạt hiệu lực, chính sách ngày tương lai sẽ không bao giờ EFFECTIVE.

### F-7 (Medium) Báo cáo kiểm thử đã ghi "Pass" cho các ca chỉ đạt một phần
- Vị trí: `docs/TEST_RESULTS.md` TC-PB-02, 12, 13, 14.
- Nguyên nhân: đặc tả yêu cầu chạy lệnh/API/T16 nhưng test gọi hàm hoặc dựng dữ liệu trực tiếp. Vi phạm tinh thần AGENTS.md §4.
- Khắc phục: đổi sang "Pass (biến thể)" kèm ghi chú phần chưa kiểm.

### F-8 (High) Toàn bộ phần phụ thuộc PostgreSQL chưa được chạy – CẬP NHẬT cùng ngày
- **Kết quả sau khi cài PostgreSQL 16.9 cục bộ và chạy:** nghi ngờ trong review là đúng. Migration **không chạy được** trên PostgreSQL (BUG-015, mức High, đã sửa). Sau khi sửa: toàn bộ 216 test pass trên PostgreSQL, TC-WF-20 và TC-VC-15 đã chạy và pass, trigger được kiểm bằng `psql`. Chi tiết: TEST_RESULTS "Chạy trên PostgreSQL".
- CI GitHub Actions (run #3, commit 295918d): 4/4 job thành công gồm PostgreSQL 16 và build image Docker; hai run trước thất bại ở job PostgreSQL (khớp BUG-015). run #4 (12f8717): job `docker-smoke` chạy thật stack Docker Compose (db, web/gunicorn prod, scheduler, nginx/TLS) và đạt – xem TEST_RESULTS.
- Còn mở: kiểm thử chức năng trong container (đăng nhập/luồng nghiệp vụ qua nginx, upload vào volume, giữ dữ liệu qua restart); role DB tách quyền chưa có; chưa đo hiệu năng.
- Phát hiện gốc (giữ để truy vết):
- Phạm vi: trigger append-only/guard của bảng workflow và distribution (đặc biệt trigger chỉ chặn DELETE gọi `isplm_block_modification`), `select_for_update` khi phê duyệt/ban hành/xác nhận đồng thời, TC-WF-20, TC-VC-15, mô hình quyền DB.
- Ảnh hưởng: sản phẩm có thể đúng trên SQLite nhưng sai khi triển khai thật (đã từng gặp BUG-007 ở đúng loại này). Cơ chế khóa dòng hiện không có tác dụng trên SQLite nên **chưa có bằng chứng** về an toàn đồng thời.
- Khắc phục/kiểm lại: chạy CI trên PostgreSQL 16, chạy các test `postgres_only`, viết TC-VC-15. Cần người dùng cho phép push/cài PostgreSQL.
- Đây là điều kiện chặn khi đưa vào vận hành, không chặn việc xây Phase 7.

### F-9 (Low, suy luận) Trạng thái `PolicyRecipient` có thể bị sửa trực tiếp trong DB
- Bảng chỉ chặn DELETE; ai có quyền ghi DB có thể đặt `ACKNOWLEDGED` mà không có `Acknowledgement`. Bằng chứng gốc vẫn là bảng `Acknowledgement` (append-only), nên rủi ro thấp. Gợi ý: trigger yêu cầu `ACKNOWLEDGED` chỉ khi tồn tại xác nhận, hoặc kiểm đối chiếu trong `verify_integrity` (Phase 9).

### F-10 (Informational) API REST/ack-rate chưa có
- API_SPECIFICATION mô tả các endpoint; hiện chỉ có giao diện web. TC-PB-12 đã hạ xuống "biến thể".

### F-11 (Informational) Người nhận cố định tại thời điểm ban hành (ADR-033)
- Nhân viên mới vào phòng ban sau ban hành sẽ không tự nhận chính sách; phải thêm đối tượng thủ công. Cần xác nhận với chủ đề tài đây là hành vi mong muốn.

### F-12 (Informational) SMTP thật chưa thử; email chỉ kiểm bằng locmem và backend lỗi giả lập.

## Đối chiếu Definition of Done (Phase 6)
Đủ: backend + frontend, kiểm tra quyền ở service, validate, xử lý lỗi, audit, migration, test pass (212), tài liệu. **Chưa đủ**: "thao tác được thực tế" (chưa dùng trình duyệt), chạy trên PostgreSQL, TC đồng thời.

## Kết quả sau khắc phục
`pytest --cov=apps`: 212 passed, 2 skipped (postgres_only = Not Run), coverage 95%; `ruff check`/`format` sạch; `bandit` 0 vấn đề; `makemigrations --check` không thay đổi.

## Kết luận: **CONDITIONAL PASS**
Không còn lỗi nghiệp vụ hoặc bảo mật nghiêm trọng được xác minh trên SQLite. Có thể chuyển sang Phase 7 với điều kiện:
1. F-8: đã chạy trên PostgreSQL cục bộ (đạt, sau khi sửa BUG-015). Còn lại: CI/Docker và role DB tách quyền trước khi vận hành.
2. F-11: xác nhận quy tắc người nhận cố định.
3. Thao tác thủ công trên trình duyệt và thử SMTP thật khi có môi trường.
