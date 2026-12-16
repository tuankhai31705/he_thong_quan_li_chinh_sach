# WORKFLOW_DESIGN – Thiết kế Workflow Engine

Cập nhật: 2026-12-16 · Phase 1 (T1.01) · Trạng thái: **Thiết kế v1 – chưa triển khai**

## 1. Các máy trạng thái (không gộp một trường status)

| Thực thể | Trường | Tập trạng thái |
|---|---|---|
| Chính sách (`Policy`) | `status` | `DRAFT` (chưa từng có hiệu lực) · `ACTIVE` (có 1 phiên bản EFFECTIVE) · `WITHDRAWN` · `ARCHIVED` |
| Phiên bản (`PolicyVersion`) | `status` | `DRAFT` · `PENDING_REVIEW` · `REVISION_REQUIRED` · `REVIEWED` · `PENDING_APPROVAL` · `REJECTED` · `APPROVED` · `PUBLISHED` · `EFFECTIVE` · `SUPERSEDED` · `WITHDRAWN` · `ARCHIVED` · `DISCARDED` |
| Yêu cầu thẩm định (`ReviewRequest`, 1 lượt) | `status` | `OPEN` · `CHANGES_REQUESTED` · `COMPLETED` · `CANCELLED` |
| Phân công thẩm định (`ReviewAssignment`, 1 người/lượt) | `status` | `PENDING` · `COMPLETED` · `CHANGES_REQUESTED` · `CANCELLED` |
| Yêu cầu phê duyệt (`ApprovalRequest`) | `status` | `PENDING` · `APPROVED` · `REJECTED` · `CANCELLED` |
| Nhiệm vụ rà soát định kỳ (`PolicyReviewTask`) | `status` | `OPEN` · `COMPLETED` · `CANCELLED` (quá hạn = `OPEN` và `due_date < hôm nay`, suy ra, không lưu) |
| Người nhận phân phối (`PolicyRecipient`) | `status` | `PENDING` · `ACKNOWLEDGED` · `CANCELLED` (phiên bản bị thay thế/thu hồi trước khi xác nhận) |

`DISCARDED` (bổ sung so với danh sách gợi ý): bản nháp/bản bị từ chối bị hủy bỏ – không xóa dữ liệu, chỉ đóng.

## 2. FSM phiên bản chính sách

```mermaid
stateDiagram-v2
  [*] --> DRAFT: T01 create / T16 new_version
  DRAFT --> DRAFT: T02 save_draft
  DRAFT --> PENDING_REVIEW: T03 submit_review
  REVISION_REQUIRED --> REVISION_REQUIRED: T02 save_draft
  REVISION_REQUIRED --> PENDING_REVIEW: T03 submit_review
  PENDING_REVIEW --> REVISION_REQUIRED: T04 request_revision
  PENDING_REVIEW --> PENDING_REVIEW: T05 complete_review (chưa đủ)
  PENDING_REVIEW --> REVIEWED: T05 complete_review (người cuối)
  PENDING_REVIEW --> DRAFT: T06 recall_review
  REVIEWED --> PENDING_APPROVAL: T07 submit_approval
  REVIEWED --> DRAFT: T06b reopen_reviewed
  PENDING_APPROVAL --> APPROVED: T08 approve
  PENDING_APPROVAL --> REJECTED: T09 reject
  REJECTED --> DRAFT: T10 reopen
  APPROVED --> PUBLISHED: T11 publish (ngày hiệu lực tương lai)
  APPROVED --> EFFECTIVE: T11 publish (hiệu lực hôm nay)
  PUBLISHED --> EFFECTIVE: T12 activate (SYSTEM)
  EFFECTIVE --> SUPERSEDED: T13 supersede (tự động khi bản mới EFFECTIVE)
  EFFECTIVE --> WITHDRAWN: T14 withdraw
  PUBLISHED --> WITHDRAWN: T14 withdraw
  SUPERSEDED --> ARCHIVED: T15 archive
  WITHDRAWN --> ARCHIVED: T15 archive
  DRAFT --> DISCARDED: T17 discard
  REVISION_REQUIRED --> DISCARDED: T17 discard
  REJECTED --> DISCARDED: T17 discard
  APPROVED --> DISCARDED: T18 cancel_approved
  ARCHIVED --> [*]
  DISCARDED --> [*]
```

