# THREAT_MODEL – Mô hình hóa mối đe dọa (STRIDE)

Cập nhật: 2026-12-16 · Phase 1 (T1.05) · Trạng thái: **Thiết kế v1** – cột "Test xác minh" sẽ liên kết tới TEST_CASES khi có.

## 1. Tài sản cần bảo vệ

| ID | Tài sản | C | I | A | Ghi chú |
|---|---|---|---|---|---|
| AS-01 | Nội dung phiên bản chính sách (đặc biệt bản đã phê duyệt/ban hành) | TB (CONFIDENTIAL: Cao) | **Rất cao** | Cao | Nguồn chân lý của tổ chức |
| AS-02 | Bản ghi phê duyệt (hash, người, thời điểm, chữ ký HMAC) | Thấp | **Rất cao** | TB | Bằng chứng kiểm toán |
| AS-03 | Tệp đính kèm PDF/DOCX | TB/Cao | Cao | TB | |
| AS-04 | Bản ghi xác nhận tiếp nhận | Thấp | Cao | TB | Bằng chứng phổ biến |
| AS-05 | Nhật ký kiểm toán | TB | **Rất cao** | Cao | |
| AS-06 | Tài khoản, mật khẩu (hash), vai trò, quyền | Cao | **Rất cao** | Cao | Thay đổi quyền = chiếm toàn bộ quy trình |
| AS-07 | Phiên đăng nhập (session cookie) | Cao | Cao | — | |
| AS-08 | Bí mật hệ thống: `SECRET_KEY`, `AUDIT_HMAC_KEY`, `APPROVAL_HMAC_KEY`, mật khẩu DB/SMTP | **Rất cao** | Rất cao | — | |
| AS-09 | Bản sao lưu | Cao | Cao | Cao | |

## 2. Thành phần, luồng dữ liệu và ranh giới tin cậy

```mermaid
flowchart LR
  subgraph Z0[Vùng không tin cậy: Internet / mạng người dùng]
    U[Trình duyệt người dùng]
    ATK[Kẻ tấn công bên ngoài]
  end
  subgraph Z1[DMZ – Reverse proxy]
    NG[Nginx: TLS, giới hạn body 12MB, rate limit /login]
  end
  subgraph Z2[Vùng ứng dụng – mạng Docker nội bộ]
    WEB[Django/Gunicorn]
    SCH[Scheduler]
  end
  subgraph Z3[Vùng dữ liệu]
    DB[(PostgreSQL)]
    FS[[Private media volume]]
    SEC[[Biến môi trường / Docker secrets]]
  end
  subgraph Z4[Ngoài hệ thống]
    SMTP[[SMTP]]
    BK[[Kho sao lưu]]
  end
  U -- "TB1: HTTPS (cookie session, CSRF token, form, tệp)" --> NG
  ATK -.-> NG
  NG -- "TB2: HTTP nội bộ, X-Forwarded-*" --> WEB
  WEB -- "TB3: SQL (psycopg, tham số hóa)" --> DB
  WEB -- "đọc/ghi tệp theo UUID" --> FS
  SCH --> DB
  WEB -- "đọc lúc khởi động" --> SEC
  WEB -- "TB4: SMTP/TLS" --> SMTP
  DB -- "TB5: pg_dump" --> BK
  FS --> BK
```

Ranh giới: **TB1** người dùng ↔ hệ thống (mọi input không tin cậy); **TB2** proxy ↔ app (chỉ tin header `X-Forwarded-For/Proto` từ proxy đã cấu hình); **TB3** app ↔ DB (DBA là tác nhân đặc quyền); **TB4** hệ thống ↔ SMTP; **TB5** hệ thống ↔ kho sao lưu.

## 3. Tác nhân đe dọa

