# UI_DESIGN – Thiết kế giao diện

Cập nhật: 2026-12-16 · Phase 1 (T1.06) · Trạng thái: **Thiết kế v1 – chưa triển khai**

## 1. Nguyên tắc

- Tiếng Việt toàn bộ giao diện; mã nguồn tiếng Anh.
- Bootstrap 5 + Bootstrap Icons **vendored** (`static/vendor/`), Chart.js vendored; không CDN, không inline script/style (CSP `'self'`).
- Bố cục: thanh trên (logo, chuông thông báo + số chưa đọc, menu người dùng) + thanh bên trái (menu theo quyền) + vùng nội dung có breadcrumb.
- Menu chỉ hiển thị mục người dùng có quyền (`{% if perms.app.codename %}`), **nhưng** backend luôn kiểm lại.
- Trạng thái hiển thị bằng badge màu **và** chữ (không chỉ dựa vào màu – accessibility).
- Thao tác quan trọng (gửi thẩm định, phê duyệt, từ chối, ban hành, thu hồi, khóa tài khoản, gán vai trò): nút mở **modal xác nhận** tóm tắt hậu quả; form POST có CSRF; sau xử lý chuyển trang và hiện **toast/alert** thành công/thất bại (Django messages).
- Không có nút "giả": nút chỉ được hiển thị khi transition hợp lệ với trạng thái hiện tại (lấy từ `engine.available_actions(version, user)`).
- Form: nhãn `<label for>`, thông báo lỗi gắn `aria-describedby`, focus vào lỗi đầu tiên, điều hướng bàn phím đầy đủ.
- Bảng danh sách: phân trang (25 dòng), lọc bằng GET, sắp xếp theo whitelist.
- Nhãn dữ liệu giả lập: khi `DEMO_DATA_ENABLED=true`, banner vàng cố định "MÔI TRƯỜNG DEMO – DỮ LIỆU GIẢ LẬP".

Nhãn trạng thái phiên bản: Bản nháp · Chờ thẩm định · Cần chỉnh sửa · Đã thẩm định · Chờ phê duyệt · Bị từ chối · Đã phê duyệt · Đã ban hành (chờ hiệu lực) · Đang hiệu lực · Bị thay thế · Đã thu hồi · Đã lưu trữ · Đã hủy.

## 2. Sitemap và bản đồ URL