**Trạng thái "đang xây dựng"** (in-progress): `DRAFT, PENDING_REVIEW, REVISION_REQUIRED, REVIEWED, PENDING_APPROVAL, REJECTED, APPROVED, PUBLISHED`. Mỗi chính sách có **tối đa 1** phiên bản in-progress và **tối đa 1** phiên bản `EFFECTIVE` (unique partial index – xem DATABASE_DESIGN).

**Nội dung bất biến:** chỉ ở `DRAFT` và `REVISION_REQUIRED` mới sửa được các trường nội dung và tệp đính kèm. Bảo vệ 3 lớp: (1) service kiểm trạng thái, (2) form không cho sửa, (3) trigger DB chặn UPDATE cột nội dung khi `OLD.status` không thuộc 2 trạng thái này.

## 3. FSM chính sách

```mermaid
stateDiagram-v2
  [*] --> DRAFT: tạo chính sách
  DRAFT --> ACTIVE: phiên bản đầu tiên EFFECTIVE
  ACTIVE --> ACTIVE: bản mới thay thế bản cũ
  ACTIVE --> WITHDRAWN: thu hồi
  DRAFT --> WITHDRAWN: thu hồi bản PUBLISHED chưa hiệu lực
  WITHDRAWN --> ARCHIVED: lưu trữ
```

`Policy.status` và `Policy.current_version_id` **chỉ** được Workflow Engine cập nhật, trong cùng transaction với chuyển trạng thái phiên bản.

## 4. Khái niệm dùng trong điều kiện

- **Tác giả phiên bản** `authors(v)` = `v.created_by` ∪ mọi người đã lưu nội dung `v` (bảng `PolicyVersionContributor`).
- **Người thẩm định của phiên bản** `reviewers(v)` = mọi người dùng có `ReviewAssignment` thuộc `v` (mọi lượt).
- `H(v)` = SHA-256 trên biểu diễn chuẩn hóa nội dung `v` (tính lại từ dữ liệu, không đọc giá trị lưu sẵn).
- `today` = ngày hiện tại theo `Asia/Ho_Chi_Minh`.

## 5. State Transition Matrix – phiên bản

Quyền ghi theo codename (xem RBAC_MATRIX). Mọi lần bị từ chối: ném `WorkflowError` có mã, rollback, ghi audit `result=DENIED` với `failure_reason` (ghi audit ở transaction riêng để không bị rollback).

