# Hệ thống quản lý vòng đời chính sách an toàn thông tin (ISPLM)

> Đề tài: **Xây dựng hệ thống quản lý vòng đời chính sách an toàn thông tin cho tổ chức.**

Ứng dụng web quản lý tập trung chính sách ATTT từ khi soạn thảo → thẩm định → phê duyệt → ban hành → phổ biến/xác nhận → rà soát → thay thế/thu hồi → lưu trữ, có kiểm soát phiên bản, phân tách trách nhiệm, kiểm tra toàn vẹn (SHA-256) và nhật ký kiểm toán.

## Trạng thái hiện tại

**Phase 0: hoàn thành. Phase 1 (thiết kế): hoàn thành v1, chờ rà soát.** Tiếp theo: Phase 2 (nền tảng). Xem [docs/PROGRESS.md](docs/PROGRESS.md).
Chưa có mã nguồn ứng dụng. Chưa có chức năng nào được nghiệm thu.

## Công nghệ (đề xuất, xem [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/DECISIONS.md](docs/DECISIONS.md))

Python · Django 5.2 LTS · Django REST Framework (giới hạn) · PostgreSQL 16 · Django Templates + Bootstrap 5 · Docker Compose · Nginx · pytest-django · GitHub Actions.

## Tài liệu dự án

| Tài liệu | Nội dung | Trạng thái |
|---|---|---|
| [AGENTS.md](AGENTS.md) | Quy tắc bắt buộc cho AI coding agent | Bản đầu |
| [CHANGELOG.md](CHANGELOG.md) | Nhật ký thay đổi | Bản đầu |
| [docs/PROJECT_CONTEXT.md](docs/PROJECT_CONTEXT.md) | Bối cảnh, mục tiêu, phạm vi | Bản đầu |
| [docs/REQUIREMENTS.md](docs/REQUIREMENTS.md) | Yêu cầu chức năng/phi chức năng, user story, AC | Bản đầu |
| [docs/PROJECT_PLAN.md](docs/PROJECT_PLAN.md) | WBS, roadmap, phase, rủi ro, deliverables | Bản đầu |
| [docs/TASKS.md](docs/TASKS.md) | Product backlog / danh sách công việc | Bản đầu |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc, 9 loại sơ đồ + chỉ mục 13 sơ đồ | Thiết kế v1 |
| [docs/DECISIONS.md](docs/DECISIONS.md) | Nhật ký quyết định kỹ thuật (ADR) | Bản đầu |
| [docs/PROGRESS.md](docs/PROGRESS.md) | Tiến độ, việc tiếp theo | Cập nhật liên tục |
| [docs/REQUIREMENTS_TRACEABILITY.md](docs/REQUIREMENTS_TRACEABILITY.md) | Ma trận truy vết yêu cầu → test case | Chi tiết (87 FR, 16 NFR đều có TC) |
| [docs/STANDARDS_MAPPING.md](docs/STANDARDS_MAPPING.md) | Đối chiếu ISO 27001/27002, NIST CSF 2.0, OWASP | Bản đầu |
| [docs/WORKFLOW_DESIGN.md](docs/WORKFLOW_DESIGN.md), [docs/RBAC_MATRIX.md](docs/RBAC_MATRIX.md), [docs/DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), [docs/SECURITY_DESIGN.md](docs/SECURITY_DESIGN.md) | Thiết kế | Thiết kế v1 (Phase 1) |
| [docs/UI_DESIGN.md](docs/UI_DESIGN.md), [docs/API_SPECIFICATION.md](docs/API_SPECIFICATION.md) | Giao diện (25 màn hình), API JSON giới hạn | Thiết kế v1 |
| [docs/TEST_PLAN.md](docs/TEST_PLAN.md), [docs/TEST_CASES.md](docs/TEST_CASES.md), [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) | Kế hoạch, 133 ca kiểm thử, sổ kết quả | Đặc tả v1; **0 ca đã chạy** |
| docs/DEPLOYMENT_GUIDE.md, USER_GUIDE.md, DEMO_SCENARIO.md, EVALUATION_REPORT.md | Triển khai, sử dụng, đánh giá | Phase 13–14 – chưa thực hiện |

## Cài đặt

Chưa áp dụng (Phase 2). Hướng dẫn sẽ có tại `docs/DEPLOYMENT_GUIDE.md`.
