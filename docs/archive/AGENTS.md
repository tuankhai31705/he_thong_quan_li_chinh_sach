# AGENTS.md – Quy tắc bắt buộc cho AI Coding Agent

Tài liệu này là quy tắc làm việc bắt buộc cho mọi AI agent (và người phát triển) trên repository. Đọc file này, `docs/archive/PROGRESS.md` và `docs/archive/TASKS.md` **trước khi** làm bất kỳ việc gì trong một phiên mới.

## 1. Khởi đầu mỗi phiên

1. Đọc `AGENTS.md` → `docs/archive/PROGRESS.md` → `docs/archive/TASKS.md` → tài liệu thiết kế liên quan tới nhiệm vụ.
2. Kiểm tra `git status` và mã nguồn hiện có trước khi sửa. Không giả định trạng thái từ lịch sử hội thoại.
3. Xác định nhiệm vụ tiếp theo đúng theo thứ tự phụ thuộc trong `docs/archive/PROJECT_PLAN.md`.

## 2. Nguyên tắc an toàn (không được vi phạm)

- Kiểm tra quyền **tại backend** (service layer) cho mọi hành động; không chỉ ẩn nút ở giao diện.
- Deny by default: view/endpoint mới mặc định yêu cầu đăng nhập và quyền cụ thể.
- Mọi chuyển trạng thái nghiệp vụ đi qua Workflow Engine (`apps/workflow`). Cấm cập nhật trực tiếp trường `status` từ form/view/API.
- Không cho tác giả tự thẩm định/tự phê duyệt/tự ban hành phiên bản của chính mình (SoD).
- Phiên bản đã nộp thẩm định trở đi là bất biến về nội dung; thay đổi = phiên bản/revision mới.
- Không xóa vĩnh viễn chính sách, phiên bản, xác nhận, nhật ký qua chức năng nghiệp vụ.
- Audit log là append-only; không viết code update/delete audit log.
- Không ghi mật khẩu, token, session id, nội dung secret vào log.
- Không hardcode secret; mọi secret đọc từ biến môi trường. `.env` không được commit.
- Không tự viết thuật toán mã hóa / xác thực; dùng Django và thư viện chuẩn (hashlib, hmac, secrets).
- Dùng ORM / truy vấn tham số hóa; cấm nối chuỗi SQL với dữ liệu người dùng.
- Không dùng `|safe`, `mark_safe` với dữ liệu người dùng trừ khi đã qua sanitizer (nh3) có allowlist.
- Tệp tải lên: kiểm tra kích thước, phần mở rộng, chữ ký nội dung; lưu ngoài web root với tên do hệ thống sinh; tải xuống qua view có kiểm tra quyền.

## 3. Quy tắc mã nguồn

- Mã, tên biến/hàm/lớp, commit message: **tiếng Anh**. Giao diện, tài liệu: **tiếng Việt**.
- Logic nghiệp vụ nằm trong `services.py` / `selectors.py` của từng app; view mỏng.
- Thao tác ghi nhiều bảng dùng `transaction.atomic()`; thao tác cạnh tranh dùng `select_for_update()` và/hoặc ràng buộc DB.
- Thay đổi model ⇒ tạo migration và chạy lại toàn bộ test.
- Ghim phiên bản dependency trong `requirements/*.txt`.
- Lint: ruff; bảo mật: bandit, pip-audit trước khi kết thúc phase.

## 4. Kiểm thử và báo cáo trung thực

- Mỗi chức năng phải có test (unit/integration) trước khi đánh dấu hoàn thành.
- **Không** sửa test để che lỗi nghiệp vụ. **Không** tắt cơ chế bảo mật để test pass.
- **Không** báo cáo đã chạy lệnh/kiểm thử khi chưa chạy. Không bịa kết quả Pass, số liệu hiệu năng, minh chứng.
- Kết quả kiểm thử thực tế ghi vào `docs/archive/TEST_RESULTS.md` kèm ngày, lệnh, môi trường.

## 5. Definition of Done (tóm tắt – đầy đủ ở `docs/archive/REQUIREMENTS.md` §8)

Chức năng chỉ "Hoàn thành" khi: đúng yêu cầu + quy tắc nghiệp vụ, có backend + frontend, kiểm tra quyền, validate input, xử lý lỗi, audit log, migration, test pass, không còn lỗi nghiêm trọng, có tài liệu, thao tác được thực tế.

## 6. Thao tác cần xin phép người dùng

- Xóa/ghi đè dữ liệu, file cấu hình, migration đã áp dụng; `git push --force`; reset DB không phải môi trường test.
- Cài đặt phần mềm hệ thống (Docker, PostgreSQL) trên máy người dùng.
- Thay đổi phạm vi, kiến trúc, hoặc công nghệ đã ghi trong `docs/archive/DECISIONS.md`.
- Commit/push chỉ khi người dùng yêu cầu.

## 7. Kết thúc mỗi nhiệm vụ / phiên

Cập nhật `docs/archive/PROGRESS.md`, `docs/archive/TASKS.md`, `docs/archive/CHANGELOG.md`, `docs/archive/DECISIONS.md` (nếu có quyết định mới), và báo cáo theo 8 mục: việc đã làm, file tạo/sửa, quyết định kỹ thuật, lệnh đã chạy, kết quả test thực tế, lỗi/hạn chế, trạng thái nghiệm thu, nhiệm vụ tiếp theo.
