# Technical Design Document (`TDD.md`) — TechRetail Data Warehouse

> **Source of Truth:** Toàn bộ tên bảng, tên cột, kiểu dữ liệu, chỉ mục và ràng buộc trong tài liệu này tuân thủ tuyệt đối [`backend_schema.md`](./backend_schema.md).
> **Quy tắc trình bày (theo [`agent.md`](../agent.md)):** Mỗi mục kỹ thuật tách bạch rõ **Nền tảng lý thuyết theo Slide** (kèm chương & số slide) và **Áp dụng thực tế cho TechRetail**.

---

## 1. Kiến trúc hệ thống 4 tầng (*Chapter 1 — Slides 7–13*)

### 1.1. Nền tảng lý thuyết theo Slide
- *Chapter 1 — Slides 7–12:* Kiến trúc chuẩn gồm 4 tầng: **Back-end Tier** (nguồn OLTP/ngoài, Staging Area, ETL), **Data Warehouse Tier** (EDW, Data Marts, Metadata Repository), **OLAP Tier** (OLAP Server hỗ trợ MDX và SQL/OLAP), và **Front-end Tier** (OLAP Tools, Reporting Tools).
- *Chapter 1 — Slide 13 & Chapter 3 — Slide 3:* Với kiến trúc **ROLAP**, công cụ phân tích làm việc trực tiếp trên CSDL quan hệ thông qua mở rộng SQL/OLAP và các kỹ thuật tối ưu vật lý mà không bắt buộc dựng MOLAP server tách rời.

### 1.2. Áp dụng thực tế cho TechRetail (Tech Stack & Sơ đồ 4 tầng)

- **Infrastructure:** Docker Compose điều phối 3 dịch vụ:
  - `db`: PostgreSQL 16 (chứa 2 logical databases `techretail_oltp` và `techretail_dw`, cổng `5432`).
  - `backend`: Python 3.12 + FastAPI + `psycopg` (v3) + Pydantic v2 (cổng `8000`).
  - `frontend`: Next.js 15 (App Router, TypeScript, Tailwind CSS, Recharts, TanStack Table — cổng `3000`).

```mermaid
flowchart LR
    subgraph T1["1. Back-end Tier (Sources & ETL)"]
        OLTP[("techretail_oltp<br/>(PostgreSQL 3NF)")]
        EXT["External Files<br/>(exchange_rates.csv,<br/>geo_regions.csv,<br/>warehouse_stock_feed.json)"]
        ETL["Python BPMN ETL Engine<br/>(Extract → Stage → Lookup/SCD → Load)"]
        STG[("techretail_dw.stg<br/>(Staging Area)")]
        OLTP --> ETL
        EXT --> ETL
        ETL <--> STG
    end

    subgraph T2["2. Data Warehouse Tier (PostgreSQL 16)"]
        DW[("techretail_dw.dw<br/>Starflake Fact Constellation<br/>+ Range Partitions")]
        MART[("techretail_dw.mart<br/>Materialized Views")]
        META[("techretail_dw.meta<br/>ETL Audit, Error Quarantine,<br/>Watermarks, Benchmarks")]
        ETL --> DW
        ETL --> MART
        ETL --> META
    end

    subgraph T3["3. OLAP & Query Tier (FastAPI)"]
        SQLOLAP["Whitelisted SQL/OLAP Engine<br/>(ROLLUP, CUBE, GROUPING SETS,<br/>Window, Recursive CTE, Drill-across)"]
        MDXGEN["MDX Equivalent Generator<br/>(Ch. 4 Theory Translator)"]
        BENCH["Physical Benchmark Runner<br/>(EXPLAIN ANALYZE + Buffers)"]
        DW --> SQLOLAP
        MART --> SQLOLAP
        DW --> BENCH
        MART --> BENCH
        SQLOLAP -.-> MDXGEN
    end

    subgraph T4["4. Front-end Tier (Next.js 15)"]
        SHOP["Mini Storefront UI<br/>(/, /checkout, /demo-triggers)"]
        STUDIO["DW & OLAP Studio<br/>(/studio/etl, /studio/olap,<br/>/studio/benchmark, /studio/schema)"]
        SHOP -->|Write CRUD| OLTP
        STUDIO --> SQLOLAP
        STUDIO --> MDXGEN
        STUDIO --> ETL
        STUDIO --> BENCH
    end
```

---

## 2. Thiết kế Logical & Ánh xạ từ Conceptual sang Relational (*Chapter 3*)

### 2.1. Nền tảng lý thuyết theo Slide
- **Starflake & Constellation (*Ch. 3 — Slides 10–11*):** Kết hợp Star (phi chuẩn hóa để giảm Join) và Snowflake (chuẩn hóa phân cấp cân bằng), đồng thời chia sẻ Conformed Dimensions giữa nhiều bảng Fact.
- **Surrogate Keys (*Ch. 3 — Slide 13*):** Khóa nguyên tự tăng tách biệt khỏi khóa tự nhiên của hệ thống nguồn, đồng thời vẫn lưu khóa nguồn (`*_id`) để đối chiếu khi ETL.
- **Time Dimension & Summarizability (*Ch. 3 — Slides 16–18*):** Tách bảng thời gian chuyên biệt; lưu ý rằng `day` cộng dồn chuẩn lên `month` và `year`, trong khi `week_of_year` có thể vắt qua 2 tháng nên **không được cuộn trực tiếp `Week → Month`**.
- **Ánh xạ các loại Hierarchy (*Ch. 3 — Slides 20–49*):**
  - *Balanced (*Sl. 21–22*):* Bảng Snowflake cho mỗi cấp hoặc làm phẳng vào 1 bảng.
  - *Unbalanced / Recursive (*Sl. 24–25*):* Tự tham chiếu (`manager_key`) và truy vấn bằng đệ quy SQL (`WITH RECURSIVE`).
  - *Generalized (*Sl. 27–30*):* Bảng chung kết hợp `CHECK` constraint loại trừ lẫn nhau theo thuộc tính phân loại (tương tự `CustomerType IN ('Person', 'Company')` ở Slide 30).
  - *Nonstrict & Many-to-Many (*Sl. 39–40, 48–49*):* Dùng bảng Bridge kèm trọng số phân bổ để tránh đếm trùng (*double-counting*).
