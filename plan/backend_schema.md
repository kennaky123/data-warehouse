# Backend & Data Warehouse Schema — Single Source of Truth (`backend_schema.md`)

> [!IMPORTANT]
> **Single Source of Truth (SSoT):** Tài liệu này định nghĩa toàn bộ cấu trúc dữ liệu chuẩn cho dự án **TechRetail Data Warehouse**, bao gồm CSDL tác nghiệp (`techretail_oltp`), nguồn dữ liệu ngoài (`data/external/`), và Kho dữ liệu (`techretail_dw` với 4 schema: `stg`, `dw`, `mart`, `meta`). Mọi tài liệu khác (`BRD.md`, `TDD.md`, `App_flow.md`), mã nguồn ETL, API và câu truy vấn OLAP/MDX **bắt buộc phải khớp chính xác 100%** với tên bảng, tên cột, kiểu dữ liệu và ràng buộc trong tài liệu này.

---

## 1. Quy ước đặt tên & Kiến trúc tổng quan

- **Hệ quản trị CSDL:** PostgreSQL 16 (chạy trên Docker Compose, 2 logical databases trên cùng instance hoặc tách container).
- **2 Logical Databases:**
  1. `techretail_oltp` (schema `public`): CSDL tác nghiệp 3NF phục vụ Mini Storefront Web bán hàng.
  2. `techretail_dw` (4 schemas):
     - `stg`: Staging Area / Operational Data Store tạm thời cho quá trình trích xuất & làm sạch (*Chapter 1 — Slide 9*).
     - `dw`: Kho dữ liệu chính theo mô hình **Starflake Fact Constellation** (*Chapter 3 — Slide 10–11*).
     - `mart`: Các bảng tổng hợp vật lý (**Materialized Views / Summary Tables**) tối ưu truy vấn phân tích (*Chapter 5 — Slide 4, 10*).
     - `meta`: **Metadata Repository**, nhật ký thực thi ETL theo BPMN, bảng cách ly lỗi (*Error Quarantine*), watermark incremental và kết quả benchmark (*Chapter 1 — Slide 10, Chapter 6 — Slide 26*).
- **Quy ước khóa:**
  - Khóa thay thế (**Surrogate Key**, *Chapter 3 — Slide 13*): Hậu tố `*_key` kiểu `INT` hoặc `BIGINT` (`SERIAL` / `BIGSERIAL`).
  - Khóa nghiệp vụ (**Business / Natural Key**): Giữ lại với hậu tố `*_id` hoặc `*_code` / `*_no` để đối chiếu với hệ thống nguồn.
  - **Unknown Member (`key = 0`)**: Các bảng `dw.dim_time`, `dw.dim_geography`, `dw.dim_promotion` dành riêng dòng `key = 0` làm giá trị mặc định an toàn (ví dụ: `ship_date_key = 0` khi đơn hàng chưa giao, tránh `NULL` trong Foreign Key theo chuẩn ROLAP *Chapter 5 — Slide 32*).

---

## 2. Database 1: `techretail_oltp` (3NF Operational Database)

> **Nền tảng lý thuyết (*Chapter 1 — Slide 4*):** CSDL OLTP được chuẩn hóa 3NF để tối ưu các giao dịch CRUD hằng ngày, đảm bảo tính toàn vẹn dữ liệu, không lưu lịch sử thay đổi giá/địa chỉ khách hàng (SCD), và mọi bảng đều có `created_at` / `updated_at` phục vụ cơ chế Incremental Watermark ETL.

### 2.1. DDL PostgreSQL 16 cho `techretail_oltp`

