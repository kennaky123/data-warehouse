# Application & Data Flow Specification (`App_flow.md`) — TechRetail Data Warehouse

> **Source of Truth:** Toàn bộ bảng, cột và API endpoint trong tài liệu này tham chiếu nhất quán với [`backend_schema.md`](./backend_schema.md) và [`TDD.md`](./TDD.md).

---

## 1. Kiến trúc thông tin & Bản đồ trang (Route Map)

Ứng dụng Next.js 15 chia thành **2 phân khu rõ ràng** trên thanh điều hướng trên cùng (Top Navbar): **Mini Storefront (OLTP)** để tạo dữ liệu tác nghiệp và **DW & OLAP Studio** để trình diễn toàn bộ 6 chương Data Warehouse.

| Phân khu | Route | Tên màn hình | Mục đích & API sử dụng |
| --- | --- | --- | --- |
| **Mini Storefront (OLTP)** | `/` | Storefront Catalog & Quick Order | Xem sản phẩm từ `techretail_oltp.products`, thêm vào giỏ, chọn nhanh khách hàng B2C/B2B để đặt đơn (`GET /api/v1/shop/catalog`). |
| **Mini Storefront (OLTP)** | `/checkout` | Multi-Currency & Multi-Promo Checkout | Chọn tiền tệ (`VND`, `USD`, `EUR`), kênh bán (`WEB`, `MOBILE`, `B2B_PORTAL`, `POS`), áp nhiều mã khuyến mãi (M:N), tạo đơn (`POST /api/v1/shop/orders`). |
| **Demo Control** | `/demo-triggers` | SCD & Data Quality Triggers | Nút bấm 1-click kích hoạt SCD Type 1, SCD Type 2 (Customer/Product) và chèn bản ghi lỗi (`PATCH /api/v1/demo/...`, `POST /api/v1/demo/inject-bad-record`). |
| **DW Studio** | `/studio` | Executive Overview | Thẻ KPI tổng quan (Net Sales, Gross Profit, Orders, Ending Stock) và 4 thẻ điều hướng nhanh sang ETL / OLAP / Benchmark / Schema. |
| **DW Studio (Ch. 6)** | `/studio/etl` | BPMN ETL Monitor & SCD Inspector | Kích hoạt ETL Full/Incremental (`POST /api/v1/etl/run`), xem từng bước BPMN, soi lịch sử phiên bản SCD2 (`GET /api/v1/etl/scd-history`) và `meta.etl_error_log`. |
| **DW Studio (Ch. 1, 2, 3, 4)** | `/studio/olap` | Interactive OLAP & MDX Studio | Giao diện phân tích đa chiều: Roll-up, Drill-down, Slice, Dice, Pivot, Drill-across, Employee Tree, B2C vs B2B, kèm khung đối chiếu **SQL/OLAP ↔ MDX** (`POST /api/v1/olap/query`). |
| **DW Studio (Ch. 5)** | `/studio/benchmark` | Physical Optimization Benchmark Lab | Chạy đo hiệu năng 3 tầng (Unoptimized vs Partition+Index vs Materialized View), xem `EXPLAIN (ANALYZE, BUFFERS)` và biểu đồ speedup (`POST /api/v1/benchmark/run`). |
| **DW Studio (Ch. 2, 3)** | `/studio/schema` | Starflake Constellation Explorer | Hiển thị sơ đồ tương tác Fact Constellation, Bus Matrix, phân loại Measure và từ điển dữ liệu đọc từ `techretail_dw`. |

---

## 2. Các luồng nghiệp vụ & Luồng dữ liệu chi tiết

### 2.1. Luồng A — Đặt đơn hàng trên Mini Storefront (`/` → `/checkout`)

```mermaid
sequenceDiagram
    actor User as Người dùng / Demo Presenter
    participant UI as Next.js (/ & /checkout)
    participant API as FastAPI (/api/v1/shop/orders)
    participant OLTP as PostgreSQL (techretail_oltp)

    User->>UI: Chọn sản phẩm, khách hàng (B2C/B2B), tiền tệ (USD/VND), 2 mã KM
    User->>UI: Nhấn "Place Order"
    UI->>API: POST /api/v1/shop/orders
    API->>OLTP: BEGIN TRANSACTION
    API->>OLTP: INSERT INTO public.orders (status='PAID', currency_code, ...)
    API->>OLTP: INSERT INTO public.order_items (line_no, unit_price_orig, ...)
    API->>OLTP: INSERT INTO public.order_promotions (allocation_weight = 1/k)
    API->>OLTP: UPDATE public.inventory_balances SET quantity_on_hand = quantity_on_hand - qty
    API->>OLTP: COMMIT
    API-->>UI: 201 Created { order_no, total_orig }
    UI-->>User: Hiển thị mã đơn + nút "Đi tới ETL Studio để nạp vào DW →"
```