- **Slowly Changing Dimensions (*Ch. 3 — Slides 51–54*):** Type 1 ghi đè lỗi/thông tin phụ; Type 2 tạo phiên bản mới theo dòng thời gian.

### 2.2. Áp dụng thực tế cho TechRetail (`dw.*` trong `backend_schema.md`)

1. **Starflake Fact Constellation:**
   - Snowflaked ở cụm sản phẩm: `dw.dim_product → dw.dim_subcategory → dw.dim_category` và `dw.dim_product → dw.dim_supplier`.
   - Flattened Star ở `dw.dim_geography` (`city_name`, `province_name`, `region_name`, `country_name`) để giảm 3 phép Join khi truy vấn doanh số theo vùng.
2. **Generalized Hierarchy trên `dw.dim_customer`:**
   - Áp dụng y hệt mẫu Slide 30 bằng cặp ràng buộc `chk_dw_customer_b2c` và `chk_dw_customer_b2b`: nếu `customer_type = 'B2C'` thì bắt buộc có `age_group`, `profession` và `industry`, `company_size` phải `NULL` (và ngược lại với `'B2B'`).
3. **Unbalanced / Recursive Hierarchy trên `dw.dim_employee`:**
   - Truy vấn doanh số quản lý + toàn bộ cấp dưới sử dụng `WITH RECURSIVE`:
     ```sql
     WITH RECURSIVE emp_tree AS (
         SELECT employee_key, employee_key AS root_manager_key, full_name, 0 AS depth
         FROM dw.dim_employee
         WHERE employee_key = %(manager_key)s
         UNION ALL
         SELECT e.employee_key, et.root_manager_key, e.full_name, et.depth + 1
         FROM dw.dim_employee e
         JOIN emp_tree et ON e.manager_key = et.employee_key
     )
     SELECT
         et.root_manager_key,
         COUNT(DISTINCT et.employee_key) AS team_size,
         SUM(f.net_sales_vnd) AS team_net_sales_vnd
     FROM emp_tree et
     JOIN dw.fact_sales f ON f.employee_key = et.employee_key
     GROUP BY et.root_manager_key;
     ```
4. **Chống đếm trùng với Bridge Tables (`bridge_order_promotion`, `bridge_employee_territory`):**
   - Mọi truy vấn phân tích theo Promotion bắt buộc nhân trọng số `SUM(f.net_sales_vnd * bp.weight_factor)` (hoặc dùng `COUNT(DISTINCT ...)` nếu chỉ đếm số thành phố như Slide 4.3.6 ở Chương 4 Slide 42).
   - Khi ETL nạp `dw.bridge_order_promotion`, nếu 1 dòng đơn hàng áp dụng $k$ khuyến mãi mà tổng `allocation_weight` không bằng $1.0$, bước Transform tự chuẩn hóa `weight_factor = allocation_weight / SUM(allocation_weight)` để tổng doanh thu sau Join luôn bằng chính xác `fact_sales.net_sales_vnd`.
5. **Thuật toán SCD Type 1 & Type 2 (Hash-based Merge):**
   - Tính `row_hash = SHA256(...)` trên các cột SCD Type 2 đã quy định tại `backend_schema.md` Mục 5.2.
   - Với mỗi `natural_key` (`customer_id` hoặc `product_id`):
     - **Chưa tồn tại** trong `dw.dim_*`: `INSERT` bản ghi mới với `version_num = 1`, `effective_from = '1970-01-01'` (hoặc `source_updated_at` cho lần tạo mới sau seed), `effective_to = '9999-12-31 23:59:59+00'`, `is_current = TRUE`.
     - **Đã tồn tại và `row_hash` giống nhau:** Chỉ chạy **SCD Type 1** `UPDATE` các cột không nằm trong hash (`full_name`, `email`, `phone` hoặc `product_name`, `brand`, `is_discontinued`) khi có thay đổi.
     - **Đã tồn tại và `row_hash` khác nhau (SCD Type 2):** Trong cùng một transaction:
       1. `UPDATE` dòng `is_current = TRUE`: set `effective_to = v_change_ts`, `is_current = FALSE`.
       2. `INSERT` dòng mới: `version_num = old_version + 1`, `effective_from = v_change_ts`, `effective_to = '9999-12-31 23:59:59+00'`, `is_current = TRUE`.
   - **Point-in-time Fact Lookup:** Khi nạp `dw.fact_sales`, tìm `customer_key` và `product_key` thỏa `effective_from <= order_date AND order_date < effective_to` (fallback về `is_current = TRUE` nếu đơn phát sinh trước mốc hiệu lực đầu tiên).

---

## 3. ROLAP Query Engine & SQL/OLAP (*Chapter 1 & Chapter 3 Section 3.8*)

