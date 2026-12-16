# Hướng dẫn sử dụng – từ cài đặt đến demo sản phẩm

Tài liệu này dành cho người lần đầu tiếp xúc với hệ thống ISPLM (quản lý vòng đời chính sách an toàn thông tin). Hãy làm lần lượt từ đầu đến cuối. Sau khoảng 15–20 phút, bạn sẽ có hệ thống chạy trên máy mình với dữ liệu mẫu và có thể tự trình diễn toàn bộ vòng đời của một chính sách.

Mục lục:

1. [Chuẩn bị](#1-chuẩn-bị)
2. [Cài đặt](#2-cài-đặt)
3. [Tạo dữ liệu demo và chạy hệ thống](#3-tạo-dữ-liệu-demo-và-chạy-hệ-thống)
4. [Làm quen giao diện](#4-làm-quen-giao-diện)
5. [Demo vòng đời một chính sách](#5-demo-vòng-đời-một-chính-sách)
6. [Demo các tình huống an toàn](#6-demo-các-tình-huống-an-toàn)
7. [Làm lại từ đầu, dừng hệ thống](#7-làm-lại-từ-đầu-dừng-hệ-thống)
8. [Xử lý sự cố](#8-xử-lý-sự-cố)

---

## 1. Chuẩn bị

| Cần có | Ghi chú |
|---|---|
| **Python 3.12 trở lên** | Đã thử với 3.13 và 3.14. Tải tại python.org. Trên Windows, khi cài nhớ tích "Add python.exe to PATH". |
| **Git** | Để tải mã nguồn. Có thể tải file ZIP từ GitHub thay cho Git. |
| Trình duyệt | Chrome, Edge hoặc Firefox |
| Kết nối Internet | Chỉ cần khi cài thư viện (bước 2.2) |

Bạn **không cần** cài PostgreSQL hay Docker. Ở chế độ chạy trên máy cá nhân, hệ thống dùng SQLite, là một file cơ sở dữ liệu nằm trong thư mục `var/`.

Kiểm tra Python đã cài đúng bằng lệnh sau. Trên Windows, mở **PowerShell**:

```powershell
py --version        # Windows
python3 --version   # macOS / Linux
```

---

## 2. Cài đặt

Các lệnh trong tài liệu được viết cho **Windows PowerShell**. Nếu dùng macOS/Linux, hãy xem ghi chú bên dưới mỗi khối lệnh.

### 2.1. Tải mã nguồn

```powershell
git clone https://github.com/tuankhai31705/he_thong_quan_li_chinh_sach.git
cd he_thong_quan_li_chinh_sach
```

Mọi lệnh tiếp theo đều chạy **từ thư mục gốc này**, trừ khi được ghi khác.

### 2.2. Tạo môi trường ảo và cài thư viện

```powershell
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements\dev.txt
```

> macOS/Linux: `python3 -m venv .venv` và `.venv/bin/python -m pip install -r requirements/dev.txt`

Bước cài thư viện mất khoảng 1–2 phút.

### 2.3. Tạo file cấu hình `.env`

```powershell
.venv\Scripts\python scripts\init_env.py
```

Lệnh này tạo file `.env` từ mẫu `.env.example` và tự sinh 3 khóa bí mật ngẫu nhiên. Không đưa file `.env` lên Git.

Tiếp theo, mở file `.env` bằng một trình soạn thảo (Notepad, VS Code…) và sửa **một dòng** để bật dữ liệu demo:

```
DEMO_DATA_ENABLED=true
```

> Chỉ bật cờ này trên máy demo. Nếu cờ này bật, cấu hình production sẽ từ chối khởi động.

### 2.4. Tạo cơ sở dữ liệu

```powershell
cd src
..\.venv\Scripts\python manage.py migrate
```

> macOS/Linux: `cd src` rồi `../.venv/bin/python manage.py migrate`

Thấy một loạt dòng `Applying ... OK` là thành công.

---

## 3. Tạo dữ liệu demo và chạy hệ thống

Vẫn ở trong thư mục `src`:

```powershell
..\.venv\Scripts\python manage.py seed_demo
```

Lệnh chạy khoảng 20–30 giây. Cuối cùng nó in ra một dòng như sau:

```
Mật khẩu chung của tài khoản demo_*: xxxxxxxxxxxxxxxx
```

**Hãy chép lại mật khẩu này.** Mọi tài khoản demo dùng chung mật khẩu đó, và nó chỉ được in **một lần**.

Lệnh tạo sẵn một tổ chức giả lập gồm:
- 5 phòng ban: IT, HR, FIN, OPS, SEC;
- 30 tài khoản;
- 11 chính sách, từ POL-101 đến POL-111, ở đủ các trạng thái: bản nháp, chờ thẩm định, chờ phê duyệt, đang hiệu lực, đã thu hồi, đã lưu trữ…

Khởi động web server:

```powershell
..\.venv\Scripts\python manage.py runserver
```

Mở trình duyệt tại **http://127.0.0.1:8000**. Trang đăng nhập có biểu ngữ "MÔI TRƯỜNG DEMO – DỮ LIỆU GIẢ LẬP".

### Tài khoản demo

| Vai trò | Tài khoản | Dùng để |
|---|---|---|
| Quản trị viên | `demo_admin` | Quản lý người dùng, phòng ban, vai trò |
| Tác giả | `demo_author_sec`, `demo_author_it`, `demo_author_hr` | Soạn chính sách, gửi thẩm định/phê duyệt |
| Người thẩm định | `demo_reviewer_it`, `demo_reviewer_sec`, `demo_reviewer_fin` | Nhận xét, đánh giá đạt hoặc yêu cầu sửa |
| Người phê duyệt | `demo_approver1`, `demo_approver2` | Phê duyệt, ban hành, rà soát, thu hồi |
| Nhân viên | `demo_emp_hr1`, `demo_emp_it1`, … | Đọc và xác nhận đã đọc chính sách |
| Kiểm toán viên | `demo_auditor1`, `demo_auditor2` | Xem nhật ký, kiểm tra toàn vẹn, báo cáo (chỉ đọc) |

> **Mẹo khi demo:** mỗi vai trò mở một **cửa sổ ẩn danh riêng**, hoặc dùng các trình duyệt khác nhau. Như vậy bạn chuyển vai trò nhanh mà không phải đăng xuất rồi đăng nhập lại.

---

## 4. Làm quen giao diện

- **Menu bên trái chỉ hiện chức năng mà vai trò hiện tại được phép dùng.** Ví dụ, nhân viên chỉ thấy "Chính sách", "Thông báo" và "Cần xác nhận".
- **Biểu tượng chuông (Thông báo)** cho biết việc cần làm, ví dụ "có yêu cầu thẩm định mới".
- Trang chi tiết một chính sách có khung **"Quy trình"**. Khung này chỉ hiện những nút mà bạn được làm ở trạng thái hiện tại, ví dụ "Gửi thẩm định", "Gửi phê duyệt", "Ban hành", "Thu hồi chính sách".
- Nếu gõ thẳng địa chỉ một trang ngoài quyền, bạn sẽ nhận **403** (thiếu quyền) hoặc **404** (chính sách ngoài phạm vi). Sự việc được ghi vào nhật ký kiểm toán.

Các trạng thái của một chính sách:

```
Bản nháp → Chờ thẩm định → (Cần chỉnh sửa ↺) → Đã thẩm định → Chờ phê duyệt → Đã phê duyệt
        → Hiệu lực → Đã thay thế (khi có phiên bản mới) / Đã thu hồi → Đã lưu trữ
```

---

## 5. Demo vòng đời một chính sách

Kịch bản dưới đây đi trọn một vòng: tạo chính sách mới **POL-201 "Chính sách quản lý mật khẩu"**, rồi soạn, thẩm định, phê duyệt, ban hành và để nhân viên xác nhận đã đọc. Thời gian khoảng 15 phút.

### Bước 1 – Quản trị viên xem tổ chức (`demo_admin`)
1. Đăng nhập `demo_admin`.
2. Vào **Người dùng**: thấy 30 tài khoản.
3. Vào **Vai trò và quyền**: mỗi vai trò có tập quyền riêng.
4. Lưu ý rằng quản trị viên **không** có quyền soạn hay duyệt chính sách. Đây là nguyên tắc tách nhiệm vụ.

### Bước 2 – Tác giả tạo chính sách (`demo_author_sec`)
1. Đăng nhập `demo_author_sec`, vào **Chính sách** rồi bấm **Tạo chính sách**.
2. Nhập các trường sau:
   - mã `POL-201` (bắt buộc theo dạng `POL-` + 3–6 chữ số);
   - tên "Chính sách quản lý mật khẩu";
   - chọn danh mục và phân loại;
   - phạm vi áp dụng: toàn tổ chức;
   - mục đích, phạm vi và nội dung. Nội dung viết bằng Markdown, ví dụ `## Điều 1`.
3. Bấm **Tạo chính sách**. Chính sách ở trạng thái **Bản nháp**, phiên bản 1.0, đã có mã băm SHA-256.
4. *(Tùy chọn)* Tải một tệp PDF/DOCX đính kèm, tối đa 10 MB.

### Bước 3 – Gửi thẩm định
1. Trên trang chính sách, trong khung **Quy trình**, chọn người thẩm định `demo_reviewer_it` rồi bấm **Gửi thẩm định**.
2. Trạng thái chuyển sang **Chờ thẩm định**. Nội dung bị khóa, tác giả không sửa được nữa.

### Bước 4 – Thẩm định yêu cầu sửa (`demo_reviewer_it`)
1. Đăng nhập `demo_reviewer_it`, vào **Chờ thẩm định** rồi mở POL-201.
2. Nhập một nhận xét, ví dụ "Cần nêu độ dài tối thiểu của mật khẩu", rồi bấm **Thêm nhận xét**.
3. Bấm **Yêu cầu chỉnh sửa**. Trạng thái chuyển sang **Cần chỉnh sửa**.

### Bước 5 – Tác giả sửa và gửi lại (`demo_author_sec`)
1. Mở POL-201. Tác giả thấy nhận xét, sửa nội dung rồi bấm **Lưu bản nháp**.
2. Bấm **Gửi thẩm định** lại cho `demo_reviewer_it`.

### Bước 6 – Thẩm định đạt (`demo_reviewer_it`)
1. Vào **Chờ thẩm định**, mở POL-201 rồi bấm **Hoàn tất thẩm định (đạt)**.
2. Trạng thái chuyển sang **Đã thẩm định**.

### Bước 7 – Gửi phê duyệt (`demo_author_sec`)
1. Trong khung **Quy trình**, chọn người phê duyệt `demo_approver1` rồi bấm **Gửi phê duyệt**.
2. Người phê duyệt phải khác tác giả và khác người đã thẩm định. Nếu chọn sai, hệ thống từ chối.

### Bước 8 – Phê duyệt (`demo_approver1`)
1. Đăng nhập `demo_approver1`, vào **Chờ phê duyệt**, mở POL-201 rồi bấm **Phê duyệt**.
2. Trạng thái chuyển sang **Đã phê duyệt**. Chữ ký phê duyệt (HMAC) được gắn với mã băm nội dung, nên nội dung không thể bị sửa sau đó.

### Bước 9 – Ban hành (`demo_approver1`)
1. Vào **Ban hành** (hoặc khung Quy trình của POL-201) rồi bấm **Ban hành**.
2. Nhập các trường sau rồi bấm **Ban hành**:
   - ngày hiệu lực **hôm nay**;
   - hạn xác nhận khoảng 14 ngày sau;
   - tích **Toàn tổ chức**.
3. Trạng thái chuyển sang **Hiệu lực**. Mọi nhân viên nhận được yêu cầu xác nhận đã đọc.

> Nếu chọn ngày hiệu lực trong tương lai, chính sách sẽ tự chuyển sang Hiệu lực khi đến ngày. Việc chuyển này cần tiến trình lập lịch chạy, nên khi demo hãy chọn **hôm nay**.

### Bước 10 – Nhân viên xác nhận (`demo_emp_hr1`)
1. Đăng nhập `demo_emp_hr1`, vào **Cần xác nhận** rồi mở POL-201.
2. Đọc nội dung, tích **"Tôi đã đọc và tiếp nhận nội dung chính sách này"** rồi bấm **Xác nhận**.
3. Trạng thái của nhân viên chuyển sang **Đã xác nhận**. Xác nhận gắn với đúng phiên bản 1.0.

### Bước 11 – Theo dõi tỷ lệ xác nhận (`demo_approver1`)
- Mở **Tổng quan**, hoặc vào trang POL-201 rồi chọn **Xem phân phối và xác nhận**. Tại đây xem ai đã và chưa xác nhận, và có thể gửi nhắc nhở.

### Bước 12 – Phiên bản mới và so sánh (`demo_author_sec`)
1. Mở POL-201, bấm **Tạo phiên bản mới** (chọn điều chỉnh nhỏ, nên số phiên bản sẽ là 1.1), nhập lý do rồi sửa nội dung.
2. Lặp lại các bước 3 → 9 cho phiên bản 1.1. Có thể bỏ qua vòng yêu cầu sửa.
3. Sau khi ban hành, bản 1.0 chuyển sang **Đã thay thế** và bản 1.1 chuyển sang **Hiệu lực**.
4. Trên trang chính sách, bấm **So sánh** để xem đoạn đã thay đổi giữa 1.0 và 1.1.

### Bước 13 – Kiểm toán (`demo_auditor1`)
1. Vào **Toàn vẹn** rồi bấm **Kiểm tra toàn bộ phiên bản**. Kết quả: 0 sai lệch.
2. Vào **Nhật ký kiểm toán** để xem mọi thao tác vừa làm, gồm ai làm, lúc nào và kết quả. Có thể lọc theo hành động.
3. Bấm **Xác minh chuỗi** để kiểm tra nhật ký không bị sửa. Kết quả phải là chuỗi hợp lệ.
4. Bấm **Xuất CSV**. File mở được bằng Excel.
5. Vào **Báo cáo** để xem lịch sử phiên bản và tình trạng xác nhận.

### Bước 14 – Rà soát và thu hồi (`demo_approver1`)
1. Vào **Lịch rà soát**, chọn một chính sách, rồi bấm **Giao nhiệm vụ** rà soát cho một người.
2. Mở chính sách **POL-102** (đang hiệu lực) rồi bấm **Thu hồi chính sách**. Nhập:
   - lý do;
   - số và ngày quyết định;
   - **mã chính sách** một lần nữa để xác nhận.
3. POL-102 chuyển sang **Đã thu hồi**. Sau đó chính sách này có thể được lưu trữ. Hệ thống không có chức năng xóa vĩnh viễn.

---

## 6. Demo các tình huống an toàn

Phần này cho thấy hệ thống **chặn** các hành vi sai.

| # | Tình huống | Cách làm | Kết quả mong đợi |
|---|---|---|---|
| S1 | Tác giả tự thẩm định | Đăng nhập `demo_author_it`, mở **POL-108** (bản nháp) và xem danh sách người thẩm định trong khung Quy trình | Tác giả không có trong danh sách. Nếu gửi yêu cầu giả mạo chọn chính mình, backend vẫn từ chối với lỗi vi phạm tách nhiệm vụ (chứng minh bằng test `test_s1_…` bên dưới) |
| S2 | Xem chính sách ngoài phạm vi | Đăng nhập `demo_emp_it1`, mở **POL-103** (chính sách mật, chỉ phòng IT) và **chép địa chỉ trang**. Đăng nhập `demo_emp_hr1` ở cửa sổ khác rồi dán địa chỉ đó | Nhân viên IT xem được. Nhân viên HR nhận **404**, và nhật ký kiểm toán có bản ghi `ACCESS_DENIED` |
| S3 | Sửa nội dung sau khi duyệt | Sau bước 8, thử sửa nội dung POL-201 | Không có nút sửa. Nếu gõ thẳng địa chỉ trang sửa thì bị từ chối |
| S4 | Tải tệp độc hại | Đổi tên một tệp `.exe` thành `.pdf` rồi tải lên làm tệp đính kèm của một bản nháp | Bị từ chối, không lưu tệp, có nhật ký `ATTACHMENT_REJECTED` |
| S5 | Dò mật khẩu | Ở trang đăng nhập, nhập sai mật khẩu của một tài khoản **5 lần** | Lần thứ 6 bị chặn 15 phút. Thông báo lỗi chung chung, không lộ tài khoản có tồn tại hay không (cách mở khóa xem mục 8) |
| S6 | Sửa trực tiếp CSDL | Cần can thiệp vào cơ sở dữ liệu, nên dùng test tự động (bên dưới) | Kiểm tra toàn vẹn phát hiện nội dung bị sửa. Xác minh chuỗi phát hiện nhật ký bị sửa |

Toàn bộ kịch bản ở mục 5 và 6 cũng đã được tự động hóa thành test. Nếu không có trình duyệt hoặc muốn chứng minh nhanh, mở một cửa sổ PowerShell khác, rồi chạy từ thư mục `src`:

```powershell
..\.venv\Scripts\python -m pytest apps/core/tests/test_demo_scenario.py apps/core/tests/test_demo_safety.py -v
```

Chạy toàn bộ bộ kiểm thử (khoảng 3–4 phút): `..\.venv\Scripts\python -m pytest`. Kết quả mong đợi: 354 passed, 4 skipped. Bốn test bị bỏ qua chỉ chạy trên PostgreSQL.

---

## 7. Làm lại từ đầu, dừng hệ thống

- **Dừng server:** bấm `Ctrl + C` trong cửa sổ đang chạy `runserver`.
- **Chạy lại lần sau:** chỉ cần `cd src` rồi chạy `..\.venv\Scripts\python manage.py runserver`. Dữ liệu vẫn còn.
- **Xóa dữ liệu để demo lại từ đầu:**
  1. Dừng server.
  2. Xóa file `var\db.sqlite3` cùng các thư mục `var\private_media` và `var\audit_checkpoints`.
  3. Chạy lại `migrate` và `seed_demo` (mục 2.4 và 3).
  4. Mật khẩu demo **mới** sẽ được in ra.

  > Lệnh `seed_demo` từ chối chạy nếu dữ liệu demo đã tồn tại, để tránh ghi đè.

---

## 8. Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| `py` hoặc `python` không được nhận diện | Cài lại Python và tích "Add python.exe to PATH", rồi mở lại PowerShell |
| PowerShell báo lỗi về "execution policy" | Hướng dẫn này không cần kích hoạt môi trường ảo (luôn gọi `.venv\Scripts\python`). Nếu vẫn muốn kích hoạt: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `.env already exists` | File `.env` đã có từ trước, giữ nguyên. Chỉ dùng `init_env.py --force` nếu muốn tạo khóa mới |
| `seed_demo chỉ chạy khi DEMO_DATA_ENABLED=true` | Chưa sửa dòng `DEMO_DATA_ENABLED=true` trong `.env` (mục 2.3) |
| `Dữ liệu demo đã tồn tại` | Đã seed rồi. Dùng mật khẩu đã in lần trước, hoặc làm lại theo mục 7 |
| Quên mật khẩu demo | Làm lại theo mục 7 |
| Bị khóa đăng nhập sau khi nhập sai nhiều lần | Đợi 15 phút, hoặc chạy `..\.venv\Scripts\python manage.py axes_reset` trong thư mục `src` |
| Cổng 8000 đang bị dùng | `..\.venv\Scripts\python manage.py runserver 8001` rồi mở http://127.0.0.1:8001 |
| Trang báo 403/404 | Vai trò đang dùng không có quyền, hoặc chính sách ngoài phạm vi. Đổi sang đúng tài khoản trong kịch bản |
| Không thấy nút mong muốn trong khung Quy trình | Chính sách chưa ở đúng trạng thái, hoặc bạn đang đăng nhập sai vai trò. Xem lại thứ tự các bước ở mục 5 |
| Trang lỗi 500 | Ghi lại mã yêu cầu hiển thị trên trang, rồi xem cửa sổ đang chạy `runserver` để biết lỗi |

---

Thông tin khác (công nghệ, kiến trúc, triển khai bằng Docker/PostgreSQL, sao lưu và phục hồi, kết quả kiểm thử, hạn chế) xem trong [README.md](README.md).