| # | Màn hình | URL (dự kiến) | Quyền tối thiểu | FR |
|---|---|---|---|---|
| S01 | Đăng nhập | `/accounts/login/` | Công khai | FR-01.01 |
| S02 | Dashboard | `/` | `reports.view_dashboard` (EMP không có ⇒ chuyển S13) | FR-08.01–04 |
| S03 | Danh sách chính sách | `/policies/` | Đăng nhập (dữ liệu theo phạm vi) | FR-02.06–07 |
| S04 | Tạo chính sách | `/policies/new/` | `policies.add_policy` | FR-02.01 |
| S05 | Soạn thảo phiên bản | `/versions/<id>/edit/` | `policies.change_policyversion` + tác giả/owner | FR-02.02–05 |
| S06 | Chi tiết chính sách | `/policies/<id>/` (tab: Tổng quan, Phiên bản, Quy trình, Phân phối, Rà soát, Hoạt động) | Trong phạm vi xem | FR-02.08–11 |
| S07 | Danh sách chờ thẩm định | `/workflow/reviews/` | `workflow.perform_review` | FR-03.02 |
| S08 | Màn hình thẩm định | `/workflow/reviews/<assignment_id>/` | Reviewer được giao | FR-03.03–05 |
| S09 | Danh sách chờ phê duyệt | `/workflow/approvals/` | `workflow.approve_version` | FR-03.06 |
| S10 | Màn hình phê duyệt | `/workflow/approvals/<request_id>/` | Approver được giao | FR-03.07–09 |
| S11 | Quản lý ban hành | `/distribution/publish/` (DS phiên bản APPROVED) + `/versions/<id>/publish/` | `workflow.publish_version` | FR-04.01–02 |
| S12 | Quản lý phân phối | `/distribution/<publication_id>/` | `distribution.view_ack_status` (+ `manage_distribution` để thêm người nhận/nhắc) | FR-04.03–04, 09–11 |
| S13 | Chính sách cần xác nhận | `/me/policies/` + `/me/policies/<recipient_id>/` | Đăng nhập | FR-04.07–08 |
| S14 | Lịch sử xác nhận của tôi | `/me/acknowledgements/` | Đăng nhập | FR-04.12 |
| S15 | Quản lý phiên bản | `/policies/<id>/versions/` | Phạm vi xem phiên bản | FR-05.01–03, 06 |
| S16 | So sánh phiên bản | `/policies/<id>/compare/?a=<vid>&b=<vid>` | Phạm vi xem phiên bản | FR-05.04 |
| S17 | Lịch rà soát | `/reviews/schedule/` (tab: Sắp đến hạn, Quá hạn, Nhiệm vụ của tôi) + `/reviews/tasks/<id>/` | `reviews.view_review_schedule` | FR-06.01–09 |
| S18 | Quản lý thu hồi | `/reviews/withdrawals/` + `/versions/<id>/withdraw/` | `workflow.withdraw_policy` (xem: AUD) | FR-06.10–12 |
| S19 | Quản lý người dùng | `/admin-panel/users/` | `accounts.view_user` | FR-01.03, 08, 09, 15 |
| S20 | Quản lý phòng ban | `/admin-panel/departments/` | `accounts.view_department` | FR-01.05 |
| S21 | Vai trò và quyền | `/admin-panel/roles/` | `accounts.manage_role` (xem: AUD) | FR-01.06–07 |
| S22 | Trung tâm thông báo | `/notifications/` | Đăng nhập | FR-04.05 |
| S23 | Nhật ký kiểm toán | `/audit/` + `/audit/verify/` | `audit.view_auditlog` hoặc `view_security_log` | FR-07.07–09 |
| S24 | Thống kê và báo cáo | `/reports/` (versions, reviews, audit-evidence) | `reports.view_reports` | FR-08.05–09 |
| S25 | Cài đặt hệ thống | `/admin-panel/settings/` | `core.manage_settings` | FR-01, A-09 |
| + | Hồ sơ cá nhân, đổi mật khẩu | `/accounts/profile/`, `/accounts/password/` | Đăng nhập | FR-01.02, 04 |
| + | Kiểm tra toàn vẹn | `/integrity/` | `policies.verify_integrity` | FR-05.07–08 |
| + | Trang lỗi 403/404/500 | — | — | SECURITY_DESIGN §9 |

`/admin-panel/` là giao diện quản trị tự xây (không phải Django admin – ADR-017).

## 3. Mô tả màn hình (thành phần, hành động, backend)