| ID | Tác nhân | Năng lực / động cơ |
|---|---|---|
| TA-01 | Kẻ tấn công bên ngoài chưa xác thực | Dò mật khẩu, khai thác lỗ hổng web |
| TA-02 | Nhân viên đã xác thực (EMP) tò mò/ác ý | Dò ID (IDOR), xem chính sách mật, giả mạo xác nhận |
| TA-03 | Tác giả muốn "đi tắt" | Tự phê duyệt, sửa nội dung sau thẩm định, ban hành bản chưa duyệt |
| TA-04 | Người phê duyệt/thẩm định thông đồng hoặc sơ suất | Phê duyệt bản khác bản đã thẩm định |
| TA-05 | Administrator lạm quyền | Tự nâng quyền, gán vai trò để vượt SoD, xóa dấu vết |
| TA-06 | DBA / người có quyền máy chủ | Sửa trực tiếp DB, tắt trigger, sửa log |
| TA-07 | Chuỗi cung ứng | Thư viện có mã độc/lỗ hổng |
| TA-08 | Người nhận tệp đính kèm độc hại | Tác giả tải lên tệp chứa mã độc/khai thác |

## 4. Bề mặt tấn công

Form đăng nhập; mọi form POST; tham số URL (ID đối tượng, bộ lọc, sắp xếp, phân trang); upload tệp; download tệp; nội dung Markdown hiển thị; xuất CSV/PDF; endpoint JSON dashboard; header `Host`, `X-Forwarded-*`; email thông báo (liên kết); trang lỗi; Django admin site (tắt ở prod); cổng PostgreSQL (không public); management commands; biến môi trường; bản sao lưu.

## 5. Kịch bản đe dọa STRIDE

Mức rủi ro = Khả năng (1–3) × Tác động (1–3): 1–2 Thấp, 3–4 TB, 6–9 Cao. "Còn lại" = sau kiểm soát.

