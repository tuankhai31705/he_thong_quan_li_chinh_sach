# ARCHITECTURE – Kiến trúc hệ thống

Cập nhật: 2026-12-16 · Phase 1 (T1.04) · Trạng thái: **Thiết kế v1 – chưa triển khai**

Danh mục sơ đồ (mục X master prompt):

| # | Sơ đồ | Vị trí |
|---|---|---|
| 1 | System Context | §2 |
| 2 | System Architecture (thành phần) | §3 |
| 3 | Use Case | §5 |
| 4 | Activity | §6 |
| 5 | Sequence | §7 + WORKFLOW_DESIGN §9 |
| 6 | State Machine | WORKFLOW_DESIGN §2, §3 |
| 7 | ERD | DATABASE_DESIGN §2 |
| 8 | Data Flow (DFD mức 0, mức 1) | §8 |
| 9 | Deployment | §9 |
| 10 | Trust Boundary | THREAT_MODEL §2 |
| 11 | Ma trận RBAC | RBAC_MATRIX |
| 12 | Data Dictionary | DATABASE_DESIGN §3 |
| 13 | API Specification | API_SPECIFICATION |

## 1. Kiểu kiến trúc

**Modular Monolith** trên Django: một tiến trình web, một CSDL, chia module theo nghiệp vụ (Django app), giao tiếp giữa module qua lớp `services`/`selectors`. Lý do: phạm vi đồ án, 1 nhóm phát triển, cần transaction ACID xuyên module (phê duyệt + audit + thông báo trong cùng transaction). Microservices không có lợi ích tương xứng (ADR-002). CSDL: SQLite trên máy phát triển, PostgreSQL 16 ở CI và triển khai (ADR-020).

## 2. System Context

```mermaid
flowchart LR
  subgraph Users[Người dùng tổ chức]
    ADM[Administrator]; AUT[Policy Author]; REV[Policy Reviewer]
    APP[Policy Approver]; EMP[Employee]; AUD[Auditor]
  end
  SYS[(ISPLM<br/>Hệ thống quản lý vòng đời<br/>chính sách ATTT)]
  SMTP[[Máy chủ SMTP<br/>tùy chọn]]
  BK[[Kho sao lưu<br/>ngoài hệ thống]]
  Users -- HTTPS --> SYS
  SYS -- email thông báo --> SMTP
  SYS -- pg_dump + tệp + checkpoint log --> BK
```

## 3. Kiến trúc thành phần

```mermaid
flowchart TB
  B[Trình duyệt] -->|HTTPS| N[Nginx<br/>TLS, static, giới hạn body, rate limit /login]
  N --> G
  subgraph G[Django – Modular Monolith]
    direction TB
    MW[Middleware: Security headers, CSP, Session, CSRF,<br/>RequestID, Axes lockout, ForcePasswordChange, AccessDenied audit]
    subgraph apps[Django apps]
      core[core<br/>request id, canonical hash, base views, settings, healthz]
      audit[audit<br/>AuditLog append-only, hash chain, verify, checkpoint]
      accounts[accounts<br/>User, Department, roles/permissions, SoD helpers]
      policies[policies<br/>Policy, PolicyVersion, Category, StoredFile, Attachment]
      workflow[workflow<br/>FSM engine, Review, Approval, Transition log]
      distribution[distribution<br/>Publication, Target, Recipient, Acknowledgement]
      reviews[reviews<br/>Review task/result, Withdrawal]
      integrity[integrity<br/>Integrity check run/finding]
      notifications[notifications<br/>in-app + email on_commit]
      reports[reports<br/>dashboard, báo cáo, CSV/PDF]
    end
  end
  G --> DB[(PostgreSQL 16 / SQLite dev)]
  G --> FS[[Private media volume<br/>ngoài web root]]
  SCH[Scheduler<br/>management commands định kỳ] --> DB
```

Phụ thuộc một chiều: `core` ← `audit` ← `accounts` ← `policies` ← `workflow` ← `distribution` ← `reviews` ← `integrity` ← `reports`; `notifications` phụ thuộc `accounts`, được gọi từ `workflow`, `distribution`, `reviews`, `integrity`.

