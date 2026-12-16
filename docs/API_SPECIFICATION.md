# API_SPECIFICATION – Đặc tả API

Cập nhật: 2026-12-16 · Phase 1 (T1.07) · Trạng thái: **Thiết kế v1 – chưa triển khai**

## 1. Phạm vi (ADR-005)

Hệ thống chủ yếu render phía server. API JSON chỉ dùng cho: dữ liệu biểu đồ dashboard, bộ đếm thông báo, xem trước Markdown, kiểm tra sức khỏe. **Không** có API thực hiện chuyển trạng thái workflow – mọi hành động nghiệp vụ đi qua form POST có CSRF ⇒ giảm bề mặt tấn công. Có thể mở rộng sau, khi đó mọi endpoint ghi phải gọi cùng service/Workflow Engine.

## 2. Quy ước chung

| Hạng mục | Quy định |
|---|---|
| Tiền tố | `/api/v1/` |
| Xác thực | DRF `SessionAuthentication` (cookie session); không có token API |
| CSRF | Bắt buộc cho phương thức không an toàn (header `X-CSRFToken`) |
| Phân quyền | `DEFAULT_PERMISSION_CLASSES = [IsAuthenticated, HasDeclaredPermission]` – mỗi view khai báo `required_permission`; thiếu ⇒ từ chối (deny by default) |
| Phạm vi dữ liệu | Số liệu tính qua `selectors` theo người dùng (RBAC_MATRIX §4, Dashboard) |
| Renderer | Chỉ `JSONRenderer` (tắt Browsable API ở prod) |
| Throttle | `UserRateThrottle` 120/phút; `/preview` 30/phút |
| Định dạng thời gian | ISO 8601 có múi giờ; ngày `YYYY-MM-DD` |
| Phân trang | Không cần (dữ liệu tổng hợp) |
| Cache | `Cache-Control: no-store` |

**Lỗi** (mọi endpoint):
```json
{"error": {"code": "PERMISSION_DENIED", "message": "Bạn không có quyền thực hiện thao tác này.", "request_id": "6f1c…"}}
```
| HTTP | code |
|---|---|
| 400 | `VALIDATION_ERROR` |
| 401/403 | `NOT_AUTHENTICATED` / `PERMISSION_DENIED` (ghi audit `ACCESS_DENIED`) |
| 404 | `NOT_FOUND` |
| 429 | `THROTTLED` |
| 500 | `INTERNAL_ERROR` (không lộ chi tiết) |

## 3. Endpoint

### 3.1 `GET /healthz`
Không yêu cầu đăng nhập; không có tiền tố API. Kiểm tra kết nối CSDL bằng `SELECT 1`.
- 200 `{"status": "ok"}` · 503 `{"status": "unavailable"}`. Không trả phiên bản phần mềm, tên host hay chi tiết lỗi.

### 3.2 `GET /api/v1/dashboard/summary`
Quyền: `reports.view_dashboard`. Phạm vi theo vai trò.
```json
{
  "scope": "ORGANIZATION",
  "generated_at": "2026-12-16T08:00:00+07:00",
  "counts": {
    "total": 0, "effective": 0, "draft": 0, "pending_review": 0,
    "pending_approval": 0, "review_due_soon": 0, "review_overdue": 0, "withdrawn": 0
  }
}
```
`scope` ∈ `ORGANIZATION` (APP, AUD), `OWNED` (AUT: chính sách mình tạo/phụ trách), `ASSIGNED` (REV), `ACCOUNTS` (ADM: chỉ số liệu tài khoản, không có `counts` chính sách). Định nghĩa đếm:
- `total`: chính sách có `status ≠ ARCHIVED`; `effective`: `status = ACTIVE`;
- `draft`: phiên bản ở `DRAFT` hoặc `REVISION_REQUIRED`; `pending_review`: phiên bản `PENDING_REVIEW`; `pending_approval`: `PENDING_APPROVAL`;
- `review_due_soon`: `ACTIVE` và `today ≤ next_review_date ≤ today + review_due_soon_days`; `review_overdue`: `ACTIVE` và `next_review_date < today`; `withdrawn`: `status = WITHDRAWN`.

### 3.3 `GET /api/v1/dashboard/charts/<chart>`
Quyền: `reports.view_dashboard`. `chart` ∈ whitelist:

| chart | Tham số | Dữ liệu |
|---|---|---|
| `by-category` | — | `{"labels": [...], "series": [{"name": "Đang hiệu lực", "data": [...]}, {"name": "Khác", "data": [...]}]}` |
| `by-department` | — | như trên, theo phòng ban phụ trách |
| `ack-rate` | `limit` (1–50, mặc định 10) | `{"items": [{"policy_code": "POL-002", "version": "2.0", "recipients": 0, "acknowledged": 0, "rate": 0.0}]}` – chỉ phiên bản EFFECTIVE |
| `activity` | `days` (7–90, mặc định 30) | `{"labels": ["2026-11-17", …], "series": [{"name": "Sự kiện nghiệp vụ", "data": [...]}]}` – đếm audit log category ∉ {AUTH, ACCESS} |

Giá trị ngoài whitelist/khoảng ⇒ 400. `rate = acknowledged / recipients` (0 khi `recipients = 0`), làm tròn 4 chữ số.

### 3.4 `GET /api/v1/notifications/unread-count`
Quyền: đăng nhập. `{"unread": 3}` – chỉ thông báo của `request.user`.

### 3.5 `POST /api/v1/markdown/preview`
Quyền: `policies.change_policyversion`. Body `{"content": "..."}` (≤ 500.000 ký tự).
Phản hồi `{"html": "<p>…</p>"}` – HTML đã qua renderer + nh3 (giống hệt khi hiển thị chính thức). Không lưu gì, không ghi audit. Frontend chèn vào vùng xem trước bằng cách gán HTML đã sanitize phía server (không dùng `eval`, không chèn script).

## 4. Endpoint form (không phải API, liệt kê để đầy đủ)

Các hành động nghiệp vụ là `POST` form-encoded đến URL ở UI_DESIGN §2, mẫu chung `POST /versions/<id>/actions/<action>/` với `action` ∈ {`submit-review`, `recall-review`, `reopen`, `submit-approval`, `discard`, `cancel-approved`, `publish`, `withdraw`, `archive`, `new-version`} và `POST /workflow/reviews/<assignment_id>/<request-revision|complete|comment>/`, `POST /workflow/approvals/<request_id>/<approve|reject>/`. Đáp ứng: 302 + Django message; lỗi validate: 200 với form lỗi; lỗi workflow: 302 về trang chi tiết + message lỗi theo mã (WORKFLOW_DESIGN §8); thiếu quyền: 403; ngoài phạm vi: 404.

Tải tệp: `GET /attachments/<attachment_id>/download/` (kiểm quyền xem phiên bản, kiểm SHA-256, `Content-Disposition: attachment`).
Xuất: `GET /audit/export.csv?…`, `GET /reports/<report>/export.<csv|pdf>?…` (kiểm quyền xuất, giới hạn khoảng thời gian ≤ 366 ngày, ghi audit `AUDIT_EXPORTED`/`REPORT_EXPORTED`).
