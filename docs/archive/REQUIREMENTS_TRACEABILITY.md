# REQUIREMENTS_TRACEABILITY – Ma trận truy vết yêu cầu

Cập nhật: 2026-12-16 · Trạng thái: **Chi tiết hóa Phase 1 (T1.08)** – cột mã nguồn và kết quả được điền từ Phase 3.

Chuỗi truy vết: Mục tiêu đề tài → Mục đề cương → Requirement ID → Thiết kế → Mã nguồn → Test Case → Kết quả.

| Mục đề cương | Module | Requirement IDs | Thiết kế | Mã nguồn | Test Case | Trạng thái |
|---|---|---|---|---|---|---|
| 2.4 / 3.2 – M01 | Người dùng & phân quyền | FR-01.01–FR-01.15, BR-01.01–07 | RBAC_MATRIX, SECURITY_DESIGN | `apps/accounts` | TC-UA-* | Chưa triển khai |
| 2.4 / 3.2 – M02 | Soạn thảo, quản lý, lưu trữ | FR-02.01–FR-02.11, BR-02.01–04 | DATABASE_DESIGN | `apps/policies` | TC-WF-01..04, 24–30 | Chưa triển khai |
| 2.4 / 3.2 – M03 | Thẩm định & phê duyệt | FR-03.01–FR-03.10, BR-03.01–08 | WORKFLOW_DESIGN | `apps/workflow` | TC-WF-05..23, 31 | Chưa triển khai |
| 2.4 / 3.2 – M04 | Ban hành, phổ biến, xác nhận | FR-04.01–FR-04.12, BR-04.01–08 | WORKFLOW_DESIGN | `apps/distribution` | TC-PB-* | Chưa triển khai |
| 2.4 / 3.2 – M05 | Phiên bản & kiểm soát thay đổi | FR-05.01–FR-05.09, BR-05.01–02 | DATABASE_DESIGN, SECURITY_DESIGN | `apps/policies`, `apps/workflow` | TC-VC-* | Chưa triển khai |
| 2.4 / 3.2 – M06 | Rà soát, thay thế, thu hồi | FR-06.01–FR-06.12, BR-06.01–05 | WORKFLOW_DESIGN | `apps/reviews` | TC-RV-* | Chưa triển khai |
| 2.4 / 3.2 – M07 | Nhật ký kiểm toán | FR-07.01–FR-07.09, BR-07.01–07 | SECURITY_DESIGN | `apps/audit` | TC-AL-* | Chưa triển khai |
| 2.4 / 3.2 – M08 | Thống kê & báo cáo | FR-08.01–FR-08.09 | API_SPECIFICATION, UI_DESIGN | `apps/reports` | TC-RPT-* | Chưa triển khai |
| NFR | Phi chức năng | NFR-* (REQUIREMENTS §6) | ARCHITECTURE, SECURITY_DESIGN | — | TC-NFR-*, TC-BCK-* | Chưa triển khai |

## Chi tiết Requirement → Test Case

Sinh tự động từ cột "Req" của TEST_CASES.md (133 ca, 2026-12-16).

