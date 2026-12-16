# DATABASE_DESIGN – Thiết kế cơ sở dữ liệu

Cập nhật: 2026-12-16 · Phase 1 (T1.03) · Trạng thái: **Thiết kế v1 – chưa triển khai** · DBMS: PostgreSQL 16

## 1. Nguyên tắc

- Tận dụng bảng của framework: `auth_group` (vai trò), `auth_permission`, `accounts_user_groups` (UserRoles), `auth_group_permissions` (RolePermissions), `django_session`, bảng của `django-axes`.
- Khóa chính `bigint` identity (Django `BigAutoField`); bảng có ID lộ ra URL công khai nhạy cảm (tệp) dùng thêm UUID.
- Mọi FK nghiệp vụ dùng `on_delete=PROTECT` – **không xóa cứng**. Đóng/hủy bằng trạng thái.
- Thời gian lưu `timestamptz` (UTC); ngày nghiệp vụ (`effective_date`, `due_date`) lưu `date` theo lịch `Asia/Ho_Chi_Minh`.
- Ràng buộc nghiệp vụ quan trọng được nhân đôi ở DB (unique partial, check, trigger) để chống lỗi logic và race condition.
- Tên bảng theo quy ước Django `<app>_<model>`.

Tên thực thể so với gợi ý: Users→`accounts_user`; Roles→`auth_group`; Permissions→`auth_permission`; UserRoles→`accounts_user_groups`; RolePermissions→`auth_group_permissions`; PolicyAssignments→`distribution_distributiontarget` + `distribution_policyrecipient`; PolicyReviewSchedules→thuộc tính lịch trên `policies_policy` + `reviews_policyreviewtask`.

## 1a. Tính di động giữa PostgreSQL và SQLite (ADR-020)

| Cơ chế | PostgreSQL (CI, triển khai) | SQLite (máy phát triển) |
|---|---|---|
| Unique có điều kiện (1 EFFECTIVE, 1 in-progress…) | Partial unique index | Partial unique index (SQLite hỗ trợ) – tương đương |
| Check constraint | Có | Có; check dùng regex (`code`) chỉ áp ở PostgreSQL, SQLite dựa vào validator của ứng dụng |
| Trigger chặn UPDATE/DELETE | PL/pgSQL `RAISE EXCEPTION` | `CREATE TRIGGER … BEGIN SELECT RAISE(ABORT, …); END` – tương đương |
| Khóa hàng `select_for_update` | Có | Không có tác dụng; `transaction_mode="IMMEDIATE"` khóa ghi toàn CSDL ⇒ vẫn tuần tự hóa ghi, nhưng **không** kiểm chứng được logic khóa hàng |
| Advisory lock cho audit chain | `pg_advisory_xact_lock` | Không cần (ghi đã tuần tự nhờ IMMEDIATE) |
| `inet`, `jsonb` | Có | Lưu dạng text/JSON qua `GenericIPAddressField`, `JSONField` |
| Full-text | GIN + `to_tsvector('simple', …)` | `icontains` |
| Phân quyền theo role DB | Có (§5) | Không có |

## 2. ERD

