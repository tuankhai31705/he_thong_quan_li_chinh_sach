# PROJECT_PLAN – Kế hoạch dự án

Cập nhật: 2026-12-16 · Phase 0

## 1. Phụ thuộc giữa các module

```mermaid
flowchart LR
  F[Nền tảng P2<br/>core, audit infra, CI] --> M01[M01 Người dùng & phân quyền]
  M01 --> M02[M02 Chính sách + dữ liệu phiên bản]
  M02 --> M03[M03 Thẩm định & phê duyệt<br/>+ Workflow Engine]
  M03 --> M04[M04 Ban hành, phổ biến, xác nhận]
  M03 --> M05[M05 Phiên bản & toàn vẹn]
  M04 --> M06[M06 Rà soát, thay thế, thu hồi]
  M05 --> M06
  F -.audit từ đầu.-> M07[M07 Nhật ký kiểm toán]
  M01 & M02 & M03 & M04 & M05 & M06 --> M07
  M04 & M06 & M07 --> M08[M08 Thống kê & báo cáo]
```

- Hạ tầng audit (`audit.services.record_event`) được làm ở **Phase 2** và mọi module dùng từ Phase 3; Phase 9 chỉ hoàn thiện UI tra cứu, xuất, xác minh chuỗi, checkpoint.
- Thông báo trong hệ thống (`notifications`) xây tối thiểu ở Phase 5 (cần cho workflow), hoàn thiện email ở Phase 6.

## 2. Work Breakdown Structure (WBS)

```
1 ISPLM
├─ 1.0 Phase 0 Khởi tạo & phân tích (tài liệu, môi trường, yêu cầu, backlog)
├─ 1.1 Phase 1 Thiết kế
│   ├─ 1.1.1 Kiến trúc & sơ đồ (context, component, deployment, trust boundary, DFD)
│   ├─ 1.1.2 Workflow FSM + State Transition Matrix
│   ├─ 1.1.3 RBAC matrix + SoD rules + phạm vi dữ liệu
│   ├─ 1.1.4 Database (ERD, data dictionary, constraints, retention)
│   ├─ 1.1.5 UI (sitemap, wireframe 25 màn hình)
│   ├─ 1.1.6 Security design + Threat model STRIDE
│   └─ 1.1.7 Test plan + Test case khung + RTM
├─ 1.2 Phase 2 Nền tảng (repo, settings, Docker, deps, logging, audit infra, pytest, CI)
├─ 1.3 Phase 3 M01
├─ 1.4 Phase 4 M02 (+ dữ liệu phiên bản M05)
├─ 1.5 Phase 5 Workflow Engine + M03 (+ notifications cơ bản)
├─ 1.6 Phase 6 M04
├─ 1.7 Phase 7 M05 hoàn thiện (diff, integrity, concurrency)
├─ 1.8 Phase 8 M06
├─ 1.9 Phase 9 M07 hoàn thiện
├─ 1.10 Phase 10 M08
├─ 1.11 Phase 11 Security hardening
├─ 1.12 Phase 12 Kiểm thử hệ thống
├─ 1.13 Phase 13 Triển khai & đánh giá (seed, thực nghiệm, đối chiếu tiêu chuẩn)
└─ 1.14 Phase 14 Hoàn thiện (tài liệu, demo, cài lại từ đầu)
```

## 3. Roadmap

Không có hạn chót do người dùng cung cấp; thứ tự là bắt buộc, thời lượng là ước lượng theo "phiên làm việc" (S = 1 phiên, M = 2–3, L = 4+).