```sql
-- ============================================================================
-- DATABASE: techretail_oltp (Schema: public)
-- ============================================================================

CREATE TABLE public.categories (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(100) NOT NULL UNIQUE,
    description     TEXT NOT NULL DEFAULT '',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.subcategories (
    id              SERIAL PRIMARY KEY,
    category_id     INT NOT NULL REFERENCES public.categories(id),
    name            VARCHAR(100) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (category_id, name)
);

CREATE TABLE public.suppliers (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(150) NOT NULL UNIQUE,
    origin_country  VARCHAR(80) NOT NULL,
    origin_region   VARCHAR(80) NOT NULL,
    contact_email   VARCHAR(150) NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.products (
    id              SERIAL PRIMARY KEY,
    sku             VARCHAR(40) NOT NULL UNIQUE,
    name            VARCHAR(200) NOT NULL,
    brand           VARCHAR(100) NOT NULL,
    subcategory_id  INT NOT NULL REFERENCES public.subcategories(id),
    supplier_id     INT NOT NULL REFERENCES public.suppliers(id),
    list_price_vnd  NUMERIC(14, 2) NOT NULL CHECK (list_price_vnd > 0),
    unit_cost_vnd   NUMERIC(14, 2) NOT NULL CHECK (unit_cost_vnd >= 0),
    is_discontinued BOOLEAN NOT NULL DEFAULT FALSE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.customers (
    id               SERIAL PRIMARY KEY,
    customer_code    VARCHAR(32) NOT NULL UNIQUE,
    full_name        VARCHAR(150) NOT NULL,
    email            VARCHAR(150) NOT NULL UNIQUE,
    phone            VARCHAR(30) NOT NULL,
    customer_type    VARCHAR(10) NOT NULL CHECK (customer_type IN ('B2C', 'B2B')),
    -- B2C attributes
    age_group        VARCHAR(30),
    profession       VARCHAR(80),
    -- B2B attributes
    industry         VARCHAR(80),
    company_size     VARCHAR(40),
    -- Shared analytical attributes
    customer_segment VARCHAR(50) NOT NULL,
    loyalty_tier     VARCHAR(30) NOT NULL CHECK (loyalty_tier IN ('STANDARD', 'SILVER', 'GOLD', 'PLATINUM')),
    city_name        VARCHAR(100) NOT NULL,
    province_name    VARCHAR(100) NOT NULL,
    country_name     VARCHAR(80) NOT NULL DEFAULT 'Vietnam',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_oltp_customer_b2c CHECK (
        customer_type <> 'B2C' OR (
            age_group IS NOT NULL AND profession IS NOT NULL
            AND industry IS NULL AND company_size IS NULL
        )
    ),
    CONSTRAINT chk_oltp_customer_b2b CHECK (
        customer_type <> 'B2B' OR (
            industry IS NOT NULL AND company_size IS NOT NULL
            AND age_group IS NULL AND profession IS NULL
        )
    )
);

CREATE TABLE public.employees (
    id              SERIAL PRIMARY KEY,
    employee_code   VARCHAR(32) NOT NULL UNIQUE,
    full_name       VARCHAR(150) NOT NULL,
    role_title      VARCHAR(100) NOT NULL,
    manager_id      INT REFERENCES public.employees(id),
    hire_date       DATE NOT NULL,
    assigned_cities TEXT[] NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.warehouses (
    id              SERIAL PRIMARY KEY,
    warehouse_code  VARCHAR(32) NOT NULL UNIQUE,
    name            VARCHAR(150) NOT NULL,
    city_name       VARCHAR(100) NOT NULL,
    province_name   VARCHAR(100) NOT NULL,
    country_name    VARCHAR(80) NOT NULL DEFAULT 'Vietnam',
    capacity_units  INT NOT NULL CHECK (capacity_units > 0),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.promotions (
    id              SERIAL PRIMARY KEY,
    promo_code      VARCHAR(40) NOT NULL UNIQUE,
    promo_name      VARCHAR(150) NOT NULL,
    promo_type      VARCHAR(50) NOT NULL CHECK (promo_type IN ('SEASONAL', 'VOUCHER', 'B2B_CONTRACT', 'FLASH_SALE')),
    discount_pct    NUMERIC(5, 4) NOT NULL CHECK (discount_pct >= 0 AND discount_pct <= 0.80),
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (end_date >= start_date)
);

CREATE TABLE public.orders (
    id                  BIGSERIAL PRIMARY KEY,
    order_no            VARCHAR(32) NOT NULL UNIQUE,
    customer_id         INT NOT NULL REFERENCES public.customers(id),
    employee_id         INT NOT NULL REFERENCES public.employees(id),
    channel_code        VARCHAR(20) NOT NULL CHECK (channel_code IN ('WEB', 'MOBILE', 'B2B_PORTAL', 'POS')),
    order_date          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ship_date           TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL CHECK (status IN ('PENDING', 'PAID', 'SHIPPED', 'COMPLETED', 'CANCELLED')),
    currency_code       CHAR(3) NOT NULL CHECK (currency_code IN ('VND', 'USD', 'EUR')),
    shipping_city       VARCHAR(100) NOT NULL,
    shipping_province   VARCHAR(100) NOT NULL,
    shipping_country    VARCHAR(80) NOT NULL DEFAULT 'Vietnam',
    freight_amount_orig NUMERIC(14, 2) NOT NULL DEFAULT 0 CHECK (freight_amount_orig >= 0),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE public.order_items (
    id              BIGSERIAL PRIMARY KEY,
    order_id        BIGINT NOT NULL REFERENCES public.orders(id) ON DELETE CASCADE,
    line_no         SMALLINT NOT NULL CHECK (line_no > 0),
    product_id      INT NOT NULL REFERENCES public.products(id),
    quantity        INT NOT NULL CHECK (quantity > 0),
    unit_price_orig NUMERIC(14, 2) NOT NULL CHECK (unit_price_orig >= 0),
    discount_rate   NUMERIC(5, 4) NOT NULL DEFAULT 0 CHECK (discount_rate >= 0 AND discount_rate <= 1),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (order_id, line_no)
);

CREATE TABLE public.order_promotions (
    order_id          BIGINT NOT NULL,
    line_no           SMALLINT NOT NULL,
    promotion_id      INT NOT NULL REFERENCES public.promotions(id),
    allocation_weight NUMERIC(5, 4) NOT NULL CHECK (allocation_weight > 0 AND allocation_weight <= 1),
    PRIMARY KEY (order_id, line_no, promotion_id),
    FOREIGN KEY (order_id, line_no) REFERENCES public.order_items(order_id, line_no) ON DELETE CASCADE
);

CREATE TABLE public.inventory_balances (
    warehouse_id      INT NOT NULL REFERENCES public.warehouses(id),
    product_id        INT NOT NULL REFERENCES public.products(id),
    quantity_on_hand  INT NOT NULL CHECK (quantity_on_hand >= 0),
    quantity_reserved INT NOT NULL DEFAULT 0 CHECK (quantity_reserved >= 0),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (warehouse_id, product_id)
);

-- Indexes phục vụ OLTP API & ETL Incremental Watermark
CREATE INDEX idx_oltp_orders_updated_at ON public.orders(updated_at);
CREATE INDEX idx_oltp_order_items_updated_at ON public.order_items(updated_at);
CREATE INDEX idx_oltp_customers_updated_at ON public.customers(updated_at);
CREATE INDEX idx_oltp_products_updated_at ON public.products(updated_at);
```

---

## 3. Nguồn dữ liệu ngoài (`data/external/`)

> **Nền tảng lý thuyết (*Chapter 1 — Slide 8; Chapter 6 — Slide 21–22*):** ETL trích xuất dữ liệu từ nhiều nguồn không đồng nhất (OLTP DB kết hợp tệp CSV/JSON bên ngoài) để chuẩn hóa tỷ giá, hệ thống phân cấp địa lý và dữ liệu tồn kho cuối ngày từ các kho vệ tinh.

| Tên tệp | Định dạng | Các cột / thuộc tính | Mục đích trong ETL |
| --- | --- | --- | --- |
| `data/external/exchange_rates.csv` | CSV (UTF-8) | `rate_date` (`YYYY-MM-DD`), `currency_code` (`VND\|USD\|EUR`), `rate_to_vnd` (`NUMERIC(12,4)`) | Quy đổi `unit_price_orig`, `freight_amount_orig` sang chuẩn `VND` khi nạp `dw.fact_sales`. |
| `data/external/geo_regions.csv` | CSV (UTF-8) | `city_name`, `province_name`, `region_name`, `country_name`, `region_code`, `population` (`INT`) | Bảng tra cứu chuẩn để nạp `dw.dim_geography` (Balanced Hierarchy). Dòng địa danh không khớp được chuyển vào `meta.etl_error_log`. |
| `data/external/warehouse_stock_feed.json` | JSON Array | `snapshot_date` (`YYYY-MM-DD`), `warehouse_code`, `sku`, `quantity_on_hand` (`INT`), `quantity_reserved` (`INT`), `units_received` (`INT`), `units_sold_day` (`INT`) | Nạp bảng sự kiện thứ 2 `dw.fact_inventory_snapshot` cho mô hình **Fact Constellation** & **Drill-across**. |

---