```mermaid
erDiagram
  DEPARTMENT ||--o{ USER : "thuộc"
  DEPARTMENT ||--o{ DEPARTMENT : "cha"
  USER }o--o{ GROUP : "user_groups (vai trò)"
  GROUP }o--o{ PERMISSION : "group_permissions"
  POLICY_CATEGORY ||--o{ POLICY : "phân loại"
  DEPARTMENT ||--o{ POLICY : "phụ trách"
  USER ||--o{ POLICY : "owner"
  POLICY }o--o{ DEPARTMENT : "scope_departments"
  POLICY ||--o{ POLICY_VERSION : "có"
  POLICY |o--o| POLICY_VERSION : "current_version"
  POLICY_VERSION |o--o{ POLICY_VERSION : "based_on"
  POLICY_VERSION ||--o{ VERSION_CONTRIBUTOR : ""
  POLICY_VERSION ||--o{ POLICY_ATTACHMENT : ""
  STORED_FILE ||--o{ POLICY_ATTACHMENT : "blob"
  POLICY_VERSION ||--o{ WORKFLOW_TRANSITION : ""
  POLICY_VERSION ||--o{ REVIEW_REQUEST : "lượt"
  REVIEW_REQUEST ||--o{ REVIEW_ASSIGNMENT : ""
  REVIEW_REQUEST ||--o{ REVIEW_COMMENT : ""
  POLICY_VERSION ||--o{ APPROVAL_REQUEST : ""
  APPROVAL_REQUEST ||--o| APPROVAL_DECISION : ""
  POLICY_VERSION ||--o| POLICY_PUBLICATION : ""
  POLICY_PUBLICATION ||--o{ DISTRIBUTION_TARGET : ""
  POLICY_VERSION ||--o{ POLICY_RECIPIENT : ""
  POLICY_RECIPIENT ||--o| ACKNOWLEDGEMENT : ""
  POLICY ||--o{ REVIEW_TASK : ""
  REVIEW_TASK ||--o| REVIEW_RESULT : ""
  POLICY ||--o{ POLICY_WITHDRAWAL : ""
  USER ||--o{ NOTIFICATION : ""
  INTEGRITY_RUN ||--o{ INTEGRITY_FINDING : ""
  AUDIT_LOG }o..o| USER : "actor_id (không FK)"
```

## 3. Data Dictionary

Ký hiệu: PK, FK, UQ (unique), CK (check), IX (index), NN (not null). Kiểu theo PostgreSQL.

### 3.1 `accounts_department`
| Cột | Kiểu | Ràng buộc | Ghi chú |
|---|---|---|---|
| id | bigint | PK | |
| code | varchar(20) | NN, UQ, CK `^[A-Z0-9_]{2,20}$` | VD `ATTT` |
| name | varchar(150) | NN, UQ | |
| parent_id | bigint | FK→department, NULL, CK `parent_id <> id` | 1 cấp |
| is_active | boolean | NN default true | |
| created_at, updated_at | timestamptz | NN | |

### 3.2 `accounts_user` (custom `AbstractUser`, `AUTH_USER_MODEL`)
| Cột | Kiểu | Ràng buộc | Ghi chú |
|---|---|---|---|
| id | bigint | PK | |
| username | varchar(150) | NN, UQ | |
| password | varchar(128) | NN | Hash Argon2id dạng chuẩn Django |
| email | varchar(254) | NN, UQ trên `lower(email)` | |
| full_name | varchar(150) | NN | |
| department_id | bigint | FK→department PROTECT, NULL (chỉ user `system`) | IX |
| job_title, phone | varchar(150)/varchar(20) | NULL | |
| is_active | boolean | NN | Vô hiệu hóa (không xóa) |
| is_locked | boolean | NN default false | Khóa thủ công |
| locked_at, locked_reason | timestamptz / varchar(500) | NULL | |
| must_change_password | boolean | NN default true | |
| password_changed_at | timestamptz | NULL | |
| is_system | boolean | NN default false | Actor SYSTEM, không đăng nhập |
| is_superuser, is_staff | boolean | | Không dùng trong vận hành |
| last_login, date_joined | timestamptz | | |

CK: `NOT (is_system AND is_active)` – user hệ thống không đăng nhập được.

### 3.3 `core_systemsetting`
`key varchar(100) PK`, `value jsonb NN`, `updated_by_id FK user`, `updated_at`. Khóa hợp lệ do code định nghĩa (whitelist): `review_due_soon_days`, `ack_due_days_default`, `email_enabled`, `ack_reminder_interval_days`.

### 3.4 `policies_policycategory`
`id PK`, `code varchar(20) UQ`, `name varchar(150) UQ`, `description text`, `is_active bool`.

