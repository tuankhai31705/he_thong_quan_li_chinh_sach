# USER_GUIDE – Hướng dẫn sử dụng theo vai trò

Cập nhật: 2026-12-16 (Phase 14). Nội dung viết theo menu và biểu mẫu trong mã nguồn và đã đối chiếu với kịch bản demo tự động (DEMO_SCENARIO). **Chưa được kiểm tra bằng thao tác trên trình duyệt thật hay có người dùng thử**; ảnh chụp màn hình chưa có.

## 1. Chung cho mọi người dùng

- **Đăng nhập** tại `/accounts/login/`. Tài khoản mới (và sau khi quản trị viên đặt lại) bắt buộc đổi mật khẩu ở lần đăng nhập đầu: tối thiểu 12 ký tự, không quá đơn giản. Sai mật khẩu 5 lần ⇒ tài khoản tạm bị chặn 15 phút; thông báo lỗi luôn chung chung.
- **Đăng xuất** chỉ bằng nút (POST); phiên tự hết hạn khi không hoạt động.
- Menu bên trái **chỉ hiện chức năng bạn được phép dùng**. Gõ trực tiếp địa chỉ trang ngoài quyền sẽ nhận 403 hoặc 404 và sự việc được ghi nhật ký.
- **Thông báo** (biểu tượng chuông): việc cần làm, kết quả xử lý; "Đánh dấu đã đọc" từng thông báo hoặc tất cả.
- **Hồ sơ cá nhân** (`/accounts/profile/`): chỉ sửa họ tên, chức danh, số điện thoại. Email, phòng ban, vai trò do quản trị viên quản lý.
- Mọi thao tác quan trọng đều được ghi vào nhật ký kiểm toán, bất kể thành công hay bị từ chối.

## 2. Nhân viên (Employee)

1. **Chính sách**: xem các chính sách đang hiệu lực áp dụng cho phòng ban của bạn (chính sách mật chỉ hiện với phòng ban được phạm vi). Mở chi tiết để đọc nội dung, tải tệp đính kèm, xem lịch sử phiên bản đã ban hành.
2. **Cần xác nhận**: danh sách chính sách bạn phải đọc. Mở chính sách → đọc → tích "Tôi đã đọc và tiếp nhận nội dung chính sách này" → *Xác nhận*. Xác nhận gắn với **đúng phiên bản** và mã băm nội dung; khi có phiên bản mới bạn sẽ phải xác nhận lại. Quá hạn sẽ có nhắc nhở (thông báo, email nếu bật).
3. **Lịch sử xác nhận** của bạn xem trong mục xác nhận của tôi.

## 3. Tác giả chính sách (Policy Author)

1. **Tạo chính sách**: Chính sách → *Tạo chính sách*. Nhập mã (dạng `POL-123`, 3–6 chữ số), tên, danh mục, phân loại (Công khai/Nội bộ/Mật), phòng ban phụ trách, phạm vi (toàn tổ chức hoặc chọn phòng ban), chu kỳ rà soát, mục đích, phạm vi, nội dung (Markdown; có xem trước). Kết quả: chính sách ở trạng thái *Bản nháp*, phiên bản 1.0.
2. **Sửa bản nháp** chỉ khi *Bản nháp* hoặc *Cần chỉnh sửa*. Hệ thống dùng khóa phiên bản: nếu người khác vừa lưu, bạn sẽ được báo xung đột và cần tải lại.
3. **Tệp đính kèm**: tối đa 5 tệp PDF/DOCX, mỗi tệp ≤ 10 MB; tệp có macro, cấu trúc lạ hoặc sai định dạng bị từ chối.
4. **Gửi thẩm định** → chọn một hoặc nhiều người thẩm định (không được là chính bạn). Từ lúc này **nội dung bị khóa**. Có thể *Thu hồi yêu cầu* nếu chưa ai quyết định.
5. Nếu bị *Yêu cầu chỉnh sửa*: đọc nhận xét, sửa, gửi lại. Sau khi *Đã thẩm định* → **Gửi phê duyệt** → chọn người phê duyệt (không phải tác giả hoặc người thẩm định).
6. **Phiên bản mới**: trên chính sách đang hiệu lực chọn *Tạo phiên bản mới* (điều chỉnh nhỏ 1.x hoặc thay đổi lớn), nhập lý do. Bản đang hiệu lực vẫn có hiệu lực cho tới khi bản mới được ban hành. Dùng *So sánh* để xem khác biệt giữa hai phiên bản.
7. Bạn **không thể** tự thẩm định, tự phê duyệt hay tự ban hành phiên bản mình soạn (tách nhiệm vụ).

## 4. Người thẩm định (Policy Reviewer)