### 3.1. Cơ chế dựng truy vấn an toàn (Whitelisted Query Builder)
Frontend **không gửi SQL thô**. `POST /api/v1/olap/query` nhận JSON có cấu trúc:
```json
{
  "cube": "sales",
  "rows": ["category_name", "region_name"],
  "columns": ["calendar_year"],
  "measures": ["net_sales_vnd", "gross_profit_vnd", "quantity"],
  "filters": {
    "calendar_year": [2025, 2026],
    "customer_type": ["B2C", "B2B"],
    "region_name": ["Miền Bắc", "Miền Nam"]
  },
  "calendar_mode": "CALENDAR",
  "olap_mode": "ROLLUP",
  "window_fn": "NONE",
  "limit": 200
}
```
Backend kiểm tra toàn bộ tên chiều/measure dựa trên từ điển whitelist ánh xạ trực tiếp sang cột trong `backend_schema.md`, biên dịch thành SQL tham số hóa (parameterized query), thực thi trên `techretail_dw` và trả về: `{ columns, rows, executed_sql, equivalent_mdx, execution_ms, source_layer }` (`mart` nếu truy vấn khớp MV, hoặc `dw` nếu chi tiết).

### 3.2. Các mẫu SQL/OLAP trọng tâm (*Chapter 3 — Slides 63–76*)

- **1. `GROUP BY ROLLUP` (*Ch. 3 — Slides 63–65*):** Tổng hợp doanh thu theo phân cấp `Category → Subcategory` và `Region`:
  ```sql
  SELECT
      c.category_name,
      s.subcategory_name,
      g.region_name,
      SUM(f.net_sales_vnd) AS net_sales_vnd,
      GROUPING(c.category_name, s.subcategory_name, g.region_name) AS grouping_bitmask
  FROM dw.fact_sales f
  JOIN dw.dim_product p     ON f.product_key = p.product_key
  JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
  JOIN dw.dim_category c    ON s.category_key = c.category_key
  JOIN dw.dim_geography g   ON f.shipping_city_key = g.city_key
  GROUP BY ROLLUP (c.category_name, s.subcategory_name, g.region_name);
  ```

- **2. `GROUP BY CUBE` & `GROUPING SETS` (*Ch. 3 — Slides 64, 66*):**
  ```sql
  SELECT
      ch.channel_code,
      c.category_name,
      g.region_name,
      SUM(f.net_sales_vnd) AS net_sales_vnd
  FROM dw.fact_sales f
  JOIN dw.dim_channel ch    ON f.channel_key = ch.channel_key
  JOIN dw.dim_product p     ON f.product_key = p.product_key
  JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
  JOIN dw.dim_category c    ON s.category_key = c.category_key
  JOIN dw.dim_geography g   ON f.shipping_city_key = g.city_key
  GROUP BY CUBE (ch.channel_code, c.category_name, g.region_name);
  ```

- **3. Window Functions: Ranking, 3-Month Moving Average & YTD (*Ch. 3 — Slides 68–76*):**
  ```sql
  WITH monthly_cat AS (
      SELECT
          c.category_name,
          t.calendar_year,
          t.calendar_month,
          SUM(f.net_sales_vnd) AS monthly_sales
      FROM dw.fact_sales f
      JOIN dw.dim_time t        ON f.order_date_key = t.time_key
      JOIN dw.dim_product p     ON f.product_key = p.product_key
      JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
      JOIN dw.dim_category c    ON s.category_key = c.category_key
      GROUP BY c.category_name, t.calendar_year, t.calendar_month
  )
  SELECT
      category_name,
      calendar_year,
      calendar_month,
      monthly_sales,
      AVG(monthly_sales) OVER (
          PARTITION BY category_name
          ORDER BY calendar_year, calendar_month
          ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
      ) AS moving_avg_3m,
      SUM(monthly_sales) OVER (
          PARTITION BY category_name, calendar_year
          ORDER BY calendar_month
          ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
      ) AS ytd_sales,
      RANK() OVER (
          PARTITION BY calendar_year, calendar_month
          ORDER BY monthly_sales DESC
      ) AS category_month_rank
  FROM monthly_cat;
  ```

- **4. Drill-Across (`FactSales` × `FactInventorySnapshot` trên Conformed Dimensions):**
  ```sql
  WITH sales_agg AS (
      SELECT t.calendar_year, t.calendar_month, p.product_id, g.region_name,
             SUM(f.quantity) AS sold_qty, SUM(f.net_sales_vnd) AS net_sales_vnd
      FROM dw.fact_sales f
      JOIN dw.dim_time t      ON f.order_date_key = t.time_key
      JOIN dw.dim_product p   ON f.product_key = p.product_key
      JOIN dw.dim_geography g ON f.shipping_city_key = g.city_key
      GROUP BY t.calendar_year, t.calendar_month, p.product_id, g.region_name
  ),
  inv_month_end AS (
      SELECT t.calendar_year, t.calendar_month, MAX(inv.snapshot_date_key) AS last_key
      FROM dw.fact_inventory_snapshot inv
      JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key
      GROUP BY t.calendar_year, t.calendar_month
  ),
  inv_agg AS (
      SELECT ime.calendar_year, ime.calendar_month, p.product_id, g.region_name,
             SUM(inv.quantity_on_hand) AS ending_stock_qty,
             SUM(inv.inventory_value_vnd) AS ending_stock_value_vnd
      FROM inv_month_end ime
      JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = ime.last_key
      JOIN dw.dim_product p               ON inv.product_key = p.product_key
      JOIN dw.dim_warehouse w             ON inv.warehouse_key = w.warehouse_key
      JOIN dw.dim_geography g             ON w.city_key = g.city_key
      GROUP BY ime.calendar_year, ime.calendar_month, p.product_id, g.region_name
  )
  SELECT
      COALESCE(s.calendar_year, i.calendar_year)   AS calendar_year,
      COALESCE(s.calendar_month, i.calendar_month) AS calendar_month,
      COALESCE(s.product_id, i.product_id)         AS product_id,
      COALESCE(s.region_name, i.region_name)       AS region_name,
      COALESCE(s.sold_qty, 0)                      AS sold_qty,
      COALESCE(s.net_sales_vnd, 0)                 AS net_sales_vnd,
      COALESCE(i.ending_stock_qty, 0)              AS ending_stock_qty,
      ROUND(COALESCE(s.sold_qty, 0)::NUMERIC / NULLIF(i.ending_stock_qty, 0), 2) AS stock_turnover_ratio
  FROM sales_agg s
  FULL OUTER JOIN inv_agg i
      ON s.calendar_year = i.calendar_year
     AND s.calendar_month = i.calendar_month
     AND s.product_id = i.product_id
     AND s.region_name = i.region_name;
  ```

