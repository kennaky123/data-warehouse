# Business Requirements Document (`BRD.md`) — TechRetail Data Warehouse

> **Source of Truth:** Toàn bộ tên bảng, tên cột, ràng buộc và schema trong tài liệu này tham chiếu trực tiếp từ [`backend_schema.md`](./backend_schema.md).
> **Phương pháp đặc tả yêu cầu (*Chapter 1 — Slides 38–58*):** Áp dụng **Analysis/Source-Driven Hybrid Approach** — kết hợp nhu cầu phân tích từ các cấp người dùng (Executive, Management, Professional) và khả năng cung cấp dữ liệu từ hệ thống nguồn (`techretail_oltp` + `data/external/`).

---

## 1. Tóm tắt điều hành & Định vị đồ án

**TechRetail Data Warehouse** là hệ thống kho dữ liệu và phân tích kinh doanh (BI/OLAP) phục vụ bài thi cuối kỳ môn **Data Warehouse** (hình thức thuyết trình bằng slide kèm demo trực tiếp).

- **Trọng tâm của dự án:** Thiết kế và triển khai hoàn chỉnh vòng đời Kho dữ liệu phủ trọn vẹn **6 chương học phần** (Kiến trúc 4 tầng, Conceptual MultiDim & Hierarchies, Logical Starflake & SCD, Truy vấn OLAP/MDX, Tối ưu Physical, Quy trình ETL theo BPMN).
- **Vai trò của Web bán hàng:** Đóng vai trò **Mini Storefront (OLTP)** gọn nhẹ để sinh dữ liệu giao dịch trực tiếp trong buổi thuyết trình (đặt đơn B2C/B2B, đổi giá, chuyển địa chỉ khách hàng) nhằm chứng minh trực quan luồng **OLTP → ETL → Data Warehouse → OLAP Dashboard**.

---

## 2. Bối cảnh nghiệp vụ — TechRetail

**TechRetail** là chuỗi bán lẻ thiết bị công nghệ đa kênh (Omnichannel: `WEB`, `MOBILE`, `B2B_PORTAL`, `POS`) hoạt động tại nhiều tỉnh/thành phố và vùng địa lý, phục vụ đồng thời hai tệp khách hàng:
1. **Khách hàng cá nhân (B2C):** Phân tích theo nhóm tuổi (`age_group`), nghề nghiệp (`profession`), phân khúc (`customer_segment`).
2. **Khách hàng doanh nghiệp (B2B):** Phân tích theo ngành nghề (`industry`), quy mô công ty (`company_size`), phân khúc (`customer_segment`).

Hệ thống cần tích hợp dữ liệu từ:
- **Hệ thống bán hàng tác nghiệp (`techretail_oltp`):** Quản lý danh mục sản phẩm, nhà cung cấp, khách hàng, nhân viên phân cấp quản lý, đơn hàng đa tiền tệ (`VND`, `USD`, `EUR`), một dòng đơn hàng có thể áp dụng đồng thời nhiều mã khuyến mãi.
- **Nguồn dữ liệu ngoài (`data/external/`):** Tỷ giá hối đoái hằng ngày (`exchange_rates.csv`), chuẩn hóa vùng địa lý (`geo_regions.csv`), và báo cáo tồn kho cuối ngày từ các kho (`warehouse_stock_feed.json`).

---

## 3. Mục tiêu, Phi mục tiêu & Anti-Goals

### 3.1. Mục tiêu (Goals)
- **G1 — Phủ 100% kiến thức 6 chương Slide bằng hệ thống chạy thật:** Không chỉ dừng ở bản vẽ lý thuyết; mọi khái niệm trọng tâm (Fact Constellation, 6 loại Hierarchy, M:N Bridge, SCD Type 1/2, `ROLLUP`/`CUBE`/`GROUPING SETS`, Window Functions, Range Partitioning, Materialized Views, BPMN ETL) đều có bảng thật, dữ liệu thật và giao diện tương tác để demo.
- **G2 — Khởi chạy đơn giản:** Toàn bộ hệ thống (PostgreSQL 16 + FastAPI/ETL + Next.js) dựng bằng Docker Compose để sẵn sàng cho buổi thuyết trình.
- **G3 — Cung cấp bằng chứng định lượng cho Slide:** Tự động sinh số liệu benchmark (`meta.benchmark_runs`) và nhật ký `EXPLAIN (ANALYZE, BUFFERS)` chứng minh hiệu quả tối ưu truy vấn vật lý.