## 4. Database 2: `techretail_dw` — Schema `stg` (Staging Area)

> **Nền tảng lý thuyết (*Chapter 1 — Slide 9; Chapter 6 — Slide 22, 44*):** Staging Area là vùng đệm trung gian nơi dữ liệu thô từ OLTP và tệp ngoài được lưu trữ tạm thời, chuẩn hóa kiểu dữ liệu, gán `batch_run_id` trước khi Lookup khóa thay thế và kiểm tra SCD.

```sql
-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: stg
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS stg;

CREATE TABLE stg.stg_geo_regions (
    batch_run_id    BIGINT NOT NULL,
    extracted_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    city_name       VARCHAR(100),
    province_name   VARCHAR(100),
    region_name     VARCHAR(100),
    country_name    VARCHAR(80),
    region_code     VARCHAR(20),
    population      INT
);

CREATE TABLE stg.stg_exchange_rates (
    batch_run_id    BIGINT NOT NULL,
    extracted_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    rate_date       DATE NOT NULL,
    currency_code   CHAR(3) NOT NULL,
    rate_to_vnd     NUMERIC(12, 4) NOT NULL
);

CREATE TABLE stg.stg_customers (
    batch_run_id     BIGINT NOT NULL,
    extracted_at     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    customer_id      INT NOT NULL,
    customer_code    VARCHAR(32) NOT NULL,
    full_name        VARCHAR(150) NOT NULL,
    email            VARCHAR(150) NOT NULL,
    phone            VARCHAR(30) NOT NULL,
    customer_type    VARCHAR(10) NOT NULL,
    age_group        VARCHAR(30),
    profession       VARCHAR(80),
    industry         VARCHAR(80),
    company_size     VARCHAR(40),
    customer_segment VARCHAR(50) NOT NULL,
    loyalty_tier     VARCHAR(30) NOT NULL,
    city_name        VARCHAR(100) NOT NULL,
    province_name    VARCHAR(100) NOT NULL,
    country_name     VARCHAR(80) NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_products (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    product_id        INT NOT NULL,
    sku               VARCHAR(40) NOT NULL,
    product_name      VARCHAR(200) NOT NULL,
    brand             VARCHAR(100) NOT NULL,
    subcategory_id    INT NOT NULL,
    subcategory_name  VARCHAR(100) NOT NULL,
    category_id       INT NOT NULL,
    category_name     VARCHAR(100) NOT NULL,
    category_desc     TEXT NOT NULL,
    supplier_id       INT NOT NULL,
    supplier_name     VARCHAR(150) NOT NULL,
    origin_country    VARCHAR(80) NOT NULL,
    origin_region     VARCHAR(80) NOT NULL,
    list_price_vnd    NUMERIC(14, 2) NOT NULL,
    unit_cost_vnd     NUMERIC(14, 2) NOT NULL,
    is_discontinued   BOOLEAN NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_employees (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    employee_id       INT NOT NULL,
    employee_code     VARCHAR(32) NOT NULL,
    full_name         VARCHAR(150) NOT NULL,
    role_title        VARCHAR(100) NOT NULL,
    manager_id        INT,
    hire_date         DATE NOT NULL,
    assigned_cities   TEXT[] NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_orders (
    batch_run_id        BIGINT NOT NULL,
    extracted_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    order_id            BIGINT NOT NULL,
    order_no            VARCHAR(32) NOT NULL,
    customer_id         INT NOT NULL,
    employee_id         INT NOT NULL,
    channel_code        VARCHAR(20) NOT NULL,
    order_date          TIMESTAMPTZ NOT NULL,
    ship_date           TIMESTAMPTZ,
    status              VARCHAR(20) NOT NULL,
    currency_code       CHAR(3) NOT NULL,
    shipping_city       VARCHAR(100) NOT NULL,
    shipping_province   VARCHAR(100) NOT NULL,
    shipping_country    VARCHAR(80) NOT NULL,
    freight_amount_orig NUMERIC(14, 2) NOT NULL,
    source_updated_at   TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_order_items (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    order_id          BIGINT NOT NULL,
    line_no           SMALLINT NOT NULL,
    product_id        INT NOT NULL,
    quantity          INT NOT NULL,
    unit_price_orig   NUMERIC(14, 2) NOT NULL,
    discount_rate     NUMERIC(5, 4) NOT NULL,
    source_updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE stg.stg_order_promotions (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    order_id          BIGINT NOT NULL,
    line_no           SMALLINT NOT NULL,
    promotion_id      INT NOT NULL,
    allocation_weight NUMERIC(5, 4) NOT NULL
);

CREATE TABLE stg.stg_warehouse_stock (
    batch_run_id      BIGINT NOT NULL,
    extracted_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    snapshot_date     DATE NOT NULL,
    warehouse_code    VARCHAR(32) NOT NULL,
    sku               VARCHAR(40) NOT NULL,
    quantity_on_hand  INT NOT NULL,
    quantity_reserved INT NOT NULL,
    units_received    INT NOT NULL,
    units_sold_day    INT NOT NULL
);
```

---

## 5. Database 2: `techretail_dw` — Schema `dw` (Starflake Fact Constellation)

> **Nền tảng lý thuyết (*Chapter 2 — Slides 6–18; Chapter 3 — Slides 5–18, 21–55*):**
> - Mô hình **Fact Constellation** gồm 2 bảng Fact dùng chung các Conformed Dimensions (`dim_time`, `dim_product`, `dim_geography`).
> - Kết hợp **Starflake Schema**: `dim_category` và `dim_subcategory` được chuẩn hóa (Snowflake) để minh họa rõ cấp bậc Balanced Hierarchy, trong khi `dim_geography` và `dim_time` làm phẳng (Star) để tối ưu số lượng Join.
> - Phủ toàn bộ 6 loại Hierarchy + Many-to-Many Dimension + SCD Type 1 & Type 2.

### 5.1. DDL PostgreSQL 16 cho `dw` (Dimensions, Bridges & Facts)