| ID | Nguồn | Hành động | Người được phép (quyền + điều kiện đối tượng) | Điều kiện nghiệp vụ (guards) | Đích | Thay đổi dữ liệu | Sự kiện audit | Thông báo | Từ chối khi |
|---|---|---|---|---|---|---|---|---|---|
| T01 | — | `create_policy` | `policies.add_policy` | Mã chính sách duy nhất, hợp lệ; trường bắt buộc | Policy `DRAFT`, Version 1.0 `DRAFT` | Tạo Policy, Version (rev 0), contributor = actor; tính `content_hash` | `POLICY_CREATED`, `VERSION_CREATED` | — | Trùng mã; thiếu quyền |
| T02 | DRAFT, REVISION_REQUIRED | `save_draft` | `policies.change_policyversion` **và** actor ∈ {`v.created_by`, `policy.owner`} | `lock_version` gửi lên = giá trị DB (optimistic lock); tệp hợp lệ | (giữ nguyên) | Cập nhật nội dung, `lock_version += 1`, `content_hash = H(v)`, thêm contributor | `VERSION_UPDATED` (changes: tên trường, không chứa toàn bộ nội dung) | — | Trạng thái khác; xung đột phiên bản (`STALE_LOCK`); không phải tác giả/owner |
| T03 | DRAFT, REVISION_REQUIRED | `submit_review` | `workflow.submit_for_review` **và** actor ∈ authors(v) ∪ {owner} | ≥1 reviewer; mỗi reviewer có quyền `workflow.perform_review`, đang hoạt động, ∉ authors(v); trường bắt buộc đầy đủ; không có ReviewRequest `OPEN` | PENDING_REVIEW | Tạo ReviewRequest(round=n+1, `OPEN`, `submitted_hash = H(v)`) + ReviewAssignment `PENDING` cho từng reviewer | `REVIEW_SUBMITTED` | Reviewer: "Có yêu cầu thẩm định" | Reviewer là tác giả (`SOD_VIOLATION`); thiếu reviewer |
| T04 | PENDING_REVIEW | `request_revision` | `workflow.perform_review` **và** actor có assignment `PENDING` trong lượt `OPEN` | Lý do không rỗng (≤ 4000 ký tự) | REVISION_REQUIRED | Assignment → `CHANGES_REQUESTED` + comment; các assignment `PENDING` khác → `CANCELLED`; ReviewRequest → `CHANGES_REQUESTED`, `closed_at` | `REVIEW_CHANGES_REQUESTED` | Tác giả + owner | Không phải reviewer được giao; assignment đã xử lý (idempotent: `ALREADY_PROCESSED`) |
| T05 | PENDING_REVIEW | `complete_review` | như T04 | `H(v) == request.submitted_hash` (nếu khác ⇒ `INTEGRITY_MISMATCH`) | PENDING_REVIEW, hoặc REVIEWED nếu là assignment `PENDING` cuối cùng | Assignment → `COMPLETED` (+ nhận xét tùy chọn). Nếu hết `PENDING`: ReviewRequest → `COMPLETED`; `v.reviewed_hash = H(v)`, `v.reviewed_at` | `REVIEW_COMPLETED`; `VERSION_REVIEWED` khi đủ | Khi đủ: tác giả + owner | Như T04; hash lệch |
| T06 | PENDING_REVIEW | `recall_review` | actor ∈ authors(v) ∪ {owner}, quyền `workflow.submit_for_review` | Chưa có assignment `COMPLETED`/`CHANGES_REQUESTED` trong lượt | DRAFT | ReviewRequest → `CANCELLED`; assignment `PENDING` → `CANCELLED` | `REVIEW_RECALLED` | Reviewer | Đã có reviewer xử lý |
| T06b | REVIEWED | `reopen_reviewed` | như T06 | Lý do bắt buộc | DRAFT | `reviewed_hash = NULL`, `revision += 1` | `VERSION_REOPENED` | — | — |
| T07 | REVIEWED | `submit_approval` | `workflow.submit_for_approval` **và** actor ∈ authors(v) ∪ {owner} | Approver có quyền `workflow.approve_version`, hoạt động, ∉ authors(v) ∪ reviewers(v); `H(v) == v.reviewed_hash`; không có ApprovalRequest `PENDING` | PENDING_APPROVAL | Tạo ApprovalRequest(`PENDING`, `requested_hash = H(v)`, approver) | `APPROVAL_SUBMITTED` | Approver | SoD; hash lệch |
| T08 | PENDING_APPROVAL | `approve` | `workflow.approve_version` **và** actor = `request.approver` | actor ∉ authors(v) ∪ reviewers(v) (kiểm lại lúc thực hiện); `H(v) == v.reviewed_hash == request.requested_hash` | APPROVED | ApprovalDecision(`APPROVED`, `content_hash`, `decided_at`, comment, `signature = HMAC(K, version_id‖hash‖approver_id‖decided_at)`); request → `APPROVED`; `v.approved_hash`, `v.approved_at`, `v.approved_by` | `VERSION_APPROVED` | Tác giả, owner, người có quyền publish | Tự phê duyệt (`SOD_VIOLATION`); không phải approver được giao; hash lệch (`INTEGRITY_MISMATCH`); đã quyết định (`ALREADY_PROCESSED`) |
| T09 | PENDING_APPROVAL | `reject` | như T08 | Lý do bắt buộc | REJECTED | ApprovalDecision(`REJECTED`, lý do, hash, signature); request → `REJECTED` | `VERSION_REJECTED` | Tác giả, owner | như T08 |
| T10 | REJECTED | `reopen` | actor ∈ authors(v) ∪ {owner}, `policies.change_policyversion` | — | DRAFT | `revision += 1`; xóa `reviewed_hash`; lịch sử lượt cũ giữ nguyên | `VERSION_REOPENED` | — | — |
| T11 | APPROVED | `publish` | `workflow.publish_version` **và** actor ∉ authors(v) | `H(v) == v.approved_hash`; chữ ký HMAC của ApprovalDecision hợp lệ; `effective_date ≥ today`; ≥1 đối tượng phân phối (hoặc phạm vi toàn tổ chức) | PUBLISHED nếu `effective_date > today`; nếu `= today` thực hiện tiếp T12 trong cùng transaction | Tạo PolicyPublication(effective_date, ack_due_date, người ban hành); `v.published_at`; tạo PolicyRecipient cho từng người nhận (khử trùng lặp) | `VERSION_PUBLISHED`, `DISTRIBUTION_CREATED` | Người nhận (khi EFFECTIVE) | Chưa APPROVED (`INVALID_TRANSITION`); hash/chữ ký lệch (`INTEGRITY_MISMATCH`); tác giả tự ban hành |
| T12 | PUBLISHED | `activate` | SYSTEM (command `run_effective_transitions`) hoặc nội bộ từ T11 | `effective_date ≤ today`; khóa Policy | EFFECTIVE | `v.effective_at`; nếu có bản EFFECTIVE cũ ⇒ T13; `policy.current_version = v`, `policy.status = ACTIVE`; `policy.next_review_date = effective_date + review_cycle` | `VERSION_EFFECTIVE` | Người nhận: "Chính sách mới cần xác nhận" | — (idempotent: đã EFFECTIVE thì bỏ qua) |
| T13 | EFFECTIVE | `supersede` | Chỉ nội bộ từ T12 | — | SUPERSEDED | `superseded_at`, `superseded_by = v_new`; PolicyRecipient `PENDING` của bản cũ → `CANCELLED` | `VERSION_SUPERSEDED` | — | Không gọi trực tiếp từ UI |
| T14 | EFFECTIVE, PUBLISHED | `withdraw` | `workflow.withdraw_policy` **và** actor ∉ authors(v) | Lý do + số/ngày quyết định bắt buộc | WITHDRAWN | `withdrawn_at/by/reason`; `policy.status = WITHDRAWN`, `current_version = NULL`; phiên bản in-progress khác → DISCARDED; ReviewTask `OPEN` → `CANCELLED`; recipient `PENDING` → `CANCELLED` | `POLICY_WITHDRAWN` | Người nhận bản đang hiệu lực, owner | Thiếu quyền (`PERMISSION_DENIED`) |
| T15 | SUPERSEDED, WITHDRAWN | `archive` | `workflow.archive_policy` hoặc SYSTEM | — | ARCHIVED | `archived_at`; nếu policy WITHDRAWN và không còn bản nào khác ngoài ARCHIVED/DISCARDED ⇒ `policy.status = ARCHIVED` | `VERSION_ARCHIVED` | — | — |
| T16 | (policy ACTIVE/DRAFT, không có in-progress) | `new_version` | `policies.add_policyversion` | Lý do thay đổi bắt buộc; loại `MINOR`/`MAJOR`; nguồn = bản EFFECTIVE hiện hành (hoặc bản mới nhất) | Version mới `DRAFT` | Sao chép nội dung + metadata tệp (tham chiếu cùng blob, hash giữ nguyên); `version_number` mới; `based_on = nguồn`; bản EFFECTIVE **giữ nguyên** | `VERSION_CREATED` | — | Đã có in-progress (`IN_PROGRESS_EXISTS`); policy WITHDRAWN/ARCHIVED |
| T17 | DRAFT, REVISION_REQUIRED, REJECTED | `discard` | actor ∈ authors(v) ∪ {owner} | Lý do bắt buộc | DISCARDED | `discarded_at/by/reason` | `VERSION_DISCARDED` | — | — |
| T18 | APPROVED | `cancel_approved` | `workflow.publish_version` | Lý do bắt buộc | DISCARDED | như T17 | `VERSION_DISCARDED` | Tác giả, approver | — |