| # | Thành phần chính | Hành động (→ service) | Xác nhận/Thông báo |
|---|---|---|---|
| S01 | Form username/mật khẩu, thông báo lỗi chung | Đăng nhập (axes + backend) | Lỗi chung; khóa tạm |
| S02 | 8 thẻ số liệu; biểu đồ theo danh mục, phòng ban, tỷ lệ xác nhận, hoạt động 30 ngày; danh sách "Việc của tôi" | Liên kết sang S07/S09/S13/S17 | — |
| S03 | Ô tìm kiếm; lọc danh mục/trạng thái/phòng ban/phân loại; bảng mã, tên, phiên bản hiện hành, trạng thái, owner, ngày rà soát | Mở S06; "Tạo chính sách" (nếu có quyền) | — |
| S04 | Form: mã, tên, danh mục, mô tả, mục đích, phạm vi (toàn tổ chức/phòng ban), owner, phòng ban phụ trách, chu kỳ rà soát, phân loại, nội dung | `create_policy` (T01) | Thành công ⇒ S05 |
| S05 | Editor Markdown 2 cột (soạn / xem trước sanitize qua POST `preview`), tệp đính kèm (danh sách + upload), trường ẩn `lock_version`, hiển thị hash hiện tại | Lưu nháp (T02); Tải lên/Gỡ tệp; Gửi thẩm định (T03, modal chọn reviewer); Hủy bản nháp (T17) | Xung đột ⇒ cảnh báo + giữ nội dung người dùng để so sánh |
| S06 | Header: mã, tên, badge trạng thái chính sách, phiên bản hiện hành, ngày hiệu lực, ngày rà soát tiếp theo, cảnh báo toàn vẹn (nếu có). Tabs. | Nút theo `available_actions`: Tạo phiên bản mới (T16), Gửi phê duyệt (T07), Ban hành (S11), Thu hồi (S18), Giao rà soát (S17), Kiểm tra toàn vẹn | Modal + toast |
| S07 | Bảng: chính sách, phiên bản, lượt, người gửi, ngày gửi, hạn | Mở S08 | — |
| S08 | Nội dung chỉ đọc + tệp; danh sách nhận xét theo lượt; form nhận xét (mục tham chiếu, nội dung) | Thêm nhận xét; Yêu cầu chỉnh sửa (T04, lý do bắt buộc); Xác nhận hoàn thành (T05) | Modal; lỗi `INTEGRITY_MISMATCH`/`ALREADY_PROCESSED` hiển thị rõ |
| S09 | Bảng chờ phê duyệt của tôi; tab "Lịch sử quyết định" | Mở S10 | — |
| S10 | Nội dung + tệp; tóm tắt thẩm định (reviewer, kết quả, nhận xét); so sánh với bản hiện hành; hash đã thẩm định vs hash hiện tại | Phê duyệt (T08); Từ chối (T09, lý do bắt buộc) | Modal hiển thị hash; nút bị ẩn nếu SoD vi phạm, kèm giải thích |
| S11 | Bảng phiên bản APPROVED chờ ban hành; form ban hành: ngày hiệu lực, hạn xác nhận, đối tượng (toàn tổ chức / phòng ban / vai trò / cá nhân) + xem trước số người nhận | Ban hành (T11); Hủy bản đã duyệt (T18) | Modal tóm tắt số người nhận, ngày hiệu lực |
| S12 | Thống kê đã/chưa xác nhận (tổng, theo phòng ban), bảng người nhận + trạng thái + thời điểm | Thêm người nhận; Nhắc người chưa xác nhận; Xuất CSV | Toast số nhắc đã gửi |
| S13 | Danh sách chính sách cần đọc (hạn, trạng thái); trang đọc: nội dung, tệp, checkbox "Tôi đã đọc và tiếp nhận…", lưu ý xác nhận ≠ hiểu/tuân thủ | Xác nhận | Toast; nút ẩn khi đã xác nhận |
| S14 | Bảng: chính sách, phiên bản, thời điểm xác nhận, hash | — | — |
| S15 | Bảng phiên bản: số, trạng thái, người tạo, lý do thay đổi, các mốc ngày; chọn 2 bản để so sánh | Xem bản cũ (chỉ đọc); So sánh | — |
| S16 | Diff theo dòng (thêm xanh/xóa đỏ + ký hiệu +/− cho người không phân biệt màu); bảng so sánh metadata | — | — |
| S17 | Tab sắp đến hạn/quá hạn (ngày còn lại/quá), nhiệm vụ của tôi; trang nhiệm vụ: form kết quả (giữ nguyên/cập nhật/đề nghị thu hồi + nhận xét) | Giao nhiệm vụ; Ghi kết quả; Tạo phiên bản cập nhật | Modal |
| S18 | Danh sách đã thu hồi (quyết định số, ngày, lý do, người); form thu hồi | Thu hồi (T14); Lưu trữ (T15) | Modal cảnh báo mạnh (nhập lại mã chính sách để xác nhận) |
| S19 | Bảng người dùng (lọc phòng ban, vai trò, trạng thái); form tạo/sửa; gán vai trò (checkbox) | Tạo; Sửa; Khóa/Mở khóa; Vô hiệu hóa; Buộc đổi MK; Gán vai trò | Modal; chặn tự gán (thông báo) |
| S20 | Cây phòng ban; form | Tạo; Sửa; Ngừng hoạt động | — |
| S21 | Danh sách vai trò; ma trận quyền (checkbox theo nhóm app) | Lưu quyền vai trò | Modal tóm tắt quyền thêm/bớt |
| S22 | Danh sách thông báo (chưa đọc in đậm), lọc | Đánh dấu đã đọc / tất cả đã đọc; mở liên kết | — |
| S23 | Bộ lọc: khoảng thời gian, người, category, action, tài nguyên, kết quả; bảng; chi tiết sự kiện (JSON changes đã redact) | Xuất CSV/PDF; Xác minh chuỗi (kết quả: số bản ghi, vị trí sai lệch đầu tiên) | Toast |
| S24 | Báo cáo lịch sử phiên bản, tình trạng rà soát, bằng chứng kiểm toán (theo chính sách: chuỗi soạn–thẩm định–phê duyệt–ban hành–xác nhận–rà soát kèm hash và audit event) | Xuất CSV/PDF | — |
| S25 | Form cấu hình: ngày cảnh báo trước hạn rà soát, hạn xác nhận mặc định, chu kỳ nhắc, bật email | Lưu | Toast; audit `SETTING_CHANGED` |

