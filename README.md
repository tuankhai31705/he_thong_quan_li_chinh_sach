# Hệ thống quản lý vòng đời chính sách an toàn thông tin (ISPLM)

> Đồ án môn học – Đề tài: **Xây dựng hệ thống quản lý vòng đời chính sách an toàn thông tin cho tổ chức.**
>
> Người mới: đọc **[HUONG_DAN_SU_DUNG.md](HUONG_DAN_SU_DUNG.md)**, gồm các bước từ cài đặt đến demo sản phẩm.

Ứng dụng web quản lý tập trung chính sách ATTT qua toàn bộ vòng đời: soạn thảo → thẩm định → phê duyệt → ban hành → phổ biến/xác nhận đã đọc → rà soát định kỳ → thay thế/thu hồi → lưu trữ. Hệ thống có kiểm soát phiên bản, phân tách trách nhiệm (SoD), kiểm tra toàn vẹn bằng SHA-256 và nhật ký kiểm toán không sửa được.

## 1. Chức năng (8 module)

| # | Module | Nội dung chính |
|---|---|---|
| 01 | Tài khoản & phân quyền | Người dùng, phòng ban, 6 vai trò (Quản trị, Tác giả, Thẩm định, Phê duyệt, Nhân viên, Kiểm toán viên), khóa tài khoản khi đăng nhập sai nhiều lần |
| 02 | Chính sách & phiên bản | Soạn thảo Markdown, tệp đính kèm, tạo phiên bản mới, so sánh 2 phiên bản |
| 03 | Quy trình (Workflow Engine) | 15 chuyển trạng thái, mọi thay đổi trạng thái chỉ đi qua engine; tác giả không tự thẩm định/phê duyệt |
| 04 | Phổ biến & xác nhận | Ban hành tới phòng ban/người dùng, nhân viên xác nhận đã đọc, nhắc hạn |
| 05 | Toàn vẹn | Băm SHA-256 nội dung và tệp, kiểm tra định kỳ, phát hiện sửa đổi trái phép |
| 06 | Rà soát định kỳ | Giao rà soát, nhắc hạn, kết quả rà soát |
| 07 | Báo cáo | Báo cáo tình trạng chính sách, tỷ lệ xác nhận; xuất CSV/PDF |
| 08 | Thông báo | Thông báo trong ứng dụng và email |

Ngoài ra: **nhật ký kiểm toán** chỉ ghi thêm (trigger CSDL chặn sửa/xóa), có chuỗi băm + HMAC và chức năng xác minh.

## 2. Công nghệ và kiến trúc

- Python, Django 5.2 LTS, Django Templates + Bootstrap 5 (tự lưu trữ, không CDN).
- SQLite khi chạy trên máy cá nhân; bộ kiểm thử cũng được chạy trên PostgreSQL 16 (trong CI).
- Bảo mật: Argon2 (mật khẩu), django-axes (chống dò mật khẩu), CSP không có JS/CSS nội tuyến, nh3 (lọc HTML từ Markdown).
- Kiểm thử và chất lượng mã: pytest-django, ruff, bandit, pip-audit, GitHub Actions.

Kiến trúc: một ứng dụng Django nguyên khối, chia app theo module. Logic nghiệp vụ nằm trong `services.py`; view chỉ nhận request và gọi service. Quyền được kiểm tra ở backend với nguyên tắc từ chối mặc định. Truy cập ngoài phạm vi trả 404 và ghi nhật ký; thiếu quyền trả 403.

```
src/config/        cấu hình (base/dev/test/prod), urls
src/apps/core/     middleware bảo mật, log, healthz, lập lịch, dữ liệu demo
src/apps/audit/    nhật ký kiểm toán (hash chain + HMAC, checkpoint)
src/apps/accounts/ Module 01
src/apps/{policies,workflow,distribution,integrity,reviews,reports,notifications}/  Module 02–08
src/templates/     giao diện
scripts/           init_env.py, backup.sh, restore.sh, loadtest.py
.github/workflows/ci.yml   CI: lint, bảo mật, test trên SQLite và PostgreSQL
```

## 3. Cài đặt và chạy (máy cá nhân, SQLite)