---

## 4. Bộ truy vấn MDX chuẩn đối chiếu (*Chapter 4 — Slides 3–34*)

> **Tách bạch Lý thuyết vs Thực tế:** Do TechRetail chạy kiến trúc **ROLAP trên PostgreSQL 16** (không cài đặt SSAS/Mondrian), hệ thống sử dụng module `backend/app/olap/mdx_translator.py` để dịch song song cấu hình OLAP JSON từ UI sang cú pháp **MDX chuẩn giáo trình Chương 4** nhằm hiển thị đối chiếu trực tiếp khi thuyết trình. Dưới đây là bộ 10 truy vấn MDX tham chiếu cho toàn bộ cấu trúc trong Chương 4:

1. **Slicing & Basic Query (*Ch. 4 — Slides 4–5*):** Doanh số theo Năm dương lịch, cắt lát tại vùng Miền Nam:
   ```mdx
   SELECT { Measures.[Net Sales VND], Measures.[Gross Profit VND] } ON COLUMNS,
          [Order Date].[Calendar].[Calendar Year].MEMBERS ON ROWS
   FROM [TechRetailSales]
   WHERE ( [Geography].[Region Name].[Miền Nam] )
   ```

2. **Navigation `.CHILDREN` & `NON EMPTY` (*Ch. 4 — Slide 6*):**
   ```mdx
   SELECT [Order Date].[Calendar].[Calendar Year].MEMBERS ON COLUMNS,
          NON EMPTY { [Geography].[Miền Bắc].CHILDREN, [Geography].[Miền Nam].CHILDREN } ON ROWS
   FROM [TechRetailSales]
   WHERE ( Measures.[Net Sales VND] )
   ```

3. **Cross Join (`CROSSJOIN` / `*`) (*Ch. 4 — Slide 7*):** Kết hợp Quốc gia khách hàng × Quốc gia nhà cung cấp (Parallel Hierarchy):
   ```mdx
   SELECT [Product].[Category Hierarchy].[Category Name].MEMBERS ON COLUMNS,
          NON EMPTY CROSSJOIN(
              [Geography].[Country Name].MEMBERS,
              [Product].[Supplier Hierarchy].[Origin Country].MEMBERS
          ) ON ROWS
   FROM [TechRetailSales]
   WHERE ( Measures.[Net Sales VND] )
   ```

4. **Subqueries (*Ch. 4 — Slide 8*):** Lọc tập con trước khi tổng hợp:
   ```mdx
   SELECT Measures.[Net Sales VND] ON COLUMNS,
          [Order Date].[Fiscal].[Fiscal Quarter].MEMBERS *
          [Product].[Category Hierarchy].[Category Name].MEMBERS ON ROWS
   FROM (
       SELECT { [Product].[Category Hierarchy].[Laptop],
                [Product].[Category Hierarchy].[Smartphone] } ON COLUMNS
       FROM [TechRetailSales]
   )
   ```

5. **Calculated Members & Formatting (*Ch. 4 — Slide 9*):** Tính Biên lợi nhuận gộp (`Profit Margin %`):
   ```mdx
   WITH MEMBER Measures.[Gross Margin %] AS
       IIF(Measures.[Net Sales VND] = 0, NULL,
           Measures.[Gross Profit VND] / Measures.[Net Sales VND]),
       FORMAT_STRING = '#0.00%'
   SELECT { Measures.[Net Sales VND], Measures.[Gross Profit VND], Measures.[Gross Margin %] } ON COLUMNS,
          [Channel].[Channel Group].MEMBERS ON ROWS
   FROM [TechRetailSales]
   ```

6. **Relative Navigation (`CURRENTMEMBER.PARENT`, `DESCENDANTS`) (*Ch. 4 — Slides 10–11*):** Tỷ trọng đóng góp của từng Tỉnh trong Vùng:
   ```mdx
   WITH MEMBER Measures.[Share Of Region %] AS
       (Measures.[Net Sales VND], [Geography].CURRENTMEMBER) /
       (Measures.[Net Sales VND], [Geography].CURRENTMEMBER.PARENT),
       FORMAT_STRING = '#0.00%'
   SELECT { Measures.[Net Sales VND], Measures.[Share Of Region %] } ON COLUMNS,
          DESCENDANTS([Geography].[Miền Nam], [Geography].[Province Name], SELF_AND_BEFORE) ON ROWS
   FROM [TechRetailSales]
   ```