### 2.2. Luồng B — Kích hoạt thay đổi dữ liệu nguồn (`/demo-triggers`)

Màn hình `/demo-triggers` gồm 4 thẻ thao tác nhanh (mỗi thẻ hiển thị trạng thái **Hiện tại trên OLTP** vs **Hiện tại trên DW** trước khi bấm):

1. **Thẻ 1 — SCD Type 1 (Sửa thông tin liên hệ khách hàng):**
   - Thao tác: Sửa `full_name` hoặc `phone` của khách hàng mẫu (`customer_id = 1`) → gọi `PATCH /api/v1/demo/customers/1` với `mode: "SCD1"`.
   - Kỳ vọng sau ETL: `dw.dim_customer` giữ nguyên `version_num = 1`, chỉ ghi đè cột `full_name`/`phone`.
2. **Thẻ 2 — SCD Type 2 Customer (Chuyển thành phố / Nâng hạng thành viên):**
   - Thao tác: Đổi `city_name` (VD: `Hà Nội → Đà Nẵng`) hoặc `loyalty_tier` (`SILVER → PLATINUM`) → gọi `PATCH /api/v1/demo/customers/1` với `mode: "SCD2"`.
   - Kỳ vọng sau ETL: Phiên bản cũ cập nhật `is_current = FALSE`, `effective_to = <timestamp>`; mở bản ghi mới `version_num = 2`, `is_current = TRUE`.
3. **Thẻ 3 — SCD Type 2 Product (Điều chỉnh giá bán & giá vốn):**
   - Thao tác: Thay đổi `list_price_vnd` và `unit_cost_vnd` của 1 SKU chủ lực → gọi `PATCH /api/v1/demo/products/1`.
   - Kỳ vọng sau ETL: Phiên bản sản phẩm mới được tạo; các dòng đơn cũ trong `dw.fact_sales` vẫn trỏ `product_key` cũ (bảo toàn lịch sử giá và biên lợi nhuận).
4. **Thẻ 4 — Error Quarantine Injection (Dữ liệu lỗi từ nguồn ngoài / OLTP):**
   - Thao tác: Bấm nút "Inject Unknown City Customer" → gọi `POST /api/v1/demo/inject-bad-record`, tạo khách hàng mang `city_name = 'Atlantis City'`.
   - Kỳ vọng sau ETL: Lookup `dw.dim_geography` trả về `NotFound`, bản ghi lỗi bị cách ly vào `meta.etl_error_log`, các đơn hàng hợp lệ khác vẫn nạp thành công (`status = 'PARTIAL_ERROR'`).

### 2.3. Luồng C — Chạy ETL theo BPMN & Kiểm tra SCD/Error (`/studio/etl`)

```mermaid
flowchart LR
    Btn["Nhấn 'Run Incremental ETL'"] --> Call["POST /api/v1/etl/run {mode: INCREMENTAL}"]
    Call --> Track["Hiển thị 4 Lane BPMN:<br/>1. Extract Sources → stg<br/>2. Load Geography & Dims (SCD1/2)<br/>3. Load FactSales, Inventory & Bridges<br/>4. Refresh mart.mv_* CONCURRENTLY"]
    Track --> Summary["Cập nhật KPI Run:<br/>Extracted | Loaded | SCD2 | Rejected"]
    Summary --> Tab1["Tab: SCD2 Version Diff<br/>(v1 expired vs v2 active)"]
    Summary --> Tab2["Tab: Error Quarantine<br/>(meta.etl_error_log)"]
```

### 2.4. Luồng D — Interactive OLAP Studio (`/studio/olap`)

#### Phác thảo bố cục màn hình `/studio/olap`