**Cộng chu kỳ rà soát:** `next_review_date = add_months(ngày gốc, review_cycle_months)`; nếu ngày không tồn tại trong tháng đích thì lấy ngày cuối tháng (31/01 + 3 tháng = 30/04). Ngày gốc: `effective_date` (T12) hoặc ngày ghi kết quả `NO_CHANGE`.

**Đánh số phiên bản (A-08):** bản đầu `1.0`; `MINOR` ⇒ `x.(y+1)`; `MAJOR` ⇒ `(x+1).0`, tính từ `max(version)` của chính sách (gồm cả DISCARDED để không tái sử dụng số). Duy nhất `(policy_id, major, minor)`.

## 6. Các máy trạng thái phụ

**ReviewRequest:** `OPEN → COMPLETED` (T05 cuối) · `OPEN → CHANGES_REQUESTED` (T04) · `OPEN → CANCELLED` (T06, T14). Tối đa 1 `OPEN`/phiên bản (partial unique).

**ApprovalRequest:** `PENDING → APPROVED` (T08) · `PENDING → REJECTED` (T09) · `PENDING → CANCELLED` (T14 thu hồi chính sách khi đang chờ). Tối đa 1 `PENDING`/phiên bản; mỗi request tối đa 1 ApprovalDecision (unique FK).