7. **Time Series (`PARALLELPERIOD`, `PERIODSTODATE`, `LAG`) (*Ch. 4 — Slides 12–13, 25–26, 30–31*):** So sánh cùng kỳ năm trước (YoY) và Trung bình trượt 3 tháng:
   ```mdx
   WITH MEMBER Measures.[Prev Year Sales] AS
       (Measures.[Net Sales VND], PARALLELPERIOD([Order Date].[Calendar].[Calendar Quarter], 4)),
       MEMBER Measures.[YoY Growth] AS
       Measures.[Net Sales VND] - Measures.[Prev Year Sales],
       MEMBER Measures.[MovAvg 3M] AS
       AVG([Order Date].[Calendar].CURRENTMEMBER.LAG(2) : [Order Date].[Calendar].CURRENTMEMBER,
           Measures.[Net Sales VND])
   SELECT { Measures.[Net Sales VND], Measures.[Prev Year Sales],
            Measures.[YoY Growth], Measures.[MovAvg 3M] } ON COLUMNS,
          [Order Date].[Calendar].[Calendar Month].MEMBERS ON ROWS
   FROM [TechRetailSales]
   ```

8. **Filtering & Sorting (`FILTER`, `ORDER(..., BDESC)`) (*Ch. 4 — Slides 14–16*):**
   ```mdx
   SELECT { Measures.[Net Sales VND], Measures.[Gross Profit VND] } ON COLUMNS,
          ORDER(
              FILTER([Customer].[Customer Type].MEMBERS * [Customer].[Customer Segment].MEMBERS,
                     (Measures.[Net Sales VND], [Order Date].[Calendar].[2025]) > 500000000),
              Measures.[Net Sales VND], BDESC
          ) ON ROWS
   FROM [TechRetailSales]
   ```

9. **Top/Bottom Analysis (`TOPCOUNT`, `TOPPERCENT`, `AGGREGATE`) (*Ch. 4 — Slides 17–18, 27*):**
   ```mdx
   WITH SET [Top 3 Cities] AS
       TOPCOUNT([Geography].[City Name].MEMBERS, 3, Measures.[Net Sales VND])
   MEMBER [Geography].[Top 3 Sum] AS AGGREGATE([Top 3 Cities])
   MEMBER [Geography].[Other Cities] AS [Geography].[All] - [Geography].[Top 3 Sum]
   SELECT { Measures.[Net Sales VND], Measures.[Quantity] } ON COLUMNS,
          { [Top 3 Cities], [Geography].[Top 3 Sum], [Geography].[Other Cities], [Geography].[All] } ON ROWS
   FROM [TechRetailSales]
   ```

10. **Aggregation & Recursive Employee (`MAX`, `AVG`, `COUNT(..., EXCLUDEEMPTY)`, `.DATAMEMBER`) (*Ch. 4 — Slides 19–22, 32*):**
    ```mdx
    WITH MEMBER Measures.[Personal Sales] AS
        ([Employee].[Supervision].DATAMEMBER, Measures.[Net Sales VND])
    MEMBER Measures.[Active Customers] AS
        COUNT({ Measures.[Net Sales VND] * [Customer].[Customer Code].MEMBERS }, EXCLUDEEMPTY)
    SELECT { Measures.[Personal Sales], Measures.[Net Sales VND], Measures.[Active Customers] } ON COLUMNS,
           ORDER([Employee].[Supervision].MEMBERS - [Employee].[Supervision].[All],
                 Measures.[Net Sales VND], BDESC) ON ROWS
    FROM [TechRetailSales]
    WHERE ( [Order Date].[Calendar].[2025] )
    ```

---

## 5. Thiết kế Physical & Benchmark hiệu năng (*Chapter 5*)

### 5.1. Nền tảng lý thuyết theo Slide vs Áp dụng PostgreSQL 16

| Kỹ thuật Physical | Lý thuyết trong Slide (*Chapter 5*) | Áp dụng thực tế trong TechRetail (`PostgreSQL 16`) |
| --- | --- | --- |
| **Materialized Views & Summary Tables** | Lưu vật lý bảng tổng hợp; hỗ trợ Query Rewriting và Maintenance (*Ch. 5 — Slides 4, 7–10, 25–26, 42*). | 3 bảng `mart.mv_sales_monthly_category_region`, `mart.mv_sales_customer_segment_quarter`, `mart.mv_inventory_monthly_summary`. Cập nhật cuối ETL bằng `REFRESH MATERIALIZED VIEW CONCURRENTLY`. (*Ghi chú lý thuyết: Slide đề cập thuật toán Summary-Delta tăng dần cho OLAP; PostgreSQL làm mới snapshot đồng thời theo MV chuẩn.*) |
| **Indexing for DW** | Bitmap Indexes cho cột low-cardinality, Join Indexes, B+-Tree, Column-store (*Ch. 5 — Slides 5, 16–19, 29*). | Chỉ mục B-Tree đơn cột trên `channel_key`, `shipping_city_key` cho phép PostgreSQL kích hoạt **Bitmap Index Scan + BitmapAnd**; chỉ mục Composite + `INCLUDE` trên `(order_date_key, product_key, customer_key)`; chỉ mục **BRIN** trên `order_date_key`. |
| **Horizontal Partitioning & Pruning** | Range Partitioning theo thời gian giúp **Partition Pruning** loại bỏ các phân vùng không liên quan (*Ch. 5 — Slides 6, 20–24, 27–28*). | `dw.fact_sales` dùng `PARTITION BY RANGE (order_date_key)` chia 5 partition (`2023`, `2024`, `2025`, `2026`, `default`). Khi lọc `order_date_key BETWEEN 20250101 AND 20251231`, `EXPLAIN` chỉ quét `fact_sales_2025`. |

