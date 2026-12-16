# EVALUATION_REPORT – Báo cáo đánh giá hệ thống

Cập nhật: 2026-12-16 (Phase 13) · Mọi số liệu lấy từ `docs/TEST_RESULTS.md` và các lần chạy ghi bên dưới; không có số liệu ước tính.

> **Giả định về cấu trúc.** File đề cương gốc (mục 3.4.1–3.4.5) chưa có trong repository (REQUIREMENTS Q-01). Năm nhóm đánh giá dưới đây là cách đặt theo master prompt/PROJECT_CONTEXT; cần đối chiếu lại khi có đề cương.
> Hệ thống là **công cụ hỗ trợ** quản lý vòng đời chính sách; không tuyên bố đạt chứng nhận ISO/IEC 27001.

## 0. Môi trường và dữ liệu thực nghiệm

| Hạng mục | Giá trị |
|---|---|
| Máy | Windows 11, 8 lõi, Python 3.14.5 (CI dùng 3.13) |
| CSDL | SQLite (dev/test); PostgreSQL 16.9 cục bộ cổng 5433 và PostgreSQL trong CI |
| Dữ liệu chức năng | `seed_demo`: 5 phòng ban, 30 tài khoản, 11 chính sách ở đủ 9 trạng thái (DRAFT, PENDING_REVIEW, REVISION_REQUIRED, REVIEWED, PENDING_APPROVAL, APPROVED, EFFECTIVE, WITHDRAWN, ARCHIVED) + SUPERSEDED; 157 người nhận, 175 sự kiện audit ngay sau seed |
| Dữ liệu tải | `seed_load`: 1.000 người dùng, 200 chính sách, 1.000 phiên bản, 100.000 sự kiện audit |
| CI | GitHub Actions run #6 (2026-12-16): lint-and-security, test-sqlite, test-postgres, docker-build, docker-smoke đều `success`. Phase 11–13 chưa có run CI mới |
| Chưa có | Docker cục bộ, trình duyệt thật, Locust, Nginx+Gunicorn trong lần đo hiệu năng |

## 3.4.1 Mức đáp ứng chức năng

- 8 module FR-01…FR-08 đã xây dựng (tài khoản/RBAC, chính sách, thẩm định–phê duyệt, phân phối–xác nhận, phiên bản–so sánh–toàn vẹn, rà soát–thu hồi–lưu trữ, nhật ký, thống kê–báo cáo) với Workflow Engine với 15 hành động chuyển trạng thái (cùng tạo chính sách và tạo phiên bản mới ở service chính sách).
- Bộ ca kiểm thử TEST_CASES gồm 133 ca. Kết quả (TEST_RESULTS): **129 Pass, 2 Fail, 2 Not Run**. Test tự động: SQLite 315 passed/4 skipped (4 ca chỉ chạy trên PostgreSQL), PostgreSQL 319 passed. Coverage 94% (workflow engine 95%, quyền 100%).
- `seed_demo` đưa 11 chính sách vào đủ các trạng thái **chỉ bằng service và Workflow Engine**; sau seed chuỗi audit (175 mục) và toàn vẹn 13 phiên bản đều hợp lệ; 12 test seed Pass.
- Hạn chế chức năng đã biết: F-11 (người nhận cố định khi ban hành) chưa được chủ dự án quyết định; T15 `archive` chưa có tự động bởi SYSTEM; chưa kiểm bằng trình duyệt thật.

## 3.4.2 An toàn thông tin của chính hệ thống

Kết quả rà soát Phase 11 và thực nghiệm Phase 13 (trên bản sao dữ liệu demo):