### 3.5 `policies_policy`
| Cột | Kiểu | Ràng buộc | Ghi chú |
|---|---|---|---|
| id | bigint | PK | |
| code | varchar(20) | NN, UQ, CK `^POL-[0-9]{3,6}$` | Bất biến (BR-02.04) |
| category_id | bigint | FK PROTECT, NN | IX |
| owner_id | bigint | FK user PROTECT, NN | Người phụ trách |
| owner_department_id | bigint | FK PROTECT, NN | IX |
| applies_to_all | boolean | NN default false | Phạm vi toàn tổ chức |
| review_cycle_months | smallint | NN, CK `IN (3,6,12,24)` | |
| next_review_date | date | NULL (NULL khi chưa EFFECTIVE) | IX |
| last_reviewed_at | timestamptz | NULL | |
| status | varchar(20) | NN, CK `IN ('DRAFT','ACTIVE','WITHDRAWN','ARCHIVED')` | IX; chỉ Engine cập nhật |
| current_version_id | bigint | FK→policyversion PROTECT, NULL, UQ | Bản EFFECTIVE |
| created_by_id | bigint | FK user | |
| created_at, updated_at | timestamptz | NN | |

CK: `(status = 'ACTIVE') = (current_version_id IS NOT NULL)`.
M2M `policies_policy_scope_departments(policy_id, department_id)` UQ cặp.

### 3.6 `policies_policyversion`
| Cột | Kiểu | Ràng buộc | Ghi chú |
|---|---|---|---|
| id | bigint | PK | |
| policy_id | bigint | FK PROTECT, NN | IX |
| major, minor | smallint | NN, CK ≥ 0, `major ≥ 1` | UQ `(policy_id, major, minor)` |
| revision | smallint | NN default 0 | Tăng khi reopen |
| status | varchar(20) | NN, CK ∈ 13 trạng thái | IX `(policy_id, status)` |
| title | varchar(255) | NN | |
| purpose | text | NN | |
| scope_text | text | NN | Mô tả phạm vi áp dụng |
| content | text | NN, CK `length(content) <= 500000` | Markdown |
| classification | varchar(20) | NN, CK `IN ('PUBLIC','INTERNAL','CONFIDENTIAL')` | |
| change_type | varchar(10) | NN, CK `IN ('INITIAL','MINOR','MAJOR')` | |
| change_reason | text | NN (rỗng chỉ khi INITIAL) | |
| based_on_id | bigint | FK self, NULL | |
| review_result_id | bigint | FK reviews_policyreviewresult, NULL | Phiên bản sinh từ rà soát |
| content_hash | char(64) | NN, CK `^[0-9a-f]{64}$` | Cập nhật mỗi lần lưu nháp |
| reviewed_hash, approved_hash | char(64) | NULL, CK hex | |
| reviewed_at, approved_at, published_at, effective_at, superseded_at, withdrawn_at, archived_at, discarded_at | timestamptz | NULL | |
| approved_by_id | bigint | FK user, NULL | |
| effective_date | date | NULL | |
| superseded_by_id | bigint | FK self, NULL | |
| discarded_by_id / discard_reason | FK / text | NULL | |
| lock_version | integer | NN default 1 | Optimistic lock |
| created_by_id | bigint | FK user, NN | |
| created_at, updated_at | timestamptz | NN | |