**PolicyReviewTask (rà soát định kỳ):**

| Nguồn | Hành động | Ai | Điều kiện | Đích | Hệ quả |
|---|---|---|---|---|---|
| — | `assign_review_task` | `reviews.add_policyreviewtask` (owner/approver) | Policy `ACTIVE`; không có task `OPEN`; assignee có quyền AUT hoặc REV | OPEN | audit `REVIEW_TASK_ASSIGNED`, thông báo assignee |
| OPEN | `record_result(NO_CHANGE)` | assignee | Nhận xét bắt buộc | COMPLETED | Tạo PolicyReviewResult; `policy.last_reviewed_at`; `next_review_date = today + cycle`; audit `PERIODIC_REVIEW_COMPLETED` |
| OPEN | `record_result(UPDATE_REQUIRED)` | assignee | — | COMPLETED | Như trên nhưng **không** dời `next_review_date`; nút tạo phiên bản mới (T16) với `review_result` liên kết; khi bản mới EFFECTIVE ⇒ `next_review_date` tính lại (T12) |
| OPEN | `record_result(WITHDRAW_RECOMMENDED)` | assignee | — | COMPLETED | Thông báo người có quyền `withdraw_policy`; thu hồi vẫn phải qua T14 |
| OPEN | `cancel` | người giao / SYSTEM (T14) | Lý do | CANCELLED | audit |

**PolicyRecipient / Acknowledgement:** `PENDING → ACKNOWLEDGED` khi chính người nhận (lấy từ `request.user`) bấm xác nhận trên phiên bản `EFFECTIVE`; tạo `Acknowledgement(user, version, acknowledged_at, content_hash, ip)` – unique `(user, version)`, không sửa/xóa. `PENDING → CANCELLED` khi T13/T14. Xác nhận bản cũ không được chuyển sang bản mới (bản mới tạo recipient mới, `PENDING`).

## 7. Quy tắc thực thi chung của Engine

