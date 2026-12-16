# SECURITY_DESIGN – Thiết kế an toàn thông tin

Cập nhật: 2026-12-16 · Phase 1 (T1.05) · Trạng thái: **Thiết kế v1 – chưa triển khai**. Liên quan: THREAT_MODEL, RBAC_MATRIX, WORKFLOW_DESIGN.

## 1. Xác thực và phiên

| Hạng mục | Thiết kế |
|---|---|
| Băm mật khẩu | `PASSWORD_HASHERS = [Argon2PasswordHasher, PBKDF2PasswordHasher]` (PBKDF2 chỉ để xác minh hash cũ – không có) |
| Chính sách mật khẩu | `MinimumLengthValidator(min_length=12)`, `CommonPasswordValidator`, `UserAttributeSimilarityValidator`, `NumericPasswordValidator`; buộc đổi ở lần đầu |
| Khóa đăng nhập | django-axes: `AXES_FAILURE_LIMIT=5`, `AXES_COOLOFF_TIME=15 phút`, khóa theo `[username, ip_address]`, reset khi thành công; khóa thủ công `is_locked` qua backend xác thực tùy chỉnh (kiểm sau khi xác minh mật khẩu, thông báo chung) |
| Phiên | `SESSION_COOKIE_AGE=1800`, `SESSION_SAVE_EVERY_REQUEST=True` (sliding), `SESSION_EXPIRE_AT_BROWSER_CLOSE=True`, `SESSION_COOKIE_SECURE/HTTPONLY=True`, `SESSION_COOKIE_SAMESITE='Lax'`; đổi mật khẩu ⇒ `update_session_auth_hash` cho phiên hiện tại, xóa phiên khác; khóa/vô hiệu hóa ⇒ xóa mọi phiên của user |
| Đăng xuất | Chỉ POST, `flush()` session |

## 2. Phân quyền

- Mixin `PermissionRequiredMixin` + hàm object-level trong service; test "mọi URL khai báo quyền" (deny by default).
- 404 cho đối tượng ngoài phạm vi, 403 cho thiếu quyền hành động; middleware ghi audit `ACCESS_DENIED` cho mọi 403.
- Không có quyền xóa nghiệp vụ; Django admin site **không** đăng ký ở production (`ADMIN_ENABLED=False`) – ADR-017.

## 3. Bảo vệ đầu vào / đầu ra

| Mối đe dọa | Biện pháp |
|---|---|
| CSRF | `CsrfViewMiddleware`, `CSRF_COOKIE_SECURE`, `CSRF_TRUSTED_ORIGINS` từ env; thao tác ghi chỉ POST |
| XSS | Autoescape; Markdown→HTML qua `markdown` (không bật extension raw HTML) rồi `nh3.clean` allowlist tag (`p, h1–h4, ul, ol, li, strong, em, code, pre, blockquote, table, thead, tbody, tr, th, td, a, hr, br`), thuộc tính `a[href]` với scheme `http, https, mailto`, thêm `rel="noopener noreferrer"`; không inline JS; CSP |
| SQLi | Chỉ ORM; sắp xếp/lọc qua whitelist |
| Mass assignment | `ModelForm.fields` liệt kê tường minh |
| Input validation | Độ dài tối đa mọi trường; regex mã; ngày hợp lệ; enum |
| Open redirect | `next` kiểm bằng `url_has_allowed_host_and_scheme` |
| CSV injection | Thoát ô bắt đầu `= + - @ \t \r` |

## 4. Security headers (Nginx + Django)

`Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'` · `Strict-Transport-Security: max-age=31536000; includeSubDomains` (prod) · `X-Content-Type-Options: nosniff` · `X-Frame-Options: DENY` · `Referrer-Policy: same-origin` · `Cross-Origin-Opener-Policy: same-origin` · `Permissions-Policy: camera=(), microphone=(), geolocation=()` · `Cache-Control: no-store` cho trang đã đăng nhập.

## 5. Tệp tải lên / tải xuống