### 3.2. Phi mục tiêu (Non-Goals)
- Không xây dựng cổng thanh toán trực tuyến thật (VNPay/Stripe), giỏ hàng phức tạp hay hệ thống phân quyền RBAC nhiều vai trò.
- Không tích hợp đơn vị vận chuyển bên thứ 3 hoặc chức năng SEO/CMS thương mại điện tử.
- Không triển khai OLAP Cube server riêng (SSAS/Mondrian); thay vào đó sử dụng ROLAP trên PostgreSQL 16 kèm bộ sinh câu lệnh MDX tương đương (*xem Mục 4*).

### 3.3. Anti-Goals (Những điều tránh làm)
- **Không để phần Web bán hàng lấn át Data Warehouse:** Giao diện bán hàng chỉ giữ ở mức tối giản phục vụ tạo/sửa dữ liệu nguồn.
- **Không bịa số liệu hiệu năng hay hardcode kết quả OLAP:** Mọi biểu đồ, bảng tổng hợp và tốc độ truy vấn trên UI phải được tính trực tiếp từ `techretail_dw`.

---

## 4. Các phương án kiến trúc đã cân nhắc & Quyết định lựa chọn

| Phương án | Kiến trúc tóm tắt | Ưu điểm | Đánh đổi | Quyết định |
| --- | --- | --- | --- | --- |
| **Phương án A (Đã chọn)** | **PostgreSQL 16 + Python (FastAPI/ETL) + Next.js 15** | Nhẹ, Docker chạy nhanh; hỗ trợ đầy đủ Range Partitioning, Materialized Views (`CONCURRENTLY`), `ROLLUP`/`CUBE`/`GROUPING SETS`, Window Functions, Recursive CTE và `EXPLAIN (ANALYZE, BUFFERS)` trực quan cho slide. | Không chạy trực tiếp truy vấn MDX trên Cube server (hiển thị truy vấn MDX tương đương song song để đối chiếu Chương 4). | **CHỌN** |
| Phương án B | SQL Server + Python + Next.js (ROLAP) | Khớp nguyên văn cú pháp T-SQL trong Chương 5.8 (Columnstore, Indexed Views). | Container nặng RAM hơn, cấu hình Partition Function/Scheme phức tạp hơn khi demo nhanh. | Không chọn |
| Phương án C | SQL Server + SSAS/Mondrian + Python + Next.js | Chạy được MDX thật trên MOLAP/HOLAP Cube. | Hạ tầng rất nặng, rủi ro lỗi môi trường trước giờ thuyết trình cao. | Không chọn |

---

## 5. Phân tích các nhóm người dùng (*Chapter 1 — Slides 42, 45*)

Theo mô hình phân cấp người dùng trong giáo trình:

1. **Executive Users (Ban giám đốc / CEO):** Cần cái nhìn tổng quan toàn công ty theo năm tài chính và năm dương lịch: tăng trưởng doanh thu thuần, biên lợi nhuận gộp, hiệu quả theo kênh bán hàng và vùng địa lý.
2. **Management Users (Quản lý khu vực / Quản lý kho):** Cần phân tích chi tiết theo vùng, hiệu suất đội ngũ kinh doanh theo cây phân cấp quản lý, và đối chiếu bán hàng với tồn kho cuối kỳ để chống đứt hàng hoặc tồn đọng vốn.
3. **Professional Users (Chuyên viên phân tích danh mục & Marketing):** Cần phân tích sâu theo phân khúc B2C (tuổi/nghề nghiệp) vs B2B (ngành/quy mô), hiệu quả các chiến dịch khuyến mãi (Xử lý M:N không đếm trùng), và xu hướng sản phẩm (Top-N, Moving Average).
4. **DW Admin / Người thuyết trình:** Cần kích hoạt các kịch bản thay đổi dữ liệu nguồn (SCD Type 1/2, lỗi dữ liệu), bấm chạy ETL theo dõi BPMN, kiểm tra `meta.etl_error_log` và chạy Benchmark Physical Design.