Cần Python 3.12 trở lên. Trên Windows (PowerShell), tại thư mục gốc của repo:

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements\dev.txt
.venv\Scripts\python scripts\init_env.py     # tạo .env với secret ngẫu nhiên (không commit)
```

Muốn có dữ liệu mẫu để trình diễn, mở `.env` và đặt `DEMO_DATA_ENABLED=true`. Chỉ bật cờ này khi demo, vì cấu hình production sẽ từ chối khởi động nếu cờ này đang bật. Sau đó:

```powershell
cd src
..\.venv\Scripts\python manage.py migrate
..\.venv\Scripts\python manage.py seed_demo      # in ra mật khẩu chung của các tài khoản demo_*
..\.venv\Scripts\python manage.py runserver
```

Mở trình duyệt tại http://127.0.0.1:8000. Nếu không dùng dữ liệu demo, tạo tài khoản quản trị bằng lệnh sau:
`manage.py create_admin --username <tên> --email <email> --full-name "<họ tên>"`.

## 4. Tài khoản demo

Lệnh `seed_demo` tạo 5 phòng ban, 30 tài khoản và 11 chính sách (POL-101 đến POL-111) ở đủ các trạng thái. Mọi tài khoản dùng chung một mật khẩu ngẫu nhiên, được in ra khi chạy lệnh.

| Vai trò | Tài khoản |
|---|---|
| Quản trị | `demo_admin` |
| Tác giả | `demo_author_sec`, `demo_author_it`, `demo_author_hr` |
| Người thẩm định | `demo_reviewer_it`, `demo_reviewer_sec`, `demo_reviewer_fin` |
| Người phê duyệt/ban hành | `demo_approver1`, `demo_approver2` |
| Nhân viên | `demo_emp_hr1`, `demo_emp_it1`, … |
| Kiểm toán viên | `demo_auditor1`, `demo_auditor2` |

## 5. Kịch bản trình diễn ngắn

1. `demo_author_sec` tạo chính sách mới, soạn nội dung rồi **gửi thẩm định** cho `demo_reviewer_it`. Từ lúc này nội dung bị khóa.
2. `demo_reviewer_it` nhận xét, rồi **yêu cầu sửa** hoặc **hoàn tất thẩm định**.
3. Tác giả **gửi phê duyệt** cho `demo_approver1`. Người phê duyệt **phê duyệt**, rồi **ban hành** tới các phòng ban.
4. `demo_emp_hr1` vào **Cần xác nhận**, đọc chính sách và **xác nhận đã đọc**.
5. `demo_auditor1` xem nhật ký kiểm toán, **xác minh chuỗi nhật ký**, chạy **kiểm tra toàn vẹn** và xuất báo cáo CSV.
6. Các tình huống an toàn có thể thử:
   - tác giả tự chọn mình làm người thẩm định → bị từ chối (SoD);
   - `demo_emp_hr1` mở URL của chính sách mật POL-103 (chỉ dành cho IT) → 404, có ghi nhật ký;
   - sửa trực tiếp nội dung trong CSDL → kiểm tra toàn vẹn phát hiện.

Các bước trên đã được tự động hóa: `pytest apps/core/tests/test_demo_scenario.py apps/core/tests/test_demo_safety.py`.

## 6. Sao lưu và phục hồi (PostgreSQL)

```bash
DATABASE_URL=postgres://... scripts/backup.sh [thư_mục_sao_lưu]
DATABASE_URL=postgres://.../csdl_trống scripts/restore.sh <thư_mục_bản_sao> [media_dir] [checkpoint_dir]
```

- `backup.sh` tạo `pg_dump`, nén tệp đính kèm và checkpoint nhật ký, rồi ghi `SHA256SUMS`.
- `restore.sh` kiểm tra checksum và chỉ phục hồi vào CSDL trống. Sau khi phục hồi, script tự chạy `verify_integrity` và `verify_audit_chain`.

## 7. Kiểm thử

```powershell
.venv\Scripts\python -m pytest --cov      # từ thư mục gốc, dùng SQLite
.venv\Scripts\ruff check src scripts
```

Kết quả gần nhất (2026-12-30):

| Hạng mục | Kết quả |
|---|---|
| SQLite | 367 passed, 4 skipped (4 test chỉ dành cho PostgreSQL) |
| Độ phủ mã | 94% |
| PostgreSQL 16 (chạy trong CI) | Đạt |
| Trình duyệt thật (Chrome, Edge; 2026-12-19) | 154/155 ca đạt. Ca còn lại là lỗi mức thấp: form Ban hành hiện tên vai trò bằng tiếng Anh |
| CI (GitHub Actions) | Test SQLite và PostgreSQL đạt. Job lint/bảo mật dừng ở bước pip-audit (xem dòng dưới) |
| ruff, bandit | Sạch |
| pip-audit | 1 lỗ hổng: `pillow` 13.0.0, CVE-2026-137940, chưa có bản vá. Lỗi nằm ở `ImageMath`, thành phần mà mã nguồn hệ thống không gọi tới |

## 8. Hạn chế

- **Hiệu năng chưa được chứng minh.** Với 30 người dùng đồng thời trên `runserver`, p95 là 1,8–4,4 giây, chưa đạt mục tiêu. Chưa đo trên Gunicorn + PostgreSQL thật.
- **Một số phần mới kiểm thử ở mức giả lập:** gửi email (dùng máy nhận thư cục bộ), các mốc thời gian (ngày hiệu lực, hạn rà soát, hết phiên sau 30 phút). Chưa thử trên Firefox và Safari.
- **Chưa có chức năng khôi phục phiên bản cũ.** Hệ thống chỉ cho xem và so sánh các phiên bản.
- **Checkpoint nhật ký kiểm toán lưu trên cùng máy chủ.** Kẻ có quyền quản trị máy chủ có thể xóa cả phần cuối nhật ký lẫn checkpoint. Nên chép checkpoint ra nơi khác.
- **Role PostgreSQL chưa tách** thành role migrate và role ứng dụng.
- Đây là đồ án môn học. Hệ thống có đối chiếu với ISO/IEC 27001/27002 và NIST CSF, nhưng **không tuyên bố đạt chứng nhận** ISO/IEC 27001.