| Thực nghiệm | Kết quả thực tế |
|---|---|
| E1 – kẻ có quyền DB gỡ trigger và sửa nội dung bản đã phê duyệt | `verify_integrity`: **1 sai lệch** phát hiện (13 phiên bản kiểm) |
| E2 – sửa hành động của bản ghi audit #5 | `verify_audit_chain`: `ENTRY_HASH_MISMATCH sequence=5`, thoát mã 2 |
| E3 – xóa đuôi chuỗi audit (từ #170) | Phát hiện `CHECKPOINT_MISSING` **chỉ khi đã có checkpoint** (xuất checkpoint #177 trước khi xóa). Khi chưa có checkpoint, xóa đuôi không để lại dấu vết trong chuỗi – đây là lý do job `export_audit_checkpoint` phải chạy đều và checkpoint nên lưu ngoài máy chủ ứng dụng |
| E4 – SoD: tác giả tự thẩm định | `SOD_VIOLATION`; tự/ngoài người được giao phê duyệt → `PERMISSION_DENIED` |
| E5 – IDOR: nhân viên HR mở chính sách CONFIDENTIAL/nháp của phòng khác | 404; `/audit/` và `/admin-panel/users/` → 403; chính sách đang hiệu lực trong phạm vi → 200 |
| E6 – gửi `status=EFFECTIVE` qua form sửa bản nháp | Trường bị bỏ qua, trạng thái vẫn DRAFT |
| Upload độc hại | 25 mẫu (9 + 16) bị từ chối với đúng mã lý do; không có tệp nào được ghi ra đĩa |
| SAST/SCA | bandit: 0 phát hiện; pip-audit: không có lỗ hổng đã biết; `check --deploy` sạch (1 cảnh báo bỏ qua có chủ đích, ADR-021) |

Hạn chế: không có MFA; không kiểm thử xâm nhập độc lập; chưa quét bí mật bằng gitleaks; DB role separation chưa làm (trigger là lớp bảo vệ thứ hai, người có quyền DDL vẫn gỡ được – E1 chứng minh kẻ đó bị **phát hiện**, không bị **ngăn**); header HTTP kiểm ở CI, chưa kiểm cục bộ bằng curl.

## 3.4.3 Hiệu năng và độ tin cậy

| Chỉ tiêu | Ngưỡng | Kết quả đo | Kết luận |
|---|---|---|---|
| NFR-PERF.01 p95 trang danh sách/chi tiết, 30 người dùng | ≤ 500 ms | 4 tiến trình `runserver`: 1,9–2,3 s; 1 tiến trình: 2,0–4,4 s; 1 người dùng: ≤ 0,28 s | **Không đạt trong môi trường đo** (không phải Nginx+Gunicorn); chưa kết luận về hệ thống triển khai |
| NFR-PERF.02 p95 dashboard | ≤ 1 s | 1,8 s (4 tiến trình) / 2,7 s (1 tiến trình) | Không đạt trong môi trường đo |
| NFR-PERF.02 xuất CSV 10.000 dòng | ≤ 5 s | 0,51 s (đo trong tiến trình) | Đạt |
| NFR-REL.02 rollback khi lỗi giữa chừng | không để lại dữ liệu dở dang | Test Pass; có audit FAILURE | Đạt |
| NFR-BCK.01 sao lưu/phục hồi | RTO ≤ 1 h | backup 5,4 s; restore + 2 kiểm tra 29,6 s (dữ liệu `seed_load`) | Đạt trên dữ liệu thử |
| NFR-AVL.01 `/healthz` | 200/503 | Test Pass | Đạt (chưa đo availability 99% thực tế) |

Phân tích: đo trong tiến trình mỗi trang tốn 38–73 ms với 10–22 truy vấn (SQL ≤ 35 ms), nên nghẽn nằm ở hàng đợi của máy chủ phát triển đơn tiến trình và việc bộ sinh tải chạy chung máy. Điều này là suy luận từ số đo, chưa được kiểm chứng bằng cấu hình đúng. **Cần đo lại bằng Locust trên Docker Compose** trước khi kết luận.

## 3.4.4 Khả năng sử dụng và vận hành

- Giao diện tiếng Việt, 6 vai trò, menu theo quyền; có trang lỗi 400/403/404/500 (500 hiển thị mã yêu cầu để tra log); thông báo trong ứng dụng; email tuỳ chọn.
- **Chưa đánh giá thực nghiệm**: TC-NFR-05 (Lighthouse ≥ 90) và TC-NFR-09 (xác nhận ≤ 3 thao tác) cần trình duyệt – Not Run; không có khảo sát người dùng.
- Vận hành: Docker Compose (Nginx, web, PostgreSQL), scheduler 7 job, script backup/restore, DEPLOYMENT_GUIDE. Docker build/smoke chỉ được xác nhận qua CI; chưa chạy cục bộ.

## 3.4.5 Đối chiếu tiêu chuẩn

Chi tiết ở `docs/STANDARDS_MAPPING.md` (26 dòng: ISO/IEC 27001/27002:2022, NIST CSF 2.0, OWASP Top 10:2025, ASVS 5.0). Tóm tắt mức đáp ứng đã ghi: phần lớn "Đáp ứng" hoặc "Đáp ứng một phần" ở mức chức năng hỗ trợ; ASVS V8/V16 **chưa đối chiếu từng yêu cầu**. Các dòng có mức kiểm chứng nguồn K/S cần đối chiếu bản chính thức trước khi trích dẫn.

## Kết luận

Hệ thống thực hiện được vòng đời chính sách từ soạn đến lưu trữ với kiểm soát quyền, tách nhiệm vụ, bất biến nội dung và nhật ký phát hiện được can thiệp (E1–E3). Điểm chưa chứng minh được: hiệu năng ở tải 30 người dùng trên cấu hình triển khai thật; khả năng sử dụng với người dùng thật; Docker chạy đủ luồng; các mục "Đáp ứng một phần" trong đối chiếu tiêu chuẩn. Mức nghiệm thu đề xuất: **đạt có điều kiện**.