```text
+---------------------------------------------------------------------------------------------------+
| [Storefront] [Demo Triggers] | [Overview] [ETL BPMN] [*OLAP Studio*] [Benchmark] [Schema]         |
+---------------------------------------------------------------------------------------------------+
| Cube: [Sales v] [Drill-Across: Sales vs Inventory]   Time Mode: (o) Calendar  ( ) Fiscal (Apr)    |
| SQL/OLAP Mode: [Standard] [ROLLUP] [CUBE] [GROUPING SETS] [Window: MovAvg 3M & YTD] [Emp Tree]    |
+-----------------------------------+---------------------------------------------------------------+
| DIMENSION PALETTE (Slice/Dice)    | VISUALIZATION & PIVOT TABLE                                   |
|                                   |  +---------------------------------------------------------+  |
| Rows: [Category v] [+ SubCat]     |  | Bar / Line Chart (Recharts)                             |  |
| Cols: [Year v]     [Pivot <->]    |  | (Doanh thu & Lợi nhuận gộp theo chiều đang chọn)        |  |
|                                   |  +---------------------------------------------------------+  |
| Filters (Dice):                   |  | Pivot Data Grid (TanStack Table)                        |  |
| - Customer Type: [All | B2C | B2B]|  | Category | 2024 | 2025 | 2026 | Total | Growth / Rank   |  |
| - Region: [All v]                 |  | Laptop   | ...  | ...  | ...  | ...   | [Drill-down +]  |  |
| - Channel: [All v]                |  +---------------------------------------------------------+  |
|                                   |  | QUERY INSPECTOR (Tabs: [Executed SQL/OLAP] | [Equiv MDX]) |
| Measures:                         |  | SELECT c.category_name, t.calendar_year, ...            |  |
| [x] net_sales_vnd  (Additive)     |  | -- Equivalent MDX (Chapter 4):                          |  |
| [x] gross_profit_vnd (Additive)   |  | SELECT { Measures.[Net Sales VND] } ON COLUMNS, ...     |  |
| [ ] quantity       (Additive)     |  | Source Layer: mart.mv_sales_monthly_category_region (9ms) |
+-----------------------------------+---------------------------------------------------------------+
```

#### Tương tác chính trên `/studio/olap`
1. **Roll-up / Drill-down:** Bấm `[+]` hoặc chọn cấp sâu hơn trên Dimension (`Category → Subcategory → Product` hoặc `Region → Province → City`) để gửi lại `POST /api/v1/olap/query`.
2. **Slice / Dice / Pivot:** Đổi bộ lọc hoặc bấm nút `Pivot <->` để tráo đổi mảng `rows` và `columns` ngay lập tức.
3. **Calendar vs Fiscal Toggle:** Đổi `calendar_mode` giữa `CALENDAR` và `FISCAL` (chứng minh **Alternative Hierarchy** trên `dw.dim_time`).
4. **Generalized B2C vs B2B View:** Khi chọn `Customer Type = B2C`, bảng tự mở trục phân cấp `age_group → profession`; khi chọn `B2B`, tự chuyển sang `industry → company_size`.
5. **Employee Recursive Tree:** Bấm chế độ `Emp Tree` gọi `GET /api/v1/olap/employee-tree` để hiển thị bảng cây cha-con (doanh số cá nhân vs doanh số gộp toàn đội).
6. **Dual Query Inspector:** Mọi thao tác trên đều cập nhật đồng thời câu lệnh SQL/OLAP thực thi thật và câu MDX tương đương (Ch. 4), kèm badge cho biết truy vấn vừa được phục vụ từ tầng `mart` (Materialized View) hay tầng `dw` (`fact_sales`).

### 2.5. Luồng E — Physical Optimization Benchmark Lab (`/studio/benchmark`)

1. Người dùng chọn 1 trong 3 kịch bản (`BM_CAT_REG_MONTH`, `BM_CUST_SEG_QTR`, `BM_SLICE_CHANNEL_CITY`) và nhấn **Run Benchmark**.
2. `POST /api/v1/benchmark/run` thực thi tuần tự 3 mức trên dữ liệu 150.000+ dòng `dw.fact_sales`, thu thập `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`.
3. Giao diện hiển thị:
   - Biểu đồ cột so sánh **Latency (ms)**: *Unoptimized Baseline* vs *Partitioned + Indexed DW* vs *Materialized View (`mart.*`)*.
   - Thẻ chỉ số **Speedup Factor** (ví dụ `18.4x faster`) và số Block/Buffer đọc (`shared hit/read`).
   - Hộp trích xuất **Partition Pruning Proof** chỉ rõ PostgreSQL chỉ quét `fact_sales_2025` thay vì toàn bộ 5 phân vùng.

---

## 3. Xử lý lỗi & Các trường hợp biên (Edge Cases)

