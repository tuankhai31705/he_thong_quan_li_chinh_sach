# TEST_PLAN – Kế hoạch kiểm thử

Cập nhật: 2026-12-16 · Phase 1 (T1.08) · Trạng thái: **Kế hoạch v1** – chưa có kết quả kiểm thử nào.

## 1. Mục tiêu

Xác minh hệ thống đáp ứng FR-01…FR-08, quy tắc nghiệp vụ, NFR (REQUIREMENTS §6) và các kiểm soát trong THREAT_MODEL; cung cấp minh chứng cho đánh giá mục 3.4 và bảng đối chiếu tiêu chuẩn.

## 2. Phạm vi

**Trong phạm vi:** 6 nhóm kiểm thử theo mục 3.3 đề cương + thống kê/báo cáo + NFR + sao lưu/phục hồi.

| Nhóm | Mục đề cương | Tiền tố TC |
|---|---|---|
| Quản lý và phân quyền người dùng | 3.3.1 | `TC-UA-` |
| Soạn thảo, thẩm định, phê duyệt | 3.3.2 | `TC-WF-` |
| Ban hành, phổ biến, xác nhận | 3.3.3 | `TC-PB-` |
| Phiên bản và kiểm soát thay đổi | 3.3.4 | `TC-VC-` |
| Rà soát, cập nhật, thu hồi | 3.3.5 | `TC-RV-` |
| Kiểm soát truy cập và nhật ký kiểm toán | 3.3.6 | `TC-AL-` |
| Thống kê, báo cáo | bổ sung | `TC-RPT-` |
| Phi chức năng | bổ sung | `TC-NFR-` |
| Sao lưu và phục hồi | bổ sung | `TC-BCK-` |

**Ngoài phạm vi:** kiểm thử xâm nhập bởi bên thứ ba; kiểm thử trên hệ thống không thuộc dự án; tải ở quy mô > 1.000 người dùng.

Mọi hoạt động kiểm thử an toàn chỉ thực hiện trên môi trường của dự án (máy phát triển, CI, môi trường demo).

## 3. Mức kiểm thử và công cụ

| Mức | Nội dung | Công cụ | Môi trường |
|---|---|---|---|
| Unit | Canonical hash, HMAC, redaction, validator tệp, tính ngày, bảng transition | pytest | SQLite + CI |
| Integration | Service + DB: workflow, SoD, ràng buộc, trigger, audit chain | pytest-django, factory-boy | SQLite + CI (PostgreSQL) |
| Functional | View/form qua Django test client: quyền, CSRF, message, redirect | pytest-django | SQLite + CI |
| End-to-End | Luồng trọn vẹn qua trình duyệt (kịch bản chính) | Playwright for Python (tùy chọn; nếu không cài được ⇒ E2E bằng test client nhiều bước, ghi rõ) | Máy dev |
| Security | RBAC matrix, IDOR, XSS, CSRF, mass assignment, upload độc hại, tamper, log nhạy cảm, headers; SAST/SCA | pytest, bandit, pip-audit, `check --deploy`, curl | SQLite + CI |
| Concurrency | Phê duyệt/ban hành đồng thời | pytest + threads, `TransactionTestCase` | **Chỉ PostgreSQL (CI)** – marker `postgres_only` |
| Performance | p95 phản hồi, xuất CSV | Locust, dữ liệu seed mở rộng | PostgreSQL (Docker Compose hoặc CI runner) |
| Regression | Toàn bộ bộ test tự động mỗi lần commit | GitHub Actions | CI |
| UAT | Kịch bản theo vai trò, checklist usability | Thủ công | Môi trường demo |
| Accessibility | Lighthouse | Chrome Lighthouse | Máy dev |

## 4. Môi trường và dữ liệu