Ràng buộc bổ sung:
- `uq_one_effective_per_policy`: UNIQUE `(policy_id)` WHERE `status = 'EFFECTIVE'`.
- `uq_one_in_progress_per_policy`: UNIQUE `(policy_id)` WHERE `status IN ('DRAFT','PENDING_REVIEW','REVISION_REQUIRED','REVIEWED','PENDING_APPROVAL','REJECTED','APPROVED','PUBLISHED')`.
- CK `status NOT IN ('APPROVED','PUBLISHED','EFFECTIVE','SUPERSEDED') OR (approved_hash IS NOT NULL AND approved_at IS NOT NULL)`.
- CK `status NOT IN ('PUBLISHED','EFFECTIVE','SUPERSEDED') OR effective_date IS NOT NULL`.
- Trigger `trg_policyversion_immutable` (BEFORE UPDATE):
  1. Nếu `OLD.status NOT IN ('DRAFT','REVISION_REQUIRED')` và bất kỳ cột nội dung `title, purpose, scope_text, content, classification, major, minor, policy_id, content_hash` thay đổi ⇒ `RAISE EXCEPTION`.
  2. Cột phê duyệt `approved_hash, approved_by_id, approved_at` chỉ được thay đổi khi `OLD.status = 'PENDING_APPROVAL' AND NEW.status = 'APPROVED'`; mọi trường hợp khác ⇒ `RAISE EXCEPTION`.
  3. `reviewed_hash` chỉ được đặt khi `OLD.status='PENDING_REVIEW' AND NEW.status='REVIEWED'`, và chỉ được xóa (về NULL) khi `NEW.status='DRAFT'` (T06b, T10).
  4. Tệp đính kèm: trigger trên `policies_policyattachment` chặn INSERT/DELETE khi phiên bản cha không ở `DRAFT`/`REVISION_REQUIRED`.
- Trigger `trg_policyversion_nodelete` (BEFORE DELETE) ⇒ `RAISE EXCEPTION`.

`policies_policyversioncontributor`: `id`, `version_id FK`, `user_id FK`, `first_edited_at`; UQ `(version_id, user_id)`.

### 3.7 Tệp
`policies_storedfile`: `id uuid PK`, `sha256 char(64) UQ`, `size bigint CK > 0 AND <= 10485760`, `content_type varchar(100) CK IN ('application/pdf','application/vnd.openxmlformats-officedocument.wordprocessingml.document')`, `storage_path varchar(255) UQ` (sinh từ uuid, ví dụ `ab/cd/<uuid>.bin`), `uploaded_by_id`, `uploaded_at`.
`policies_policyattachment`: `id`, `version_id FK`, `file_id FK storedfile PROTECT`, `original_name varchar(200)` (đã chuẩn hóa, chỉ để hiển thị/đặt tên khi tải), `added_by_id`, `added_at`; UQ `(version_id, file_id)`; giới hạn 5 tệp/phiên bản kiểm ở service.

### 3.8 Workflow
| Bảng | Cột chính | Ràng buộc |
|---|---|---|
| `workflow_workflowtransition` | id, policy_id, version_id, action varchar(40), from_status, to_status, actor_id, comment text, request_id uuid, occurred_at | IX `(version_id, occurred_at)`; trigger chặn UPDATE/DELETE |
| `workflow_reviewrequest` | id, version_id, round smallint, status, submitted_hash char(64), requested_by_id, created_at, closed_at | UQ `(version_id, round)`; UQ `(version_id)` WHERE `status='OPEN'`; CK status |
| `workflow_reviewassignment` | id, review_request_id, reviewer_id, status, decided_at | UQ `(review_request_id, reviewer_id)`; IX `(reviewer_id, status)` |
| `workflow_reviewcomment` | id, review_request_id, assignment_id NULL, author_id, section_ref varchar(100), body text CK length ≤ 4000, kind (`COMMENT`/`CHANGE_REQUEST`/`COMPLETION`), created_at | Trigger chặn UPDATE/DELETE |
| `workflow_approvalrequest` | id, version_id, approver_id, requested_by_id, requested_hash, status, created_at, closed_at | UQ `(version_id)` WHERE `status='PENDING'`; IX `(approver_id, status)` |
| `workflow_approvaldecision` | id, approval_request_id UQ, decision CK `IN ('APPROVED','REJECTED')`, content_hash, comment, decided_by_id, decided_at, signature char(64) | CK `decision <> 'REJECTED' OR length(trim(comment)) > 0`; trigger chặn UPDATE/DELETE |

