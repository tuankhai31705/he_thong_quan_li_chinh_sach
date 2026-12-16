# CHANGELOG

Định dạng theo [Keep a Changelog](https://keepachangelog.com/). Phiên bản theo SemVer khi bắt đầu có mã nguồn.

## [Unreleased]

### Added (Phase 1 hoàn tất)
- 2026-12-16 – ARCHITECTURE v1 (Use Case, Activity, Sequence ban hành/xác nhận/đăng nhập, DFD mức 0–1, Deployment), UI_DESIGN (25 màn hình, URL map, wireframe), API_SPECIFICATION, TEST_PLAN, TEST_CASES (133 ca), TEST_RESULTS (sổ Not Run), RTM chi tiết sinh tự động.

### Changed
- 2026-12-16 – ADR-020: CSDL máy phát triển đổi sang SQLite; PostgreSQL 16 dùng trong CI và Docker Compose (thay ADR-016).

### Added
- 2026-12-16 – Phase 1: WORKFLOW_DESIGN (FSM + State Transition Matrix T01–T18), RBAC_MATRIX, DATABASE_DESIGN (ERD, data dictionary, ràng buộc, trigger, retention), THREAT_MODEL (32 kịch bản STRIDE), SECURITY_DESIGN; ADR-016…ADR-019.
- 2026-12-16 – Phase 0: bộ tài liệu quản lý dự án ban đầu (README, AGENTS, PROJECT_CONTEXT, REQUIREMENTS, PROJECT_PLAN, TASKS, ARCHITECTURE (đề xuất), DECISIONS, PROGRESS, REQUIREMENTS_TRACEABILITY (khung), STANDARDS_MAPPING (bản đầu)) và khung các tài liệu Phase 1+.