```sql
-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: dw
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS dw;

-- 1. Conformed Dimension: Time (Alternative Hierarchy: Calendar vs Fiscal)
CREATE TABLE dw.dim_time (
    time_key         INT PRIMARY KEY, -- YYYYMMDD; 0 = Unknown / Unshipped
    full_date        DATE UNIQUE,
    day_of_week      SMALLINT NOT NULL,
    day_name         VARCHAR(15) NOT NULL,
    day_of_month     SMALLINT NOT NULL,
    day_of_year      SMALLINT NOT NULL,
    week_of_year     SMALLINT NOT NULL,
    calendar_month   SMALLINT NOT NULL,
    month_name       VARCHAR(15) NOT NULL,
    calendar_quarter SMALLINT NOT NULL, -- 1..4
    calendar_semester SMALLINT NOT NULL, -- 1..2
    calendar_year    SMALLINT NOT NULL,
    is_weekend       BOOLEAN NOT NULL,
    -- Alternative Hierarchy: Fiscal Year (starts April 1)
    fiscal_month     SMALLINT NOT NULL, -- Apr = 1 .. Mar = 12
    fiscal_quarter   SMALLINT NOT NULL, -- 1..4
    fiscal_year      SMALLINT NOT NULL
);

-- 2. Conformed Dimension: Geography (Balanced Hierarchy flattened as Star Dim)
-- Path: City -> Province -> Region -> Country
CREATE TABLE dw.dim_geography (
    city_key      SERIAL PRIMARY KEY, -- 0 reserved for Unknown
    city_name     VARCHAR(100) NOT NULL,
    province_name VARCHAR(100) NOT NULL,
    region_name   VARCHAR(100) NOT NULL,
    region_code   VARCHAR(20) NOT NULL,
    country_name  VARCHAR(80) NOT NULL,
    population    INT NOT NULL DEFAULT 0,
    UNIQUE (city_name, province_name, country_name)
);

-- 3. Snowflaked Product Hierarchies (Balanced + Parallel Hierarchy)
CREATE TABLE dw.dim_category (
    category_key  SERIAL PRIMARY KEY,
    category_id   INT NOT NULL UNIQUE,
    category_name VARCHAR(100) NOT NULL,
    description   TEXT NOT NULL DEFAULT ''
);

CREATE TABLE dw.dim_subcategory (
    subcategory_key  SERIAL PRIMARY KEY,
    subcategory_id   INT NOT NULL UNIQUE,
    subcategory_name VARCHAR(100) NOT NULL,
    category_key     INT NOT NULL REFERENCES dw.dim_category(category_key)
);

CREATE TABLE dw.dim_supplier (
    supplier_key   SERIAL PRIMARY KEY,
    supplier_id    INT NOT NULL UNIQUE,
    supplier_name  VARCHAR(150) NOT NULL,
    origin_country VARCHAR(80) NOT NULL,
    origin_region  VARCHAR(80) NOT NULL
);

-- 4. Product Dimension (SCD Type 1 & Type 2 + Parallel Hierarchies)
-- Path A (Balanced): Product -> Subcategory -> Category
-- Path B (Parallel): Product -> Supplier -> OriginCountry -> OriginRegion
CREATE TABLE dw.dim_product (
    product_key     SERIAL PRIMARY KEY,
    product_id      INT NOT NULL,
    sku             VARCHAR(40) NOT NULL,
    product_name    VARCHAR(200) NOT NULL,
    brand           VARCHAR(100) NOT NULL,
    subcategory_key INT NOT NULL REFERENCES dw.dim_subcategory(subcategory_key),
    supplier_key    INT NOT NULL REFERENCES dw.dim_supplier(supplier_key),
    list_price_vnd  NUMERIC(14, 2) NOT NULL,
    unit_cost_vnd   NUMERIC(14, 2) NOT NULL,
    is_discontinued BOOLEAN NOT NULL DEFAULT FALSE,
    -- SCD Type 2 Tracking Columns
    effective_from  TIMESTAMPTZ NOT NULL,
    effective_to    TIMESTAMPTZ NOT NULL DEFAULT '9999-12-31 23:59:59+00',
    is_current      BOOLEAN NOT NULL DEFAULT TRUE,
    version_num     INT NOT NULL DEFAULT 1,
    row_hash        CHAR(64) NOT NULL
);
CREATE UNIQUE INDEX uq_dim_product_current ON dw.dim_product(product_id) WHERE is_current = TRUE;

-- 5. Customer Dimension (Generalized Hierarchy B2C/B2B + SCD Type 1 & Type 2)
-- Path B2C: Customer -> AgeGroup -> Profession -> Segment
-- Path B2B: Customer -> Industry -> CompanySize -> Segment
-- Shared Geography Path: Customer -> City (dim_geography)
CREATE TABLE dw.dim_customer (
    customer_key     SERIAL PRIMARY KEY,
    customer_id      INT NOT NULL,
    customer_code    VARCHAR(32) NOT NULL,
    full_name        VARCHAR(150) NOT NULL,
    email            VARCHAR(150) NOT NULL,
    phone            VARCHAR(30) NOT NULL,
    customer_type    VARCHAR(10) NOT NULL CHECK (customer_type IN ('B2C', 'B2B')),
    age_group        VARCHAR(30),
    profession       VARCHAR(80),
    industry         VARCHAR(80),
    company_size     VARCHAR(40),
    customer_segment VARCHAR(50) NOT NULL,
    loyalty_tier     VARCHAR(30) NOT NULL,
    city_key         INT NOT NULL REFERENCES dw.dim_geography(city_key),
    -- SCD Type 2 Tracking Columns
    effective_from   TIMESTAMPTZ NOT NULL,
    effective_to     TIMESTAMPTZ NOT NULL DEFAULT '9999-12-31 23:59:59+00',
    is_current       BOOLEAN NOT NULL DEFAULT TRUE,
    version_num      INT NOT NULL DEFAULT 1,
    row_hash         CHAR(64) NOT NULL,
    CONSTRAINT chk_dw_customer_b2c CHECK (
        customer_type <> 'B2C' OR (
            age_group IS NOT NULL AND profession IS NOT NULL
            AND industry IS NULL AND company_size IS NULL
        )
    ),
    CONSTRAINT chk_dw_customer_b2b CHECK (
        customer_type <> 'B2B' OR (
            industry IS NOT NULL AND company_size IS NOT NULL
            AND age_group IS NULL AND profession IS NULL
        )
    )
);
CREATE UNIQUE INDEX uq_dim_customer_current ON dw.dim_customer(customer_id) WHERE is_current = TRUE;

-- 6. Employee Dimension (Unbalanced / Recursive Parent-Child Hierarchy)
CREATE TABLE dw.dim_employee (
    employee_key  SERIAL PRIMARY KEY,
    employee_id   INT NOT NULL UNIQUE,
    employee_code VARCHAR(32) NOT NULL,
    full_name     VARCHAR(150) NOT NULL,
    role_title    VARCHAR(100) NOT NULL,
    hire_date     DATE NOT NULL,
    manager_key   INT REFERENCES dw.dim_employee(employee_key)
);

-- 7. Channel Dimension
CREATE TABLE dw.dim_channel (
    channel_key   SERIAL PRIMARY KEY,
    channel_code  VARCHAR(20) NOT NULL UNIQUE,
    channel_name  VARCHAR(60) NOT NULL,
    channel_group VARCHAR(40) NOT NULL -- 'ONLINE' | 'DIRECT_ENTERPRISE' | 'OFFLINE'
);

-- 8. Promotion Dimension
CREATE TABLE dw.dim_promotion (
    promotion_key SERIAL PRIMARY KEY, -- 0 reserved for No Promotion
    promotion_id  INT NOT NULL UNIQUE,
    promo_code    VARCHAR(40) NOT NULL,
    promo_name    VARCHAR(150) NOT NULL,
    promo_type    VARCHAR(50) NOT NULL,
    discount_pct  NUMERIC(5, 4) NOT NULL
);

-- 9. Warehouse Dimension
CREATE TABLE dw.dim_warehouse (
    warehouse_key  SERIAL PRIMARY KEY,
    warehouse_id   INT NOT NULL UNIQUE,
    warehouse_code VARCHAR(32) NOT NULL,
    warehouse_name VARCHAR(150) NOT NULL,
    city_key       INT NOT NULL REFERENCES dw.dim_geography(city_key),
    capacity_units INT NOT NULL
);

-- 10. Bridge Table: Employee <-> Territory (Nonstrict Hierarchy: 1 Employee -> N Cities)
CREATE TABLE dw.bridge_employee_territory (
    employee_key  INT NOT NULL REFERENCES dw.dim_employee(employee_key),
    city_key      INT NOT NULL REFERENCES dw.dim_geography(city_key),
    is_primary    BOOLEAN NOT NULL DEFAULT FALSE,
    weight_factor NUMERIC(5, 4) NOT NULL CHECK (weight_factor > 0 AND weight_factor <= 1),
    PRIMARY KEY (employee_key, city_key)
);

-- 11. Fact Table 1: FactSales (Partitioned by Range on order_date_key)
-- Grain: 1 Order Line Item (order_no, order_line_no)
CREATE TABLE dw.fact_sales (
    sales_fact_key        BIGSERIAL,
    order_date_key        INT NOT NULL REFERENCES dw.dim_time(time_key),
    ship_date_key         INT NOT NULL REFERENCES dw.dim_time(time_key),
    customer_key          INT NOT NULL REFERENCES dw.dim_customer(customer_key),
    product_key           INT NOT NULL REFERENCES dw.dim_product(product_key),
    employee_key          INT NOT NULL REFERENCES dw.dim_employee(employee_key),
    shipping_city_key     INT NOT NULL REFERENCES dw.dim_geography(city_key),
    channel_key           INT NOT NULL REFERENCES dw.dim_channel(channel_key),
    -- Degenerate Dimensions
    order_no              VARCHAR(32) NOT NULL,
    order_line_no         SMALLINT NOT NULL,
    currency_code         CHAR(3) NOT NULL,
    -- Additive & Non-Additive Measures
    quantity              INT NOT NULL,
    unit_price_vnd        NUMERIC(14, 2) NOT NULL,
    exchange_rate_to_vnd  NUMERIC(12, 4) NOT NULL,
    discount_rate         NUMERIC(5, 4) NOT NULL,
    gross_amount_vnd      NUMERIC(16, 2) NOT NULL,
    discount_amount_vnd   NUMERIC(16, 2) NOT NULL,
    net_sales_vnd         NUMERIC(16, 2) NOT NULL,
    cogs_vnd              NUMERIC(16, 2) NOT NULL,
    gross_profit_vnd      NUMERIC(16, 2) NOT NULL,
    freight_allocated_vnd NUMERIC(14, 2) NOT NULL,
    etl_batch_id          BIGINT NOT NULL,
    PRIMARY KEY (sales_fact_key, order_date_key),
    UNIQUE (order_no, order_line_no, order_date_key)
) PARTITION BY RANGE (order_date_key);

-- Range Partitions by Year (Ch. 5 Slides 23-24, 27-28)
CREATE TABLE dw.fact_sales_2023 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20230101) TO (20240101);
CREATE TABLE dw.fact_sales_2024 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20240101) TO (20250101);
CREATE TABLE dw.fact_sales_2025 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20250101) TO (20260101);
CREATE TABLE dw.fact_sales_2026 PARTITION OF dw.fact_sales
    FOR VALUES FROM (20260101) TO (20270101);
CREATE TABLE dw.fact_sales_default PARTITION OF dw.fact_sales
    DEFAULT;

-- 12. Bridge Table: FactSales <-> Promotion (Many-to-Many Dimension)
CREATE TABLE dw.bridge_order_promotion (
    sales_fact_key BIGINT NOT NULL,
    order_date_key INT NOT NULL,
    promotion_key  INT NOT NULL REFERENCES dw.dim_promotion(promotion_key),
    weight_factor  NUMERIC(5, 4) NOT NULL CHECK (weight_factor > 0 AND weight_factor <= 1),
    PRIMARY KEY (sales_fact_key, order_date_key, promotion_key),
    FOREIGN KEY (sales_fact_key, order_date_key)
        REFERENCES dw.fact_sales(sales_fact_key, order_date_key) ON DELETE CASCADE
);

-- 13. Fact Table 2: FactInventorySnapshot (Semi-Additive Measures)
-- Grain: 1 Snapshot Date x 1 Product x 1 Warehouse
CREATE TABLE dw.fact_inventory_snapshot (
    snapshot_date_key   INT NOT NULL REFERENCES dw.dim_time(time_key),
    product_key         INT NOT NULL REFERENCES dw.dim_product(product_key),
    warehouse_key       INT NOT NULL REFERENCES dw.dim_warehouse(warehouse_key),
    quantity_on_hand    INT NOT NULL,       -- Semi-Additive (SUM across Warehouse/Product, LAST/AVG over Time)
    quantity_reserved   INT NOT NULL,       -- Semi-Additive
    inventory_value_vnd NUMERIC(16, 2) NOT NULL, -- Semi-Additive
    units_received      INT NOT NULL DEFAULT 0,  -- Additive
    units_sold_day      INT NOT NULL DEFAULT 0,  -- Additive
    etl_batch_id        BIGINT NOT NULL,
    PRIMARY KEY (snapshot_date_key, product_key, warehouse_key)
);
```