### 3.9 Phân phối và xác nhận
| Bảng | Cột chính | Ràng buộc |
|---|---|---|
| `distribution_policypublication` | id, version_id UQ, published_by_id, published_at, effective_date, ack_due_date, note | CK `ack_due_date IS NULL OR ack_due_date >= effective_date` |
| `distribution_distributiontarget` | id, publication_id, target_type (`ALL`/`DEPARTMENT`/`ROLE`/`USER`), department_id NULL, group_id NULL, user_id NULL, added_by_id, added_at | CK đúng 1 FK khớp loại (ALL ⇒ cả 3 NULL) |
| `distribution_policyrecipient` | id, version_id, user_id, first_target_id, status (`PENDING`/`ACKNOWLEDGED`/`CANCELLED`), assigned_at, last_reminded_at, reminder_count | UQ `(version_id, user_id)`; IX `(user_id, status)` |
| `distribution_acknowledgement` | id, recipient_id UQ, version_id, user_id, acknowledged_at, content_hash, ip_address inet | UQ `(version_id, user_id)`; trigger chặn UPDATE/DELETE |

### 3.10 Rà soát và thu hồi
| Bảng | Cột chính | Ràng buộc |
|---|---|---|
| `reviews_policyreviewtask` | id, policy_id, version_id (bản EFFECTIVE lúc giao), assigned_to_id, assigned_by_id, due_date, status, note, created_at, closed_at, cancel_reason | UQ `(policy_id)` WHERE `status='OPEN'`; IX `(assigned_to_id, status)`, `(due_date)` |
| `reviews_policyreviewresult` | id, task_id UQ, outcome CK `IN ('NO_CHANGE','UPDATE_REQUIRED','WITHDRAW_RECOMMENDED')`, comments text NN, reviewed_by_id, reviewed_at | Trigger chặn UPDATE/DELETE |
| `reviews_policywithdrawal` | id, policy_id, version_id, decision_number varchar(50) NN, decision_date date NN, reason text NN, withdrawn_by_id, withdrawn_at | UQ `(version_id)` |

### 3.11 Thông báo
`notifications_notification`: id, recipient_id, kind varchar(40), title varchar(200), body text, link_path varchar(300) (CK bắt đầu bằng `/`, không chứa `//` – chỉ đường dẫn nội bộ), is_read, read_at, created_at, emailed_at NULL, email_error varchar(200) NULL. IX `(recipient_id, is_read, created_at DESC)`.

### 3.12 Toàn vẹn
`integrity_integritycheckrun`: id, triggered_by_id NULL (SYSTEM), scope (`ALL`/`VERSION`), started_at, finished_at, checked_versions, checked_files, mismatch_count. `integrity_integrityfinding`: id, run_id, version_id NULL, stored_file_id NULL, finding_type (`CONTENT_HASH`/`REVIEWED_HASH`/`APPROVED_HASH`/`APPROVAL_SIGNATURE`/`FILE_HASH`/`FILE_MISSING`), expected, actual, detected_at.

### 3.13 Nhật ký kiểm toán
`audit_auditlog` – append-only:
| Cột | Kiểu | Ràng buộc | Ghi chú |
|---|---|---|---|
| id | bigint | PK | |
| event_id | uuid | NN, UQ | |
| sequence | bigint | NN, UQ | Liên tục, cấp trong advisory lock |
| timestamp | timestamptz | NN, IX | |
| actor_id | bigint | NULL, IX (không FK để log tồn tại độc lập) | |
| actor_username | varchar(150) | NULL | Snapshot |
| category | varchar(20) | NN, CK ∈ `AUTH, ACCESS, ADMIN, POLICY, WORKFLOW, DISTRIBUTION, REVIEW, INTEGRITY, SYSTEM` | IX |
| action | varchar(50) | NN, IX | VD `VERSION_APPROVED` |
| resource_type | varchar(50) | NULL | IX `(resource_type, resource_id)` |
| resource_id | varchar(64) | NULL | |
| policy_version_id | bigint | NULL, IX | |
| result | varchar(10) | NN, CK `IN ('SUCCESS','FAILURE','DENIED')` | |
| ip_address | inet | NULL | |
| user_agent | varchar(200) | NULL | Rút gọn |
| request_id | uuid | NULL | |
| before_state, after_state | varchar(30) | NULL | |
| changes | jsonb | NN default `{}` | Đã redact |
| failure_reason | varchar(500) | NULL | |
| prev_hash | char(64) | NN | Bản ghi đầu: 64 số `0` |
| entry_hash | char(64) | NN, UQ | `SHA256(prev_hash ‖ canonical(entry))` |
| hmac_key_id | varchar(8) | NN default `v1` | Phiên bản khóa (hỗ trợ xoay khóa, ADR-018) |
| hmac | char(64) | NN | `HMAC-SHA256(AUDIT_HMAC_KEY, "v1\|" ‖ entry_hash)` |

