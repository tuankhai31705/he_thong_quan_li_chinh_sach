# STANDARDS_MAPPING – Đối chiếu tiêu chuẩn

Cập nhật: 2026-12-16 · Trạng thái: **Bản cuối Phase 13 (2026-12-16)** – cột TC và Minh chứng/Mức đáp ứng điền theo kết quả thực trong TEST_RESULTS. Cột KC (mức kiểm chứng nguồn tiêu chuẩn) **chưa đổi**: các dòng K/S vẫn cần đối chiếu bản chính thức trước khi trích dẫn trong báo cáo. Hệ thống chỉ là công cụ hỗ trợ, không tuyên bố đạt chứng nhận ISO/IEC 27001.

## 1. Nguyên tắc

- Hệ thống là **công cụ hỗ trợ** thực hiện một phần yêu cầu quản lý chính sách. Không tuyên bố đạt chứng nhận ISO/IEC 27001.
- Văn bản ISO/IEC 27001:2022 và 27002:2022 là tài liệu có bản quyền; tiêu đề điều khoản/kiểm soát dưới đây được đối chiếu với mục lục công khai và nguồn thứ cấp. Mức kiểm chứng ghi rõ ở cột "KC":
  - **P** – đã đối chiếu với nguồn chính thức/công khai của tổ chức ban hành (nist.gov, owasp.org, github.com/OWASP).
  - **S** – đối chiếu qua ≥1 nguồn thứ cấp đáng tin (mục lục do tổ chức tiêu chuẩn quốc gia đăng, bảng mapping công khai); cần đối chiếu bản chính thức trước khi trích dẫn trong báo cáo.
  - **K** – theo hiểu biết chuyên môn, **chưa** tìm thấy nguồn trong phiên này – phải kiểm chứng trước khi dùng.
- Mức đáp ứng cuối cùng: Đáp ứng / Đáp ứng một phần / Chưa đáp ứng / Không thuộc phạm vi.

## 2. Bảng đối chiếu (Tiêu chuẩn → Yêu cầu quản lý → Yêu cầu hệ thống → Chức năng → Cơ chế kỹ thuật → Ca kiểm thử → Minh chứng)

