# Kế hoạch Dự án Data Warehouse (`plan/`) — TechRetail DW

Thư mục này lưu trữ toàn bộ bộ tài liệu thiết kế chuẩn mực cho đồ án môn **Data Warehouse** (chủ đề: **TechRetail — Hệ thống Kho dữ liệu & Phân tích Bán lẻ Công nghệ B2C/B2B**), phủ trọn vẹn kiến thức 6 chương trong [`docs/slides/README.md`](../docs/slides/README.md).

> [!IMPORTANT]
> Theo quy định tại [`agent.md`](../agent.md), mọi AI agent khi hỗ trợ dự án **bắt buộc phải đọc toàn bộ các file trong thư mục `plan/` này trước tiên** để nắm ngữ cảnh và bám sát kế hoạch đã thống nhất.

---

## 1. Danh mục tài liệu thiết kế (Design Docs)

| Tài liệu | Vai trò | Trạng thái | Liên kết |
| --- | --- | --- | --- |
| **Backend & DW Schema (SSoT)** | **Single Source of Truth:** DDL PostgreSQL 16 cho `techretail_oltp`, nguồn ngoài (`data/external/`), `techretail_dw` (`stg`, `dw`, `mart`, `meta`), Partitioning, Indexing & Mapping | Đã soạn — Chờ duyệt | [`backend_schema.md`](./backend_schema.md) |
| **Business Requirements (BRD)** | Bối cảnh TechRetail, Stakeholder, 12 câu hỏi KPI, Conceptual Fact Constellation, 6 loại Hierarchy, Functional/Non-Functional Requirements & Slide Traceability | Đã soạn — Chờ duyệt | [`BRD.md`](./BRD.md) |
| **Technical Design (TDD)** | Kiến trúc 4 tầng (Phương án A: PostgreSQL 16 + FastAPI/Python ETL + Next.js 15), Logical Mapping, SQL/OLAP & 10 truy vấn MDX (Ch. 4), Physical Benchmark (Ch. 5), BPMN ETL (Ch. 6) & REST API | Đã soạn — Chờ duyệt | [`TDD.md`](./TDD.md) |
| **Application & Demo Flow** | Route map, Wireframe Studio, Luồng dữ liệu OLTP → SCD/Error → BPMN ETL → OLAP → Benchmark, xử lý biên và kịch bản thuyết trình 5 phút | Đã soạn — Chờ duyệt | [`App_flow.md`](./App_flow.md) |

---

## 2. Quyết định kiến trúc đã chốt (Locked Decisions)

- **Phạm vi sản phẩm:** **Full-stack tinh gọn end-to-end** (Mini Storefront OLTP để sinh dữ liệu trực tiếp + Multi-source ETL + DW/OLAP Studio & Benchmark Lab phục vụ thuyết trình slide cuối kỳ).
- **Stack công nghệ (Phương án A):**
  - **Database:** PostgreSQL 16 (Docker Compose) — tách 2 logical DBs `techretail_oltp` và `techretail_dw` (`stg`, `dw`, `mart`, `meta`).
  - **Backend & ETL:** Python 3.12 + FastAPI + `psycopg` (v3).
  - **Frontend:** Next.js 15 (App Router, TypeScript, Tailwind CSS, Recharts, TanStack Table).
- **Trạng thái hiện tại:** Bộ 4 tài liệu thiết kế đã hoàn tất và đồng bộ theo `backend_schema.md`. Chờ người dùng phê duyệt trước khi chuyển sang bước lập kế hoạch triển khai mã nguồn (`writing-plans`).