| ID | STRIDE | Kịch bản | Tài sản | KN×TĐ | Kiểm soát | Còn lại | Test xác minh |
|---|---|---|---|---|---|---|---|
| TH-01 | S | Dò mật khẩu/credential stuffing | AS-06 | 3×3=9 Cao | Argon2id; django-axes khóa 5 lần/15'; rate limit Nginx `/login`; thông báo lỗi chung; validator mật khẩu ≥12 | TB (chưa có MFA) | TC: khóa sau 5 lần |
| TH-02 | S | Đánh cắp session (XSS, mạng) | AS-07 | 2×3=6 Cao | Cookie `Secure`, `HttpOnly`, `SameSite=Lax`; HTTPS + HSTS; rotate session khi login; timeout 30'; CSP | Thấp | TC: thuộc tính cookie, timeout |
| TH-03 | S | Session fixation | AS-07 | 1×3=3 TB | Django `login()` đổi session key | Thấp | TC: session id đổi sau login |
| TH-04 | S | Xác nhận tiếp nhận thay người khác | AS-04 | 2×2=4 TB | User lấy từ `request.user`; form không có trường user; kiểm recipient | Thấp | TC: gửi `user_id` khác bị bỏ qua |
| TH-05 | T | Tác giả sửa nội dung sau thẩm định/phê duyệt | AS-01 | 3×3=9 Cao | FSM chỉ cho sửa ở DRAFT/REVISION_REQUIRED; trigger DB; so hash khi phê duyệt/ban hành | Thấp | TC: sửa ở PENDING_APPROVAL ⇒ chặn; phê duyệt khi hash lệch ⇒ chặn |
| TH-06 | T | Sửa trực tiếp DB nội dung bản EFFECTIVE (DBA) | AS-01, AS-02 | 2×3=6 Cao | Trigger (chặn user app); kiểm tra toàn vẹn định kỳ so `content_hash`, `approved_hash`, chữ ký HMAC | TB (superuser có thể tính lại SHA-256 nhưng không giả được HMAC nếu khóa không lộ) | TC: tamper ⇒ phát hiện |
| TH-07 | T | Sửa/xóa audit log | AS-05 | 2×3=6 Cao | App không có chức năng; model chặn; trigger; quyền DB; hash chain + HMAC + checkpoint ngoài | TB | TC: sửa 1 dòng ⇒ verify báo đứt chuỗi |
| TH-08 | T | CSRF buộc người phê duyệt bấm phê duyệt | AS-01 | 2×3=6 Cao | Django CSRF middleware; chỉ POST cho thao tác ghi; SameSite | Thấp | TC: POST không token ⇒ 403 |
| TH-09 | T | Mass assignment: gửi thêm `status`, `owner`, `approved_by` | AS-01 | 2×3=6 Cao | Form khai báo trường whitelist; không có form nào chứa `status` | Thấp | TC: POST thêm trường ⇒ không đổi |
| TH-10 | T | Race: 2 phê duyệt/ban hành đồng thời tạo 2 bản EFFECTIVE | AS-01 | 2×3=6 Cao | `select_for_update`; unique partial index | Thấp | TC đồng thời |
| TH-11 | T | Sửa đè khi 2 người cùng sửa bản nháp (lost update) | AS-01 | 2×2=4 TB | Optimistic lock `lock_version` | Thấp | TC: lưu với lock cũ ⇒ báo xung đột |
| TH-12 | R | Người dùng chối bỏ đã phê duyệt/xác nhận | AS-02, AS-04 | 2×2=4 TB | Audit log có actor, thời điểm, IP, request id; ApprovalDecision có chữ ký HMAC; Acknowledgement có hash | Thấp (HMAC không phải chữ ký số cá nhân – không chống chối bỏ ở mức pháp lý) | TC: đủ trường log |
| TH-13 | R | Thiếu log cho hành động bị từ chối | AS-05 | 2×2=4 TB | Ghi DENIED trong transaction riêng; middleware log 403 | Thấp | TC: truy cập trái quyền có log |
| TH-14 | I | IDOR/BOLA xem chính sách/tệp ngoài phạm vi | AS-01, AS-03 | 3×3=9 Cao | Selectors có phạm vi bắt buộc; 404 cho ngoài phạm vi; download qua view kiểm quyền | Thấp | TC ma trận IDOR |
| TH-15 | I | Liệt kê tài khoản qua thông báo lỗi đăng nhập | AS-06 | 2×1=2 Thấp | Thông báo chung; thời gian xử lý tương đương (Django chạy hasher giả với user không tồn tại) | Thấp | TC |
| TH-16 | I | Lộ thông tin qua trang lỗi/DEBUG | AS-08 | 2×3=6 Cao | `DEBUG=False` prod; trang 4xx/5xx tùy chỉnh; `check --deploy`; khởi động thất bại nếu prod mà `DEBUG=True` | Thấp | TC cấu hình |
| TH-17 | I | Dữ liệu nhạy cảm trong log | AS-05, AS-08 | 2×2=4 TB | Redaction theo danh sách khóa; không log body request; test quét log | Thấp | TC quét log |
| TH-18 | I | Lộ secret qua repository | AS-08 | 2×3=6 Cao | `.env` trong `.gitignore`; `.env.example` không có giá trị thật; kiểm tra secret mặc định khi khởi động prod; khuyến nghị gitleaks trong CI | Thấp | TC cấu hình |
| TH-19 | I | XSS lưu trữ qua nội dung Markdown, tên tệp, bình luận | AS-07 | 3×3=9 Cao | Autoescape; Markdown → HTML qua nh3 allowlist (không `script`, `style`, `on*`, `javascript:`); CSP `script-src 'self'`; không dùng inline script | Thấp | TC payload XSS |
| TH-20 | I | CSV/formula injection khi xuất | AS-05 | 2×2=4 TB | Tiền tố `'` cho ô bắt đầu `= + - @ \t \r` | Thấp | TC |
| TH-21 | I | Truy cập trực tiếp tệp qua URL tĩnh | AS-03 | 2×3=6 Cao | Lưu ngoài web root/`MEDIA_URL` không được Nginx phục vụ; tên UUID; download qua view | Thấp | TC |
| TH-22 | D | Upload tệp lớn / zip bomb DOCX | Hệ thống | 2×2=4 TB | Giới hạn Nginx 12MB, Django 10MB; kiểm tổng kích thước giải nén ≤ 50MB và số mục ≤ 1000 | Thấp | TC |
| TH-23 | D | Truy vấn báo cáo/log nặng | Hệ thống | 2×2=4 TB | Phân trang bắt buộc, giới hạn khoảng thời gian xuất, index | Thấp | TC hiệu năng |
| TH-24 | E | Tự nâng quyền (Admin tự gán Approver, người dùng sửa vai trò) | AS-06 | 2×3=6 Cao | Quyền `assign_role` chỉ ADM; chặn tự gán (SOD-05); không trường vai trò trong form hồ sơ; audit đổi quyền | TB (2 Admin thông đồng) | TC tự nâng quyền |
| TH-25 | E | Bỏ qua kiểm tra ở frontend bằng gọi URL trực tiếp | Mọi | 3×3=9 Cao | Mọi kiểm tra ở backend; test route × vai trò | Thấp | TC RBAC matrix |
| TH-26 | E | Tác giả tự phê duyệt qua vai trò kép | AS-01 | 2×3=6 Cao | SoD theo phiên bản | Thấp | TC SoD |
| TH-27 | E | Tệp đính kèm độc hại lây nhiễm người tải | AS-03 | 2×3=6 Cao | Chỉ PDF/DOCX, kiểm chữ ký nội dung; `Content-Disposition: attachment`; `nosniff`; điểm tích hợp ClamAV (tùy chọn, ngoài phạm vi mặc định) | TB (không quét mã độc) | TC upload |
| TH-28 | T/E | SQL injection qua bộ lọc/sắp xếp | DB | 2×3=6 Cao | ORM; sắp xếp theo whitelist trường | Thấp | TC |
| TH-29 | S | Host header poisoning trong link email | Người dùng | 1×2=2 Thấp | `ALLOWED_HOSTS`; link email dựng từ `SITE_BASE_URL` cấu hình | Thấp | TC |
| TH-30 | — (A03:2025) | Thư viện có lỗ hổng/mã độc | Mọi | 2×3=6 Cao | Ghim phiên bản; pip-audit trong CI; nguồn PyPI chính thức; dependabot (tùy chọn) | TB | CI log |
| TH-31 | I/T | Bản sao lưu bị lộ/sửa | AS-09 | 2×3=6 Cao | Lưu ngoài, quyền hạn chế; checksum SHA-256 cho file backup; khuyến nghị mã hóa khi chuyển ra ngoài | TB | TC restore + verify |
| TH-32 | T | Lỗi giữa chừng để dữ liệu dở dang (A10:2025) | AS-01 | 2×2=4 TB | `transaction.atomic`; email `on_commit`; xử lý ngoại lệ tập trung | Thấp | TC fault injection |

## 6. Rủi ro còn lại được chấp nhận (ghi vào EVALUATION_REPORT)

1. Không có MFA (TH-01) – hướng phát triển.
2. Người có quyền superuser DB + khóa HMAC + mã nguồn có thể giả mạo dữ liệu mà không bị phát hiện (TH-06, TH-07).
3. HMAC bằng khóa dùng chung của hệ thống không phải chữ ký số cá nhân; không chống chối bỏ ở mức pháp lý (TH-12).
4. Không quét mã độc tệp đính kèm mặc định (TH-27).
5. Hai Administrator thông đồng có thể cấp quyền để vượt quy trình (TH-24) – giảm thiểu bằng audit và rà soát định kỳ quyền.
6. Xác nhận tiếp nhận không chứng minh đã hiểu/tuân thủ.