### 5.2. Đặc tả bộ sinh dữ liệu lớn & 3 kịch bản Benchmark

- **Seed Data Generator (`scripts/seed_dw_bulk.py`):** Sinh **150.000 dòng** `dw.fact_sales` trải đều từ `2023-01-01` đến `2026-12-07` (~37.500 dòng/năm) và **30.000 dòng** `dw.fact_inventory_snapshot`, kèm `ANALYZE` toàn bộ bảng để Planner có thống kê chính xác.
- **3 Kịch bản Benchmark (`POST /api/v1/benchmark/run`):**
  1. `BM_CAT_REG_MONTH`: Tổng doanh thu & lợi nhuận năm 2025 theo Danh mục × Vùng × Kênh.
  2. `BM_CUST_SEG_QTR`: Doanh thu theo Quý × `customer_type` (`B2C`/`B2B`) × `loyalty_tier` năm 2025.
  3. `BM_SLICE_CHANNEL_CITY`: Lọc đa điều kiện trên 1 quý năm 2025 + `channel_code = 'WEB'` + `region_name = 'Miền Nam'` (chứng minh **Partition Pruning + Bitmap Index Scan**).
- **Cách đo công bằng & tái lập được:**
  - *Cấp 1 (Unoptimized Baseline):* Tạo bảng tham chiếu `stg.bench_fact_sales_unindexed` (hoặc chạy trong transaction `SET LOCAL enable_indexscan = off; SET LOCAL enable_bitmapscan = off; SET LOCAL enable_partition_pruning = off;`) đo thời gian Execution Time thực bằng `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`.
  - *Cấp 2 (Partitioned + Indexed DW):* Bật mặc định Planner trên `dw.fact_sales`, trích xuất Execution Time & danh sách partition được quét từ JSON plan.
  - *Cấp 3 (Materialized View `mart.*`):* Chạy truy vấn tương đương trên `mart.mv_*` (áp dụng với Kịch bản 1 & 2) và lưu kết quả vào `meta.benchmark_runs`.

---

## 6. Thiết kế quy trình ETL theo BPMN 2.0 (*Chapter 6*)

### 6.1. Nền tảng lý thuyết theo Slide (*Chapter 6 — Slides 4–32*)
- Mô hình hóa quy trình ETL ở mức ý niệm bằng **BPMN 2.0** chia thành **Control Tasks** (Sequence Flow, Parallel Gateway `AND-split/merge`, Exclusive Gateway, Loops, Error/Compensation Events, Swimlanes) và **Data Tasks** (Unary: Input, Convert, Add Column; n-ary Rowset: Join, Union, Aggregate; Lookup với 2 nhánh `Found` / `NotFound`).

### 6.2. Sơ đồ Control Flow BPMN của TechRetail ETL

```mermaid
flowchart TB
    Start((Start:<br/>Trigger UI/CLI)) --> InitRun["Control Task:<br/>Create meta.etl_runs<br/>& Read Watermarks"]
    InitRun --> PG1{"+ Parallel<br/>Split"}

    subgraph Lane1["Lane 1: External & Staging Extract"]
        PG1 --> ExGeo["Subprocess: Extract<br/>geo_regions.csv → stg"]
        PG1 --> ExFX["Subprocess: Extract<br/>exchange_rates.csv → stg"]
        PG1 --> ExOLTP["Subprocess: Extract OLTP<br/>(Incremental via updated_at)"]
        PG1 --> ExInv["Subprocess: Extract<br/>warehouse_stock_feed.json → stg"]
    end

    ExGeo --> PG2{"+ Parallel<br/>Merge"}
    ExFX --> PG2
    ExOLTP --> PG2
    ExInv --> PG2

    PG2 --> LoadGeo["Data Subprocess:<br/>Load dw.dim_geography<br/>(Bad rows → meta.etl_error_log)"]
    LoadGeo --> PG3{"+ Parallel<br/>Dim Split"}

    subgraph Lane2["Lane 2: Conformed Dimensions & SCD"]
        PG3 --> LoadTime["Load dw.dim_time<br/>(Calendar + Fiscal)"]
        PG3 --> LoadProd["Load dim_category →<br/>dim_subcategory & dim_supplier →<br/>dw.dim_product (SCD1 & SCD2)"]
        PG3 --> LoadCust["Lookup City →<br/>dw.dim_customer (SCD1 & SCD2)<br/>(NotFound → Error Log)"]
        PG3 --> LoadEmp["Load dw.dim_employee (2-pass)<br/>& bridge_employee_territory"]
        PG3 --> LoadChWhPr["Load dim_channel,<br/>dim_warehouse, dim_promotion"]
    end

    LoadTime --> PG4{"+ Parallel<br/>Dim Merge"}
    LoadProd --> PG4
    LoadCust --> PG4
    LoadEmp --> PG4
    LoadChWhPr --> PG4

    PG4 --> PG5{"+ Parallel<br/>Fact Split"}

    subgraph Lane3["Lane 3: Fact & Bridge Load"]
        PG5 --> LoadSales["Load dw.fact_sales<br/>(Lookup SCD2 Point-in-Time +<br/>FX Rate → VND + Partition Insert)"]
        LoadSales --> LoadBridgePromo["Load dw.bridge_order_promotion<br/>(Normalize weight_factor = 1.0)"]
        PG5 --> LoadInv["Load dw.fact_inventory_snapshot<br/>(Lookup Warehouse & Product)"]
    end

    LoadBridgePromo --> PG6{"+ Parallel<br/>Fact Merge"}
    LoadInv --> PG6

    PG6 --> RefreshMV["MV Refresh Task:<br/>REFRESH MATERIALIZED VIEW<br/>CONCURRENTLY mart.mv_*"]
    RefreshMV --> UpdateWM["Control Task:<br/>Update meta.etl_watermarks<br/>& Finalize meta.etl_runs"]
    UpdateWM --> End((End))
```