| Tiêu chuẩn / mã | KC | Yêu cầu quản lý (tóm lược) | Yêu cầu hệ thống | Chức năng | Cơ chế kỹ thuật | TC | Minh chứng |
|---|---|---|---|---|---|---|---|
| ISO/IEC 27001:2022 cl. 5.2 Policy | K | Lãnh đạo thiết lập chính sách ATTT; chính sách là thông tin dạng văn bản, được truyền đạt và sẵn có | FR-02, FR-03, FR-04 | Soạn, phê duyệt, ban hành, phân phối | Workflow FSM, Publication | TC-WF-05..23, TC-PB-* | Đáp ứng một phần – hệ thống hỗ trợ soạn/duyệt/ban hành/phân phối; việc lãnh đạo thiết lập chính sách nằm ngoài hệ thống. Test workflow + distribution Pass (SQLite, PostgreSQL) |
| ISO/IEC 27001:2022 cl. 7.5 Documented information | K | Tạo, cập nhật (định danh, định dạng, xem xét & phê duyệt), kiểm soát tài liệu (phân phối, truy cập, lưu trữ, kiểm soát thay đổi, lưu giữ) | FR-02, FR-05 | Metadata, phiên bản, lịch sử, quyền truy cập | PolicyVersion bất biến, selectors phạm vi | TC-VC-*, TC-UA-17 | Đáp ứng: định danh/phiên bản/phê duyệt/phạm vi truy cập/lưu trữ có kiểm soát; test Pass, trigger bất biến (TC-VC-07 chạy trên SQLite) |
| ISO/IEC 27001:2022 cl. 7.3 Awareness / 7.4 Communication | K | Nhân sự nhận thức về chính sách; xác định truyền thông | FR-04 | Phân phối, thông báo, xác nhận | Assignment, Acknowledgement | TC-PB-*, TC-RPT-* | Đáp ứng một phần – ghi nhận xác nhận đã đọc và tỷ lệ xác nhận; không đo mức hiểu |
| ISO/IEC 27002:2022 5.1 Policies for information security | S | Chính sách được định nghĩa, phê duyệt bởi lãnh đạo, công bố, truyền đạt, được nhân sự liên quan ghi nhận (acknowledge), rà soát định kỳ và khi có thay đổi đáng kể | FR-02…FR-06 | Toàn bộ vòng đời | FSM, review schedule, ack | TC-WF-*, TC-PB-*, TC-RV-* | Đáp ứng: phê duyệt, công bố, xác nhận, rà soát định kỳ; test Pass |
| ISO/IEC 27002:2022 5.3 Segregation of duties | S | Tách các nhiệm vụ, phạm vi trách nhiệm xung đột | FR-01.13, BR-03.01/02 | Chặn tự thẩm định/phê duyệt/ban hành | Guard SoD theo phiên bản | TC-AL-02, TC-WF-*, TC-UA-13 | Đáp ứng: SOD-01..06 có test; chặn tự thẩm định/phê duyệt/ban hành/thu hồi; test Pass |
| ISO/IEC 27002:2022 5.15 Access control / 5.18 Access rights / 8.3 Information access restriction | K | Quy tắc kiểm soát truy cập; cấp, rà soát, thu hồi quyền; giới hạn truy cập thông tin | FR-01, FR-08.09 | RBAC, quản lý vai trò, phạm vi dữ liệu | Django permissions + object-level selectors | TC-UA-11..21, TC-AL-01 | Đáp ứng: ma trận vai trò × route 100% khớp; IDOR trả 404 + audit; test Pass |
| ISO/IEC 27002:2022 5.12 Classification of information | K | Phân loại thông tin | FR-02 (trường phân loại) | Mức PUBLIC/INTERNAL/CONFIDENTIAL | Lọc truy cập theo phân loại | TC-UA-17, TC-PB-* | Đáp ứng một phần – lọc truy cập theo phân loại CONFIDENTIAL; không gắn nhãn tự động |
| ISO/IEC 27002:2022 5.33 Protection of records | S | Bảo vệ hồ sơ khỏi mất, hủy, giả mạo, truy cập trái phép | FR-05, FR-07 | Lưu trữ phiên bản, audit log | Không xóa cứng, trigger, hash, HMAC | TC-VC-*, TC-AL-05..11 | Đáp ứng: không xóa cứng, trigger chặn sửa/xóa, hash + HMAC, phát hiện sửa DB (thực nghiệm E1–E3); trigger chạy trên PostgreSQL theo CI |
| ISO/IEC 27002:2022 5.36 Compliance with policies, rules and standards for information security | K | Rà soát việc tuân thủ chính sách | FR-06, FR-08 | Rà soát định kỳ, báo cáo tỷ lệ xác nhận | Review tasks, reports | TC-RV-*, TC-RPT-* | Đáp ứng một phần – xác nhận đã đọc ≠ tuân thủ; hệ thống không kiểm tra việc thực thi |
| ISO/IEC 27002:2022 6.3 Information security awareness, education and training | K | Nâng cao nhận thức về chính sách | FR-04 | Phổ biến, nhắc nhở | Notifications | TC-PB-* | Đáp ứng một phần (không có đào tạo) |
| ISO/IEC 27002:2022 8.5 Secure authentication | K | Xác thực an toàn | FR-01.01/02/09/10 | Đăng nhập, khóa | Argon2id, axes, session | TC-UA-01..10 | Đáp ứng một phần – Argon2id, khóa tài khoản, phiên an toàn; không có MFA |
| ISO/IEC 27002:2022 8.15 Logging | S | Ghi, bảo vệ, phân tích nhật ký sự kiện | FR-07 | Audit log | Append-only, hash chain, HMAC | TC-AL-01..11 | Đáp ứng: append-only, chuỗi hash + HMAC, checkpoint, xuất CSV/PDF; test Pass (hạn chế xóa đuôi: xem EVALUATION_REPORT) |
| ISO/IEC 27002:2022 8.24 Use of cryptography | K | Quy tắc sử dụng mật mã | FR-05, FR-07 | Băm, HMAC | hashlib/hmac chuẩn, TLS | TC-VC-*, TC-AL-*, TC-NFR-03 | Đáp ứng một phần – dùng hashlib/hmac/Argon2 chuẩn; TLS do Nginx/cấu hình triển khai, chưa kiểm trên môi trường thật |
| ISO/IEC 27002:2022 8.32 Change management | K | Thay đổi được kiểm soát | FR-05 | Phiên bản, lý do thay đổi, phê duyệt lại | FSM, diff | TC-VC-* | Đáp ứng: bản đã nộp thẩm định bất biến, phiên bản mới + lý do + phê duyệt lại, diff; test Pass |
| ISO/IEC 27002:2022 8.13 Information backup | K | Sao lưu và kiểm thử khôi phục | NFR-BCK.01 | Script backup/restore | pg_dump + media | TC-BCK-01..03 | Đáp ứng một phần – backup/restore diễn tập trên PostgreSQL cục bộ (backup 5,4 s, restore + verify 29,6 s); chưa có lịch tự động/Docker |
| NIST CSF 2.0 GV.PO-01 | P* | Chính sách quản lý rủi ro ATTT được thiết lập dựa trên bối cảnh, chiến lược, ưu tiên; được truyền đạt và thực thi | FR-02, FR-03, FR-04 | Soạn–duyệt–ban hành–phân phối | FSM, Publication | TC-WF-*, TC-PB-* | Đáp ứng một phần – cơ chế thiết lập/truyền đạt có test; nội dung chính sách do tổ chức quyết định |
| NIST CSF 2.0 GV.PO-02 | P* | Chính sách được rà soát, cập nhật, truyền đạt, thực thi để phản ánh thay đổi. Ví dụ triển khai: yêu cầu nhân sự xác nhận tiếp nhận khi mới vào, hằng năm và khi chính sách cập nhật | FR-04, FR-05, FR-06 | Rà soát định kỳ, phiên bản mới, xác nhận lại theo phiên bản | Review schedule, ack theo version | TC-RV-*, TC-PB-* | Đáp ứng: rà soát định kỳ, phiên bản mới, xác nhận lại theo phiên bản; test Pass |
| NIST CSF 2.0 PR.AA-05 | S | Quyền truy cập được định nghĩa trong chính sách, quản lý, thực thi, rà soát; áp dụng least privilege và SoD | FR-01 | RBAC, SoD | permissions, guards | TC-UA-16, TC-AL-01..02 | Đáp ứng: RBAC + SoD, ma trận route; test Pass |
| NIST CSF 2.0 PR.PS-04 | S | Bản ghi nhật ký được tạo và sẵn sàng cho giám sát liên tục | FR-07 | Audit log, xuất | record_event, export | TC-AL-* | Đáp ứng: nhật ký sẵn sàng cho giám sát, có giao diện lọc/xuất; không có SIEM |
| NIST CSF 2.0 GV.RR-02 | K | Vai trò, trách nhiệm, thẩm quyền ATTT được thiết lập, truyền đạt, thực thi | FR-01, FR-02.09 | Vai trò, người phụ trách chính sách | RBAC | TC-UA-11..16 | Đáp ứng một phần – vai trò và người phụ trách chính sách; không có mô hình RACI đầy đủ |
| NIST CSF 2.0 PR.DS-01 / PR.DS-11 | K | Bảo vệ dữ liệu lưu trữ; sao lưu được tạo, bảo vệ, duy trì, kiểm thử | FR-05, NFR-BCK.01 | Integrity check, backup | SHA-256, pg_dump | TC-VC-*, TC-BCK-* | Đáp ứng một phần – toàn vẹn SHA-256, sao lưu có kiểm thử; không mã hóa dữ liệu lưu trữ ở tầng ứng dụng |
| OWASP Top 10:2025 A01 Broken Access Control | P | — | FR-01.11/12 | RBAC, object-level | selectors, test IDOR | TC-UA-16..21, TC-AL-01 | Đáp ứng trong phạm vi test: mọi route có kỳ vọng RBAC, IDOR trả 404; test Pass |
| OWASP Top 10:2025 A03 Software Supply Chain Failures | P | — | NFR-SEC.01 | — | Ghim dependency, pip-audit | TC-NFR-04 | Đáp ứng: dependency ghim, pip-audit không có lỗ hổng đã biết, CI chạy bandit/pip-audit (2026-12-16) |
| OWASP Top 10:2025 A10 Mishandling of Exceptional Conditions | P | — | NFR-REL.02 | Xử lý lỗi | transaction rollback, error pages không lộ thông tin | TC-NFR-07, TC-NFR-08 | Đáp ứng: rollback + audit FAILURE khi lỗi giữa chừng, trang lỗi không lộ chi tiết, healthz; test Pass |
| OWASP Top 10:2025 (các mục còn lại) | K | — | SECURITY_DESIGN | — | Bổ sung danh sách đầy đủ ở Phase 1 sau khi đối chiếu owasp.org/Top10/2025 | — | — |
| OWASP ASVS 5.0.0 V8 Authorization | P | — | FR-01 | — | Đối chiếu từng yêu cầu V8.1–V8.4 ở Phase 1 | TC-UA-16..21 | Chưa đối chiếu từng yêu cầu V8.x; bằng chứng test RBAC/IDOR ở cột TC |
| OWASP ASVS 5.0.0 V16 Security Logging and Error Handling | P | — | FR-07 | — | Đối chiếu V16.1–V16.5 ở Phase 1 | TC-AL-*, TC-NFR-07 | Chưa đối chiếu từng yêu cầu V16.x; có nhật ký bảo mật, trang lỗi, test không lộ bí mật trong log (luồng đăng nhập) |