- Dev: Windows 11, Python 3.14.5, SQLite 3.50.4 (ADR-020).
- CI: Ubuntu runner, Python 3.13, PostgreSQL 16.
- Dữ liệu: factory cho unit/integration; seed `seed_demo` (tổ chức giả lập) cho UAT/E2E; seed `seed_load` (1.000 user, 200 chính sách, 1.000 phiên bản, 100.000 audit log) cho hiệu năng.
- Test tamper: dùng SQL trực tiếp trong test để mô phỏng DBA (tạm vô hiệu hóa trigger trong transaction test trên PostgreSQL bằng `ALTER TABLE … DISABLE TRIGGER` dưới role sở hữu; trên SQLite `DROP TRIGGER` trong DB test) – chỉ trong CSDL test, ghi rõ trong ca kiểm thử.

## 5. Tiêu chí vào / ra

**Vào (một module):** module đã code xong, migration chạy được, test unit của dev Pass.
**Ra (nghiệm thu module):** 100% TC mức Critical/High của module Pass trên SQLite **và** CI PostgreSQL; không còn lỗi Critical/High mở; TC `postgres_only` Pass trên CI (nếu CI chưa chạy ⇒ module ghi "Đạt có điều kiện – chờ CI").
**Ra (hệ thống):** tiêu chí AC tổng thể (REQUIREMENTS §8).

## 6. Mức độ nghiêm trọng

| Mức | Định nghĩa |
|---|---|
| Critical | Vượt quyền, vượt SoD, bỏ qua bước workflow, mất/sửa dữ liệu không bị phát hiện, lộ bí mật |
| High | Sai trạng thái/dữ liệu nghiệp vụ, thiếu audit cho hành động quan trọng, XSS/CSRF |
| Medium | Sai số liệu báo cáo, thông báo không gửi, lỗi validate |
| Low | Giao diện, chính tả, usability nhỏ |

## 7. Quy tắc ghi kết quả (trung thực)

- Test case (đặc tả) ở `TEST_CASES.md`; kết quả từng lần chạy ở `TEST_RESULTS.md` theo cùng ID: kết quả thực tế, Pass/Fail/Not Run, minh chứng (tên test tự động + log CI/lệnh + ảnh chụp với ca thủ công), ngày.
- Ca chưa chạy ⇒ **Not Run**. Ca `postgres_only` bị skip trên SQLite ⇒ Not Run cho môi trường đó.
- Không sửa test để che lỗi nghiệp vụ; lỗi được ghi kèm ID và trạng thái khắc phục.
- Số liệu hiệu năng chỉ ghi khi đã đo, kèm cấu hình máy và dữ liệu.

## 8. Ánh xạ test tự động

Mỗi test tự động gắn ID bằng marker: `@pytest.mark.tc("TC-WF-15")`. Script `scripts/test_report.py` (Phase 12) đọc kết quả JUnit XML ⇒ sinh bảng kết quả cho `TEST_RESULTS.md`, tránh nhập tay.

## 9. Lịch kiểm thử

| Phase | Kiểm thử |
|---|---|
| P2 | Test hạ tầng: audit chain, settings, healthz |
| P3–P10 | TC của module tương ứng (bước 11–13 quy trình module) |
| P11 | Security checklist, SAST/SCA |
| P12 | Toàn bộ TC, performance, E2E, UAT, regression |
| P13 | Thực nghiệm với dữ liệu tổ chức giả lập; sao lưu/phục hồi |

## 10. Rủi ro kiểm thử

| Rủi ro | Giảm thiểu |
|---|---|
| Máy dev không có PostgreSQL ⇒ ca đồng thời chỉ chạy trên CI | CI bắt buộc; ghi Not Run trung thực |
| Chưa push lên GitHub ⇒ CI chưa chạy | Nhắc người dùng trước nghiệm thu từng module |
| Không có Docker ⇒ chưa kiểm chứng Compose, đo hiệu năng | Đo trên CI runner (ghi rõ cấu hình) hoặc máy có Docker |
| Playwright không cài được | E2E bằng test client, ghi hạn chế |