---

## 6. Mục tiêu phân tích & Bộ 12 câu hỏi nghiệp vụ đại diện (*Chapter 1 — Slides 43, 46–49*)

Mục tiêu tổng quát: **Tăng doanh thu thuần và tối ưu biên lợi nhuận toàn chuỗi TechRetail, đồng thời cân bằng mức tồn kho giữa các khu vực.**

| Mã KPI | Nhóm người dùng | Câu hỏi phân tích nghiệp vụ | Fact Table(s) | Measures & Loại (*Ch. 1 Sl. 23–24*) | Dimensions & Hierarchies | Thao tác OLAP / Kỹ thuật | Chương Slide |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Q01** | Executive | Tổng doanh thu thuần (`net_sales_vnd`) và lợi nhuận gộp (`gross_profit_vnd`) theo Năm dương lịch vs Năm tài chính (bắt đầu từ tháng 4)? | `dw.fact_sales` | `net_sales_vnd` (**Additive**), `gross_profit_vnd` (**Additive**) | `dim_time` (**Alternative Hierarchy**: Calendar vs Fiscal) | Roll-up, Drill-down, Toggle Hierarchy | Ch. 1, 2, 3 |
| **Q02** | Executive | Cơ cấu doanh thu theo Danh mục (`Category → SubCategory → Product`) và Vùng địa lý (`Country → Region → Province → City`) kèm tổng phụ? | `dw.fact_sales` | `net_sales_vnd` (**Additive**), `quantity` (**Additive**) | `dim_product → dim_subcategory → dim_category`, `dim_geography` (**Balanced**) | Slice, Dice, Pivot, `GROUP BY ROLLUP` | Ch. 1, 3 |
| **Q03** | Executive | Ma trận chéo (Cross-tab) doanh thu theo mọi tổ hợp `Channel × Category × Region`? | `dw.fact_sales` | `net_sales_vnd` (**Additive**), `line_count` (**Additive**) | `dim_channel`, `dim_category`, `dim_geography` | `GROUP BY CUBE` & `GROUPING SETS` | Ch. 1, 3 |
| **Q04** | Professional | So sánh doanh thu giữa nhóm khách hàng **B2C** (theo `age_group → profession`) và **B2B** (theo `industry → company_size`)? | `dw.fact_sales` | `net_sales_vnd` (**Additive**), `avg_order_value` (**Non-Additive**) | `dim_customer` (**Generalized Hierarchy**) | Slice theo `customer_type`, Drill-down | Ch. 2, 3 |
| **Q05** | Professional | Doanh thu theo **Quốc gia khách hàng × Quốc gia/Khu vực nhà cung cấp** (xu hướng hàng nhập khẩu theo vùng)? | `dw.fact_sales` | `net_sales_vnd` (**Additive**) | `dim_geography`, `dim_product → dim_supplier` (**Parallel Hierarchy**) | Cross Join, Dice | Ch. 2, 4 |
| **Q06** | Management | Tổng doanh số của một **Quản lý và toàn bộ nhân viên cấp dưới trực tiếp/gián tiếp** trong quý? | `dw.fact_sales` | `net_sales_vnd` (**Additive**) | `dim_employee` (**Unbalanced / Recursive Parent-Child**) | Recursive CTE (`WITH RECURSIVE`), Roll-up | Ch. 2, 3 |
| **Q07** | Management | Doanh số và số tỉnh/thành phố phụ trách của từng nhân viên kinh doanh (**không đếm trùng doanh số** khi 1 nhân viên phụ trách nhiều thành phố)? | `dw.fact_sales` | `net_sales_vnd * weight_factor` (**Additive weighted**) | `dim_employee ↔ bridge_employee_territory ↔ dim_geography` (**Nonstrict**) | Weighted Aggregation via Bridge | Ch. 2, 3, 4 |
| **Q08** | Professional | Hiệu quả doanh thu mang lại của từng **Mã khuyến mãi** khi một dòng đơn hàng áp nhiều mã đồng thời? | `dw.fact_sales` | `net_sales_vnd * weight_factor` (**Additive weighted**), `discount_rate` (**Non-Additive**) | `bridge_order_promotion ↔ dim_promotion` (**M:N Dimension**) | Weighted M:N Join | Ch. 2, 3 |
| **Q09** | Professional | Top 5 sản phẩm bán chạy nhất theo từng Danh mục trong năm, kèm xếp hạng (`RANK`) và tỷ trọng đóng góp? | `dw.fact_sales` | `net_sales_vnd` (**Additive**), `rank` (Derived) | `dim_product`, `dim_category`, `dim_time` | Window `RANK() OVER`, Top-N | Ch. 3, 4 |
| **Q10** | Executive | Xu hướng doanh thu **Trung bình trượt 3 tháng (Moving Average)** và **Lũy kế đầu năm (YTD)** theo từng danh mục? | `dw.fact_sales` | `net_sales_vnd` (**Additive**), `mov_avg_3m`, `ytd_sales` | `dim_time`, `dim_category` | Window Framing (`ROWS 2 PRECEDING`, `ROWS UNBOUNDED PRECEDING`) | Ch. 3, 4 |
| **Q11** | Management | Theo dõi **tồn kho cuối tháng (`ending_on_hand`)** và giá trị tồn kho theo Kho × Danh mục (xử lý đúng Semi-Additive)? | `dw.fact_inventory_snapshot` | `quantity_on_hand`, `inventory_value_vnd` (**Semi-Additive**) | `dim_time`, `dim_warehouse`, `dim_product → dim_category` | `LAST_VALUE` / Month-end snapshot filter | Ch. 1, 2 |
| **Q12** | Management | Đối chiếu **Doanh số bán ra (`FactSales`)** và **Tồn kho hiện có (`FactInventorySnapshot`)** theo Tháng × Sản phẩm × Khu vực để tính tỷ lệ vòng quay tồn kho? | `dw.fact_sales` + `dw.fact_inventory_snapshot` | `net_sales_vnd`, `quantity`, `quantity_on_hand` (**Semi-Additive**) | Conformed: `dim_time`, `dim_product`, `dim_geography` | **Drill-across** (Multi-Fact Join on Conformed Dims) | Ch. 1, 3 |