## 4. Phân lớp trong mỗi app

| Lớp | Trách nhiệm |
|---|---|
| `models.py` | Dữ liệu + ràng buộc DB. Không chứa logic chuyển trạng thái. |
| `selectors.py` | Truy vấn đọc **đã áp phạm vi theo người dùng** (chống IDOR). View không gọi `Model.objects` trực tiếp cho dữ liệu nghiệp vụ. |
| `services.py` | Lệnh ghi: quyền → SoD → FSM → ghi DB (`transaction.atomic`) → audit → thông báo. |
| `permissions.py` | Kiểm RBAC + object-level. |
| `forms.py` | Validate input, whitelist trường. |
| `views.py` | Mỏng; gọi selector/service; mặc định yêu cầu đăng nhập + quyền. |
| `templates/` | Django Templates + Bootstrap 5 vendored. |

## 5. Use Case

```mermaid
flowchart LR
  ADM([Administrator]); AUT([Policy Author]); REV([Policy Reviewer])
  APP([Policy Approver]); EMP([Employee]); AUD([Auditor]); SYS([Scheduler])
  subgraph S[ISPLM]
    UC01((Đăng nhập / đổi mật khẩu))
    UC02((Quản lý tài khoản, khóa/mở))
    UC03((Quản lý phòng ban, vai trò, quyền))
    UC04((Cấu hình hệ thống))
    UC10((Tạo chính sách / soạn bản nháp))
    UC11((Tải lên tệp đính kèm))
    UC12((Gửi thẩm định))
    UC13((Tạo phiên bản mới))
    UC14((Gửi phê duyệt))
    UC20((Thẩm định: góp ý / yêu cầu sửa / xác nhận))
    UC30((Phê duyệt / từ chối))
    UC31((Ban hành + phân phối))
    UC32((Thu hồi / lưu trữ))
    UC33((Giao nhiệm vụ rà soát))
    UC34((Ghi kết quả rà soát))
    UC40((Đọc chính sách / tải tệp))
    UC41((Xác nhận tiếp nhận))
    UC42((Xem thông báo, lịch sử xác nhận))
    UC50((Tra cứu nhật ký / xác minh chuỗi / xuất))
    UC51((Kiểm tra toàn vẹn))
    UC52((Dashboard / báo cáo))
    UC60((Chuyển hiệu lực, nhắc hạn, kiểm tra định kỳ))
  end
  ADM --> UC02 & UC03 & UC04
  AUT --> UC10 & UC11 & UC12 & UC13 & UC14 & UC33 & UC34
  REV --> UC20 & UC34
  APP --> UC30 & UC31 & UC32 & UC33 & UC51 & UC52
  EMP --> UC40 & UC41 & UC42
  AUD --> UC50 & UC51 & UC52 & UC40
  SYS --> UC60
  ADM & AUT & REV & APP & EMP & AUD --> UC01
```

Ghi chú: mọi vai trò kế thừa use case của Employee (UC40–UC42).

## 6. Activity – vòng đời một phiên bản

```mermaid
flowchart TD
  A[Tác giả tạo chính sách / phiên bản mới] --> B[Soạn nội dung, đính kèm tệp]
  B --> C{Gửi thẩm định?}
  C -- chưa --> B
  C -- có --> D[Chọn ≥1 reviewer ≠ tác giả<br/>Khóa nội dung, lưu submitted_hash]
  D --> E{Mỗi reviewer}
  E -- yêu cầu sửa --> F[REVISION_REQUIRED] --> B
  E -- xác nhận --> G{Tất cả đã xác nhận?}
  G -- chưa --> E
  G -- rồi --> H[REVIEWED, lưu reviewed_hash]
  H --> I[Tác giả chọn approver ∉ tác giả, reviewer]
  I --> J{Approver quyết định<br/>hash hiện tại = reviewed_hash?}
  J -- hash lệch --> X[Chặn + log INTEGRITY_MISMATCH]
  J -- từ chối --> K[REJECTED] --> L{Mở lại?}
  L -- có --> B
  L -- không --> Z1[DISCARDED]
  J -- phê duyệt --> M[APPROVED, lưu approved_hash + HMAC]
  M --> N[Người có quyền ban hành ∉ tác giả<br/>đặt ngày hiệu lực, đối tượng phân phối]
  N --> O{Ngày hiệu lực = hôm nay?}
  O -- không --> P[PUBLISHED] --> Q[Scheduler đến ngày hiệu lực]
  O -- có --> R
  Q --> R[EFFECTIVE; bản cũ → SUPERSEDED<br/>tạo người nhận, thông báo]
  R --> S[Nhân viên đọc + xác nhận]
  R --> T[Đến hạn rà soát → nhiệm vụ rà soát]
  T --> U{Kết quả}
  U -- giữ nguyên --> V[Cập nhật ngày rà soát tiếp theo] --> R
  U -- cập nhật --> A
  U -- đề nghị thu hồi --> W[Người có quyền thu hồi + lý do] --> Y[WITHDRAWN] --> Z[ARCHIVED]
```