### 6.3. Bảng chi tiết Data Tasks, Lookup & Xử lý lỗi (*Ch. 6 — Slides 16–17, 26–32*)

| Bước ETL (`step_name`) | Loại Task BPMN | Nguồn vào (`stg` / file) | Phép biến đổi (Transform / Lookup) | Đích & Nhánh lỗi (`NotFound`) |
| --- | --- | --- | --- | --- |
| `01_extract_sources` | `DATA` (Input) | `techretail_oltp` + 3 files `data/external/` | Lọc theo `updated_at > last_extracted_at` (nếu `INCREMENTAL`), gắn `batch_run_id`. | Đổ vào các bảng `stg.*`. |
| `02_load_geography` | `DATA` + `LOOKUP` | `stg.stg_geo_regions` | `TRIM`, kiểm tra `population >= 0` và không rỗng `city_name`. | `dw.dim_geography` (Upsert); lỗi → `meta.etl_error_log`. |
| `03_load_product_hierarchy` | `DATA` + `SCD` | `stg.stg_products` | Upsert `dim_category` → `dim_subcategory` → `dim_supplier` → tính `row_hash` cho `dim_product`. | `dw.dim_product` (SCD1 overwrite / SCD2 close+insert). |
| `04_load_customers` | `LOOKUP` + `SCD` | `stg.stg_customers` | **Lookup** `city_key` trong `dw.dim_geography` theo `(city_name, province_name, country_name)`. Kiểm tra quy tắc B2C/B2B & tính `row_hash`. | `Found`: `dw.dim_customer` (SCD1/SCD2). **`NotFound`**: cách ly sang `meta.etl_error_log` (không làm sập cả batch). |
| `05_load_employees_bridge` | `DATA` + `ROWSET` | `stg.stg_employees` | Pass 1 upsert nhân viên; Pass 2 tự Lookup `manager_key`; Unnest `assigned_cities`, tính `weight_factor = 1.0 / n`. | `dw.dim_employee`, `dw.bridge_employee_territory`. |
| `06_load_fact_sales` | `LOOKUP` + `DATA` | `stg.stg_orders`, `stg.stg_order_items`, `stg.stg_exchange_rates` | Loại đơn `CANCELLED`; Lookup `customer_key` & `product_key` theo thời điểm `order_date`; Lookup `rate_to_vnd`; tính `net_sales_vnd`, `gross_profit_vnd`; phân bổ `freight_allocated_vnd`. | `dw.fact_sales` (`ON CONFLICT (order_no, order_line_no, order_date_key) DO NOTHING` đảm bảo **Idempotency**); thiếu FX rate hoặc FK → `meta.etl_error_log`. |
| `07_load_bridge_promotions` | `LOOKUP` + `ROWSET` | `stg.stg_order_promotions` | Lookup `(sales_fact_key, order_date_key)` từ `fact_sales`, chuẩn hóa `weight_factor`. | `dw.bridge_order_promotion`. |
| `08_load_fact_inventory` | `LOOKUP` + `DATA` | `stg.stg_warehouse_stock` | Lookup `warehouse_key`, `product_key` (current), `snapshot_date_key`; tính `inventory_value_vnd`. | `dw.fact_inventory_snapshot` (Upsert). |
| `09_refresh_marts` | `MV_REFRESH` | `dw.*` | Chạy `REFRESH MATERIALIZED VIEW CONCURRENTLY` cho 3 view trong `mart.*`. | `mart.mv_*` + ghi nhận thời gian vào `meta.etl_step_logs`. |

---

## 7. Hợp đồng REST API (FastAPI `/api/v1/*`)