---

## 7. Mô hình Đa chiều Mức Ý niệm (Conceptual Design — Chapter 2)

### 7.1. Sơ đồ Fact Constellation mức ý niệm

```mermaid
flowchart TB
    T["DimTime<br/>(Alternative: Calendar / Fiscal)"]
    G["DimGeography<br/>(Balanced: City→Province→Region→Country)"]
    P["DimProduct<br/>(Parallel: Category + Supplier<br/>SCD Type 1 & 2)"]
    C["DimCustomer<br/>(Generalized: B2C / B2B<br/>SCD Type 1 & 2)"]
    E["DimEmployee<br/>(Unbalanced Recursive +<br/>Nonstrict Bridge Territory)"]
    CH["DimChannel"]
    PR["DimPromotion<br/>(M:N Bridge)"]
    W["DimWarehouse"]

    FS(("FactSales<br/>[Grain: Order Line]<br/>net_sales_vnd, quantity,<br/>gross_profit_vnd"))
    FI(("FactInventorySnapshot<br/>[Grain: Date x Product x Warehouse]<br/>quantity_on_hand, inventory_value_vnd"))

    T --> FS
    G --> FS
    P --> FS
    C --> FS
    E --> FS
    CH --> FS
    PR -.->|bridge_order_promotion| FS

    T --> FI
    P --> FI
    W --> FI
    G --> W
```

### 7.2. Enterprise Bus Matrix (Fact × Conformed Dimensions)

| Fact Table | `dim_time` | `dim_geography` | `dim_product` | `dim_customer` | `dim_employee` | `dim_channel` | `dim_promotion` | `dim_warehouse` |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `dw.fact_sales` | ✓ (Order & Ship) | ✓ (Shipping City) | ✓ | ✓ | ✓ | ✓ | ✓ (via M:N Bridge) | — |
| `dw.fact_inventory_snapshot` | ✓ (Snapshot Date) | ✓ (via Warehouse) | ✓ | — | — | — | — | ✓ |