## 7. Sequence

### 7.1 Ban hành (T11 + T12 cùng ngày)

```mermaid
sequenceDiagram
  actor P as Approver (publisher)
  participant V as PublishView
  participant E as WorkflowEngine
  participant D as DistributionService
  participant DB as CSDL
  participant AU as AuditService
  participant NT as NotificationService
  P->>V: POST publish (effective_date, targets, ack_due_date)
  V->>E: perform_transition(v, "publish", user, payload)
  E->>DB: BEGIN; khóa Policy, Version
  E->>E: APPROVED? quyền publish? user ∉ tác giả?
  E->>E: H(v) == approved_hash? verify HMAC ApprovalDecision?
  E->>D: tạo Publication + Targets; mở rộng thành Recipients (khử trùng)
  alt effective_date == today
    E->>DB: bản EFFECTIVE cũ → SUPERSEDED; recipient PENDING cũ → CANCELLED
    E->>DB: v → EFFECTIVE; policy.current_version = v; next_review_date
    E->>NT: thông báo cho recipients (email qua on_commit)
  else tương lai
    E->>DB: v → PUBLISHED
  end
  E->>AU: VERSION_PUBLISHED, DISTRIBUTION_CREATED, (VERSION_EFFECTIVE, VERSION_SUPERSEDED)
  E->>DB: COMMIT
  V-->>P: 302 + thông báo thành công
```

### 7.2 Xác nhận tiếp nhận

```mermaid
sequenceDiagram
  actor U as Employee
  participant V as AcknowledgeView
  participant S as DistributionService
  participant DB as CSDL
  participant AU as AuditService
  U->>V: GET /me/policies/{recipient_id} (đọc nội dung)
  V->>S: get_recipient_for_user(request.user, id) – 404 nếu không phải của U
  U->>V: POST acknowledge (checkbox cam kết, csrf)
  V->>S: acknowledge(user=request.user, recipient_id)
  S->>DB: BEGIN; khóa recipient
  S->>S: recipient.user == user? status PENDING? version EFFECTIVE?
  S->>DB: INSERT Acknowledgement(user, version, content_hash, ip); recipient → ACKNOWLEDGED
  S->>AU: ACK_RECORDED
  S->>DB: COMMIT
  V-->>U: "Đã xác nhận tiếp nhận phiên bản x.y" (kèm lưu ý: xác nhận ≠ đã hiểu/tuân thủ)
```

### 7.3 Phê duyệt: WORKFLOW_DESIGN §9.

### 7.4 Đăng nhập

```mermaid
sequenceDiagram
  actor U as Người dùng
  participant AX as django-axes
  participant AB as AuthBackend
  participant AU as AuditService
  U->>AX: POST /login (username, password, csrf)
  AX->>AX: đang bị khóa (username+IP)? → trả "Đăng nhập thất bại hoặc tạm khóa"
  AX->>AB: authenticate
  AB->>AB: Argon2 verify; is_active? is_locked? is_system?
  alt thành công
    AB-->>U: cycle session key; must_change_password → chuyển trang đổi MK
    AB->>AU: LOGIN_SUCCESS
  else thất bại
    AX->>AX: tăng bộ đếm; ≥5 → khóa 15 phút (ACCOUNT_LOCKED)
    AB->>AU: LOGIN_FAILURE (không ghi mật khẩu)
    AB-->>U: thông báo chung
  end
```