### 5.2. Ma trận phân loại SCD (Type 1 vs Type 2)

> **Nền tảng lý thuyết (*Chapter 3 — Slides 51–55*):** Kết hợp **SCD Type 1** (ghi đè sửa lỗi chính tả hoặc thuộc tính không mang tính lịch sử phân tích) và **SCD Type 2** (tạo dòng phiên bản mới với `effective_from`, `effective_to`, `is_current` khi thuộc tính ngữ cảnh phân tích thay đổi).

| Bảng Dimension | Thuộc tính **SCD Type 1** (Overwrite) | Thuộc tính **SCD Type 2** (New Version, đưa vào `row_hash`) | Ý nghĩa Demo |
| --- | --- | --- | --- |
| `dw.dim_customer` | `full_name`, `email`, `phone` | `customer_type`, `age_group`, `profession`, `industry`, `company_size`, `customer_segment`, `loyalty_tier`, `city_key` | Sửa lỗi chính tả tên/SĐT → ghi đè; Khách chuyển thành phố hoặc lên hạng `GOLD` → giữ nguyên doanh số lịch sử ở thành phố/hạng cũ, đơn mới gắn vào phiên bản mới. |
| `dw.dim_product` | `sku`, `product_name`, `brand`, `is_discontinued` | `list_price_vnd`, `unit_cost_vnd`, `subcategory_key`, `supplier_key` | Thay đổi giá niêm yết/giá vốn → giữ nguyên biên lợi nhuận thực tế của các đơn hàng quá khứ. |
| `dw.dim_employee` | Toàn bộ cột (`full_name`, `role_title`, `manager_key`) | Không áp dụng (SCD1) | Cập nhật sơ đồ báo cáo quản lý trực tiếp ngay lập tức. |