- **Chờ thẩm định**: danh sách yêu cầu được giao. Mở yêu cầu để đọc nội dung, *Thêm nhận xét* (có thể ghi mục tham chiếu; nhận xét không sửa/xóa được), rồi chọn *Hoàn tất thẩm định* hoặc *Yêu cầu chỉnh sửa* (bắt buộc ghi lý do).
- Chỉ người được giao trong lượt thẩm định đang mở mới xử lý được.

## 5. Người phê duyệt / ban hành (Policy Approver)

- **Chờ phê duyệt**: mở yêu cầu → xem nội dung và nhận xét thẩm định → *Phê duyệt* hoặc *Từ chối* (từ chối bắt buộc ghi lý do). Chữ ký phê duyệt gắn với mã băm nội dung.
- **Ban hành**: chính sách *Đã phê duyệt* → chọn ngày hiệu lực (không ở quá khứ), hạn xác nhận, đối tượng nhận (toàn tổ chức/phòng ban/vai trò/người dùng), ghi chú. Ngày hiệu lực là hôm nay ⇒ hiệu lực ngay; tương lai ⇒ tự chuyển hiệu lực khi đến ngày (bộ lập lịch kiểm tra 15 phút/lần). Trang ban hành cho theo dõi tỷ lệ xác nhận, **nhắc nhở** (có giới hạn tần suất) và *Thêm đối tượng* sau ban hành.
- **Lịch rà soát**: giao nhiệm vụ rà soát định kỳ cho một người; người được giao ghi kết quả (giữ nguyên/cần cập nhật/thu hồi). Kết quả "cần cập nhật" cho phép tạo phiên bản mới.
- **Thu hồi**: chính sách đang hiệu lực → nhập lý do, số và ngày quyết định, nhập lại mã chính sách để xác nhận. Thu hồi đóng các bản nháp/yêu cầu đang dở của chính sách đó. Người đã soạn phiên bản đó không được thu hồi chính phiên bản của mình. Chính sách đã thu hồi có thể *Lưu trữ*; không có xóa vĩnh viễn.
- **Tổng quan** và **Báo cáo**: số liệu theo phạm vi của bạn; xuất CSV/PDF.

## 6. Kiểm toán viên (Auditor)

- Chỉ **đọc**: không có thao tác ghi nghiệp vụ.
- **Nhật ký kiểm toán**: lọc theo thời gian, người, nhóm, hành động, tài nguyên, kết quả; xem chi tiết một sự kiện; *Xuất CSV/PDF* (việc xuất cũng được ghi lại).
- **Xác minh chuỗi**: kiểm tra băm liên kết, chữ ký HMAC và checkpoint của nhật ký. Báo lỗi nêu số thứ tự và loại sai lệch.
- **Toàn vẹn**: *Chạy kiểm tra* so khớp mã băm nội dung, tệp đính kèm và chữ ký phê duyệt với dữ liệu; sai lệch hiển thị theo phiên bản.
- **Báo cáo** lịch sử phiên bản, tình trạng rà soát, bằng chứng kiểm toán một chính sách.
- Theo quy tắc tách nhiệm vụ, Auditor không được kiêm Tác giả/Thẩm định/Phê duyệt.

## 7. Quản trị viên (Administrator)

- **Người dùng**: tạo tài khoản (mật khẩu tạm, buộc đổi), sửa, khóa/mở khóa, vô hiệu hóa, đặt lại mật khẩu. Không xóa vĩnh viễn tài khoản.
- **Phòng ban**: tạo/sửa/ngừng hoạt động, cây phòng ban.
- **Vai trò và quyền**: gán vai trò cho người dùng; chỉnh quyền của vai trò. Ràng buộc: không tự gán vai trò cho mình, không gỡ Administrator cuối cùng, không cấp quyền sửa/xóa nhật ký, Auditor không kiêm vai trò nghiệp vụ.
- Administrator **không** mặc định có quyền soạn/duyệt chính sách.
- Cài đặt, lập lịch, sao lưu/phục hồi: xem DEPLOYMENT_GUIDE.

## 8. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân/cách xử lý |
|---|---|
| Trang 403/404 | Không đủ quyền hoặc đối tượng ngoài phạm vi của bạn; liên hệ quản trị viên nếu cần quyền |
| "Xung đột phiên bản" khi lưu | Người khác đã lưu bản nháp; tải lại rồi sửa |
| Không gửi thẩm định được | Thiếu mục bắt buộc, chưa chọn người thẩm định, hoặc đã có yêu cầu đang mở |
| Không ban hành được | Chưa *Đã phê duyệt*, ngày hiệu lực ở quá khứ, hoặc mã băm nội dung không khớp chữ ký (cần kiểm tra toàn vẹn) |
| Trang 500 | Ghi lại mã yêu cầu hiển thị trên trang và báo quản trị viên để tra nhật ký |