\* GV.PO-01/02: nội dung khớp nhiều nguồn, có liên kết tài liệu trên nist.gov; cần đối chiếu nguyên văn trong NIST CSWP 29 (CSF 2.0) trước khi trích dẫn.

## 3. Nguồn đã tham khảo (2026-12-16)

- NIST – CSF 2.0 Implementation Examples: https://www.nist.gov/system/files/documents/2024/02/21/CSF%202.0%20Implementation%20Examples.pdf
- NIST – CSF 2.0 Core, withdrawn CSF 1.1 elements: https://www.nist.gov/document/nist-csf-20-core-withdrawn-csf-11-elements
- CSF Tools – PR.PS-04: https://csf.tools/reference/nist-cybersecurity-framework/v2-0/pr/pr-ps/pr-ps-04/
- Open Security Architecture – NIST CSF 2.0 controls: https://opensecurityarchitecture.org/frameworks/nist-csf-2/controls
- Open Security Architecture – ISO/IEC 27002:2022: https://www.opensecurityarchitecture.org/frameworks/iso-27002-2022
- DIN – mục lục ISO/IEC 27002:2022 (bản DIN EN): https://www.din.de/de/mitwirken/normenausschuesse/nia/veroeffentlichungen/wdc-beuth:din21:352094880/toc-3338241/download
- ISO – trang tiêu chuẩn ISO/IEC 27002:2022: https://www.iso.org/en/contents/data/standard/07/56/75652.html
- OWASP Top 10:2025: https://owasp.org/Top10/2025/0x00_2025-Introduction/
- OWASP ASVS: https://owasp.org/ASVS/ và https://github.com/OWASP/ASVS
