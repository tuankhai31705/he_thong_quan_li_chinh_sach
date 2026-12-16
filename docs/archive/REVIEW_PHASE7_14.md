# REVIEW_PHASE7_14 – Review độc lập các Phase 7–14

Ngày: 2026-12-16 · Phạm vi: Module 05–08 (phiên bản, rà soát/thu hồi/lưu trữ, nhật ký, báo cáo), hardening, kiểm thử/NFR, seed demo, tài liệu, cài lại sạch. Đối chiếu: REQUIREMENTS, PROJECT_PLAN, ARCHITECTURE, RBAC_MATRIX, WORKFLOW_DESIGN, SECURITY_DESIGN, Definition of Done.

## Giới hạn của review này (đọc trước)
- **Người review là cùng một AI agent đã viết phần lớn mã này**, không phải người độc lập; kết luận cần được người thật xác nhận. Cách giảm thiên lệch: viết test tấn công *trước*, chỉ ghi "Đã xác minh" khi có test/lệnh tái hiện, còn lại ghi "Suy luận".
- **Không có đề cương gốc (Q-01)** nên không đối chiếu được với đề cương.
- Không đọc từng dòng toàn bộ mã; Phase 1–6 không review lại (đã có REVIEW_PHASE6). Không thao tác bằng trình duyệt thật, không thử SMTP/Docker cục bộ (CI run #8 lần 2 có chạy Docker smoke: success), không kiểm thử đồng thời hai luồng thật, không pentest công cụ chuyên dụng.
- Test mới: `apps/core/tests/test_independent_review.py` (15 probe: phạm vi truy cập bản nháp/đang xử lý, so sánh phiên bản, quyền báo cáo/nhật ký, CSV formula, open redirect, Markdown XSS, GET trên endpoint ghi, hành động nhiệm vụ rà soát, tải tệp, SUPERSEDED/WITHDRAWN/ARCHIVED, ~1.500 tổ hợp tham số truy vấn bất thường).

## Kết quả kiểm tra không phát hiện lỗi (đã xác minh bằng probe)
Employee không đọc được bản nháp/đang thẩm định/chờ phê duyệt qua 5 loại URL; `compare` không lộ bản nháp; Admin chỉ thấy sự kiện AUTH/ACCESS, không xuất nhật ký; EMP bị chặn `/reports/`, `/dashboard/`, API; CSV nhật ký và báo cáo vô hiệu hóa công thức (`=`, `+`, `@`); `next=` không gây open redirect; Markdown: `onerror`, `javascript:`, `<script>` bị loại; GET không kích hoạt thao tác ghi; người không được giao không xử lý được nhiệm vụ rà soát; tệp đính kèm chỉ tác giả/Auditor tải được; chính sách đã thu hồi/lưu trữ không thể ban hành/phê duyệt/thu hồi lại/kích hoạt; lưu trữ không tạo trạng thái không nhất quán (T15 chỉ từ SUPERSEDED/WITHDRAWN); khi thay thế phiên bản, bản ghi chờ xác nhận của bản cũ bị hủy và `next_review_date` được đặt lại; thu hồi loại chính sách khỏi danh sách "Cần xác nhận".

## Phát hiện

| ID | Mức | Loại | Trạng thái |
|---|---|---|---|
| R-01 | Medium | Đã xác minh | Đã sửa |
| R-02 | **High** | Đã xác minh | Đã sửa |
| R-03 | Medium | Suy luận từ mã + test cấu hình | Đã sửa |
| R-04 | Low | Đã xác minh (trên PostgreSQL) | Đã sửa |
| R-05 | Low | Suy luận | Đã sửa |
| R-06 | Medium | Đã xác minh (thực nghiệm E3) | **Còn mở** (giảm thiểu bằng vận hành) |
| R-07 | Medium | Đã xác minh | **Còn mở** |
| R-08 | Low | Đã xác minh | Đã sửa |
| R-09 | Low | Đã xác minh | Đã sửa |
| R-10 | Informational | Suy luận | Còn mở (chấp nhận) |
| R-11 | Informational | Đã xác minh (E1) | Còn mở (chấp nhận, đã ghi) |
| R-12 | Informational | — | Còn mở |

### R-02 (High) – Từ chối dịch vụ lưu trữ qua Markdown: thời gian hiển thị tăng bình phương theo số liên kết
- **Vị trí:** `apps/policies/rendering.py::render_markdown` → `markdown.markdown` (Python-Markdown 3.11.4); gọi từ `markdown_safe` ở 4 template (chi tiết phiên bản, thẩm định, phê duyệt, xem của nhân viên) và xem trước Markdown.
- **Nguyên nhân:** xử lý nội tuyến của thư viện chậm theo bình phương số liên kết/tham chiếu trong một đoạn; nội dung tối đa 500.000 ký tự được form chấp nhận. Escape dấu `[` cũng không cứu được.
- **Bằng chứng (đo thực):** `"[a](b) " × 2.000` (14 KB) = 9,6 s; × 4.000 = 38,8 s; × 8.000 (56 KB) = 162 s. Nhiều đoạn mỗi đoạn 140 liên kết, tổng 500 KB ≈ 34 s. nh3 chỉ mất 0,00 s – nguyên nhân là Markdown.
- **Ảnh hưởng:** một Tác giả lưu nội dung độc hại (sau khi nộp thẩm định thì **bất biến**, không sửa được) làm mỗi lượt xem trang của bất kỳ ai ghim một worker hàng phút; vài yêu cầu là đủ làm cạn worker Gunicorn.
- **Khắc phục:** giới hạn ≤ 60 `[` mỗi khối và ≤ 2.000 tổng (sau đó đo: tệ nhất ≈ 0,4 s); vượt giới hạn thì hiển thị văn bản thô đã escape trong `<pre>` (không phân tích); service `create_policy`/`save_draft` từ chối lưu nội dung như vậy (`VALIDATION_ERROR`).
- **Kiểm thử lại:** `test_authoring.py::test_markdown_with_pathological_link_density_is_refused_and_rendered_safely`; đo tay lại các biến thể (CRLF, dòng trắng có khoảng trắng, danh sách, blockquote, bảng, heading).
- **Hạn chế còn lại:** các cấu trúc Markdown khác chưa được dò toàn diện (đã thử nhấn mạnh, mã, autolink, HTML nội tuyến, thực thể: tuyến tính).

### R-01 (Medium) – So sánh phiên bản: difflib chính xác chạy bình phương
- **Vị trí:** `apps/policies/diff.py::line_diff` (`autojunk=False`); `CompareView` cho mọi người xem được cả hai phiên bản.
- **Bằng chứng:** 10.000 dòng chỉ gồm 2 ký tự khác nhau: 17 s; 5.000: 7,6 s (dòng khác hẳn nhau thì 0,04 s). Nội dung 500 KB tương ứng ~250.000 dòng ngắn ⇒ nhiều giờ.
- **Khắc phục:** trên 2.000 dòng dùng heuristic `autojunk` (đo 0,03 s cho 50.000 dòng); trên 100.000 dòng từ chối so sánh (`too_large`, có thông báo trên giao diện); văn bản nhỏ vẫn chính xác.
- **Kiểm thử lại:** `test_versions.py::test_line_diff_is_bounded_on_repetitive_documents`.
- **Lưu ý:** autojunk có thể cho diff kém tối ưu (không nhất thiết ít dòng nhất) với tài liệu rất dài và lặp.

### R-03 (Medium) – Cờ demo được phép bật trong cấu hình production
- **Vị trí:** `apps/core/settings_checks.py`, `config/settings/prod.py`; `seed_demo`/`seed_load` chỉ kiểm `DEMO_DATA_ENABLED`.
- **Ảnh hưởng:** người có shell trên máy chủ production đặt `DEMO_DATA_ENABLED=true` có thể tạo 30 tài khoản (không bắt đổi mật khẩu, kể cả Administrator/Auditor) và in mật khẩu; biểu ngữ demo cũng sẽ hiện. (Cần quyền chạy lệnh quản trị, nên mức Medium chứ không phải High.)
- **Khắc phục:** bộ bảo vệ production từ chối khởi động khi `DEMO_DATA_ENABLED=true`. Demo dùng cấu hình dev (đã nêu trong DEMO_SCENARIO).
- **Kiểm thử lại:** `test_http_security.py::test_production_guard_rejects_unsafe_config[kwargs1]`.

### R-04 (Low) – `?q=%00` gây HTTP 500 trên PostgreSQL
- **Vị trí:** `/admin-panel/users/` (tham số `q` đưa thẳng vào bộ lọc ORM); khả năng tương tự ở mọi view lọc thô.
- **Bằng chứng:** probe `test_p15` **fail trên PostgreSQL** (`[('demo_admin','/admin-panel/users/','q','\x00',500)]`), pass trên SQLite – đúng loại lỗi chỉ lộ ra khi chạy trên PostgreSQL.
- **Khắc phục:** `NullByteMiddleware` trả 400 khi đường dẫn/chuỗi truy vấn có NUL.
- **Kiểm thử lại:** `test_http_security.py::test_nul_byte_in_query_or_path_gets_400_not_500`; chạy lại toàn bộ suite trên PostgreSQL (358 passed).

### R-05 (Low) – Mật khẩu DB lộ trên dòng lệnh khi sao lưu/phục hồi *(suy luận)*
- **Vị trí:** `scripts/backup.sh`, `restore.sh` truyền `DATABASE_URL` (có mật khẩu) qua `--dbname`; tiến trình `pg_dump`/`pg_restore`/`psql` hiển thị đối số cho người dùng khác trên máy.
- **Khắc phục:** tách mật khẩu sang `PGPASSWORD` (giải mã `%xx`), URL còn lại không chứa mật khẩu. **Đã chạy lại** backup → restore → verify trên PostgreSQL (OK) và với mật khẩu sai (báo lỗi xác thực).
- **Chưa kiểm:** mật khẩu chứa ký tự đặc biệt/`@` đã mã hóa phần trăm.

### R-06 (Medium) – Xóa đuôi nhật ký chỉ bị phát hiện nếu có checkpoint ngoài
- **Bằng chứng (E3, ngày 2026-12-16):** bản demo vừa seed chưa có checkpoint; sau khi xuất checkpoint #177 rồi xóa các bản ghi từ #170 thì `verify_audit_chain` báo `CHECKPOINT_MISSING`. Không có checkpoint thì xóa đuôi hợp lệ về hash chain.
- **Giảm thiểu hiện có:** job `export_audit_checkpoint` trong scheduler; checkpoint cũng lưu trong DB (cùng nơi kẻ tấn công).
- **Còn mở:** checkpoint phải được sao chép **ra ngoài máy chủ ứng dụng** (WORM/máy khác); chưa có cơ chế tự động; chưa có cảnh báo khi không có checkpoint gần đây. Cần quyết định vận hành.

### R-07 (Medium) – Chưa chứng minh NFR hiệu năng
- Xem TEST_RESULTS Phase 12: p95 1,8–4,4 s ở 30 người dùng trên `runserver`/Windows, ngưỡng 0,5–1 s. Chưa đo trên Nginx+Gunicorn. Không kết luận được đạt hay không; **không được báo đạt**.

### R-08 / R-09 (Low)
- R-08: `seed_load` có 0% coverage ⇒ thêm test (`test_seed_load_builds_a_consistent_data_set_and_is_guarded`).
- R-09: `PROJECT_PLAN.md` ghi P3–P14 "Chưa bắt đầu"; README cũ nói "chưa có module nào" ⇒ đã cập nhật. Phát hiện ngoài mã: tài liệu lệch thực tế là rủi ro khi nghiệm thu.

### R-10, R-11, R-12 (Informational)
- R-10: `SHA256SUMS` nằm cùng thư mục bản sao lưu ⇒ phát hiện hỏng, **không** chống giả mạo (kẻ ghi được thư mục sửa cả hai). Nên ký hoặc lưu hash riêng. `tar -xzf` trên bản sao lưu không tin cậy chưa được xử lý đặc biệt (GNU tar bỏ `..`).
- R-11: người có quyền DDL trên DB gỡ được trigger và sửa dữ liệu (E1); hệ thống **phát hiện** nhưng không **ngăn**. Tách vai trò DB (`isplm_app`/`isplm_migrator`) chưa làm.
- R-12: chưa có đề cương; ASVS V8/V16 chưa đối chiếu từng yêu cầu; kế hoạch có mục "retention" nhật ký nhưng không có yêu cầu/tính năng tương ứng (nhật ký append-only, không xóa); F-11 chưa quyết định; giao diện chưa được kiểm bằng trình duyệt/Lighthouse; TC-NFR-05/09 Not Run.

## Đánh giá theo 17 hạng mục
| # | Hạng mục | Nhận xét |
|---|---|---|
| 1–2 | Hoàn thiện chức năng, đúng nghiệp vụ | 8 module hoạt động qua test và kịch bản 16 bước; 129/133 ca Pass trước review; không tìm thấy lỗi nghiệp vụ mới qua 15 probe |
| 3–5 | Kiến trúc, CSDL, chất lượng mã | Logic ở service/engine, view mỏng, trigger DB bất biến; coverage 96%; ruff/bandit sạch; điểm yếu là phụ thuộc bên thứ ba chậm (R-01/02) |
| 6–8 | Truy cập, SoD, chuyển trạng thái | Probe không bẻ được; ma trận RBAC chạy trên mọi route; không có đường ghi `status` ngoài engine |
| 9–11 | Toàn vẹn, phiên bản, nhật ký | Phát hiện sửa DB/sửa log; R-06 là giới hạn đã biết |
| 12–13 | Lỗi, dữ liệu vào | R-04 (NUL), R-02/R-01 (tài nguyên); fuzz 1.500 tổ hợp: không còn 5xx |
| 14 | Lỗ hổng bảo mật | Không thấy Critical; 1 High (R-02, DoS) đã sửa |
| 15 | Bao phủ kiểm thử | 96% dòng; chưa có kiểm thử đồng thời thật, trình duyệt, tải đúng cấu hình |
| 16 | Tích hợp module | Kịch bản 16 bước + 6 tình huống chạy trọn vẹn |
| 17 | Triển khai lại | Cài sạch dev pass; Docker smoke pass trên CI (lần chạy lại); chưa thử từ `git clone` cục bộ |

## Kết quả kiểm thử sau khi sửa (2026-12-16)
SQLite `pytest --cov=apps`: **354 passed, 4 skipped**, coverage 96%. PostgreSQL 16.9: **358 passed**. ruff check/format sạch; bandit 0 (cả `scripts/`). Lần chạy PostgreSQL đầu (trước R-04) thất bại 1 probe – đã sửa rồi chạy lại.

## Kết luận: **CONDITIONAL PASS**
Có thể chuyển sang nghiệm thu/bảo vệ với các điều kiện: (1) đo lại NFR-PERF trên cấu hình Nginx+Gunicorn thật (R-07); (2) quyết định và thực hiện chuyển checkpoint nhật ký ra ngoài máy chủ (R-06); (3) kiểm thử thủ công bằng trình duyệt (TC-NFR-05/09, kịch bản demo); (4) người thật rà soát lại review này và quyết định F-11. Không còn lỗi nghiệp vụ hay bảo mật Critical/High mở theo những gì đã kiểm tra; các giới hạn trên là phần chưa được kiểm chứng, không phải bằng chứng là an toàn.