### 7.3. Bảng chứng minh độ phủ các loại Hierarchy & Khái niệm nâng cao (*Chapter 2 — Slides 6–18*)

| Khái niệm trong Slide (Ch. 2) | Áp dụng cụ thể trong TechRetail DW | Bảng vật lý trong `backend_schema.md` |
| --- | --- | --- |
| **Balanced Hierarchy** (Slide 7) | 2 cây cân bằng đầy đủ mọi cấp: `Product → SubCategory → Category` và `City → Province → Region → Country`. | `dw.dim_product`, `dw.dim_subcategory`, `dw.dim_category`, `dw.dim_geography` |
| **Unbalanced / Recursive Hierarchy** (Slides 8–10) | Cây quản lý nhân viên không đồng đều độ sâu (`CEO → Regional Director → Sales Lead → Sales Rep`); nhân viên cấp cuối không có cấp dưới. | `dw.dim_employee (manager_key)` |
| **Generalized Hierarchy** (Slide 11) | Khách hàng chia 2 nhánh rời nhau theo `customer_type`: **B2C** (`age_group`, `profession`) và **B2B** (`industry`, `company_size`), hội tụ ở `customer_segment`. | `dw.dim_customer` với `CHECK` constraints `chk_dw_customer_b2c` & `chk_dw_customer_b2b` |
| **Alternative Hierarchy** (Slides 12–13) | Cùng mức lá `full_date` nhưng cuộn theo 2 trục thời gian thay thế: **Năm dương lịch** (`calendar_quarter`, `calendar_year`) hoặc **Năm tài chính** (`fiscal_quarter`, `fiscal_year` từ tháng 4). | `dw.dim_time` |
| **Parallel Hierarchies** (Slides 14–15) | Chiều Product có 2 phân cấp song song độc lập: theo nhóm hàng (`Subcategory → Category`) và theo nhà cung cấp (`Supplier → OriginCountry → OriginRegion`). | `dw.dim_product`, `dw.dim_subcategory`, `dw.dim_category`, `dw.dim_supplier` |
| **Nonstrict Hierarchy** (Slide 16) | 1 nhân viên kinh doanh có thể phụ trách nhiều thành phố (`M:N`), sử dụng `weight_factor` để chia đều trọng số tránh đếm trùng. | `dw.bridge_employee_territory` |
| **Many-to-Many Dimension** (Slide 18) | 1 dòng đơn hàng (`fact_sales`) có thể áp dụng đồng thời nhiều mã khuyến mãi (`FLASH_SALE` + `VOUCHER`), dùng `weight_factor` phân bổ doanh thu. | `dw.bridge_order_promotion` |
| **Multiple Fact Granularities & Drill-across** (Slide 17) | `fact_sales` ở mức chi tiết dòng đơn hàng (từng giao dịch), còn `fact_inventory_snapshot` ở mức tổng hợp cuối ngày theo Kho × Sản phẩm. | `dw.fact_sales` + `dw.fact_inventory_snapshot` |

---

## 8. Yêu cầu chức năng (Functional Requirements)

### Module 1: Mini Storefront (`techretail_oltp`)
- **FR-01:** Hiển thị danh mục sản phẩm hiện có từ `techretail_oltp.products` (lọc theo Category, tìm kiếm SKU/tên).
- **FR-02:** Cho phép chọn khách hàng có sẵn (B2C hoặc B2B), nhân viên phụ trách, kênh bán (`WEB`, `MOBILE`, `B2B_PORTAL`, `POS`), loại tiền tệ (`VND`, `USD`, `EUR`) và áp dụng 1 hoặc nhiều mã khuyến mãi hợp lệ khi tạo đơn hàng.
- **FR-03:** Khi đặt đơn thành công, hệ thống ghi nguyên tử vào `orders`, `order_items`, `order_promotions`, đồng thời trừ `quantity_on_hand` trong `inventory_balances` và trả về `order_no`.