| Requirement | Test Case |
|---|---|
| BR-01.01 | TC-UA-06 |
| BR-01.02 | TC-UA-04 |
| BR-01.03 | TC-UA-02, TC-UA-03 |
| BR-01.04 | TC-UA-13 |
| BR-01.05 | TC-UA-14 |
| BR-01.07 | TC-UA-05 |
| BR-02.02 | TC-WF-07 |
| BR-02.03 | TC-VC-02 |
| BR-02.04 | TC-WF-02 |
| BR-03.01 | TC-WF-15 |
| BR-03.03 | TC-WF-11 |
| BR-03.04 | TC-WF-16 |
| BR-03.06 | TC-WF-21 |
| BR-03.07 | TC-WF-17 |
| BR-03.08 | TC-WF-19, TC-WF-20 |
| BR-04.01 | TC-PB-03 |
| BR-04.02 | TC-PB-04 |
| BR-04.03 | TC-PB-09, TC-PB-11 |
| BR-04.04 | TC-PB-08 |
| BR-04.05 | TC-PB-14 |
| BR-04.06 | TC-PB-14 |
| BR-04.08 | TC-PB-09 |
| BR-05.01 | TC-VC-06, TC-VC-07 |
| BR-05.02 | TC-VC-13, TC-VC-15 |
| BR-06.01 | TC-RV-07 |
| BR-06.02 | TC-VC-03 |
| BR-06.03 | TC-RV-09, TC-RV-10 |
| BR-06.04 | TC-RV-11 |
| BR-07.01 | TC-AL-06, TC-AL-07 |
| BR-07.02 | TC-AL-06 |
| BR-07.03 | TC-AL-14 |
| BR-07.04 | TC-AL-11 |
| BR-07.07 | TC-AL-10 |
| FR-01.01 | TC-UA-01, TC-UA-02 |
| FR-01.02 | TC-UA-07 |
| FR-01.03 | TC-UA-22 |
| FR-01.04 | TC-UA-15 |
| FR-01.05 | TC-UA-23 |
| FR-01.06 | TC-UA-12 |
| FR-01.07 | TC-UA-12 |
| FR-01.08 | TC-UA-11 |
| FR-01.09 | TC-UA-04, TC-UA-05 |
| FR-01.10 | TC-AL-03, TC-UA-09, TC-UA-10, TC-UA-20 |
| FR-01.11 | TC-AL-01, TC-UA-16 |
| FR-01.12 | TC-AL-01, TC-UA-17, TC-UA-18 |
| FR-01.13 | TC-AL-02 |
| FR-01.14 | TC-UA-19 |
| FR-01.15 | TC-UA-08 |
| FR-02.01 | TC-WF-01, TC-WF-02 |
| FR-02.02 | TC-WF-24 |
| FR-02.03 | TC-WF-03, TC-WF-04 |
| FR-02.04 | TC-WF-27 |
| FR-02.05 | TC-WF-25, TC-WF-26 |
| FR-02.06 | TC-WF-28 |
| FR-02.07 | TC-WF-28 |
| FR-02.08 | TC-WF-29 |
| FR-02.09 | TC-WF-30 |
| FR-02.10 | TC-WF-30 |
| FR-02.11 | TC-WF-29 |
| FR-03.01 | TC-WF-05 |
| FR-03.02 | TC-WF-09 |
| FR-03.03 | TC-WF-31 |
| FR-03.04 | TC-WF-08 |
| FR-03.05 | TC-WF-10 |
| FR-03.06 | TC-WF-12 |
| FR-03.07 | TC-WF-13 |
| FR-03.08 | TC-WF-14 |
| FR-03.09 | TC-AL-05, TC-WF-22 |
| FR-03.10 | TC-WF-23 |
| FR-04.01 | TC-PB-01 |
| FR-04.02 | TC-PB-01, TC-PB-02, TC-PB-06 |
| FR-04.03 | TC-PB-07 |
| FR-04.04 | TC-PB-07 |
| FR-04.05 | TC-PB-01 |
| FR-04.06 | TC-PB-13, TC-PB-15 |
| FR-04.07 | TC-PB-09 |
| FR-04.08 | TC-PB-09 |
| FR-04.09 | TC-PB-12 |
| FR-04.10 | TC-PB-13 |
| FR-04.11 | TC-PB-12 |
| FR-04.12 | TC-PB-16 |
| FR-05.01 | TC-VC-01 |
| FR-05.02 | TC-VC-01 |
| FR-05.03 | TC-VC-04 |
| FR-05.04 | TC-VC-05 |
| FR-05.05 | TC-VC-01 |
| FR-05.06 | TC-VC-03 |
| FR-05.07 | TC-VC-08, TC-VC-09 |
| FR-05.08 | TC-VC-10, TC-VC-11, TC-VC-12 |
| FR-05.09 | TC-VC-14 |
| FR-06.01 | TC-RV-01 |
| FR-06.02 | TC-RV-01 |
| FR-06.03 | TC-RV-02 |
| FR-06.04 | TC-RV-03 |
| FR-06.05 | TC-RV-04 |
| FR-06.06 | TC-RV-05 |
| FR-06.07 | TC-RV-06 |
| FR-06.08 | TC-RV-06 |
| FR-06.09 | TC-RV-07 |
| FR-06.10 | TC-RV-08 |
| FR-06.11 | TC-RV-09 |
| FR-06.12 | TC-RV-12 |
| FR-07.01 | TC-AL-04 |
| FR-07.02 | TC-AL-04 |
| FR-07.03 | TC-AL-04 |
| FR-07.04 | TC-AL-04, TC-AL-05 |
| FR-07.05 | TC-AL-04 |
| FR-07.06 | TC-AL-04, TC-UA-19 |
| FR-07.07 | TC-AL-12 |
| FR-07.08 | TC-AL-13 |
| FR-07.09 | TC-AL-08, TC-AL-09 |
| FR-08.01 | TC-RPT-01 |
| FR-08.02 | TC-RPT-09 |
| FR-08.03 | TC-RPT-09 |
| FR-08.04 | TC-RPT-09 |
| FR-08.05 | TC-RPT-03 |
| FR-08.06 | TC-RPT-04 |
| FR-08.07 | TC-RPT-05 |
| FR-08.08 | TC-RPT-06 |
| FR-08.09 | TC-RPT-02, TC-RPT-07, TC-RPT-08 |
| NFR-ACC.01 | TC-NFR-05 |
| NFR-AUD.01 | TC-AL-04, TC-AL-11 |
| NFR-AVL.01 | TC-NFR-08 |
| NFR-BCK.01 | TC-BCK-01, TC-BCK-02, TC-BCK-03 |
| NFR-INT.01 | TC-VC-10 |
| NFR-MNT.01 | TC-NFR-06 |
| NFR-PERF.01 | TC-NFR-01 |
| NFR-PERF.02 | TC-NFR-02 |
| NFR-REL.01 | TC-VC-15, TC-WF-20 |
| NFR-REL.02 | TC-NFR-07, TC-PB-15 |
| NFR-SCL.01 | TC-NFR-01 |
| NFR-SEC.01 | TC-NFR-04 |
| NFR-SEC.02 | TC-UA-16 |
| NFR-SEC.03 | TC-UA-04, TC-UA-09 |
| NFR-SEC.04 | TC-NFR-03 |
| NFR-USA.01 | TC-NFR-09 |
| R-10 | TC-RV-13 |
| SOD-01 | TC-WF-06 |
| SOD-02 | TC-WF-15 |
| SOD-03 | TC-WF-12 |
| SOD-04 | TC-PB-05 |
| SOD-05 | TC-UA-13 |
| SOD-06 | TC-UA-21 |
| SOD-07 | TC-PB-10 |
| TH-04 | TC-PB-10 |
| TH-09 | TC-UA-15, TC-WF-18 |
| TH-14 | TC-UA-17 |
| TH-19 | TC-WF-24 |
| TH-20 | TC-AL-13 |
| TH-21 | TC-UA-18 |
| TH-22 | TC-WF-26 |
| TH-24 | TC-UA-15 |
| TH-27 | TC-WF-26 |
| TH-28 | TC-RPT-08 |

## Khoảng trống

- FR không có TC trực tiếp: không có (tổng 87 FR).
- NFR không có TC trực tiếp: không có (tổng 16 NFR).