```mermaid
gantt
  dateFormat X
  axisFormat %s
  section Phân tích & thiết kế
  P0 Khởi tạo          :done, p0, 0, 1
  P1 Thiết kế          :p1, after p0, 3
  section Xây dựng
  P2 Nền tảng          :p2, after p1, 2
  P3 M01               :p3, after p2, 3
  P4 M02               :p4, after p3, 3
  P5 Workflow + M03    :p5, after p4, 4
  P6 M04               :p6, after p5, 3
  P7 M05               :p7, after p6, 2
  P8 M06               :p8, after p7, 3
  P9 M07               :p9, after p8, 2
  P10 M08              :p10, after p9, 2
  section Chất lượng & bàn giao
  P11 Hardening        :p11, after p10, 2
  P12 Kiểm thử         :p12, after p11, 3
  P13 Đánh giá         :p13, after p12, 2
  P14 Hoàn thiện       :p14, after p13, 2
```

## 4. Chi tiết phase

Ký hiệu: Ưu tiên (Cao/TB/Thấp) · Độ phức tạp (S/M/L) · Trạng thái (Chưa bắt đầu / Đang làm / Hoàn thành).

| Phase | Mục tiêu & phạm vi | Công việc chính | Phụ thuộc | Ưu tiên | Phức tạp | Tiêu chí nghiệm thu | Deliverables | Rủi ro | Trạng thái |
|---|---|---|---|---|---|---|---|---|---|
| P0 | Hiểu yêu cầu, xác định phạm vi, lập kế hoạch | Đọc yêu cầu, kiểm tra môi trường, FR/NFR, giả định, WBS, roadmap, backlog, rủi ro, tài liệu khung | — | Cao | M | Tài liệu P0 đủ 15 mục ở §XXIII; câu hỏi mở được nêu | README, AGENTS, PROJECT_CONTEXT, REQUIREMENTS, PROJECT_PLAN, TASKS, ARCHITECTURE (đề xuất), DECISIONS, PROGRESS, STANDARDS_MAPPING, RTM khung | Thiếu file đề cương gốc | **Hoàn thành** (Q-02 đã trả lời; Q-01 còn mở, không chặn) |
| P1 | Thiết kế đầy đủ trước khi code | 13 sơ đồ/tài liệu ở mục X; FSM + matrix; RBAC; ERD + data dictionary; threat model STRIDE; wireframe; test plan | P0 | Cao | L | Mọi FR-M có thiết kế tương ứng; mọi transition có quyền/guard/audit; mọi mối đe dọa có kiểm soát + test | DATABASE_DESIGN, WORKFLOW_DESIGN, RBAC_MATRIX, SECURITY_DESIGN, THREAT_MODEL, API_SPECIFICATION, UI_DESIGN, TEST_PLAN, TEST_CASES, RTM đầy đủ | Thiết kế quá rộng so với thời gian | **Hoàn thành v1** (2026-12-16) – chờ người dùng rà soát |
| P2 | Khung dự án chạy được (dev: SQLite; CI: PostgreSQL) | Cấu trúc `src/`, settings tách env, `.env.example`, Dockerfile, Compose, requirements ghim, migration, logging JSON + request id, `audit` infra (model + record_event + trigger), pytest, ruff, CI | P1, Q-02 | Cao | M | `runserver` trên SQLite chạy, `/healthz` 200; pytest Pass trên SQLite cục bộ **và** trên PostgreSQL trong CI; Dockerfile/Compose được viết (chỉ kiểm chứng chạy được trên CI hoặc máy có Docker – không đánh dấu đã chạy nếu chưa chạy); `check --deploy` không cảnh báo trong prod settings | Mã nền tảng, CI workflow | Không chạy được Docker cục bộ để kiểm chứng Compose | **Đạt có điều kiện** (2026-12-16): mã + test cục bộ đạt; CI và Docker chưa chạy |
| P3 | M01 | Custom User, Department, roles/permissions seed, login/logout/đổi MK, axes, quản lý user/role/dept, khóa/mở, session control, SoD helpers, audit | P2 | Cao | M | AC M01; test 3.3.1 Pass | App `accounts` | Sai sót phân quyền nền tảng ảnh hưởng mọi module | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P4 | M02 + dữ liệu phiên bản | Policy, PolicyVersion, Category, Attachment, editor Markdown, upload/download an toàn, tìm kiếm/lọc, selectors phạm vi, optimistic lock, content hash | P3 | Cao | L | AC M02; test upload độc hại bị chặn; IDOR test | App `policies` | Rủi ro upload | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P5 | Workflow + M03 | FSM engine, ReviewRequest/Comment, ApprovalRequest/Decision, WorkflowTransition, notifications in-app, màn hình thẩm định/phê duyệt | P4 | Cao | L | AC M03; test 3.3.2 Pass gồm tự phê duyệt, bỏ bước, hash lệch, race | App `workflow`, `notifications` | Race condition, logic SoD | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P6 | M04 | Publication, Assignment, Acknowledgement, EFFECTIVE/SUPERSEDED, scheduler chuyển hiệu lực, email, nhắc nhở, thống kê xác nhận | P5 | Cao | M | AC M04; test 3.3.3 Pass | App `distribution` | Ngày hiệu lực/timezone | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P7 | M05 hoàn thiện | Tạo phiên bản mới, đánh số, diff, verify integrity, HMAC approval, cảnh báo, DB trigger bất biến | P6 | Cao | M | AC M05; test 3.3.4 Pass gồm tamper | Mở rộng `policies`/`workflow` | Canonicalization sai gây false positive | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P8 | M06 | Lịch rà soát, nhiệm vụ, kết quả, nhắc hạn, thay thế, thu hồi, lưu trữ | P7 | Cao | M | AC M06; test 3.3.5 Pass | App `reviews` | — | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P9 | M07 hoàn thiện | UI tìm/lọc, xuất CSV/PDF, verify chain, checkpoint xuất ngoài, retention, phân quyền đọc | P8 | Cao | M | AC M07; test 3.3.6 Pass | Mở rộng `audit` | Hiệu năng truy vấn log lớn | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P10 | M08 | Dashboard, biểu đồ, 3 báo cáo, xuất CSV/PDF, phạm vi theo vai trò | P9 | TB | M | Số liệu khớp truy vấn kiểm chứng; test phạm vi | App `reports` | Font tiếng Việt trong PDF | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P11 | Hardening | Review mã, review quyền theo route list, config, pip-audit, bandit, upload, integrity, logging, sửa lỗi | P10 | Cao | M | 0 High/Critical mở | Báo cáo hardening trong TEST_RESULTS | Phát hiện lỗi kiến trúc muộn | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P12 | Kiểm thử hệ thống | Unit, integration, functional, E2E (Playwright tùy chọn), security, performance (Locust), regression, UAT | P11 | Cao | L | Mọi TC có kết quả thực tế; NFR đo được | TEST_CASES, TEST_RESULTS | Không có thời gian chạy hết | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P13 | Triển khai & đánh giá | Seed tổ chức giả lập, triển khai Compose, thực nghiệm, đánh giá 3.4.1–3.4.5, đối chiếu tiêu chuẩn | P12 | Cao | M | EVALUATION_REPORT dựa trên số liệu thực | EVALUATION_REPORT, STANDARDS_MAPPING cuối | — | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |
| P14 | Hoàn thiện | Tài liệu, demo script, dữ liệu demo, cài lại từ môi trường sạch | P13 | Cao | S | Cài lại thành công theo hướng dẫn | DEPLOYMENT_GUIDE, USER_GUIDE, DEMO_SCENARIO | — | Đã thực hiện (2026-12-16), nghiệm thu đạt có điều kiện – xem TEST_RESULTS/EVALUATION_REPORT |