### 5.3. Phân loại Measure trong 2 bảng Fact (*Chapter 1 — Slides 21–24*)

| Bảng Fact | Tên Measure | Phân loại | Hàm tổng hợp hợp lệ |
| --- | --- | --- | --- |
| `dw.fact_sales` | `quantity`, `gross_amount_vnd`, `discount_amount_vnd`, `net_sales_vnd`, `cogs_vnd`, `gross_profit_vnd`, `freight_allocated_vnd` | **Additive** | `SUM`, `AVG`, `MIN`, `MAX` trên mọi chiều (Time, Product, Customer, Geography). |
| `dw.fact_sales` | `unit_price_vnd`, `exchange_rate_to_vnd`, `discount_rate` | **Non-Additive** | Không được `SUM`; chỉ tính `AVG`, `MIN`, `MAX` hoặc tính tỷ số sau tổng hợp (VD: `SUM(discount_amount_vnd) / NULLIF(SUM(gross_amount_vnd), 0)`). |
| `dw.fact_inventory_snapshot` | `quantity_on_hand`, `quantity_reserved`, `inventory_value_vnd` | **Semi-Additive** | `SUM` theo Warehouse/Product tại 1 ngày; qua chiều Time phải dùng `LAST_VALUE` (tồn cuối kỳ) hoặc `AVG`, **tuyệt đối không `SUM` cộng dồn các ngày**. |
| `dw.fact_inventory_snapshot` | `units_received`, `units_sold_day` | **Additive** | `SUM` bình thường qua mọi chiều kể cả Time. |

---

## 6. Database 2: `techretail_dw` — Schema `mart` (Materialized Views)

> **Nền tảng lý thuyết (*Chapter 5 — Slides 4, 7–10, 25–28, 42*):** Summary Tables / Materialized Views lưu trữ vật lý kết quả tổng hợp trước để tăng tốc truy vấn Star Query gấp nhiều lần; cập nhật đồng bộ ở bước cuối của ETL bằng `REFRESH MATERIALIZED VIEW CONCURRENTLY` nhờ có `UNIQUE INDEX`.

```sql
-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: mart
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS mart;

-- MV 1: Tổng hợp doanh số & lợi nhuận theo Tháng x Danh mục x Vùng x Kênh
CREATE MATERIALIZED VIEW mart.mv_sales_monthly_category_region AS
SELECT
    t.calendar_year,
    t.calendar_month,
    t.fiscal_year,
    t.fiscal_quarter,
    c.category_key,
    c.category_name,
    g.region_name,
    ch.channel_code,
    SUM(f.net_sales_vnd)    AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd) AS total_gross_profit_vnd,
    SUM(f.quantity)         AS total_quantity,
    COUNT(*)                AS line_count
FROM dw.fact_sales f
JOIN dw.dim_time t        ON f.order_date_key = t.time_key
JOIN dw.dim_product p     ON f.product_key = p.product_key
JOIN dw.dim_subcategory s ON p.subcategory_key = s.subcategory_key
JOIN dw.dim_category c    ON s.category_key = c.category_key
JOIN dw.dim_geography g   ON f.shipping_city_key = g.city_key
JOIN dw.dim_channel ch    ON f.channel_key = ch.channel_key
GROUP BY
    t.calendar_year, t.calendar_month, t.fiscal_year, t.fiscal_quarter,
    c.category_key, c.category_name, g.region_name, ch.channel_code;

CREATE UNIQUE INDEX uq_mv_sales_monthly_cat_reg
    ON mart.mv_sales_monthly_category_region (
        calendar_year, calendar_month, fiscal_year, fiscal_quarter,
        category_key, region_name, channel_code
    );

-- MV 2: Tổng hợp theo Quý x Loại khách hàng (B2C/B2B) x Phân khúc x Hạng x Vùng
CREATE MATERIALIZED VIEW mart.mv_sales_customer_segment_quarter AS
SELECT
    t.calendar_year,
    t.calendar_quarter,
    cu.customer_type,
    cu.customer_segment,
    cu.loyalty_tier,
    g.region_name,
    COUNT(DISTINCT f.order_no) AS order_count,
    SUM(f.net_sales_vnd)       AS total_net_sales_vnd,
    SUM(f.gross_profit_vnd)    AS total_gross_profit_vnd,
    SUM(f.quantity)            AS total_quantity
FROM dw.fact_sales f
JOIN dw.dim_time t      ON f.order_date_key = t.time_key
JOIN dw.dim_customer cu ON f.customer_key = cu.customer_key
JOIN dw.dim_geography g ON cu.city_key = g.city_key
GROUP BY
    t.calendar_year, t.calendar_quarter,
    cu.customer_type, cu.customer_segment, cu.loyalty_tier, g.region_name;

CREATE UNIQUE INDEX uq_mv_sales_cust_seg_qtr
    ON mart.mv_sales_customer_segment_quarter (
        calendar_year, calendar_quarter,
        customer_type, customer_segment, loyalty_tier, region_name
    );

-- MV 3: Tổng hợp tồn kho cuối tháng theo Danh mục x Kho x Vùng
CREATE MATERIALIZED VIEW mart.mv_inventory_monthly_summary AS
WITH month_end AS (
    SELECT
        t.calendar_year,
        t.calendar_month,
        MAX(inv.snapshot_date_key) AS last_snapshot_date_key
    FROM dw.fact_inventory_snapshot inv
    JOIN dw.dim_time t ON inv.snapshot_date_key = t.time_key
    GROUP BY t.calendar_year, t.calendar_month
)
SELECT
    me.calendar_year,
    me.calendar_month,
    c.category_key,
    c.category_name,
    w.warehouse_key,
    w.warehouse_name,
    g.region_name,
    SUM(inv.quantity_on_hand)    AS ending_on_hand,
    SUM(inv.quantity_reserved)   AS ending_reserved,
    SUM(inv.inventory_value_vnd) AS ending_inventory_value_vnd
FROM month_end me
JOIN dw.fact_inventory_snapshot inv ON inv.snapshot_date_key = me.last_snapshot_date_key
JOIN dw.dim_product p               ON inv.product_key = p.product_key
JOIN dw.dim_subcategory s           ON p.subcategory_key = s.subcategory_key
JOIN dw.dim_category c              ON s.category_key = c.category_key
JOIN dw.dim_warehouse w             ON inv.warehouse_key = w.warehouse_key
JOIN dw.dim_geography g             ON w.city_key = g.city_key
GROUP BY
    me.calendar_year, me.calendar_month,
    c.category_key, c.category_name,
    w.warehouse_key, w.warehouse_name, g.region_name;

CREATE UNIQUE INDEX uq_mv_inv_monthly_summary
    ON mart.mv_inventory_monthly_summary (
        calendar_year, calendar_month, category_key, warehouse_key, region_name
    );
```