### Module 2: Demo Mutation & Data Quality Triggers (Phục vụ thuyết trình SCD & ETL)
- **FR-04 (SCD Type 1 Trigger):** Form/nút bấm sửa nhanh lỗi chính tả tên hoặc SĐT khách hàng (`full_name`, `phone`) trên OLTP để chứng minh DW ghi đè không tạo version mới.
- **FR-05 (SCD Type 2 Customer Trigger):** Form/nút bấm chuyển thành phố (`city_name`, `province_name`) hoặc nâng hạng (`loyalty_tier`) của khách hàng để chứng minh DW đóng bản ghi cũ (`is_current = FALSE`) và mở bản ghi mới (`version_num + 1`).
- **FR-06 (SCD Type 2 Product Trigger):** Form/nút bấm điều chỉnh `list_price_vnd` / `unit_cost_vnd` của sản phẩm để chứng minh đơn cũ giữ nguyên giá lịch sử, đơn mới áp dụng giá mới.
- **FR-07 (Data Quality / Error Injection Trigger):** Nút bấm mô phỏng thêm bản ghi lỗi vào nguồn ngoài (ví dụ thành phố không tồn tại hoặc giá trị âm) để kiểm chứng nhánh **Error Quarantine** vào `meta.etl_error_log`.

### Module 3: Multi-Source ETL & BPMN Audit Studio
- **FR-08:** Kích hoạt chạy ETL theo 2 chế độ: **Full Load** (nạp lại toàn bộ) và **Incremental Load** (chỉ nạp bản ghi mới/cập nhật sau `meta.etl_watermarks` + feed JSON/CSV).
- **FR-09:** Hiển thị sơ đồ trạng thái các bước BPMN theo thời gian thực (`SOURCE_EXTRACT → STAGING → DW_TRANSFORM_LOAD → MART_REFRESH`) đọc từ `meta.etl_runs` và `meta.etl_step_logs`.
- **FR-10:** Cho phép tra cứu lịch sử phiên bản SCD Type 2 của bất kỳ `customer_id` hoặc `product_id` nào (so sánh `v1` vs `v2` với `effective_from`, `effective_to`, `is_current`).
- **FR-11:** Hiển thị danh sách bản ghi bị từ chối trong `meta.etl_error_log` kèm lý do và payload gốc.

### Module 4: Interactive OLAP Studio & MDX Inspector
- **FR-12:** Hỗ trợ đầy đủ các thao tác OLAP tương tác trên giao diện: **Roll-up / Drill-down** theo cấp bậc, **Slice** (chọn 1 chiều cố định), **Dice** (lọc đa điều kiện), **Pivot** (đổi trục dòng/cột), **Calendar vs Fiscal Toggle**, và **Drill-across** (đối chiếu Doanh số vs Tồn kho).
- **FR-13:** Cho phép chuyển đổi chế độ truy vấn **SQL/OLAP**: Standard `GROUP BY`, `ROLLUP`, `CUBE`, `GROUPING SETS`, và **Window Functions** (`RANK`, Moving Avg 3 tháng, YTD Cumulative).
- **FR-14:** Hiển thị chế độ cây phân cấp **Unbalanced Employee Roll-up** (tính tổng doanh số quản lý + cấp dưới) và chế độ **B2C vs B2B Generalized Hierarchy**.
- **FR-15:** Đi kèm mỗi truy vấn đang xem là bảng **Query Inspector** hiển thị song song câu lệnh **SQL/OLAP đã thực thi** và câu lệnh **MDX tương đương (Ch. 4)** để đối chiếu lý thuyết ngay trong buổi thuyết trình.

### Module 5: Physical Optimization Benchmark Lab
- **FR-16:** Cung cấp tối thiểu 3 kịch bản benchmark chuẩn (doanh thu theo danh mục/vùng/năm, doanh thu theo phân khúc quý, tra cứu lát cắt ngày/kênh) chạy trực tiếp trên PostgreSQL 16.
- **FR-17:** Mỗi lần chạy benchmark thực hiện đo 3 cấp độ trên dữ liệu lớn: (1) Truy vấn thô không sử dụng partition pruning / index, (2) Truy vấn qua bảng Partitioned + Index (`fact_sales`), (3) Truy vấn qua Materialized View (`mart.mv_*`).
- **FR-18:** Lưu kết quả vào `meta.benchmark_runs`, hiển thị biểu đồ thời gian thực thi (ms), hệ số tăng tốc (`speedup_factor`) và cây kế hoạch `EXPLAIN (ANALYZE, BUFFERS)` làm nổi bật dòng chứng minh **Partition Pruning** và **Bitmap Index Scan**.