| Tình huống biên | Cơ chế xử lý trong hệ thống |
| --- | --- |
| **Đơn hàng chưa giao (`ship_date IS NULL`)** | ETL ánh xạ `ship_date_key = 0` (dòng Unknown trong `dw.dim_time`) để không vi phạm ràng buộc `NOT NULL` trên `dw.fact_sales`. |
| **Đơn hàng bị hủy (`status = 'CANCELLED'`)** | Bộ lọc ETL loại bỏ khỏi `dw.fact_sales` (hoặc không nạp), tránh làm sai lệch doanh thu thuần. |
| **Dòng lỗi từ nguồn ngoài hoặc thiếu địa danh** | Nhánh Lookup `NotFound` ghi chi tiết vào `meta.etl_error_log`, trạng thái batch đánh dấu `PARTIAL_ERROR`, không hủy các bản ghi hợp lệ khác trong batch. |
| **Chia cho 0 khi tính biên lợi nhuận / vòng quay kho** | Mọi phép chia trong SQL/OLAP và MDX đều bọc `NULLIF(..., 0)` hoặc `IIF(..., 0, NULL, ...)`. |
| **Bấm chạy Incremental ETL 2 lần liên tiếp** | Sử dụng `ON CONFLICT (order_no, order_line_no, order_date_key) DO NOTHING` và kiểm tra `row_hash` trước khi tạo SCD2 mới, đảm bảo kết quả Idempotent 100%. |
| **Lát cắt OLAP không có dữ liệu** | API trả về `{ columns, rows: [], execution_ms }` kèm thông báo "Không có bản ghi khớp bộ lọc (Empty Slice)", tương đương từ khóa `NON EMPTY` trong MDX. |

---

## 4. Kịch bản Demo 5 phút cho buổi thuyết trình cuối kỳ

| Thời gian | Phần thuyết trình (Slide) | Thao tác Demo trực tiếp trên màn hình | Điểm ăn điểm với Giảng viên |
| --- | --- | --- | --- |
| **0:00 – 1:00** | **Ch. 1 & 2:** Kiến trúc 4 tầng & Conceptual Fact Constellation | Mở `/studio/schema` chỉ nhanh 2 bảng Fact (`fact_sales`, `fact_inventory_snapshot`), 6 loại Hierarchy và phân loại Additive / Semi-Additive / Non-Additive. | Bao quát chuẩn mực thuật ngữ lý thuyết, không nhầm lẫn giữa OLTP và DW. |
| **1:00 – 2:15** | **Ch. 3 & 6:** Live OLTP → SCD Type 2 → BPMN ETL | 1. Vào `/checkout` đặt 1 đơn hàng bằng tiền tệ `USD` có 2 mã KM.<br/>2. Vào `/demo-triggers` bấm chuyển thành phố khách hàng (`SCD2`) và bấm chèn 1 dòng lỗi địa danh.<br/>3. Vào `/studio/etl` bấm **Run Incremental ETL**. | Thấy trực tiếp: đơn `USD` tự quy đổi sang `VND`, khách hàng sinh `version_num = 2` (`v1` đóng lại), dòng lỗi nằm gọn trong `meta.etl_error_log`, 4 Lane BPMN xanh lá. |
| **2:15 – 3:45** | **Ch. 1, 3 & 4:** Interactive OLAP & MDX | Vào `/studio/olap`:<br/>1. Demo **Roll-up / Drill-down** và đổi **Calendar ↔ Fiscal**.<br/>2. Chuyển chế độ **CUBE / Window Moving Avg 3M**.<br/>3. Bật **Drill-across** đối chiếu Doanh số với Tồn kho cuối tháng.<br/>4. Mở tab **Equivalent MDX** chỉ ra câu MDX tương ứng. | Chứng minh thành thạo cả SQL/OLAP (`ROLLUP`, `CUBE`, Window, Recursive CTE) lẫn cú pháp MDX Chương 4 và xử lý đúng Semi-Additive + M:N Bridge. |
| **3:45 – 5:00** | **Ch. 5:** Tối ưu Physical Design | Vào `/studio/benchmark` chạy kịch bản `BM_SLICE_CHANNEL_CITY` trên 150.000 dòng → chỉ ra biểu đồ thời gian (ms), hệ số speedup và log `EXPLAIN ANALYZE` chứng minh **Partition Pruning** chỉ đọc `fact_sales_2025` + đọc siêu nhanh từ `mart.mv_*`. | Có số liệu đo kiểm thực tế từ PostgreSQL 16 thay vì chỉ nói lý thuyết suông. |