## 5. Deliverables

| # | Deliverable | Phase |
|---|---|---|
| D1 | Ứng dụng web hoàn chỉnh + mã nguồn | P2–P10 |
| D2 | 8 module, Workflow Engine, RBAC, SoD, quản lý phiên bản, kiểm tra toàn vẹn, audit trail, dashboard/báo cáo | P3–P10 |
| D3 | PostgreSQL schema + migrations + seed data | P2–P13 |
| D4 | Dockerfile, docker-compose.yml, .env.example, cấu hình Nginx | P2, P14 |
| D5 | Sơ đồ phân tích & thiết kế (13 mục) | P1 |
| D6 | Bộ test tự động + CI | P2–P12 |
| D7 | TEST_PLAN, TEST_CASES, TEST_RESULTS (kết quả thực) | P1, P12 |
| D8 | REQUIREMENTS_TRACEABILITY, STANDARDS_MAPPING | P1, P13 |
| D9 | EVALUATION_REPORT | P13 |
| D10 | DEPLOYMENT_GUIDE, USER_GUIDE, DEMO_SCENARIO | P14 |

## 6. Rủi ro kỹ thuật và an toàn thông tin

| ID | Rủi ro | Khả năng | Tác động | Biện pháp |
|---|---|---|---|---|
| R-01 | Máy dev dùng SQLite (ADR-020): `select_for_update` không có tác dụng, không có advisory lock, hành vi khóa/đồng thời và full-text khác PostgreSQL ⇒ lỗi chỉ lộ ra trên PostgreSQL | Cao | Cao | Mã không phụ thuộc DBMS; trigger viết cho cả 2 DBMS; test đồng thời/khóa gắn `postgres_only`; CI chạy toàn bộ test trên PostgreSQL 16 là điều kiện nghiệm thu; kiểm thử Phase 12 và đo hiệu năng chạy trên PostgreSQL (CI hoặc máy có Docker) |
| R-02 | Lỗi logic phân quyền / IDOR (OWASP A01) | TB | Cao | Selectors có phạm vi bắt buộc; test ma trận vai trò × route tự sinh |
| R-03 | Bỏ sót SoD khi một người giữ nhiều vai trò | TB | Cao | SoD kiểm theo phiên bản (người soạn/sửa/thẩm định), không theo vai trò |
| R-04 | Race condition: phê duyệt/ban hành đồng thời, 2 bản EFFECTIVE | TB | Cao | `select_for_update`, unique partial index, test đồng thời |
| R-05 | XSS qua nội dung Markdown / tên tệp | TB | Cao | nh3 allowlist, autoescape, CSP chặt, test payload |
| R-06 | Upload tệp độc hại / path traversal / zip bomb | TB | Cao | Kiểm chữ ký, giới hạn giải nén, tên UUID, lưu ngoài web root, download qua view |
| R-07 | Lộ secret (SECRET_KEY, AUDIT_HMAC_KEY, DB) | Thấp | Cao | `.env` trong .gitignore, `.env.example` không giá trị thật, kiểm tra khởi động từ chối giá trị mặc định ở prod |
| R-08 | Canonicalization hash không ổn định ⇒ báo sai lệch giả | TB | TB | Hàm canonical duy nhất, test thuộc tính (idempotent, NFC, newline) |
| R-09 | Audit log bị sửa bởi người có quyền DBA | TB | TB | Hash chain + HMAC + checkpoint xuất ngoài; nêu rõ giới hạn |
| R-10 | Lệch múi giờ khi tính ngày hiệu lực/rà soát | TB | TB | Lưu UTC, tính ngày theo `Asia/Ho_Chi_Minh`, test biên |
| R-11 | Phụ thuộc có lỗ hổng (OWASP A03:2025 supply chain) | TB | TB | Ghim phiên bản, pip-audit trong CI, `--require-hashes` cân nhắc |
| R-12 | Phạm vi lớn so với thời gian | Cao | Cao | MoSCoW; làm "M" trước; minh bạch phần chưa làm |
| R-13 | Font tiếng Việt trong PDF | TB | Thấp | Nhúng font Unicode; CSV là định dạng bắt buộc |
| R-14 | Tuyên bố tuân thủ tiêu chuẩn vượt mức | TB | TB | STANDARDS_MAPPING phân loại "một phần/không thuộc phạm vi"; không tuyên bố chứng nhận |
