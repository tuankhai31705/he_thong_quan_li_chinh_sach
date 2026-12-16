# Hệ thống quản lý vòng đời chính sách an toàn thông tin (ISPLM)

> Đề tài: **Xây dựng hệ thống quản lý vòng đời chính sách an toàn thông tin cho tổ chức.**

Ứng dụng web quản lý tập trung chính sách ATTT từ khi soạn thảo → thẩm định → phê duyệt → ban hành → phổ biến/xác nhận → rà soát → thay thế/thu hồi → lưu trữ, có kiểm soát phiên bản, phân tách trách nhiệm, kiểm tra toàn vẹn (SHA-256) và nhật ký kiểm toán.

## Trạng thái hiện tại

**Phase 0–14 đã thực hiện (2026-12-16), nghiệm thu "đạt có điều kiện".** 8 module, Workflow Engine, RBAC/SoD, nhật ký kiểm toán có hash chain + HMAC, dữ liệu demo và kịch bản trình diễn. Kết quả kiểm thử thực tế và các hạn chế (hiệu năng chưa đạt trong môi trường đo, Docker chưa chạy cục bộ, chưa kiểm bằng trình duyệt thật) ở [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) và [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md). Không tuyên bố đạt chứng nhận ISO/IEC 27001.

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
| [docs/TEST_PLAN.md](docs/TEST_PLAN.md), [docs/TEST_CASES.md](docs/TEST_CASES.md), [docs/TEST_RESULTS.md](docs/TEST_RESULTS.md) | Kế hoạch, 133 ca kiểm thử, sổ kết quả | 5/133 ca Pass, 128 Not Run |
| [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md) | Cài đặt dev và cài lại từ môi trường sạch (đã kiểm chứng), sao lưu/phục hồi, Docker (chưa chạy cục bộ) | Phase 14 |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md), [docs/DEMO_SCENARIO.md](docs/DEMO_SCENARIO.md), [docs/EVALUATION_REPORT.md](docs/EVALUATION_REPORT.md) | Sử dụng theo vai trò, kịch bản demo 16 bước + 6 tình huống an toàn, đánh giá | Phase 13–14 |

## Cài đặt nhanh (máy phát triển, SQLite)

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python scripts\init_env.py
cd src; ..\.venv\Scripts\python manage.py migrate; ..\.venv\Scripts\python manage.py runserver
```

Kiểm thử: `.venv\Scripts\python -m pytest --cov` (từ thư mục gốc). Chi tiết và Docker Compose: [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md).

## Cấu trúc mã nguồn

```
src/config/            settings base/dev/test/prod, urls, wsgi
src/apps/core/         request id, IP client, header bảo mật, log JSON, hashing, healthz, scheduler, 403 audit
src/apps/audit/        AuditLog append-only, hash chain + HMAC, trigger DB, xác minh, checkpoint
src/apps/accounts/     User, Department, vai trò/quyền (Module 01)
src/apps/{policies,workflow,distribution,integrity,reviews,reports,notifications}/   Module 02–08
scripts/               init_env, backup.sh, restore.sh, loadtest.py
src/templates/, src/static/vendor/   layout Bootstrap 5.3.9 tự lưu trữ (không CDN)
docker/, Dockerfile, docker-compose.yml, .github/workflows/ci.yml
```