Trigger `trg_auditlog_append_only` BEFORE UPDATE OR DELETE ⇒ `RAISE EXCEPTION`. Model Django: `save()` từ chối khi `pk` đã có; `delete()` ném lỗi; `Meta.default_permissions = ('view',)`.
`audit_auditcheckpoint`: id, sequence, entry_hash, created_at, export_path – checkpoint định kỳ xuất ra file ngoài (volume backup) để phát hiện xóa phần đuôi.

## 4. Quy tắc lưu trữ và xóa dữ liệu

| Dữ liệu | Lưu giữ | Cơ chế xóa |
|---|---|---|
| Chính sách, phiên bản, tệp, workflow, phân phối, xác nhận, rà soát, thu hồi | Vĩnh viễn trong vòng đời hệ thống | Không xóa (PROTECT + trigger) |
| Tài khoản | Vĩnh viễn (vô hiệu hóa) | Không xóa nếu có hoạt động |
| Audit log | ≥ 3 năm (A-10); khuyến nghị vĩnh viễn | Không có chức năng xóa; lưu trữ ngoài là thủ tục vận hành có biên bản |
| Thông báo | 180 ngày | Command `purge_notifications` (ghi audit `SYSTEM`) |
| django-axes access attempts/logs | 90 ngày | Command của axes, lập lịch |
| Session hết hạn | — | `clearsessions` hằng ngày |
| Tệp tạm / tệp upload bị từ chối | Không lưu | Xóa ngay trong request |

## 5. Phân quyền ở cấp DBMS (production)

- Role `isplm_migrator` (sở hữu schema, chạy migration).
- Role `isplm_app` (ứng dụng): `SELECT, INSERT, UPDATE, DELETE` trên bảng nghiệp vụ; trên `audit_auditlog` và các bảng bất biến chỉ `SELECT, INSERT`; **không** `TRUNCATE`, không sở hữu bảng ⇒ không tắt được trigger.
- Môi trường dev/test dùng 1 role cho đơn giản (ghi rõ là khác biệt có chủ đích). Test dùng `TransactionTestCase` (flush bằng TRUNCATE) vẫn chạy được vì trigger chặn DELETE không ảnh hưởng TRUNCATE; production chặn TRUNCATE bằng phân quyền.
- Giới hạn còn lại: superuser PostgreSQL vượt qua mọi biện pháp trên ⇒ chỉ phát hiện được nhờ hash chain + HMAC + checkpoint ngoài.

## 6. Index phục vụ báo cáo/dashboard

`policies_policy(status)`, `(next_review_date) WHERE status='ACTIVE'`, `policies_policyversion(status)`, `distribution_policyrecipient(version_id, status)`, `audit_auditlog(timestamp)`, `(category, timestamp)`. Full-text: index GIN trên `to_tsvector('simple', title || ' ' || content)` của `policyversion` (cấu hình `simple` vì PostgreSQL không có từ điển tiếng Việt sẵn – hạn chế được ghi nhận).