## 8. Data Flow Diagram

### 8.1 Mức 0

```mermaid
flowchart LR
  U[Người dùng] -- thông tin đăng nhập, nội dung, quyết định, xác nhận --> P0((ISPLM))
  P0 -- trang HTML, tệp, báo cáo CSV/PDF, thông báo --> U
  P0 -- email --> M[SMTP]
  P0 -- bản sao lưu --> B[Kho sao lưu]
```

### 8.2 Mức 1

```mermaid
flowchart LR
  U[Người dùng]
  P1((1. Xác thực & phân quyền)); P2((2. Quản lý chính sách & phiên bản))
  P3((3. Workflow thẩm định/phê duyệt)); P4((4. Ban hành & phổ biến))
  P5((5. Rà soát & thu hồi)); P6((6. Ghi & tra cứu nhật ký)); P7((7. Báo cáo))
  P8((8. Kiểm tra toàn vẹn))
  D1[(D1 Người dùng/vai trò)]; D2[(D2 Chính sách/phiên bản)]; D3[(D3 Tệp riêng tư)]
  D4[(D4 Thẩm định/phê duyệt)]; D5[(D5 Phân phối/xác nhận)]; D6[(D6 Rà soát)]
  D7[(D7 Audit log)]; D8[(D8 Thông báo)]
  U --> P1 --> D1
  U --> P2 --> D2 & D3
  U --> P3 --> D4
  P3 --> D2
  U --> P4 --> D5
  P4 --> D2
  U --> P5 --> D6
  P5 --> D2
  P1 & P2 & P3 & P4 & P5 & P8 --> P6 --> D7
  P3 & P4 & P5 & P8 --> D8
  D2 & D5 & D6 & D7 --> P7 --> U
  D2 & D3 & D4 --> P8
```

Mọi luồng từ `U` đi qua ranh giới TB1 (THREAT_MODEL §2) và được xác thực, phân quyền, validate.

## 9. Deployment

```mermaid
flowchart TB
  subgraph Host[Máy chủ Linux – Docker Engine]
    subgraph net_public[mạng frontend]
      NG[nginx:stable<br/>:443 TLS, :80→301]
    end
    subgraph net_internal[mạng backend – internal]
      WEB[web: python 3.13-slim<br/>gunicorn, user không phải root]
      SCH[scheduler: cùng image<br/>vòng lặp management commands]
      DB[(db: postgres:16<br/>không publish cổng)]
    end
    V1[[volume pgdata]]; V2[[volume media_private]]; V3[[volume static]]; V4[[volume backups]]
  end
  Client[Trình duyệt] -->|HTTPS 443| NG
  NG -->|HTTP 8000| WEB
  NG --- V3
  WEB --- V2 & V3
  WEB --> DB
  SCH --> DB
  SCH --- V2
  DB --- V1
  SCH -.->|backup| V4
```

| Môi trường | CSDL | Cách chạy | Ghi chú |
|---|---|---|---|
| Dev (máy người dùng) | SQLite (`db.sqlite3`, không commit) | `py manage.py runserver` trong venv | ADR-020 |
| CI | PostgreSQL 16 (service container) | GitHub Actions | Chạy cả test `postgres_only` |
| Triển khai/demo | PostgreSQL 16 | `docker compose up -d` | Cần máy có Docker |

Scheduler (ADR-006) chạy mỗi 15 phút: `run_effective_transitions`; mỗi ngày 07:00: `send_review_reminders`, `send_ack_reminders`, `verify_integrity`, `export_audit_checkpoint`, `clearsessions`; mỗi tuần: `purge_notifications`, dọn bảng axes.

## 10. Cơ chế an toàn chính

Xem SECURITY_DESIGN (chi tiết cấu hình) và THREAT_MODEL (kịch bản STRIDE ↔ kiểm soát).