```python
# apps/workflow/engine.py (phác thảo giao diện, triển khai ở Phase 5)
def perform_transition(*, version_id: int, action: str, actor: User,
                       request_meta: RequestMeta, **payload) -> PolicyVersion:
    with transaction.atomic():
        policy = Policy.objects.select_for_update().get(versions__id=version_id)  # khóa Policy trước
        version = PolicyVersion.objects.select_for_update().get(pk=version_id)    # rồi Version
        spec = TRANSITIONS.get((version.status, action))
        if spec is None: raise InvalidTransition(...)
        spec.check_permission(actor, version)     # RBAC + object-level
        spec.check_sod(actor, version, payload)   # SoD theo phiên bản
        spec.check_guards(version, payload)       # hash, ngày, lý do...
        result = spec.apply(version, actor, payload)
        WorkflowTransition.objects.create(...)    # lịch sử chuyển trạng thái
        audit.record_event(...)                   # cùng transaction
        notifications.enqueue(...)                # cùng transaction (bản ghi in-app); email gửi sau commit
    return result
# Từ chối: bắt WorkflowError bên ngoài atomic → audit.record_event(result=DENIED) trong transaction riêng.
```

1. **Thứ tự khóa cố định** Policy → Version → các request ⇒ tránh deadlock.
2. **Kiểm tra lại sau khi khóa**: mọi guard đọc dữ liệu đã khóa, nên 2 yêu cầu đồng thời: yêu cầu thứ hai thấy trạng thái mới và nhận `INVALID_TRANSITION`/`ALREADY_PROCESSED`.
3. **Lưới an toàn ở DB**: unique partial index (1 EFFECTIVE, 1 in-progress, 1 review OPEN, 1 approval PENDING), unique `(user, version)` cho xác nhận ⇒ dù có lỗi logic cũng không tạo trạng thái xung đột; `IntegrityError` được chuyển thành `WorkflowError(CONFLICT)`.
4. **Chống gửi lặp**: form POST kèm `lock_version`/`expected_status`; redirect-after-POST; nút bị vô hiệu hóa sau khi bấm (chỉ là UX, không phải biện pháp an toàn).
5. **Email** gửi qua `transaction.on_commit` ⇒ không gửi khi transaction rollback; lỗi email không làm hỏng nghiệp vụ (ghi log `NOTIFICATION_FAILED`).
6. **Không có API/form nào nhận trường `status`.** View chỉ gửi `action`.
7. **SYSTEM actor**: người dùng kỹ thuật `system` (không đăng nhập được, `is_active=False` cho đăng nhập, không mật khẩu sử dụng được) dùng cho T12, T15 tự động, nhắc hạn.

## 8. Mã lỗi Workflow

`INVALID_TRANSITION`, `PERMISSION_DENIED`, `SOD_VIOLATION`, `INTEGRITY_MISMATCH`, `STALE_LOCK`, `ALREADY_PROCESSED`, `IN_PROGRESS_EXISTS`, `VALIDATION_ERROR`, `CONFLICT`. Mỗi mã có thông điệp tiếng Việt hiển thị cho người dùng, không lộ chi tiết nội bộ.

## 9. Sequence – phê duyệt (T08)

```mermaid
sequenceDiagram
  actor A as Approver
  participant V as ApprovalView
  participant E as WorkflowEngine
  participant DB as PostgreSQL
  participant AU as AuditService
  A->>V: POST /versions/{id}/approve (csrf, comment)
  V->>E: perform_transition(id, "approve", user)
  E->>DB: BEGIN; SELECT policy, version FOR UPDATE
  E->>E: tra bảng (PENDING_APPROVAL, approve)
  E->>E: kiểm quyền + actor = approver + SoD
  E->>E: tính H(v), so với reviewed_hash, requested_hash
  alt hợp lệ
    E->>DB: INSERT ApprovalDecision(hash, HMAC); UPDATE version, request
    E->>AU: record_event(VERSION_APPROVED) (cùng transaction)
    E->>DB: COMMIT
    V-->>A: 302 + "Đã phê duyệt phiên bản x.y"
  else vi phạm
    E->>DB: ROLLBACK
    V->>AU: record_event(result=DENIED, reason) (transaction riêng)
    V-->>A: 403/409 + thông báo lỗi
  end
```