| Nhóm | Method & Endpoint | Mục đích | Request / Response chính |
| --- | --- | --- | --- |
| **System** | `GET /api/v1/health` | Kiểm tra kết nối 2 DB `techretail_oltp` và `techretail_dw` | `{ status, oltp_ok, dw_ok, fact_sales_count }` |
| **Storefront** | `GET /api/v1/shop/catalog` | Lấy danh sách sản phẩm, khách hàng mẫu, nhân viên, khuyến mãi | `{ products[], customers[], employees[], promotions[] }` |
| **Storefront** | `POST /api/v1/shop/orders` | Tạo đơn hàng OLTP (hỗ trợ đa tiền tệ & nhiều mã KM) | Req: `{ customer_id, employee_id, channel_code, currency_code, items[], promotion_ids[] }` → Res: `{ order_no, total_orig }` |
| **Demo Triggers** | `PATCH /api/v1/demo/customers/{id}` | Kích hoạt **SCD Type 1** (sửa tên/SĐT) hoặc **SCD Type 2** (đổi thành phố / `loyalty_tier`) trên OLTP | Req: `{ mode: "SCD1" \| "SCD2", ...fields }` |
| **Demo Triggers** | `PATCH /api/v1/demo/products/{id}` | Kích hoạt **SCD Type 2** đổi giá `list_price_vnd` / `unit_cost_vnd` trên OLTP | Req: `{ list_price_vnd, unit_cost_vnd }` |
| **Demo Triggers** | `POST /api/v1/demo/inject-bad-record` | Chèn bản ghi khách hàng có `city_name` không tồn tại hoặc sửa CSV lỗi để test Error Quarantine | Res: `{ injected_customer_id, bad_city_name }` |
| **ETL Studio** | `POST /api/v1/etl/run` | Chạy pipeline ETL BPMN (`FULL` hoặc `INCREMENTAL`) | Req: `{ mode: "FULL" \| "INCREMENTAL" }` → Res: `meta.etl_runs` record kèm `steps[]` |
| **ETL Studio** | `GET /api/v1/etl/runs` | Lấy danh sách các lần chạy ETL và chi tiết `step_logs` + `error_log` | `{ runs[], latest_steps[], errors[] }` |
| **ETL Studio** | `GET /api/v1/etl/scd-history` | Tra cứu lịch sử version SCD2 của `customer_id` hoặc `product_id` | Query: `?entity=customer&id=1` → `{ versions[] }` |
| **OLAP Studio** | `POST /api/v1/olap/query` | Thực thi truy vấn động `ROLLUP`/`CUBE`/`GROUPING SETS`/Window/Drill-across | Req: OLAP JSON Spec → Res: `{ columns, rows, executed_sql, equivalent_mdx, execution_ms, source_layer }` |
| **OLAP Studio** | `GET /api/v1/olap/employee-tree` | Lấy doanh số tổng hợp theo cây phân cấp đệ quy `dim_employee` | Res: `{ nodes[] }` (kèm personal vs team sales) |
| **OLAP Studio** | `GET /api/v1/olap/mdx-reference` | Trả về bộ 10 truy vấn MDX chuẩn Chương 4 để tham khảo nhanh | Res: `{ queries[] }` |
| **Benchmark** | `POST /api/v1/benchmark/run` | Chạy 3 cấp đo hiệu năng cho kịch bản chọn sẵn | Req: `{ scenario_code }` → Res: `meta.benchmark_runs` record + `EXPLAIN` JSON |
| **Benchmark** | `GET /api/v1/benchmark/history` | Lấy lịch sử các lần đo benchmark để vẽ biểu đồ so sánh | Res: `{ runs[] }` |

---

## 8. Cấu trúc thư mục dự kiến & Kế hoạch kiểm thử (Verification Plan)

### 8.1. Cấu trúc Repository
```text
d:\VScode\data-warehouse\
├── plan/                       # Tài liệu thiết kế (SSoT): backend_schema.md, BRD.md, TDD.md, App_flow.md
├── docs/slides/                # Slide bài giảng gốc (6 chương PDF & MD)
├── data/external/              # exchange_rates.csv, geo_regions.csv, warehouse_stock_feed.json
├── sql/
│   ├── oltp_init.sql           # DDL cho techretail_oltp
│   └── dw_init.sql             # DDL cho techretail_dw (stg, dw, mart, meta + partitions + indexes)
├── backend/
│   ├── app/
│   │   ├── main.py             # FastAPI entrypoint
│   │   ├── db.py               # Psycopg3 connection pools (oltp & dw)
│   │   ├── etl/                # BPMN orchestrator, extractors, scd_loader, fact_loader
│   │   ├── olap/               # query_builder.py (SQL/OLAP) & mdx_translator.py
│   │   ├── benchmark/          # runner.py (EXPLAIN ANALYZE parser)
│   │   └── routers/            # shop.py, demo.py, etl.py, olap.py, benchmark.py
│   ├── scripts/                # seed_oltp.py, seed_dw_bulk.py (150k fact rows)
│   └── tests/                  # pytest suite (SCD2, idempotency, bridge sum, OLAP, partition pruning)
├── frontend/                   # Next.js 15 App Router (/ & /studio/*)
└── docker-compose.yml          # PostgreSQL 16 + Backend + Frontend
```

### 8.2. Ma trận kiểm chứng tự động (Verification Matrix)
1. **DDL & Constraint Check:** Nạp `oltp_init.sql` và `dw_init.sql` vào PostgreSQL 16 sạch; kiểm chứng `chk_dw_customer_b2c/b2b` từ chối bản ghi trộn lẫn B2C/B2B.
2. **SCD Type 1 & Type 2 Test:** Chạy ETL sau khi đổi SĐT (verify `version_num` giữ nguyên, `full_name`/`phone` cập nhật) và sau khi đổi `city_name` / `list_price_vnd` (verify dòng cũ `is_current = FALSE`, dòng mới `is_current = TRUE`, `version_num = 2`, không chồng lấn thời gian).
3. **ETL Idempotency & Error Quarantine Test:** Chạy Incremental ETL 2 lần liên tiếp với cùng dữ liệu → tổng số dòng `dw.fact_sales` không đổi; chèn 1 dòng lỗi địa danh → chạy ETL vẫn `PARTIAL_ERROR` thành công cho dòng hợp lệ và ghi đúng 1 dòng vào `meta.etl_error_log`.
4. **Bridge Weight Accuracy Test:** Kiểm tra `ABS(SUM(fact_sales.net_sales_vnd) - SUM(fact_sales.net_sales_vnd * bridge.weight_factor)) < 0.01`.
5. **Partition Pruning & Benchmark Assertion:** Chạy `EXPLAIN (FORMAT JSON)` cho truy vấn lọc `order_date_key BETWEEN 20250101 AND 20251231`, khẳng định cây thực thi chỉ chứa `fact_sales_2025` và không quét `fact_sales_2023/2024/2026`.