## 4. Wireframe các màn hình then chốt

**S06 – Chi tiết chính sách**
```
┌─────────────────────────────────────────────────────────────────────────────┐
│ ISPLM            [🔔 3]                                   Nguyễn Văn A ▾    │
├──────────┬──────────────────────────────────────────────────────────────────┤
│ Dashboard│ Chính sách › POL-002                                             │
│ Chính sách│ POL-002 · Chính sách quản lý mật khẩu      [Đang hiệu lực]       │
│ Cần đọc  │ Phiên bản hiện hành 1.1 · Hiệu lực 01/10/2026 · Rà soát 01/10/2027│
│ Thẩm định│ Owner: Trần B (P.ATTT) · Phạm vi: Toàn tổ chức · Nội bộ          │
│ Phê duyệt│ [Tạo phiên bản mới] [Giao rà soát] [Kiểm tra toàn vẹn] [Thu hồi] │
│ Rà soát  │ ┌Tổng quan┬Phiên bản┬Quy trình┬Phân phối┬Rà soát┬Hoạt động┐       │
│ Báo cáo  │ │ Mục đích …                                                │       │
│ Nhật ký  │ │ Nội dung (Markdown đã render)                             │       │
│          │ │ Tệp đính kèm: chinh-sach-mat-khau.pdf (1.2 MB) [Tải]       │       │
│          │ │ SHA-256: 3f9a…c21e  ✔ Khớp bản đã phê duyệt               │       │
└──────────┴──────────────────────────────────────────────────────────────────┘
```

**S10 – Phê duyệt**
```
┌ Phê duyệt POL-002 phiên bản 2.0 ─────────────────────────────────────────────┐
│ Người gửi: Lê C (tác giả) · Gửi lúc 10/12/2026 09:12                         │
│ Thẩm định lượt 2: ✔ Phạm D (09/12) ✔ Hoàng E (09/12)                         │
│ Hash đã thẩm định: 7be1…09aa   Hash hiện tại: 7be1…09aa   ✔ Trùng khớp       │
│ [Xem nội dung] [So sánh với 1.1] [Nhận xét thẩm định (5)]                    │
│ Ý kiến: [______________________________________________]                    │
│                                   [Từ chối (bắt buộc lý do)]  [Phê duyệt]    │
└──────────────────────────────────────────────────────────────────────────────┘
Modal: "Phê duyệt phiên bản 2.0 với nội dung SHA-256 7be1…09aa? Sau khi phê duyệt,
nội dung không thể thay đổi." [Hủy] [Xác nhận phê duyệt]
```

**S13 – Đọc và xác nhận**
```
┌ Chính sách cần xác nhận › POL-002 v2.0 ─────────────────── Hạn: 31/12/2026 ─┐
│ (nội dung chính sách …)                                                     │
│ Tệp: chinh-sach-mat-khau-v2.pdf [Tải]                                       │
│ ☐ Tôi xác nhận đã nhận và đọc chính sách này.                               │
│ ⓘ Xác nhận tiếp nhận không đồng nghĩa với việc hệ thống chứng minh bạn đã   │
│   hiểu hoặc tuân thủ chính sách.                                            │
│                                                     [Xác nhận tiếp nhận]    │
└─────────────────────────────────────────────────────────────────────────────┘
```

**S02 – Dashboard (Approver/Auditor)**
```
┌Tổng 10┐┌Hiệu lực 6┐┌Bản nháp 1┐┌Chờ TĐ 1┐┌Chờ PD 1┐┌Sắp hạn 1┐┌Quá hạn 1┐┌Thu hồi 1┐
┌ Theo danh mục (bar) ─────────┐┌ Theo phòng ban (bar) ───────┐
┌ Tỷ lệ xác nhận (bar ngang theo chính sách, %) ─┐┌ Hoạt động 30 ngày (line) ┐
┌ Việc của tôi: 2 chờ phê duyệt · 1 chờ ban hành ┐
```
(Số trên wireframe chỉ minh họa bố cục; giá trị thật lấy từ CSDL.)
