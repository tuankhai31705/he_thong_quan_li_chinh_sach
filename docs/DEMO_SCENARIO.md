# DEMO_SCENARIO – Kịch bản trình diễn

Cập nhật: 2026-12-16 (Phase 14). Kịch bản được tự động hóa thành test (`apps/core/tests/test_demo_scenario.py` – 16 bước, `test_demo_safety.py` – 6 tình huống) chạy qua HTTP trên dữ liệu seed và **đã Pass**. Việc thao tác trên trình duyệt thật chưa được thực hiện; các tên nút dưới đây lấy theo menu và biểu mẫu trong mã nguồn.

## 0. Chuẩn bị

```powershell
# môi trường sạch, DEMO_DATA_ENABLED=true trong .env (chỉ cho demo, không bao giờ cho production)
cd src
..\.venv\Scripts\python manage.py migrate
..\.venv\Scripts\python manage.py seed_demo          # in mật khẩu chung của tài khoản demo_*
..\.venv\Scripts\python manage.py runserver
```

Lệnh `seed_demo` tạo 5 phòng ban, 30 tài khoản và 11 chính sách ở đủ trạng thái (xem mục "Dữ liệu demo" cuối tài liệu). Đăng nhập tại `/accounts/login/`; trang demo có biểu ngữ "MÔI TRƯỜNG DEMO – DỮ LIỆU GIẢ LẬP". Mỗi vai trò nên dùng một cửa sổ ẩn danh riêng.

| Vai trò | Tài khoản |
|---|---|
| Administrator | `demo_admin` |
| Tác giả | `demo_author_sec` (Ban ATTT) |
| Người thẩm định | `demo_reviewer_it` |
| Người phê duyệt/ban hành | `demo_approver1`, `demo_approver2` |
| Nhân viên | `demo_emp_hr1` (và `demo_emp_<phòng><số>`) |
| Kiểm toán viên | `demo_auditor1` |

## 1. Kịch bản 16 bước – "Chính sách quản lý mật khẩu" (POL-201)

| # | Vai trò | Thao tác (menu → hành động) | Kết quả mong đợi |
|---|---|---|---|
| 1 | Admin | Người dùng, Vai trò và quyền | Thấy 30 tài khoản; mỗi vai trò có tập quyền riêng; Admin không có quyền nghiệp vụ chính sách |
| 2 | Tác giả | Chính sách → Tạo chính sách (mã `POL-201`, danh mục Kiểm soát truy cập, áp dụng toàn tổ chức) | Chính sách ở trạng thái Bản nháp, phiên bản 1.0 có mã băm SHA-256 |
| 3 | Tác giả | Sửa phiên bản → lưu; Tệp đính kèm → tải `quy-dinh.pdf` | Lưu thành công; tệp PDF hợp lệ được nhận, lưu ngoài web root |
| 4 | Tác giả | Gửi thẩm định → chọn `demo_reviewer_it` | Trạng thái Chờ thẩm định; nội dung bị khóa; người thẩm định nhận thông báo |
| 5 | Thẩm định | Chờ thẩm định → mở → Thêm nhận xét → Yêu cầu chỉnh sửa | Trạng thái Cần chỉnh sửa; tác giả thấy nhận xét |
| 6 | Tác giả | Sửa nội dung → Gửi thẩm định lại | Vòng thẩm định thứ 2 mở |
| 7 | Thẩm định | Hoàn tất thẩm định | Trạng thái Đã thẩm định |
| 8 | Tác giả | Gửi phê duyệt → chọn `demo_approver1` | Chờ phê duyệt (người phê duyệt ≠ tác giả, ≠ người thẩm định) |
| 9 | Phê duyệt | Chờ phê duyệt → Phê duyệt | Đã phê duyệt; chữ ký HMAC gắn với mã băm nội dung |
| 10 | Phê duyệt | Ban hành → chọn ngày hiệu lực hôm nay, hạn xác nhận +14 ngày, toàn tổ chức | Hiệu lực; mọi nhân viên có bản ghi "cần xác nhận" |
| 11 | Nhân viên | Cần xác nhận → mở POL-201 → tích "Tôi đã đọc…" → Xác nhận | Trạng thái Đã xác nhận; có nhật ký `ACK_RECORDED` |
| 12 | Phê duyệt | Tổng quan | Số liệu và tỷ lệ xác nhận khớp dữ liệu thực |
| 13 | Tác giả | Tạo phiên bản mới (1.1, điều chỉnh nhỏ) → sửa → thẩm định → phê duyệt → ban hành → So sánh 1.0/1.1 | 1.0 chuyển "Đã thay thế", 1.1 hiệu lực; so sánh hiển thị đoạn thay đổi |
| 14 | Kiểm toán | Toàn vẹn → Chạy kiểm tra | 0 sai lệch |
| 15 | Kiểm toán | Nhật ký kiểm toán → lọc theo hành động → Xuất CSV → Xác minh chuỗi | CSV UTF-8 mở được trong Excel; chuỗi hợp lệ; việc xuất và xác minh được ghi lại |
| 16 | Phê duyệt | Lịch rà soát → giao nhiệm vụ rà soát; Thu hồi → thu hồi chính sách POL-102 (số quyết định, nhập lại mã) | Có nhiệm vụ rà soát; POL-102 Đã thu hồi, bản nháp/nhiệm vụ liên quan bị đóng |

