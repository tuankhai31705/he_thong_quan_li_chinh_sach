# PROJECT_CONTEXT – Bối cảnh dự án

Cập nhật: 2026-12-16 · Phase 0

## 1. Đề tài

**Xây dựng hệ thống quản lý vòng đời chính sách an toàn thông tin cho tổ chức** (đồ án). Ba mục tiêu:

1. Nghiên cứu tổng quan về quản lý vòng đời chính sách ATTT.
2. Xây dựng hệ thống quản lý vòng đời chính sách ATTT cho tổ chức (ứng dụng web hoàn chỉnh).
3. Kiểm thử và đánh giá hệ thống.

## 2. Nguồn yêu cầu

| Nguồn | Tình trạng |
|---|---|
| Master prompt (người dùng cung cấp trong phiên 2026-12-16) | Đã đọc toàn bộ – là nguồn yêu cầu chính hiện tại |
| File đề cương gốc (mục 2.4, 3.2, 3.3, 3.4) | **Chưa có trong repository.** Nội dung các mục 2.4/3.2 (8 module), 3.3 (6 nhóm kiểm thử), 3.4 (5 nhóm đánh giá) được tái hiện trong master prompt và được dùng làm căn cứ. Nếu có file đề cương, đặt tại `docs/reference/` để đối chiếu lại (xem Q-01). |

## 3. Vấn đề cần giải quyết

Quản lý chính sách phân tán; không kiểm soát phiên bản; thiếu quy trình thẩm định/phê duyệt; không xác định được bản đang hiệu lực; không theo dõi phổ biến/xác nhận; bỏ sót hạn rà soát; thiếu truy vết; nguy cơ sửa đổi trái phép; thiếu phân tách trách nhiệm.

## 4. Người dùng

Administrator, Policy Author, Policy Reviewer, Policy Approver, Employee, Auditor (chi tiết: `REQUIREMENTS.md` §2). Administrator **không** mặc định có quyền nghiệp vụ (phê duyệt/sửa nội dung).

## 5. Phạm vi

**Trong phạm vi:** 8 module FR-01…FR-08, Workflow Engine (FSM), RBAC + kiểm soát theo đối tượng, SoD, quản lý phiên bản + SHA-256, audit log có hash chain/HMAC, dashboard/báo cáo từ dữ liệu thật, seed dữ liệu tổ chức giả lập, Docker Compose, test tự động, tài liệu và đánh giá.

**Ngoài phạm vi (không tự mở rộng):** SIEM, SOAR, IDS/IPS, Blockchain, AI, nền tảng GRC đầy đủ (risk register, quản lý kiểm soát, quản lý nhà cung cấp…), SSO/LDAP/MFA bắt buộc (MFA chỉ ghi là hướng phát triển), chữ ký số PKI, soạn thảo cộng tác thời gian thực, ứng dụng di động, đa tổ chức (multi-tenant), quét mã độc thực tế (chỉ thiết kế điểm tích hợp ClamAV tùy chọn), chứng nhận ISO 27001.

## 6. Môi trường thực tế đã kiểm tra (2026-12-16)

| Thành phần | Kết quả |
|---|---|
| Repository | Git đã khởi tạo, nhánh `main`, chưa có commit, chưa có file |
| OS | Windows 11 Pro |
| Python | 3.14.5 (lệnh `py`; `python` trỏ tới Microsoft Store alias) |
| pip | 26.1.1 |
| Node | 24.16.0 (không bắt buộc) |
| Git | 2.53.0 |
| Docker / Docker Compose | **Không có** |
| PostgreSQL | **Không có** |
| WSL | Có `wsl.exe` nhưng không có distro |
| Phiên bản thư viện khả dụng trên PyPI | Django 6.1.4 / 5.2.20 (LTS), DRF 3.18.3, psycopg 3.3.10, argon2-cffi 25.1.0, django-axes 9.1.0, django-environ 0.14.0, celery 5.7.0, pytest-django 4.14.0, nh3 0.3.8, Markdown 3.11.4, django-csp 4.0, reportlab 5.1.3 |

Hệ quả: Q-02 chốt phương án (c) – SQLite 3.50.4 trên máy phát triển, PostgreSQL 16 trong CI và khi triển khai bằng Docker Compose (ADR-020). Repo có remote `origin` trên GitHub ⇒ CI chạy được khi mã được push (chỉ push khi người dùng yêu cầu).

## 7. Tổ chức giả lập (dữ liệu thực nghiệm)

Ban giám đốc; Phòng An toàn thông tin; Phòng Công nghệ thông tin; Phòng Nhân sự; Phòng Tài chính – Kế toán. ~30 tài khoản; 10 chính sách mẫu ở nhiều trạng thái. Toàn bộ đánh dấu **DỮ LIỆU GIẢ LẬP**, chỉ nạp bằng seed command khi bật cờ môi trường demo.

## 8. Lưu ý về tuyên bố tiêu chuẩn

Hệ thống **hỗ trợ** thực hiện một số yêu cầu quản lý chính sách trong ISO/IEC 27001:2022, ISO/IEC 27002:2022, NIST CSF 2.0. Hệ thống không làm cho tổ chức "đạt chứng nhận ISO/IEC 27001".