---

## 9. Yêu cầu phi chức năng & Tiêu chí nghiệm thu (NFRs)

- **NFR-01 (Quy mô dữ liệu Benchmark):** Dữ liệu seed mặc định tối thiểu **150.000 dòng** trong `dw.fact_sales` trải dài 4 năm (`2023–2026`) và **30.000 dòng** trong `dw.fact_inventory_snapshot` để sự khác biệt giữa Full Scan, Partition+Index và Materialized View thể hiện rõ ràng bằng con số thật.
- **NFR-02 (Hiệu năng truy vấn):** Truy vấn tổng hợp đọc từ `mart.mv_*` phản hồi **< 30 ms**; truy vấn trên `dw.fact_sales` có Partition Pruning đạt speedup tối thiểu **3x–10x** so với quét toàn bộ không index.
- **NFR-03 (Tính toàn vẹn & Idempotency):** Chạy lại ETL Incremental nhiều lần liên tiếp khi nguồn không đổi không được tạo thêm bản ghi Fact trùng lặp (`UNIQUE (order_no, order_line_no, order_date_key)`) và không làm trùng hoặc hở khoảng thời gian SCD Type 2.
- **NFR-04 (Chính xác cộng dồn Bridge):** Tổng doanh thu tính qua `bridge_order_promotion` hoặc `bridge_employee_territory` phải khớp 100% với tổng doanh thu gốc trên `fact_sales` nhờ `weight_factor`.

---

## 10. Bảng đối chiếu Slide 6 Chương ↔ Tính năng TechRetail (Traceability Matrix)

| Chương Slide | Chủ đề cốt lõi | Thành phần chứng minh trong TechRetail |
| --- | --- | --- |
| **Ch. 1: Concepts** | Kiến trúc 4 tầng, OLTP vs DW, Measures (Additive/Semi/Non), OLAP Ops, Analysis/Source-driven | Tách 2 DB `techretail_oltp` & `techretail_dw`; 4 tầng rõ ràng; Bảng phân loại Measure; Studio OLAP đủ 7 thao tác; Tài liệu `BRD.md` |
| **Ch. 2: Conceptual** | MultiDim schema, 6 loại Hierarchy, M:N Dimensions, Multiple Granularities | `FactSales` + `FactInventorySnapshot`; Đủ Balanced, Unbalanced, Generalized, Alternative, Parallel, Nonstrict; 2 Bridge tables |
| **Ch. 3: Logical** | Starflake, Constellation, Surrogate Keys, Time Dim, Mapping Hierarchies, SCD 1/2, SQL/OLAP | `backend_schema.md` (`dw.*`); `CHECK` B2C/B2B; `WITH RECURSIVE`; Hash-based SCD2; `ROLLUP`, `CUBE`, `GROUPING SETS`, Window Functions |
| **Ch. 4: Querying (MDX)** | Tuples/Sets, Slicing, CrossJoin, Calculated Members, Time Series, TopCount, Aggregation | Bộ 10 truy vấn MDX chuẩn trong `TDD.md` + Panel **SQL ↔ MDX Equivalent** hiển thị trực tiếp trên `/studio/olap` |
| **Ch. 5: Physical** | Materialized Views, Summary Tables, Indexing (Bitmap/Join/BRIN), Partitioning, Star Query Eval | Range Partition `fact_sales_2023..2026`, `mart.mv_*` (`CONCURRENTLY`), Bitmap Scan & BRIN, `/studio/benchmark` + `EXPLAIN ANALYZE` |
| **Ch. 6: ETL** | BPMN (Pools, Lanes, Gateways, Events), Control/Data/Lookup Tasks, Multi-source (DB + XML/CSV/Text) | Sơ đồ BPMN ETL trong `TDD.md`, Python ETL Orchestrator (`stg` → `dw` → `mart`), `meta.etl_step_logs` & `meta.etl_error_log` |