---

## 7. Database 2: `techretail_dw` — Schema `meta` (Metadata, ETL Audit & Benchmark Logs)

> **Nền tảng lý thuyết (*Chapter 1 — Slide 10; Chapter 6 — Slides 23, 26*):** Metadata Repository lưu trữ thông tin về nguồn dữ liệu, lịch sử chạy quy trình ETL theo BPMN, hàng đợi cách ly lỗi dữ liệu (*Error Quarantine* tương tự `BadCities.txt`), và số liệu đo hiệu năng Physical Design.

```sql
-- ============================================================================
-- DATABASE: techretail_dw — SCHEMA: meta
-- ============================================================================
CREATE SCHEMA IF NOT EXISTS meta;

CREATE TABLE meta.etl_runs (
    run_id              BIGSERIAL PRIMARY KEY,
    run_mode            VARCHAR(20) NOT NULL CHECK (run_mode IN ('FULL', 'INCREMENTAL')),
    trigger_source      VARCHAR(20) NOT NULL CHECK (trigger_source IN ('UI', 'CLI', 'SCHEDULE')),
    status              VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'PARTIAL_ERROR', 'FAILED')),
    started_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at         TIMESTAMPTZ,
    duration_ms         INT,
    rows_extracted      INT NOT NULL DEFAULT 0,
    rows_loaded         INT NOT NULL DEFAULT 0,
    rows_scd2_versioned INT NOT NULL DEFAULT 0,
    rows_rejected       INT NOT NULL DEFAULT 0,
    error_summary       TEXT
);

CREATE TABLE meta.etl_step_logs (
    step_log_id   BIGSERIAL PRIMARY KEY,
    run_id        BIGINT NOT NULL REFERENCES meta.etl_runs(run_id) ON DELETE CASCADE,
    step_name     VARCHAR(100) NOT NULL,
    bpmn_lane     VARCHAR(40) NOT NULL, -- 'SOURCE_EXTRACT' | 'STAGING' | 'DW_TRANSFORM_LOAD' | 'MART_REFRESH'
    task_type     VARCHAR(20) NOT NULL CHECK (task_type IN ('CONTROL', 'DATA', 'LOOKUP', 'SCD', 'MV_REFRESH')),
    status        VARCHAR(20) NOT NULL CHECK (status IN ('RUNNING', 'SUCCESS', 'WARNING', 'FAILED')),
    started_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at   TIMESTAMPTZ,
    duration_ms   INT,
    input_rows    INT NOT NULL DEFAULT 0,
    output_rows   INT NOT NULL DEFAULT 0,
    rejected_rows INT NOT NULL DEFAULT 0,
    detail_json   JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE meta.etl_watermarks (
    source_name       VARCHAR(64) PRIMARY KEY,
    last_extracted_at TIMESTAMPTZ NOT NULL,
    last_run_id       BIGINT REFERENCES meta.etl_runs(run_id)
);

CREATE TABLE meta.etl_error_log (
    error_id      BIGSERIAL PRIMARY KEY,
    run_id        BIGINT NOT NULL REFERENCES meta.etl_runs(run_id) ON DELETE CASCADE,
    source_name   VARCHAR(64) NOT NULL,
    natural_key   VARCHAR(120) NOT NULL,
    error_code    VARCHAR(40) NOT NULL,
    error_message TEXT NOT NULL,
    raw_payload   JSONB NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE meta.benchmark_runs (
    benchmark_id           BIGSERIAL PRIMARY KEY,
    scenario_code          VARCHAR(40) NOT NULL,
    query_label            VARCHAR(150) NOT NULL,
    unoptimized_ms         NUMERIC(10, 3) NOT NULL,
    indexed_partitioned_ms NUMERIC(10, 3) NOT NULL,
    mv_ms                  NUMERIC(10, 3) NOT NULL,
    speedup_factor         NUMERIC(10, 2) NOT NULL,
    explain_unoptimized    JSONB NOT NULL,
    explain_optimized      JSONB NOT NULL,
    explain_mv             JSONB NOT NULL,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

---

## 8. Chỉ mục vật lý bổ sung (Physical Indexing — Chapter 5)

> **Nền tảng lý thuyết (*Chapter 5 — Slides 5, 16–19, 29*):** Trong PostgreSQL 16, các chỉ mục B-Tree đơn cột trên các Foreign Key có cardinality thấp (`channel_key`, `shipping_city_key`) cho phép Query Planner tự động thực hiện **Bitmap Index Scan** và **BitmapAnd** kết hợp nhiều điều kiện lọc (tương đương cơ chế Bitmap Index trong Star Query Evaluation ở Slide 5.5–5.6), trong khi **BRIN Index** tận dụng tính đơn điệu của `order_date_key` với kích thước cực nhỏ.

```sql
-- Indexes trên bảng Partitioned dw.fact_sales (tự động kế thừa xuống từng partition năm)
CREATE INDEX idx_fact_sales_date_prod_cust
    ON dw.fact_sales (order_date_key, product_key, customer_key)
    INCLUDE (net_sales_vnd, gross_profit_vnd, quantity);