Lưu ý khi diễn: tên người dùng nhập bằng danh sách chọn; sau bước 9 thử sửa nội dung để cho thấy bị từ chối (bất biến).

## 2. Sáu tình huống an toàn

| # | Tình huống | Cách thực hiện | Kết quả mong đợi | Test |
|---|---|---|---|---|
| S1 | Tách nhiệm vụ | `demo_author_it` gửi thẩm định POL-108 và chọn chính mình | Bị từ chối `SOD_VIOLATION` | `test_s1_…` |
| S2 | Truy cập trái phạm vi | `demo_emp_hr1` mở thẳng URL chính sách mật POL-103 (chỉ IT) | 404 và có nhật ký `ACCESS_DENIED`; `demo_emp_it1` mở được | `test_s2_…` |
| S3 | Sửa dữ liệu trong CSDL | Gỡ trigger rồi sửa nội dung bản đang hiệu lực (xem `TEST_RESULTS`/EVALUATION E1) → Toàn vẹn → Chạy kiểm tra | Phát hiện ≥ 1 sai lệch, cảnh báo cho người có quyền | `test_s3_…` |
| S4 | Sửa nhật ký | Sửa một bản ghi audit trực tiếp trong CSDL → Xác minh chuỗi | Báo `ENTRY_HASH_MISMATCH` tại đúng số thứ tự | `test_s4_…` |
| S5 | Tệp độc hại | Tải `.pdf` thực chất là tệp thực thi | Bị từ chối, không có tệp nào lưu, có nhật ký `ATTACHMENT_REJECTED` | `test_s5_…` |
| S6 | Dò mật khẩu | Nhập sai 5 lần với một tài khoản | Lần tiếp theo bị chặn (429) trong 15 phút, thông báo chung không lộ tài khoản có tồn tại | `test_s6_…` |

## 3. Phương án dự phòng

- **Dữ liệu bị lệch sau khi diễn thử:** xóa CSDL demo, `migrate`, `seed_demo` lại (≈ 25 giây); mật khẩu mới được in ra.
- **Không có trình duyệt/màn hình lỗi:** chạy `pytest apps/core/tests/test_demo_scenario.py apps/core/tests/test_demo_safety.py` để chứng minh các bước (kết quả Pass nêu ở TEST_RESULTS).
- **Sai lệch giờ/ngày hiệu lực:** ban hành với ngày hôm nay để tránh chờ job `run_effective_transitions` (15 phút).
- **Docker không chạy được:** dùng chế độ phát triển (SQLite, `runserver`) như mục 1 DEPLOYMENT_GUIDE; hạn chế: không có Nginx/TLS.
- **S3/S4 cần quyền CSDL:** thực hiện trên bản sao CSDL demo, không dùng CSDL đang diễn.

## 4. Dữ liệu demo

- Phòng ban: IT, HR, FIN, OPS, SEC.
- Tài khoản (30): `demo_admin`; `demo_auditor1/2`; `demo_author_sec/it/hr`; `demo_reviewer_it/sec/fin`; `demo_approver1/2`; 19 nhân viên `demo_emp_<phòng><số>`.
- Chính sách (11): POL-101 hiệu lực (60% đã xác nhận) + bản 1.1 nháp; POL-102 hiệu lực v1.1 (v1.0 đã thay thế); POL-103 hiệu lực, mật, chỉ IT, có nhiệm vụ rà soát; POL-104 chờ phê duyệt; POL-105 đã thẩm định; POL-106 chờ thẩm định; POL-107 cần chỉnh sửa; POL-108 bản nháp; POL-109 đã thu hồi; POL-110 đã lưu trữ; POL-111 đã phê duyệt, chưa ban hành.