1. Nginx `client_max_body_size 12m`; Django `DATA_UPLOAD_MAX_MEMORY_SIZE`, `FILE_UPLOAD_MAX_MEMORY_SIZE`; kiểm `size ≤ 10 MB` trong validator.
2. Phần mở rộng ∈ {`.pdf`, `.docx`} (không phân biệt hoa thường) **và** chữ ký: PDF bắt đầu `%PDF-`; DOCX là ZIP hợp lệ, có `[Content_Types].xml` + `word/document.xml`, không có mục đường dẫn tuyệt đối/`..`, tổng giải nén ≤ 50 MB, ≤ 1000 mục, tỷ lệ nén ≤ 100; từ chối DOCX có `vbaProject.bin` (macro).
3. Tính SHA-256 trong khi đọc theo chunk; lưu vào `PRIVATE_MEDIA_ROOT/<2 ký tự>/<2 ký tự>/<uuid>.bin` – không dùng tên người dùng; tên hiển thị được chuẩn hóa (`get_valid_filename`, cắt 200 ký tự).
4. Thư mục lưu nằm ngoài `STATIC_ROOT`, không nằm dưới location nào Nginx phục vụ; container chạy user không phải root; thư mục không có quyền thực thi.
5. Tải xuống: view kiểm quyền xem phiên bản ⇒ `FileResponse` với `Content-Type` cố định theo loại, `Content-Disposition: attachment; filename*=UTF-8''…`, `X-Content-Type-Options: nosniff`; kiểm SHA-256 khi tải (phát hiện tệp bị thay) ⇒ nếu lệch: từ chối + log `INTEGRITY_MISMATCH`.
6. Điểm mở rộng `FileScanner` (mặc định no-op, ghi rõ trong tài liệu); có thể gắn ClamAV qua `clamd`.

## 6. Toàn vẹn dữ liệu

**Canonical content** của phiên bản:
```json
{"attachments":[{"name":"...","sha256":"..."}],"classification":"INTERNAL","content":"...","policy_code":"POL-001","purpose":"...","schema":1,"scope_text":"...","title":"...","version":"1.0"}
```
Chuẩn hóa: Unicode NFC; xuống dòng `\r\n`/`\r` → `\n`; bỏ khoảng trắng cuối toàn văn bản; `json.dumps(sort_keys=True, ensure_ascii=False, separators=(",", ":"))`; UTF-8; attachments sắp theo `(sha256, name)`. `content_hash = sha256(bytes).hexdigest()`. Trường `schema` cho phép thay đổi quy tắc sau này mà vẫn xác minh được bản cũ.

**Chữ ký phê duyệt:** `signature = HMAC-SHA256(APPROVAL_HMAC_KEY, "v1|{version_id}|{content_hash}|{decision}|{decided_by_id}|{decided_at_iso}")`, so sánh bằng `hmac.compare_digest`.

**Kiểm tra toàn vẹn** (UI + command `verify_integrity`, lập lịch hằng ngày): với mọi phiên bản không phải DRAFT/REVISION_REQUIRED/DISCARDED: tính lại `H(v)` so với `content_hash`; nếu có `reviewed_hash`/`approved_hash` thì phải bằng `H(v)`; xác minh chữ ký ApprovalDecision; mọi StoredFile: tồn tại và SHA-256 khớp. Sai lệch ⇒ `IntegrityFinding`, audit `INTEGRITY_MISMATCH` (category INTEGRITY), thông báo người có quyền `verify_integrity`, banner cảnh báo trên chi tiết chính sách.

**Giới hạn được nêu rõ:** SHA-256 đơn lẻ chỉ phát hiện thay đổi khi giá trị hash tham chiếu được tin cậy; người sửa được cả nội dung và hash lưu trong DB sẽ qua mặt được kiểm tra hash thuần – vì vậy bản ghi phê duyệt có HMAC với khóa nằm ngoài DB. Người kiểm soát cả khóa thì không thể bị phát hiện bằng cơ chế này.

## 7. Nhật ký kiểm toán

- API duy nhất `audit.services.record_event(category, action, *, actor, resource, version, result, changes, before, after, failure_reason, request_meta)`.
- Ghi tuần tự: `pg_advisory_xact_lock(<hằng số>)` ⇒ đọc bản ghi cuối ⇒ tính `sequence`, `prev_hash`, `entry_hash`, `hmac` ⇒ INSERT. Trong cùng transaction nghiệp vụ (thành công) hoặc transaction riêng (DENIED/FAILURE).
- Redaction: khóa khớp (không phân biệt hoa thường) `password, passwd, secret, token, session, csrf, authorization, cookie, key, signature` ⇒ `"[REDACTED]"`; nội dung chính sách không ghi vào log (chỉ hash và tên trường thay đổi).
- Xác minh chuỗi: duyệt theo `sequence`, kiểm liên tục số thứ tự, `prev_hash`, tính lại `entry_hash`, `hmac`; so với checkpoint mới nhất đã xuất ra ngoài. Báo cáo vị trí đầu tiên sai lệch.
- Danh mục sự kiện tối thiểu: `LOGIN_SUCCESS, LOGIN_FAILURE, LOGOUT, ACCOUNT_LOCKED, ACCOUNT_UNLOCKED, PASSWORD_CHANGED, USER_CREATED, USER_UPDATED, USER_DEACTIVATED, ROLE_ASSIGNED, ROLE_REVOKED, ROLE_PERMISSIONS_CHANGED, DEPARTMENT_*, SETTING_CHANGED, ACCESS_DENIED, POLICY_CREATED, POLICY_METADATA_UPDATED, VERSION_*, REVIEW_*, APPROVAL_SUBMITTED, VERSION_APPROVED, VERSION_REJECTED, VERSION_PUBLISHED, DISTRIBUTION_CREATED, ACK_RECORDED, ACK_REMINDER_SENT, REVIEW_TASK_*, PERIODIC_REVIEW_COMPLETED, POLICY_WITHDRAWN, VERSION_ARCHIVED, ATTACHMENT_UPLOADED, ATTACHMENT_REJECTED, ATTACHMENT_DOWNLOADED, INTEGRITY_CHECK_RUN, INTEGRITY_MISMATCH, AUDIT_EXPORTED, AUDIT_CHAIN_VERIFIED, REPORT_EXPORTED, NOTIFICATION_FAILED`.