CREATE INDEX idx_fact_sales_date_brin
    ON dw.fact_sales USING BRIN (order_date_key);

CREATE INDEX idx_fact_sales_channel
    ON dw.fact_sales (channel_key);

CREATE INDEX idx_fact_sales_shipping_city
    ON dw.fact_sales (shipping_city_key);

CREATE INDEX idx_fact_sales_customer
    ON dw.fact_sales (customer_key);

CREATE INDEX idx_fact_sales_product
    ON dw.fact_sales (product_key);

CREATE INDEX idx_fact_sales_employee
    ON dw.fact_sales (employee_key);

-- Indexes trên Bridge & Inventory Fact
CREATE INDEX idx_bridge_order_promo_key
    ON dw.bridge_order_promotion (promotion_key);

CREATE INDEX idx_fact_inv_prod_wh
    ON dw.fact_inventory_snapshot (product_key, warehouse_key);

-- Indexes hỗ trợ truy vấn Dimension & SCD2
CREATE INDEX idx_dim_product_subcat ON dw.dim_product (subcategory_key);
CREATE INDEX idx_dim_product_supplier ON dw.dim_product (supplier_key);
CREATE INDEX idx_dim_customer_city ON dw.dim_customer (city_key);
CREATE INDEX idx_dim_customer_type ON dw.dim_customer (customer_type, customer_segment);
CREATE INDEX idx_dim_time_cal_ym ON dw.dim_time (calendar_year, calendar_month);
CREATE INDEX idx_dim_time_fis_yq ON dw.dim_time (fiscal_year, fiscal_quarter);
```

---

## 9. Ma trận ánh xạ dữ liệu (Source → Staging → Data Warehouse)

| Nguồn | Bảng / Tệp nguồn | Bảng Staging (`stg`) | Bảng đích (`dw`) | Quy tắc chuyển đổi & Lookup chính |
| --- | --- | --- | --- | --- |
| External CSV | `geo_regions.csv` | `stg.stg_geo_regions` | `dw.dim_geography` | Chuẩn hóa tên (`TRIM`), loại trùng theo `(city_name, province_name, country_name)`, kiểm tra `population >= 0` (lỗi → `meta.etl_error_log`). |
| External CSV | `exchange_rates.csv` | `stg.stg_exchange_rates` | *(Tra cứu khi nạp `fact_sales`)* | Kiểm tra `rate_to_vnd > 0`; chuẩn hóa `currency_code` thành chữ hoa (`VND=1.0`). |
| OLTP DB | `categories`, `subcategories` | *(Join vào `stg.stg_products`)* | `dw.dim_category`, `dw.dim_subcategory` | Nạp `dim_category` trước → Lookup `category_key` để nạp `dim_subcategory` (SCD1 upsert). |
| OLTP DB | `suppliers` | *(Join vào `stg.stg_products`)* | `dw.dim_supplier` | SCD1 upsert theo `supplier_id`. |
| OLTP DB | `products` | `stg.stg_products` | `dw.dim_product` | Lookup `subcategory_key`, `supplier_key`. So sánh `row_hash` của `(list_price_vnd, unit_cost_vnd, subcategory_key, supplier_key)` để kích hoạt **SCD Type 2**; các cột còn lại cập nhật **SCD Type 1**. |
| OLTP DB | `customers` | `stg.stg_customers` | `dw.dim_customer` | Lookup `city_key` từ `dw.dim_geography`; nếu không tìm thấy địa danh → cách ly vào `meta.etl_error_log`. Kiểm tra điều kiện B2C/B2B & `row_hash` cho **SCD Type 2**. |
| OLTP DB | `employees` | `stg.stg_employees` | `dw.dim_employee`, `dw.bridge_employee_territory` | Nạp 2 pha: upsert toàn bộ nhân viên trước, sau đó tự tham chiếu cập nhật `manager_key`; tách mảng `assigned_cities` thành các dòng bridge với `weight_factor = 1.0 / COUNT(cities)`. |
| OLTP DB | `warehouses`, `promotions` | *(Đọc trực tiếp trong transaction nhỏ)* | `dw.dim_warehouse`, `dw.dim_promotion` | Lookup `city_key` cho kho; SCD1 upsert theo natural key. |
| OLTP DB | `orders`, `order_items` | `stg.stg_orders`, `stg.stg_order_items` | `dw.fact_sales` | Loại bỏ đơn `CANCELLED`; Lookup `customer_key` & `product_key` theo thời điểm `order_date` (`effective_from <= order_date < effective_to`); Lookup `rate_to_vnd` theo `(order_date::date, currency_code)` để tính `net_sales_vnd`, `cogs_vnd`, `gross_profit_vnd`; phân bổ `freight_amount_orig` theo tỷ trọng giá trị dòng hàng trong đơn. |
| OLTP DB | `order_promotions` | `stg.stg_order_promotions` | `dw.bridge_order_promotion` | Lookup `(sales_fact_key, order_date_key)` từ `dw.fact_sales` và `promotion_key` từ `dw.dim_promotion`; chuẩn hóa tổng `weight_factor = 1.0` trên mỗi dòng đơn. |
| External JSON | `warehouse_stock_feed.json` | `stg.stg_warehouse_stock` | `dw.fact_inventory_snapshot` | Lookup `warehouse_key` theo `warehouse_code`, `product_key` theo `sku` (current version), `snapshot_date_key` từ `dim_time`; tính `inventory_value_vnd = quantity_on_hand * unit_cost_vnd`. |