## 8. Quản lý bí mật và cấu hình

- Mọi bí mật từ biến môi trường (`django-environ`); `.env.example` chỉ chứa placeholder `change-me`.
- Ở `config.settings.prod`, khởi động thất bại nếu: `DEBUG=True`, `SECRET_KEY`/`AUDIT_HMAC_KEY`/`APPROVAL_HMAC_KEY` rỗng, < 50 ký tự hoặc chứa `change-me`, `ALLOWED_HOSTS` chứa `*`.
- Tách khóa: `SECRET_KEY` (Django), `AUDIT_HMAC_KEY`, `APPROVAL_HMAC_KEY` (không dùng chung). Xoay vòng khóa: lưu `key_id` trong chữ ký (`v1`) để hỗ trợ nhiều khóa – hạn chế: xoay khóa yêu cầu giữ khóa cũ để xác minh.
- Container: user không phải root, `read_only` filesystem trừ volume media/tmp; PostgreSQL không publish cổng ra host ở prod.

## 9. Xử lý lỗi

Trang 400/403/404/500 tùy chỉnh tiếng Việt, không stack trace; lỗi nghiệp vụ hiển thị thông điệp theo mã (WORKFLOW_DESIGN §8); log kỹ thuật (JSON, có `request_id`) tách khỏi audit log nghiệp vụ; `request_id` hiển thị trên trang 500 để tra cứu.

## 10. Sao lưu và phục hồi

Script `scripts/backup.sh`: `pg_dump -Fc` + tar volume media + xuất checkpoint audit + tệp `SHA256SUMS`; giữ 7 bản hằng ngày + 4 bản tuần. `scripts/restore.sh`: khôi phục vào môi trường trống ⇒ chạy `verify_integrity` và `verify_audit_chain` ⇒ ghi kết quả. Diễn tập ít nhất 1 lần (NFR-BCK.01).

## 11. Bảo mật chuỗi cung ứng và CI

Ghim phiên bản trong `requirements/*.txt`; CI chạy `ruff`, `bandit -r src`, `pip-audit -r requirements/base.txt`, `python manage.py check --deploy --settings=config.settings.prod` (với env giả hợp lệ), test trên PostgreSQL 16; khuyến nghị `gitleaks`.

## 12. Checklist hardening (Phase 11)

- [ ] Mọi URL có khai báo quyền; test RBAC matrix Pass
- [ ] Không có `|safe`/`mark_safe` ngoài renderer Markdown đã sanitize (grep)
- [ ] Không có `raw()`, `extra()`, `cursor.execute` với chuỗi ghép (grep)
- [ ] `check --deploy` sạch; headers đúng (curl)
- [ ] pip-audit, bandit: 0 High/Critical
- [ ] Upload: test 10 tệp độc hại mẫu bị từ chối
- [ ] Tamper DB ⇒ phát hiện; sửa audit log ⇒ phát hiện
- [ ] Không có secret trong repo (gitleaks/grep)
- [ ] Log không chứa trường nhạy cảm (test quét)
- [ ] Backup/restore diễn tập thành công

## 13. Đối chiếu OWASP ASVS 5.0.0 (định hướng)

V6 Authentication ↔ §1 · V7 Session Management ↔ §1 · V8 Authorization ↔ §2, RBAC_MATRIX · V1/V2 Encoding & Validation ↔ §3 · V3 Web Frontend Security ↔ §4 · V5 File Handling ↔ §5 · V11 Cryptography ↔ §6 · V16 Security Logging and Error Handling ↔ §7, §9 · V13 Configuration ↔ §8, §11. Tên chương V8 và V16 đã kiểm chứng (STANDARDS_MAPPING); số và tên các chương còn lại cần đối chiếu với bản ASVS 5.0.0 chính thức trước khi trích dẫn từng yêu cầu ở Phase 11.
