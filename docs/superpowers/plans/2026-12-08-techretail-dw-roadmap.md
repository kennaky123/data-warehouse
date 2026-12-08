# TechRetail Data Warehouse Implementation Roadmap & Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Xây dựng hoàn chỉnh hệ thống **TechRetail Data Warehouse** end-to-end (Mini Storefront OLTP + Multi-Source BPMN ETL + Starflake Fact Constellation + Interactive OLAP/MDX Studio + Physical Optimization Benchmark Lab) phủ 100% kiến thức 6 chương học phần phục vụ thuyết trình cuối kỳ.

**Architecture:** Kiến trúc 4 tầng ROLAP tinh gọn chạy trên Docker Compose gồm PostgreSQL 16 (2 logical DBs `techretail_oltp` 3NF và `techretail_dw` gồm 4 schema `stg`, `dw`, `mart`, `meta` với Range Partitioning & Materialized Views), Python 3.12 FastAPI + `psycopg` v3 đảm nhiệm BPMN ETL Orchestrator + Whitelisted SQL/OLAP Engine + MDX Translator + `EXPLAIN ANALYZE` Benchmark Runner, và Next.js 15 App Router cho 2 phân khu Mini Storefront (`/`, `/checkout`, `/demo-triggers`) và DW Studio (`/studio/*`).

**Tech Stack:** PostgreSQL 16, Docker Compose, Python 3.12, FastAPI, `psycopg[binary,pool]` (v3), Pydantic v2, `pytest`, `httpx`, Next.js 15 (App Router, TypeScript, Tailwind CSS), Recharts, TanStack Table.

**Spec:**
- [`plan/backend_schema.md`](file:///d:/VScode/data-warehouse/plan/backend_schema.md) (Single Source of Truth — DDL, SCD matrix, Indexes, Mapping)
- [`plan/BRD.md`](file:///d:/VScode/data-warehouse/plan/BRD.md) (Business context, 12 KPIs, 6 Hierarchies, FR-01..FR-18, NFR-01..NFR-04)
- [`plan/TDD.md`](file:///d:/VScode/data-warehouse/plan/TDD.md) (4-tier architecture, SQL/OLAP, 10 MDX queries, Physical benchmark, BPMN ETL, REST API)
- [`plan/App_flow.md`](file:///d:/VScode/data-warehouse/plan/App_flow.md) (Route map, Wireframes, Edge cases, 5-minute demo script)

## Global Constraints

- PostgreSQL 16 on port `5432` with 2 logical databases: `techretail_oltp` (`public`) and `techretail_dw` (`stg`, `dw`, `mart`, `meta`).
- FastAPI backend on port `8000` (Python 3.12, `psycopg` v3, Pydantic v2); Next.js 15 frontend on port `3000` (App Router, TypeScript, Tailwind CSS, Recharts, TanStack Table).
- 100% table, column, index, and constraint names must match `plan/backend_schema.md` (SSoT): `chk_dw_customer_b2c`, `chk_dw_customer_b2b`, `uq_dim_product_current`, `uq_dim_customer_current`, `UNIQUE (order_no, order_line_no, order_date_key)` on `dw.fact_sales`, and `meta.etl_step_logs.task_type IN ('CONTROL', 'DATA', 'LOOKUP', 'SCD', 'MV_REFRESH')`.
- Unknown Members `key = 0` reserved in `dw.dim_time`, `dw.dim_geography`, and `dw.dim_promotion` (avoid `NULL` foreign keys in `fact_sales` and bridges).
- Range Partitioning on `dw.fact_sales` by `order_date_key`: `fact_sales_2023` (`20230101..20240101`), `fact_sales_2024`, `fact_sales_2025`, `fact_sales_2026`, `fact_sales_default`.
- Benchmark seed scale (NFR-01): minimum `150,000` rows in `dw.fact_sales` (`2023-01-01` to `2026-12-07`) and `30,000` rows in `dw.fact_inventory_snapshot`.
- Performance targets (NFR-02): `mart.mv_*` queries `< 30 ms`; Partitioned+Indexed `dw.fact_sales` achieves `>= 3x` speedup over unoptimized full scan.
- Idempotency & Accuracy (NFR-03, NFR-04): Repeated Incremental ETL produces 0 duplicate fact rows and 0 overlapping/gapped SCD2 intervals; weighted bridge totals match `fact_sales.net_sales_vnd` within `< 0.01`.
- Security: Frontend NEVER sends raw SQL to backend; `POST /api/v1/olap/query` uses strict whitelisted column/measure compilation with parameterized queries.
- Windows host compatibility: Init SQL mounted into PostgreSQL container uses pure `.sql` (`sql/00_init.sql` with `\connect` + `\i`) rather than `.sh` scripts to avoid CRLF shell failures.

## Review Focus

1. **Bridge Double-Counting & Zero-Promotion Drop:** Order lines with 0 promotions must receive `(promotion_key=0, weight_factor=1.0000)`, and multi-promo/multi-city weights (including `1/3` rounding) must normalize so `SUM(weight_factor) == 1.0000` exactly — pinned in **Task 5** (`test_employee_bridge_weights_sum_to_one`) and **Task 6** (`test_bridge_promotion_sum_matches_fact_sales`).
2. **SCD Type 2 Overlap, Unchanged Re-run & Point-in-Time Fact Lookup:** Repeated SCD1/SCD2 runs must keep exactly 1 `is_current = TRUE` row per natural key, `effective_to` of v1 == `effective_from` of v2, and historical orders bind to the version active at `order_date` — pinned in **Task 5** (`test_scd1_overwrite_and_scd2_versioning_no_overlap`) and **Task 6** (`test_fact_sales_point_in_time_scd2_binding`).
3. **Unshipped Orders, `CANCELLED` Orders, Missing FX & Bad City Quarantine:** `ship_date IS NULL` maps to `ship_date_key = 0`; `CANCELLED` orders are excluded; unknown `city_name` or missing FX rate quarantines to `meta.etl_error_log` with run status `PARTIAL_ERROR` while valid records load — pinned in **Task 5** (`test_customer_unknown_city_quarantined`) and **Task 6** (`test_cancelled_excluded_unshipped_zero_and_missing_fx_quarantined`).
4. **OLAP SQL Injection & Semi-Additive / Divide-by-Zero Guardrails:** Unknown dimension/measure/filter keys return HTTP `422`; `inventory` time roll-ups use month-end snapshot (`MAX(snapshot_date_key)`) instead of `SUM` over dates; ratios wrap denominators in `NULLIF(..., 0)` — pinned in **Task 7** (`test_olap_rejects_unwhitelisted_fields`, `test_drill_across_semi_additive_and_zero_stock`).
5. **Partition Pruning Proof & Repeatable Demo Error Injection:** `EXPLAIN (FORMAT JSON)` for `2025` slice scans only `fact_sales_2025` (excludes `2023/2024/2026`); clicking `POST /api/v1/demo/inject-bad-record` twice generates distinct `customer_code`/`email` without OLTP unique violation — pinned in **Task 9** (`test_benchmark_proves_partition_pruning_2025`) and **Task 10** (`test_inject_bad_record_repeatable`).

---

## Roadmap Overview (6 Phases / 14 Tasks)

```mermaid
flowchart LR
    P1["Phase 1: Infra & DDL<br/>(Tasks 1-2 | Ch. 1,2,3,5)"] --> P2["Phase 2: Feeds & 150k Seed<br/>(Tasks 3-4 | Ch. 1,5,6)"]
    P2 --> P3["Phase 3: BPMN ETL & SCD2<br/>(Tasks 5-6 | Ch. 3,6)"]
    P3 --> P4["Phase 4: ROLAP, MDX & Benchmark<br/>(Tasks 7-9 | Ch. 1,3,4,5)"]
    P4 --> P5["Phase 5: FastAPI REST APIs<br/>(Tasks 10-11 | All Ch.)"]
    P5 --> P6["Phase 6: Next.js 15 UI & E2E Demo<br/>(Tasks 12-14 | All Ch.)"]
```

| Phase | Tasks | Chương Slide | Deliverable chính | Cổng kiểm chứng (Verification Gate) |
| --- | --- | --- | --- | --- |
| **1. Hạ tầng & Schema** | Task 1–2 | Ch. 1, 2, 3, 5 | Docker Compose (PG 16, Backend, Frontend), `oltp_init.sql`, `dw_init.sql` (partitions, MVs, indexes), `psycopg` v3 dual pools & `/api/v1/health` | `pytest` kiểm tra đủ bảng/partition/constraints (`chk_dw_customer_b2c/b2b`), health API `200 OK` |
| **2. Nguồn ngoài & Seed** | Task 3–4 | Ch. 1, 5, 6 | `geo_regions.csv`, `exchange_rates.csv`, `warehouse_stock_feed.json`, `seed_oltp.py`, `seed_dw_bulk.py` (`COPY`) | `dw.fact_sales >= 150,000` (2023–2026), `dw.fact_inventory_snapshot >= 30,000`, `mart.mv_*` có dữ liệu |
| **3. BPMN ETL Engine** | Task 5–6 | Ch. 3, 6 | 9 bước ETL (`01`–`09`), Hash SCD1/SCD2, Point-in-time Lookup, Bridge normalization, Error Quarantine, `run_etl()` | `pytest` xác nhận SCD1/2, Idempotency, Quarantine `PARTIAL_ERROR`, tổng Bridge khớp `fact_sales` |
| **4. ROLAP, MDX & Benchmark** | Task 7–9 | Ch. 1, 3, 4, 5 | Whitelisted SQL/OLAP engine (`ROLLUP`, `CUBE`, `GROUPING SETS`, Window, Recursive CTE, Drill-across), 10 MDX translator, Benchmark 3 tầng | `pytest` xác nhận 12 KPIs (`Q01`–`Q12`), MDX output, `< 30ms` MV, Partition Pruning `fact_sales_2025` |
| **5. FastAPI REST Layer** | Task 10–11 | Toàn bộ | 14 endpoints `/api/v1/*` cho Storefront, Demo Triggers, ETL, OLAP, Schema Metadata & Benchmark | `pytest` (`FastAPI TestClient` / `httpx`) kiểm tra contract HTTP 200/201/422 toàn bộ API |
| **6. Next.js 15 UI & E2E** | Task 12–14 | Toàn bộ | 8 màn hình (`/`, `/checkout`, `/demo-triggers`, `/studio/*`), Query Inspector SQL↔MDX, Benchmark chart & E2E kịch bản 5 phút | `npx tsc --noEmit`, `npm run build` + nghiệm thu kịch bản demo 5 phút & NFR-01..NFR-04 |

---

## File Structure

```text
d:\VScode\data-warehouse\
├── .gitignore                                # Ignore __pycache__, .venv, node_modules, .next, .env
├── docker-compose.yml                        # PostgreSQL 16 (5432), FastAPI backend (8000), Next.js frontend (3000)
├── sql/
│   ├── 00_init.sql                           # Pure-SQL bootstrap creating techretail_oltp & techretail_dw and running init scripts
│   ├── oltp_init.sql                         # DDL techretail_oltp (12 tables + 4 updated_at indexes)
│   └── dw_init.sql                           # DDL techretail_dw (stg, dw with partitions & indexes, mart MVs, meta tables + key=0 unknowns)
├── data/
│   └── external/
│       ├── geo_regions.csv                   # Standard Vietnam cities/provinces/regions for dim_geography
│       ├── exchange_rates.csv                # Daily VND/USD/EUR rates (2023-01-01..2026-12-08)
│       └── warehouse_stock_feed.json         # Daily warehouse stock snapshots
├── backend/
│   ├── Dockerfile                            # Python 3.12-slim container with FastAPI/uvicorn
│   ├── pyproject.toml                        # Dependencies: fastapi, uvicorn, psycopg[binary,pool], pydantic-settings, pytest, httpx
│   ├── app/
│   │   ├── __init__.py
│   │   ├── config.py                         # Settings (OLTP_DSN, DW_DSN, EXTERNAL_DATA_DIR, CORS_ORIGINS)
│   │   ├── db.py                             # psycopg_pool.ConnectionPool for oltp & dw + get_oltp_conn / get_dw_conn
│   │   ├── schemas.py                        # Pydantic v2 request/response schemas across all API routers
│   │   ├── main.py                           # FastAPI app, lifespan pools, CORS, /api/v1/health & router mounts
│   │   ├── etl/
│   │   │   ├── __init__.py
│   │   │   ├── audit.py                      # meta.etl_runs, meta.etl_step_logs, meta.etl_watermarks, meta.etl_error_log helpers
│   │   │   ├── extractors.py                 # Step 01: Extract OLTP & data/external/* into stg.*
│   │   │   ├── dim_loaders.py                # Steps 02-05: Geography, Product/SCD1+2, Customer/SCD1+2, Employee recursive + bridge
│   │   │   ├── fact_loaders.py               # Steps 06-09: FactSales (point-in-time + FX), BridgePromo, FactInventory, MV refresh
│   │   │   └── orchestrator.py               # run_etl(mode, trigger_source) coordinating BPMN lanes & status
│   │   ├── olap/
│   │   │   ├── __init__.py
│   │   │   ├── whitelist.py                  # Strict dictionary mapping API keys -> SQL columns, joins, measures & MV eligibility
│   │   │   ├── query_builder.py              # execute_olap_query(req), get_employee_tree(manager_key), MV vs DW routing
│   │   │   └── mdx_translator.py             # translate_to_mdx(req) & MDX_REFERENCE_CATALOG (10 Ch.4 queries)
│   │   ├── benchmark/
│   │   │   ├── __init__.py
│   │   │   └── runner.py                     # run_benchmark(scenario_code), 3-tier EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) & history
│   │   └── routers/
│   │       ├── __init__.py
│   │       ├── shop.py                       # GET /api/v1/shop/catalog, POST /api/v1/shop/orders
│   │       ├── demo.py                       # PATCH /api/v1/demo/customers/{id}, /products/{id}, POST /inject-bad-record
│   │       ├── etl.py                        # POST /api/v1/etl/run, GET /runs, GET /scd-history
│   │       ├── olap.py                       # POST /api/v1/olap/query, GET /employee-tree, GET /mdx-reference, GET /schema/metadata
│   │       └── benchmark.py                  # POST /api/v1/benchmark/run, GET /history
│   ├── scripts/
│   │   ├── __init__.py
│   │   ├── generate_external_data.py         # Deterministic generator for data/external/*
│   │   ├── seed_oltp.py                      # Seeds categories, subcategories, suppliers, products, B2C/B2B customers, employees, promos, warehouses, sample orders
│   │   └── seed_dw_bulk.py                   # Seeds dim_time (2023-2026 + key=0), runs initial ETL, COPY-loads 150k fact_sales & 30k fact_inventory_snapshot, refreshes MVs & ANALYZE
│   └── tests/
│       ├── conftest.py                       # Fixtures for clean DB / test transaction isolation / FastAPI TestClient
│       ├── test_schema_ddl.py                # Verifies OLTP + DW tables, partitions, indexes, B2C/B2B constraints
│       ├── test_seed_scale.py                # Verifies NFR-01 row counts & external data integrity
│       ├── test_etl_dimensions_scd.py        # Verifies SCD1, SCD2 non-overlap, employee bridge weights, bad city quarantine
│       ├── test_etl_facts_idempotency.py     # Verifies point-in-time lookup, CANCELLED/unshipped, missing FX, idempotency, bridge sum
│       ├── test_olap_query_builder.py        # Verifies 12 KPIs, whitelist 422, ROLLUP/CUBE/GROUPING SETS, Window, Drill-across, Employee tree
│       ├── test_mdx_translator.py            # Verifies parallel MDX output & 10 Ch.4 reference queries
│       ├── test_benchmark_runner.py          # Verifies 3 benchmark scenarios, MV < 30ms, >= 3x speedup, partition pruning 2025
│       └── test_api_endpoints.py             # Verifies all 14 REST endpoints & repeatable bad-record injection
└── frontend/
    ├── Dockerfile                            # Node 22-alpine Next.js 15 build/run
    ├── package.json                          # next@15, react, typescript, tailwindcss, recharts, @tanstack/react-table, lucide-react
    ├── tsconfig.json
    ├── next.config.ts                        # Standalone output + API base URL config
    ├── src/
    │   ├── lib/
    │   │   ├── api.ts                        # Typed fetch wrappers for all /api/v1/* endpoints
    │   │   └── types.ts                      # TypeScript interfaces matching backend/app/schemas.py
    │   ├── components/
    │   │   ├── Navbar.tsx                    # Dual-zone top navigation (Mini Storefront | DW Studio)
    │   │   ├── QueryInspector.tsx            # Dual SQL/OLAP <-> Equivalent MDX inspector with source_layer badge
    │   │   ├── OlapChart.tsx                 # Recharts Bar/Line chart adapting to rows/columns/measures
    │   │   ├── PivotTable.tsx                # TanStack Table with drill-down button & ROLLUP subtotal highlighting
    │   │   └── BpmnPipelineView.tsx          # 4-lane BPMN step status visualizer
    │   └── app/
    │       ├── layout.tsx                    # Root layout with Navbar
    │       ├── page.tsx                      # / — Storefront Catalog & Quick Cart
    │       ├── checkout/page.tsx             # /checkout — Multi-Currency & Multi-Promo Checkout
    │       ├── demo-triggers/page.tsx        # /demo-triggers — 4 1-click SCD & Quarantine trigger cards
    │       └── studio/
    │           ├── page.tsx                  # /studio — Executive Overview KPIs & 4 navigation cards
    │           ├── etl/page.tsx              # /studio/etl — BPMN Monitor, SCD2 Version Diff & Error Quarantine
    │           ├── olap/page.tsx             # /studio/olap — Interactive OLAP & MDX Studio
    │           ├── benchmark/page.tsx        # /studio/benchmark — Physical Optimization Benchmark Lab
    │           └── schema/page.tsx           # /studio/schema — Starflake Constellation, Bus Matrix & Measure Dictionary
```

---

## Phase 1: Infrastructure & Schema Foundation (Ch. 1, 2, 3, 5)

### Task 1: Workspace Git, Docker Compose & PostgreSQL 16 Dual-DB Bootstrap

**Files:**
- Create: `.gitignore`
- Create: `docker-compose.yml`
- Create: `sql/00_init.sql`
- Create: `sql/oltp_init.sql`
- Create: `sql/dw_init.sql`
- Test: `backend/tests/test_schema_ddl.py`

**Interfaces:**
- Produces:
  - Docker Compose services: `db` (`postgres:16-alpine`, port `5432`, databases `techretail_oltp` and `techretail_dw`), `backend` (port `8000`), `frontend` (port `3000`).
  - `sql/oltp_init.sql`: exact 12 tables + 4 `updated_at` indexes from `plan/backend_schema.md` Mục 2.1.
  - `sql/dw_init.sql`: exact `stg` (9 tables), `dw` (13 tables incl. `fact_sales_2023..2026` + `fact_sales_default`, `chk_dw_customer_b2c`, `chk_dw_customer_b2b`, `uq_dim_product_current`, `uq_dim_customer_current`), `mart` (3 Materialized Views + 3 Unique Indexes), `meta` (5 tables), and 15 physical indexes from `plan/backend_schema.md` Mục 4–8, plus Unknown Member `key = 0` seed rows in `dw.dim_time`, `dw.dim_geography`, `dw.dim_promotion`.

- [ ] **Step 1: Initialize Git repository and write `.gitignore` + `backend/tests/test_schema_ddl.py`**

```python
def test_oltp_and_dw_tables_and_partitions_exist(oltp_conn, dw_conn):
    oltp_tables = {
        r[0] for r in oltp_conn.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname = 'public'"
        ).fetchall()
    }
    assert {
        "categories", "subcategories", "suppliers", "products", "customers",
        "employees", "warehouses", "promotions", "orders", "order_items",
        "order_promotions", "inventory_balances",
    }.issubset(oltp_tables)

    dw_tables = {
        (r[0], r[1]) for r in dw_conn.execute(
            "SELECT schemaname, tablename FROM pg_tables WHERE schemaname IN ('stg','dw','meta')"
        ).fetchall()
    }
    for part in ("fact_sales_2023", "fact_sales_2024", "fact_sales_2025", "fact_sales_2026", "fact_sales_default"):
        assert ("dw", part) in dw_tables
    assert ("meta", "etl_step_logs") in dw_tables

    mvs = {r[0] for r in dw_conn.execute("SELECT matviewname FROM pg_matviews WHERE schemaname = 'mart'").fetchall()}
    assert mvs == {
        "mv_sales_monthly_category_region",
        "mv_sales_customer_segment_quarter",
        "mv_inventory_monthly_summary",
    }


def test_dw_customer_b2c_b2b_constraints_reject_mixed_attributes(dw_conn):
    import psycopg
    import pytest

    with pytest.raises(psycopg.errors.CheckViolation):
        dw_conn.execute(
            """
            INSERT INTO dw.dim_customer (
                customer_id, customer_code, full_name, email, phone,
                customer_type, age_group, profession, industry, company_size,
                customer_segment, loyalty_tier, city_key, effective_from, row_hash
            ) VALUES (
                9999, 'BAD-1', 'Test', 'bad@test.local', '0900',
                'B2C', '25-34', 'Engineer', 'Tech', 'SMB',
                'Retail', 'SILVER', 0, NOW(), repeat('a', 64)
            )
            """
        )
```

- [ ] **Step 2: Run test to verify it fails (no DB / schema yet)**

Run: `pytest backend/tests/test_schema_ddl.py -v`
Expected: FAIL because `docker-compose.yml` / PostgreSQL schemas are not initialized yet.

- [ ] **Step 3: Write `sql/oltp_init.sql`, `sql/dw_init.sql`, `sql/00_init.sql`, and `docker-compose.yml`**

1. Copy DDL verbatim from `plan/backend_schema.md` Mục 2.1 into `sql/oltp_init.sql`, and Mục 4, 5.1, 6, 7, 8 into `sql/dw_init.sql`.
2. In `sql/dw_init.sql`, append `INSERT ... ON CONFLICT DO NOTHING` for Unknown Members (`key = 0`) in `dw.dim_time` (`time_key = 0, full_date = NULL`), `dw.dim_geography` (`city_key = 0, city_name = 'Unknown'`), and `dw.dim_promotion` (`promotion_key = 0, promotion_id = 0, promo_code = 'NO_PROMO'`), and ensure sequences (`dim_geography_city_key_seq`, `dim_promotion_promotion_key_seq`) start >= 1.
3. Write `sql/00_init.sql` (pure SQL, no `.sh` CRLF risk on Windows): `CREATE DATABASE techretail_oltp; CREATE DATABASE techretail_dw; \connect techretail_oltp \i /docker-entrypoint-initdb.d/oltp_init.sql \connect techretail_dw \i /docker-entrypoint-initdb.d/dw_init.sql`.
4. Write `docker-compose.yml` mounting `./sql/00_init.sql`, `./sql/oltp_init.sql`, `./sql/dw_init.sql` into `/docker-entrypoint-initdb.d/` on `postgres:16-alpine` (default `POSTGRES_DB=postgres`), plus `backend` (depends on `db` healthy) and `frontend` (depends on `backend`).

- [ ] **Step 4: Boot PostgreSQL container and run DDL verification test**

Run: `docker compose up -d db; pytest backend/tests/test_schema_ddl.py -v`
Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git init
git add .gitignore docker-compose.yml sql/ backend/tests/test_schema_ddl.py
git commit -m "chore: bootstrap dual PostgreSQL 16 schemas and Docker Compose"
```

---

### Task 2: Backend Python Project Scaffold, Config, Dual Pools & `/api/v1/health`

**Files:**
- Create: `backend/Dockerfile`
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/config.py`
- Create: `backend/app/db.py`
- Create: `backend/app/schemas.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/conftest.py`
- Modify: `backend/tests/test_schema_ddl.py` (or add health test in `backend/tests/test_api_endpoints.py`)

**Interfaces:**
- Consumes: `techretail_oltp` and `techretail_dw` PostgreSQL 16 instances on `5432`.
- Produces:
  - `Settings` (`backend/app/config.py`): `oltp_dsn: str`, `dw_dsn: str`, `external_data_dir: Path`, `cors_origins: list[str]`.
  - `init_pools() -> None`, `close_pools() -> None`, `get_oltp_pool() -> ConnectionPool`, `get_dw_pool() -> ConnectionPool`, `get_oltp_conn()`, `get_dw_conn()` in `backend/app/db.py`.
  - `HealthResponse(status: str, oltp_ok: bool, dw_ok: bool, fact_sales_count: int)` in `backend/app/schemas.py`.
  - `GET /api/v1/health` returning `HealthResponse` in `backend/app/main.py`.

- [ ] **Step 1: Write `backend/pyproject.toml`, `backend/tests/conftest.py`, and failing health test**

Create `backend/pyproject.toml` with `fastapi>=0.115`, `uvicorn[standard]>=0.32`, `psycopg[binary,pool]>=3.2`, `pydantic-settings>=2.6`, `pytest>=8.3`, `httpx>=0.28`. Add `test_health_endpoint_reports_both_databases` in `backend/tests/test_schema_ddl.py`:

```python
def test_health_endpoint_reports_both_databases(client):
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["oltp_ok"] is True
    assert body["dw_ok"] is True
    assert isinstance(body["fact_sales_count"], int)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_schema_ddl.py::test_health_endpoint_reports_both_databases -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app'`

- [ ] **Step 3: Implement `config.py`, `db.py`, `schemas.py`, `main.py`, and `backend/Dockerfile`**

Implement `Settings` (reading env vars `OLTP_DSN`, `DW_DSN`, `EXTERNAL_DATA_DIR`, `CORS_ORIGINS` with localhost defaults), `psycopg_pool.ConnectionPool` singletons (`min_size=1, max_size=10`), FastAPI `lifespan`, CORS middleware, and `GET /api/v1/health` executing `SELECT 1` on `oltp` and `SELECT COUNT(*) FROM dw.fact_sales` on `dw`.

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest backend/tests/test_schema_ddl.py -v`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/
git commit -m "feat(backend): add FastAPI scaffold, psycopg3 dual pools and health endpoint"
```

---

## Phase 2: External Feeds & Bulk Seed Data (Ch. 1, 5, 6)

### Task 3: External Reference Generator & OLTP Operational Seed

**Files:**
- Create: `backend/scripts/__init__.py`
- Create: `backend/scripts/generate_external_data.py`
- Create: `backend/scripts/seed_oltp.py`
- Create: `data/external/geo_regions.csv`
- Create: `data/external/exchange_rates.csv`
- Create: `data/external/warehouse_stock_feed.json`
- Test: `backend/tests/test_seed_scale.py`

**Interfaces:**
- Consumes: `get_oltp_pool()` (`backend/app/db.py`), `sql/oltp_init.sql` tables.
- Produces:
  - `generate_all_external_files(output_dir: Path, start_date: date = date(2023, 1, 1), end_date: date = date(2026, 12, 8)) -> dict[str, int]`
  - `seed_oltp_database() -> dict[str, int]` (idempotent seed of 4 categories, 12 subcategories, 8 suppliers across Vietnam/Japan/USA/Korea/Germany, 30 products, 40 customers split B2C/B2B, 12 employees with 4-level unbalanced manager hierarchy & multi-city `assigned_cities`, 4 warehouses, 6 promotions, and 30 starter orders across `VND`/`USD`/`EUR` & multi-promo M:N).

- [ ] **Step 1: Write failing test in `backend/tests/test_seed_scale.py`**

```python
def test_external_files_and_oltp_seed_populated(tmp_path, oltp_conn):
    from scripts.generate_external_data import generate_all_external_files
    from scripts.seed_oltp import seed_oltp_database

    counts = generate_all_external_files(tmp_path)
    assert counts["geo_regions"] >= 20
    assert counts["exchange_rates"] >= 4000  # 3 currencies x ~1438 days
    assert counts["warehouse_stock"] >= 120
    assert (tmp_path / "geo_regions.csv").exists()
    assert (tmp_path / "exchange_rates.csv").exists()
    assert (tmp_path / "warehouse_stock_feed.json").exists()

    oltp_counts = seed_oltp_database()
    assert oltp_counts["products"] >= 30
    assert oltp_counts["customers"] >= 40
    assert oltp_counts["employees"] >= 12
    b2c = oltp_conn.execute("SELECT COUNT(*) FROM public.customers WHERE customer_type = 'B2C'").fetchone()[0]
    b2b = oltp_conn.execute("SELECT COUNT(*) FROM public.customers WHERE customer_type = 'B2B'").fetchone()[0]
    assert b2c >= 15 and b2b >= 15
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_seed_scale.py::test_external_files_and_oltp_seed_populated -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'scripts'`

- [ ] **Step 3: Implement `generate_external_data.py` & `seed_oltp.py` and generate `data/external/*`**

Ensure `geo_regions.csv` covers 20+ Vietnam cities across 3 regions (`Miền Bắc`, `Miền Trung`, `Miền Nam`) matching `oltp` customers/warehouses, `exchange_rates.csv` covers `VND` (`1.0000`), `USD` (~`24500..25400`), `EUR` (~`26500..27800`) daily from `2023-01-01` to `2026-12-08`, and `seed_oltp.py` guarantees `customer_id = 1` and `product_id = 1` exist for `/demo-triggers` (`App_flow.md` Mục 2.2).

- [ ] **Step 4: Run generators and test to verify it passes**

Run: `python -m scripts.generate_external_data; python -m scripts.seed_oltp; pytest backend/tests/test_seed_scale.py::test_external_files_and_oltp_seed_populated -v`
Expected: `1 passed`

- [ ] **Step 5: Commit**

```bash
git add data/external/ backend/scripts/generate_external_data.py backend/scripts/seed_oltp.py backend/tests/test_seed_scale.py
git commit -m "feat(seed): add external data generators and idempotent OLTP seed"
```

---

### Task 4: Bulk DW Seed Generator (150k `fact_sales` + 30k `fact_inventory_snapshot`)

**Files:**
- Create: `backend/scripts/seed_dw_bulk.py`
- Modify: `backend/tests/test_seed_scale.py`

**Interfaces:**
- Consumes: `get_dw_pool()`, `data/external/*`, `seed_oltp_database()`, and `dw.dim_*` / `dw.fact_*` tables.
- Produces:
  - `populate_dim_time(start_date: date = date(2023, 1, 1), end_date: date = date(2026, 12, 31)) -> int` (populates Calendar + Fiscal year starting April 1, preserving `time_key = 0`).
  - `populate_dim_channel() -> int` (seeds `WEB`, `MOBILE`, `B2B_PORTAL`, `POS`).
  - `seed_dw_bulk(fact_sales_target: int = 150000, fact_inventory_target: int = 30000) -> dict[str, int]` (populates dimensions, streams `fact_sales_target` rows across `2023-01-01..2026-12-07` via PostgreSQL `COPY FROM STDIN`, populates `bridge_order_promotion`, streams `fact_inventory_target` rows across warehouses × products × dates, refreshes all 3 `mart.mv_*`, and runs `ANALYZE`).

- [ ] **Step 1: Write failing test in `backend/tests/test_seed_scale.py`**

```python
def test_dw_bulk_seed_meets_nfr01_scale_and_partitions(dw_conn):
    sales_count = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
    inv_count = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_inventory_snapshot").fetchone()[0]
    assert sales_count >= 150000
    assert inv_count >= 30000
    for part in ("dw.fact_sales_2023", "dw.fact_sales_2024", "dw.fact_sales_2025", "dw.fact_sales_2026"):
        cnt = dw_conn.execute(f"SELECT COUNT(*) FROM {part}").fetchone()[0]
        assert cnt >= 25000
    fiscal_apr = dw_conn.execute(
        "SELECT fiscal_month, fiscal_quarter, fiscal_year FROM dw.dim_time WHERE time_key = 20250401"
    ).fetchone()
    assert fiscal_apr == (1, 1, 2025)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_seed_scale.py::test_dw_bulk_seed_meets_nfr01_scale_and_partitions -v`
Expected: FAIL (`sales_count == 0`)

- [ ] **Step 3: Implement `backend/scripts/seed_dw_bulk.py`**

Use `psycopg` v3 `cur.copy(...)` for fast bulk loading (`150,000` `fact_sales`, `bridge_order_promotion`, and `30,000` `fact_inventory_snapshot`), assign sequential `order_no` (`BULK-000001..`) so they never collide with OLTP `ORD-*` orders, refresh `mart.mv_*`, and execute `ANALYZE` on all `dw.*` and `mart.*` tables.

- [ ] **Step 4: Run bulk seed script and test to verify it passes**

Run: `python -m scripts.seed_dw_bulk; pytest backend/tests/test_seed_scale.py -v`
Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/scripts/seed_dw_bulk.py backend/tests/test_seed_scale.py
git commit -m "feat(seed): add COPY-based 150k fact_sales and 30k inventory bulk seeder"
```

---

## Phase 3: Multi-Source BPMN ETL Engine (Ch. 3, 6)

### Task 5: BPMN Audit Helpers, Staging Extractors & Dimension/SCD1+2 Loaders (Steps `01`–`05`)

**Files:**
- Create: `backend/app/etl/__init__.py`
- Create: `backend/app/etl/audit.py`
- Create: `backend/app/etl/extractors.py`
- Create: `backend/app/etl/dim_loaders.py`
- Test: `backend/tests/test_etl_dimensions_scd.py`

**Interfaces:**
- Consumes: `get_oltp_pool()`, `get_dw_pool()`, `Settings.external_data_dir`, `stg.*`, `dw.dim_*`, `meta.*`.
- Produces:
  - `audit.py`: `create_etl_run(conn, mode: str, trigger_source: str) -> int`, `log_step_start(conn, run_id: int, step_name: str, bpmn_lane: str, task_type: str) -> int`, `log_step_end(conn, step_log_id: int, status: str, input_rows: int, output_rows: int, rejected_rows: int, detail_json: dict) -> None`, `record_error(conn, run_id: int, source_name: str, natural_key: str, error_code: str, error_message: str, raw_payload: dict) -> None`, `get_watermark(conn, source_name: str) -> datetime`, `set_watermark(conn, source_name: str, ts: datetime, run_id: int) -> None`. Note: `task_type` MUST be one of `'CONTROL'`, `'DATA'`, `'LOOKUP'`, `'SCD'`, `'MV_REFRESH'`.
  - `extractors.py`: `extract_all_sources(oltp_conn, dw_conn, run_id: int, mode: str, external_dir: Path) -> dict[str, int]` (populates `stg.*`, truncating or scoping by `batch_run_id`).
  - `dim_loaders.py`: `load_geography(dw_conn, run_id: int) -> tuple[int, int]`, `load_product_hierarchy(dw_conn, run_id: int) -> tuple[int, int, int]`, `load_customers(dw_conn, run_id: int) -> tuple[int, int, int]` (returns `(loaded, scd2_versioned, rejected)`), `load_employees_and_bridge(dw_conn, run_id: int) -> int`, `load_static_dims(oltp_conn, dw_conn, run_id: int) -> int` (`dim_channel`, `dim_warehouse`, `dim_promotion`).

- [ ] **Step 1: Write failing tests in `backend/tests/test_etl_dimensions_scd.py` (covering Review Focus #1, #2, #3)**

```python
def test_scd1_overwrite_and_scd2_versioning_no_overlap(oltp_conn, dw_conn):
    # Modify customer 1 phone (SCD1) -> version_num stays 1, phone updates
    # Modify customer 1 city_name / loyalty_tier (SCD2) -> v1 is_current=False, v2 is_current=True, v1.effective_to == v2.effective_from
    # Re-run unchanged -> still 1 current row, version_num stays 2
    ...
    assert len(versions) == 2
    assert versions[0]["version_num"] == 1 and versions[0]["is_current"] is False
    assert versions[1]["version_num"] == 2 and versions[1]["is_current"] is True
    assert versions[0]["effective_to"] == versions[1]["effective_from"]


def test_employee_bridge_weights_sum_to_one(dw_conn):
    # Employee assigned 3 cities -> 3 rows with weight_factor summing exactly to Decimal('1.0000')
    sums = dw_conn.execute(
        "SELECT employee_key, SUM(weight_factor) FROM dw.bridge_employee_territory GROUP BY employee_key"
    ).fetchall()
    for _, total in sums:
        assert abs(float(total) - 1.0) < 0.0001


def test_customer_unknown_city_quarantined(oltp_conn, dw_conn):
    # Insert customer with city_name='Atlantis City' -> load_customers quarantines to meta.etl_error_log without raising
    ...
    assert rejected == 1
    err = dw_conn.execute(
        "SELECT error_code, natural_key FROM meta.etl_error_log WHERE run_id = %s", (run_id,)
    ).fetchone()
    assert err[0] == "GEO_NOT_FOUND"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_etl_dimensions_scd.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.etl'`

- [ ] **Step 3: Implement `audit.py`, `extractors.py`, and `dim_loaders.py`**

Implement SHA-256 `row_hash` matching `plan/backend_schema.md` Mục 5.2 (`dim_customer` and `dim_product`), 2-pass `dim_employee` (`manager_key`) + last-element remainder adjustment on `weight_factor` so `SUM(weight_factor) == 1.0000` even for 3 cities, and `NotFound` geography lookup quarantine into `meta.etl_error_log`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/test_etl_dimensions_scd.py -v`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/etl/audit.py backend/app/etl/extractors.py backend/app/etl/dim_loaders.py backend/app/etl/__init__.py backend/tests/test_etl_dimensions_scd.py
git commit -m "feat(etl): implement BPMN audit, staging extractors and SCD1/2 dimension loaders"
```

---

### Task 6: Fact & Bridge Loaders, MV Refresh & BPMN Orchestrator (Steps `06`–`09`)

**Files:**
- Create: `backend/app/etl/fact_loaders.py`
- Create: `backend/app/etl/orchestrator.py`
- Test: `backend/tests/test_etl_facts_idempotency.py`

**Interfaces:**
- Consumes: `audit.py`, `extractors.py`, `dim_loaders.py`, `dw.fact_sales`, `dw.bridge_order_promotion`, `dw.fact_inventory_snapshot`, `mart.mv_*`.
- Produces:
  - `fact_loaders.py`: `load_fact_sales(dw_conn, run_id: int) -> tuple[int, int]`, `load_bridge_promotions(dw_conn, run_id: int) -> int`, `load_fact_inventory(dw_conn, run_id: int) -> int`, `refresh_marts(dw_conn, run_id: int) -> None`.
  - `orchestrator.py`: `run_etl(mode: Literal["FULL", "INCREMENTAL"], trigger_source: Literal["UI", "CLI", "SCHEDULE"] = "UI") -> dict` (executes BPMN sequence `01_extract_sources` → `02_load_geography` → `03_load_product_hierarchy` → `04_load_customers` → `05_load_employees_bridge` → `06_load_fact_sales` → `07_load_bridge_promotions` → `08_load_fact_inventory` → `09_refresh_marts`, updates `meta.etl_watermarks`, sets status `SUCCESS` or `PARTIAL_ERROR` when `rows_rejected > 0`).

- [ ] **Step 1: Write failing tests in `backend/tests/test_etl_facts_idempotency.py` (covering Review Focus #1, #2, #3 & NFR-03, NFR-04)**

```python
def test_fact_sales_point_in_time_scd2_binding(oltp_conn, dw_conn):
    # Order before product price change binds to v1 product_key; order after price change binds to v2 product_key
    ...
    assert old_fact_prod_key != new_fact_prod_key


def test_cancelled_excluded_unshipped_zero_and_missing_fx_quarantined(oltp_conn, dw_conn):
    # CANCELLED order not loaded; PAID order with ship_date=NULL gets ship_date_key=0; order with missing FX date quarantines & status='PARTIAL_ERROR'
    ...
    assert res["status"] == "PARTIAL_ERROR"
    assert ship_key == 0


def test_etl_incremental_idempotency_and_bridge_sum(oltp_conn, dw_conn):
    r1 = run_etl("INCREMENTAL", "CLI")
    count_after_1 = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
    r2 = run_etl("INCREMENTAL", "CLI")
    count_after_2 = dw_conn.execute("SELECT COUNT(*) FROM dw.fact_sales").fetchone()[0]
    assert count_after_1 == count_after_2

    diff = dw_conn.execute(
        """
        SELECT ABS(
            (SELECT COALESCE(SUM(net_sales_vnd), 0) FROM dw.fact_sales) -
            (SELECT COALESCE(SUM(f.net_sales_vnd * b.weight_factor), 0)
             FROM dw.fact_sales f
             JOIN dw.bridge_order_promotion b
               ON f.sales_fact_key = b.sales_fact_key AND f.order_date_key = b.order_date_key)
        )
        """
    ).fetchone()[0]
    assert float(diff) < 0.01
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_etl_facts_idempotency.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.etl.fact_loaders'`

- [ ] **Step 3: Implement `fact_loaders.py` and `orchestrator.py`**

Key invariants to enforce:
1. `load_fact_sales`: exclude `status = 'CANCELLED'`; map `ship_date IS NULL` → `ship_date_key = 0`; point-in-time lookup `effective_from <= order_date AND order_date < effective_to` (fallback earliest/current); allocate `freight_amount_orig` proportionally by line value; `ON CONFLICT (order_no, order_line_no, order_date_key) DO NOTHING`.
2. `load_bridge_promotions`: normalize multi-promo `weight_factor` to sum `1.0000` with remainder on last row, AND insert `(sales_fact_key, order_date_key, 0, 1.0000)` for any `fact_sales` line in the batch that has 0 promotions in `stg_order_promotions`.
3. `refresh_marts`: run `REFRESH MATERIALIZED VIEW CONCURRENTLY` for all 3 `mart.mv_*` views (`autocommit` or separate connection outside failed transactions).

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/test_etl_facts_idempotency.py -v`
Expected: `3 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/etl/fact_loaders.py backend/app/etl/orchestrator.py backend/tests/test_etl_facts_idempotency.py
git commit -m "feat(etl): implement fact/bridge loaders, MV refresh and BPMN orchestrator"
```

---

## Phase 4: ROLAP Query Engine, MDX Translator & Benchmark Lab (Ch. 1, 3, 4, 5)

### Task 7: Whitelisted SQL/OLAP Query Builder (`ROLLUP`, `CUBE`, `GROUPING SETS`, Window, Drill-across, Employee Tree)

**Files:**
- Create: `backend/app/olap/__init__.py`
- Create: `backend/app/olap/whitelist.py`
- Create: `backend/app/olap/query_builder.py`
- Test: `backend/tests/test_olap_query_builder.py`

**Interfaces:**
- Consumes: `get_dw_pool()`, `OlapQueryRequest` & `OlapQueryResponse` (`backend/app/schemas.py`).
- Produces:
  - `OlapQueryRequest(cube: Literal["sales", "inventory", "drill_across"], rows: list[str], columns: list[str], measures: list[str], filters: dict[str, list[Any]], calendar_mode: Literal["CALENDAR", "FISCAL"] = "CALENDAR", olap_mode: Literal["STANDARD", "ROLLUP", "CUBE", "GROUPING_SETS", "WINDOW"] = "STANDARD", window_fn: Literal["NONE", "RANK", "MOV_AVG_3M", "YTD"] = "NONE", limit: int = 200)`
  - `OlapQueryResponse(columns: list[str], rows: list[dict[str, Any]], executed_sql: str, equivalent_mdx: str, execution_ms: float, source_layer: Literal["mart", "dw"])`
  - `execute_olap_query(dw_conn, req: OlapQueryRequest) -> OlapQueryResponse`
  - `get_employee_tree(dw_conn, manager_key: int | None = None, calendar_year: int | None = None) -> list[dict[str, Any]]` (uses `WITH RECURSIVE` from `plan/TDD.md` Mục 2.2).

- [ ] **Step 1: Write failing tests in `backend/tests/test_olap_query_builder.py` (covering 12 KPIs `Q01`–`Q12` & Review Focus #4)**

```python
def test_olap_rejects_unwhitelisted_fields(dw_conn):
    with pytest.raises(ValueError):
        execute_olap_query(dw_conn, OlapQueryRequest(
            cube="sales", rows=["category_name; DROP TABLE dw.fact_sales"],
            columns=[], measures=["net_sales_vnd"]
        ))


def test_olap_supports_rollup_cube_window_fiscal_and_mart_routing(dw_conn):
    res_mv = execute_olap_query(dw_conn, OlapQueryRequest(
        cube="sales", rows=["category_name", "region_name"], columns=["calendar_year"],
        measures=["net_sales_vnd", "gross_profit_vnd"], olap_mode="STANDARD"
    ))
    assert res_mv.source_layer == "mart"
    assert len(res_mv.rows) > 0

    for mode in ("ROLLUP", "CUBE", "GROUPING_SETS"):
        r = execute_olap_query(dw_conn, OlapQueryRequest(
            cube="sales", rows=["channel_code", "category_name"], columns=["region_name"],
            measures=["net_sales_vnd"], olap_mode=mode
        ))
        assert mode.replace("_", " ") in r.executed_sql

    r_win = execute_olap_query(dw_conn, OlapQueryRequest(
        cube="sales", rows=["category_name", "calendar_year", "calendar_month"], columns=[],
        measures=["net_sales_vnd"], olap_mode="WINDOW", window_fn="MOV_AVG_3M"
    ))
    assert "ROWS BETWEEN 2 PRECEDING AND CURRENT ROW" in r_win.executed_sql


def test_drill_across_semi_additive_and_zero_stock(dw_conn):
    res = execute_olap_query(dw_conn, OlapQueryRequest(
        cube="drill_across", rows=["calendar_year", "calendar_month", "category_name", "region_name"],
        columns=[], measures=["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"]
    ))
    assert "MAX(inv.snapshot_date_key)" in res.executed_sql
    assert "NULLIF(" in res.executed_sql


def test_employee_recursive_tree_and_b2c_b2b_generalized_and_promo_bridge(dw_conn):
    tree = get_employee_tree(dw_conn)
    assert len(tree) > 0 and tree[0]["team_net_sales_vnd"] >= tree[0]["personal_net_sales_vnd"]
    r_b2c = execute_olap_query(dw_conn, OlapQueryRequest(
        cube="sales", rows=["age_group", "profession"], columns=[],
        measures=["net_sales_vnd"], filters={"customer_type": ["B2C"]}
    ))
    assert len(r_b2c.rows) > 0
    r_promo = execute_olap_query(dw_conn, OlapQueryRequest(
        cube="sales", rows=["promo_code"], columns=[], measures=["net_sales_vnd"]
    ))
    assert "weight_factor" in r_promo.executed_sql
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_olap_query_builder.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.olap'`

- [ ] **Step 3: Implement `whitelist.py` and `query_builder.py`**

Include strict whitelist mappings for all dimensions (`category_name`, `subcategory_name`, `product_name`, `origin_country`, `origin_region`, `region_name`, `province_name`, `city_name`, `country_name`, `calendar_year`, `calendar_quarter`, `calendar_month`, `fiscal_year`, `fiscal_quarter`, `fiscal_month`, `customer_type`, `age_group`, `profession`, `industry`, `company_size`, `customer_segment`, `loyalty_tier`, `channel_code`, `promo_code`, `promo_type`, `warehouse_name`), measures (`net_sales_vnd`, `gross_profit_vnd`, `quantity`, `line_count`, `avg_order_value`, `discount_rate`, `ending_stock_qty`, `ending_stock_value_vnd`, `stock_turnover_ratio`), MV auto-routing (`mart.mv_sales_monthly_category_region` / `mart.mv_sales_customer_segment_quarter` when eligible in `STANDARD` mode), and safe parameterized filters.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/test_olap_query_builder.py -v`
Expected: `4 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/olap/ backend/app/schemas.py backend/tests/test_olap_query_builder.py
git commit -m "feat(olap): add whitelisted SQL/OLAP query builder, MV routing and recursive tree"
```

---

### Task 8: MDX Equivalent Translator & 10-Query Chapter 4 Reference Catalog

**Files:**
- Create: `backend/app/olap/mdx_translator.py`
- Modify: `backend/app/olap/query_builder.py` (populate `equivalent_mdx` via `translate_to_mdx(req)`)
- Test: `backend/tests/test_mdx_translator.py`

**Interfaces:**
- Consumes: `OlapQueryRequest` (`backend/app/schemas.py`).
- Produces:
  - `MDX_REFERENCE_CATALOG: list[dict[str, str]]` (exact 10 queries from `plan/TDD.md` Mục 4: Slicing, `.CHILDREN & NON EMPTY`, `CROSSJOIN`, Subqueries, Calculated Members, Relative Navigation, Time Series `PARALLELPERIOD`/`LAG`, `FILTER & ORDER`, `TOPCOUNT & AGGREGATE`, `.DATAMEMBER & COUNT EXCLUDEEMPTY`).
  - `translate_to_mdx(req: OlapQueryRequest) -> str` (translates active UI OLAP request to valid Ch. 4 MDX `WITH ... SELECT ... ON COLUMNS, ... ON ROWS FROM [TechRetailSales] WHERE (...)`).

- [ ] **Step 1: Write failing tests in `backend/tests/test_mdx_translator.py`**

```python
def test_mdx_catalog_has_all_10_chapter4_queries():
    from app.olap.mdx_translator import MDX_REFERENCE_CATALOG
    assert len(MDX_REFERENCE_CATALOG) == 10
    joined = "\n".join(q["mdx"] for q in MDX_REFERENCE_CATALOG)
    for kw in ("NON EMPTY", "CROSSJOIN", "PARALLELPERIOD", "TOPCOUNT", "DATAMEMBER", "FORMAT_STRING"):
        assert kw in joined


def test_translate_to_mdx_reflects_calendar_mode_measures_and_filters():
    from app.olap.mdx_translator import translate_to_mdx
    mdx = translate_to_mdx(OlapQueryRequest(
        cube="sales", rows=["category_name"], columns=["fiscal_quarter"],
        measures=["net_sales_vnd", "gross_profit_vnd"],
        filters={"region_name": ["Miền Nam"]}, calendar_mode="FISCAL"
    ))
    assert "Measures.[Net Sales VND]" in mdx
    assert "[Order Date].[Fiscal]" in mdx
    assert "[Geography].[Region Name].[Miền Nam]" in mdx
    assert "FROM [TechRetailSales]" in mdx
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_mdx_translator.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.olap.mdx_translator'`

- [ ] **Step 3: Implement `mdx_translator.py` and wire into `query_builder.py`**

Embed all 10 MDX reference queries from `plan/TDD.md` Mục 4 with slide citations and implement `translate_to_mdx(req)` including `WITH MEMBER` clauses when `window_fn` (`MOV_AVG_3M`, `YTD`) or `avg_order_value` is selected.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/test_mdx_translator.py backend/tests/test_olap_query_builder.py -v`
Expected: `6 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/olap/mdx_translator.py backend/app/olap/query_builder.py backend/tests/test_mdx_translator.py
git commit -m "feat(olap): add Chapter 4 MDX translator and 10-query reference catalog"
```

---

### Task 9: Physical Optimization Benchmark Runner (`EXPLAIN (ANALYZE, BUFFERS)`)

**Files:**
- Create: `backend/app/benchmark/__init__.py`
- Create: `backend/app/benchmark/runner.py`
- Test: `backend/tests/test_benchmark_runner.py`

**Interfaces:**
- Consumes: `get_dw_pool()`, `dw.fact_sales` (150k+ rows, partitioned), `mart.mv_*`, `meta.benchmark_runs`.
- Produces:
  - `SCENARIOS: dict[str, BenchmarkScenario]` for `"BM_CAT_REG_MONTH"`, `"BM_CUST_SEG_QTR"`, `"BM_SLICE_CHANNEL_CITY"`.
  - `run_benchmark(dw_conn, scenario_code: Literal["BM_CAT_REG_MONTH", "BM_CUST_SEG_QTR", "BM_SLICE_CHANNEL_CITY"]) -> dict[str, Any]` (executes 3 tiers inside controlled transactions, parses `Execution Time`, buffers, scanned partition names, persists to `meta.benchmark_runs`, returns record + `scanned_partitions` + `pruning_proof`).
  - `get_benchmark_history(dw_conn, limit: int = 20) -> list[dict[str, Any]]`.

- [ ] **Step 1: Write failing tests in `backend/tests/test_benchmark_runner.py` (covering NFR-02 & Review Focus #5)**

```python
def test_benchmark_proves_partition_pruning_2025(dw_conn):
    res = run_benchmark(dw_conn, "BM_SLICE_CHANNEL_CITY")
    assert res["scenario_code"] == "BM_SLICE_CHANNEL_CITY"
    assert res["speedup_factor"] >= 3.0
    assert "fact_sales_2025" in res["scanned_partitions"]
    for excluded in ("fact_sales_2023", "fact_sales_2024", "fact_sales_2026"):
        assert excluded not in res["scanned_partitions"]


def test_benchmark_mv_under_30ms_and_persisted(dw_conn):
    res = run_benchmark(dw_conn, "BM_CAT_REG_MONTH")
    assert res["mv_ms"] < 30.0
    saved = dw_conn.execute(
        "SELECT COUNT(*) FROM meta.benchmark_runs WHERE benchmark_id = %s",
        (res["benchmark_id"],)
    ).fetchone()[0]
    assert saved == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_benchmark_runner.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'app.benchmark'`

- [ ] **Step 3: Implement `backend/app/benchmark/runner.py`**

Tier 1 runs inside `SET LOCAL enable_indexscan = off; SET LOCAL enable_bitmapscan = off; SET LOCAL enable_partition_pruning = off;` (and `SET LOCAL enable_seqscan = on;`) via `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`; Tier 2 runs on `dw.fact_sales` with Planner defaults (extracting `"Relation Name"` nodes from JSON plan to prove only `fact_sales_2025` is scanned); Tier 3 runs against `mart.mv_*` (for `BM_CAT_REG_MONTH` and `BM_CUST_SEG_QTR`, or indexed cover slice for `BM_SLICE_CHANNEL_CITY`), persists row to `meta.benchmark_runs`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/test_benchmark_runner.py -v`
Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/benchmark/ backend/tests/test_benchmark_runner.py
git commit -m "feat(benchmark): add 3-tier EXPLAIN ANALYZE benchmark runner and pruning proof"
```

---

## Phase 5: FastAPI REST API Layer (All Chapters)

### Task 10: Storefront (`/api/v1/shop/*`) & Demo Triggers (`/api/v1/demo/*`) Routers

**Files:**
- Create: `backend/app/routers/__init__.py`
- Create: `backend/app/routers/shop.py`
- Create: `backend/app/routers/demo.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py` (include `shop.router` & `demo.router`)
- Create: `backend/tests/test_api_endpoints.py`

**Interfaces:**
- Consumes: `get_oltp_conn()`, `get_dw_conn()`, `techretail_oltp` tables.
- Produces:
  - `GET /api/v1/shop/catalog` → `{ products, customers, employees, promotions }`
  - `POST /api/v1/shop/orders` (atomic transaction inserting `orders`, `order_items`, `order_promotions` with `allocation_weight = 1 / len(promotion_ids)` and decrementing `inventory_balances.quantity_on_hand`) → `201 Created { order_no, total_orig }`
  - `PATCH /api/v1/demo/customers/{customer_id}` (`mode: "SCD1" | "SCD2"`, updates OLTP `customers` + `updated_at = NOW()`)
  - `PATCH /api/v1/demo/products/{product_id}` (updates `list_price_vnd`, `unit_cost_vnd`, `updated_at = NOW()`)
  - `POST /api/v1/demo/inject-bad-record` (inserts unique OLTP customer with `city_name = 'Atlantis City'` + `updated_at = NOW()`) → `{ injected_customer_id, bad_city_name }`
  - `GET /api/v1/demo/status` (returns current OLTP vs DW `is_current=TRUE` snapshots for `customer_id=1` and `product_id=1` so `/demo-triggers` cards show live state).

- [ ] **Step 1: Write failing tests in `backend/tests/test_api_endpoints.py` (covering FR-01..FR-07 & Review Focus #5)**

```python
def test_shop_order_atomic_and_multi_promo(client, oltp_conn):
    cat = client.get("/api/v1/shop/catalog").json()
    prod = cat["products"][0]
    resp = client.post("/api/v1/shop/orders", json={
        "customer_id": cat["customers"][0]["id"],
        "employee_id": cat["employees"][0]["id"],
        "channel_code": "WEB",
        "currency_code": "USD",
        "items": [{"product_id": prod["id"], "quantity": 1}],
        "promotion_ids": [cat["promotions"][0]["id"], cat["promotions"][1]["id"]],
    })
    assert resp.status_code == 201
    order_no = resp.json()["order_no"]
    assert order_no.startswith("ORD-")


def test_inject_bad_record_repeatable(client):
    r1 = client.post("/api/v1/demo/inject-bad-record")
    r2 = client.post("/api/v1/demo/inject-bad-record")
    assert r1.status_code == 200 and r2.status_code == 200
    assert r1.json()["injected_customer_id"] != r2.json()["injected_customer_id"]
    assert r1.json()["bad_city_name"] == "Atlantis City"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_api_endpoints.py -v`
Expected: FAIL with `404 Not Found`

- [ ] **Step 3: Implement `shop.py`, `demo.py`, schemas, and mount routers in `main.py`**

Ensure `inject-bad-record` uses UUID/timestamp suffixes for `customer_code` (`BAD-<suffix>`) and `email` (`bad.<suffix>@techretail.local`) so clicking multiple times never violates `UNIQUE` constraints on `public.customers`.

- [ ] **Step 4: Run tests to verify they pass**

Run: `pytest backend/tests/test_api_endpoints.py -v`
Expected: `2 passed`

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/ backend/app/schemas.py backend/app/main.py backend/tests/test_api_endpoints.py
git commit -m "feat(api): add storefront order and demo SCD/error-injection endpoints"
```

---

### Task 11: ETL, OLAP, Schema Metadata & Benchmark Routers

**Files:**
- Create: `backend/app/routers/etl.py`
- Create: `backend/app/routers/olap.py`
- Create: `backend/app/routers/benchmark.py`
- Modify: `backend/app/schemas.py`
- Modify: `backend/app/main.py` (include `etl.router`, `olap.router`, `benchmark.router`)
- Modify: `backend/tests/test_api_endpoints.py`

**Interfaces:**
- Consumes: `run_etl()`, `execute_olap_query()`, `get_employee_tree()`, `MDX_REFERENCE_CATALOG`, `run_benchmark()`, `get_benchmark_history()`.
- Produces:
  - `POST /api/v1/etl/run` (`{ mode: "FULL" | "INCREMENTAL" }`) → `meta.etl_runs` + `steps[]`
  - `GET /api/v1/etl/runs` → `{ runs[], latest_steps[], errors[] }`
  - `GET /api/v1/etl/scd-history?entity=customer|product&id=1` → `{ versions[] }`
  - `POST /api/v1/olap/query` → `OlapQueryResponse` (`422` on unwhitelisted key)
  - `GET /api/v1/olap/employee-tree` → `{ nodes[] }`
  - `GET /api/v1/olap/mdx-reference` → `{ queries[] }`
  - `GET /api/v1/schema/metadata` → `{ tables[], bus_matrix[], measures[] }` (reads live row counts & column info from `techretail_dw` `information_schema` / `pg_stat_user_tables`)
  - `POST /api/v1/benchmark/run` (`{ scenario_code }`) → `BenchmarkRunResponse`
  - `GET /api/v1/benchmark/history` → `{ runs[] }`

- [ ] **Step 1: Append failing tests to `backend/tests/test_api_endpoints.py`**

```python
def test_etl_olap_schema_and_benchmark_endpoints(client):
    etl_res = client.post("/api/v1/etl/run", json={"mode": "INCREMENTAL"})
    assert etl_res.status_code == 200
    assert etl_res.json()["status"] in ("SUCCESS", "PARTIAL_ERROR")
    assert len(etl_res.json()["steps"]) == 9

    assert client.get("/api/v1/etl/runs").status_code == 200
    assert client.get("/api/v1/etl/scd-history?entity=customer&id=1").status_code == 200

    bad_olap = client.post("/api/v1/olap/query", json={
        "cube": "sales", "rows": ["invalid_col"], "columns": [], "measures": ["net_sales_vnd"]
    })
    assert bad_olap.status_code == 422

    ok_olap = client.post("/api/v1/olap/query", json={
        "cube": "sales", "rows": ["category_name"], "columns": ["calendar_year"], "measures": ["net_sales_vnd"]
    })
    assert ok_olap.status_code == 200 and ok_olap.json()["source_layer"] == "mart"

    assert len(client.get("/api/v1/olap/mdx-reference").json()["queries"]) == 10
    assert client.get("/api/v1/olap/employee-tree").status_code == 200
    assert len(client.get("/api/v1/schema/metadata").json()["tables"]) >= 12
    bm = client.post("/api/v1/benchmark/run", json={"scenario_code": "BM_SLICE_CHANNEL_CITY"})
    assert bm.status_code == 200 and bm.json()["speedup_factor"] >= 3.0
    assert client.get("/api/v1/benchmark/history").status_code == 200
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest backend/tests/test_api_endpoints.py::test_etl_olap_schema_and_benchmark_endpoints -v`
Expected: FAIL with `404 Not Found`

- [ ] **Step 3: Implement `etl.py`, `olap.py`, `benchmark.py` and mount in `main.py`**

Translate `ValueError` from `execute_olap_query` into `HTTPException(status_code=422, detail=str(exc))` and ensure `GET /api/v1/schema/metadata` queries live row counts from `techretail_dw`.

- [ ] **Step 4: Run full backend test suite to verify everything passes**

Run: `pytest backend/tests -v`
Expected: All backend tests pass with 0 failures.

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/ backend/app/schemas.py backend/app/main.py backend/tests/test_api_endpoints.py
git commit -m "feat(api): add ETL, OLAP, schema metadata and benchmark endpoints"
```

---

## Phase 6: Next.js 15 UI & 5-Minute Presentation Verification (All Chapters)

### Task 12: Next.js 15 App Shell, Typed API Client & Mini Storefront + Demo Triggers (`/`, `/checkout`, `/demo-triggers`)

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/next.config.ts`
- Create: `frontend/src/lib/types.ts`
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/components/Navbar.tsx`
- Create: `frontend/src/app/layout.tsx`
- Create: `frontend/src/app/page.tsx`
- Create: `frontend/src/app/checkout/page.tsx`
- Create: `frontend/src/app/demo-triggers/page.tsx`

**Interfaces:**
- Consumes: `GET /api/v1/shop/catalog`, `POST /api/v1/shop/orders`, `GET /api/v1/demo/status`, `PATCH /api/v1/demo/customers/{id}`, `PATCH /api/v1/demo/products/{id}`, `POST /api/v1/demo/inject-bad-record`.
- Produces:
  - Top Navbar splitting **Mini Storefront (OLTP)** (`/`, `/checkout`, `/demo-triggers`) and **DW Studio** (`/studio`, `/studio/etl`, `/studio/olap`, `/studio/benchmark`, `/studio/schema`).
  - Storefront catalog + multi-currency (`VND`/`USD`/`EUR`) + multi-promo (M:N) checkout creating real OLTP orders with CTA link to `/studio/etl`.
  - 4-card Demo Triggers page comparing OLTP vs DW `is_current=TRUE` state before/after 1-click SCD1, SCD2 Customer, SCD2 Product, and Unknown City Error Injection.

- [ ] **Step 1: Scaffold `frontend/package.json`, `tsconfig.json`, `next.config.ts`, `Dockerfile`, `types.ts`, and `api.ts`**

Include `next@15`, `react@19`, `tailwindcss`, `recharts`, `@tanstack/react-table`, `lucide-react`. Define TypeScript types in `types.ts` matching `backend/app/schemas.py` 1:1.

- [ ] **Step 2: Implement `Navbar.tsx`, `layout.tsx`, `/`, `/checkout`, and `/demo-triggers`**

Follow route specifications in `plan/App_flow.md` Mục 1 & Mục 2.1–2.2.

- [ ] **Step 3: Verify TypeScript compilation**

Run: `cd frontend; npx tsc --noEmit`
Expected: `0` errors (note: `/studio/*` links exist in `Navbar.tsx`; pages added in Tasks 13–14).

- [ ] **Step 4: Commit**

```bash
git add frontend/
git commit -m "feat(frontend): add Next.js 15 shell, typed API client, storefront and demo triggers"
```

---

### Task 13: DW Studio — Overview, BPMN ETL Monitor & Schema Constellation Explorer (`/studio`, `/studio/etl`, `/studio/schema`)

**Files:**
- Create: `frontend/src/components/BpmnPipelineView.tsx`
- Create: `frontend/src/app/studio/page.tsx`
- Create: `frontend/src/app/studio/etl/page.tsx`
- Create: `frontend/src/app/studio/schema/page.tsx`

**Interfaces:**
- Consumes: `GET /api/v1/health`, `POST /api/v1/etl/run`, `GET /api/v1/etl/runs`, `GET /api/v1/etl/scd-history`, `POST /api/v1/olap/query`, `GET /api/v1/schema/metadata`.
- Produces:
  - `/studio`: Executive Overview KPIs (Net Sales, Gross Profit, Orders, Ending Stock from live DW queries) + 4 quick-nav cards.
  - `/studio/etl`: Run Full/Incremental buttons, 4-lane `BpmnPipelineView` (`SOURCE_EXTRACT`, `STAGING`, `DW_TRANSFORM_LOAD`, `MART_REFRESH`), KPI run counters (`Extracted`, `Loaded`, `SCD2`, `Rejected`), `SCD2 Version Diff` tab (`v1` expired vs `v2` active), and `Error Quarantine` tab (`meta.etl_error_log`).
  - `/studio/schema`: Interactive Fact Constellation diagram (`fact_sales` + `fact_inventory_snapshot`), Enterprise Bus Matrix, 6 Hierarchy showcase & Additive/Semi-Additive/Non-Additive measure dictionary backed by `GET /api/v1/schema/metadata`.

- [ ] **Step 1: Implement `BpmnPipelineView.tsx` and `/studio`, `/studio/etl`, `/studio/schema` pages**
- [ ] **Step 2: Verify TypeScript type check**

Run: `cd frontend; npx tsc --noEmit`
Expected: `0` errors.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/BpmnPipelineView.tsx frontend/src/app/studio/page.tsx frontend/src/app/studio/etl/page.tsx frontend/src/app/studio/schema/page.tsx
git commit -m "feat(frontend): add DW Studio overview, BPMN ETL monitor and schema explorer"
```

---

### Task 14: Interactive OLAP/MDX Studio, Benchmark Lab & Final E2E 5-Minute Demo Verification

**Files:**
- Create: `frontend/src/components/QueryInspector.tsx`
- Create: `frontend/src/components/OlapChart.tsx`
- Create: `frontend/src/components/PivotTable.tsx`
- Create: `frontend/src/app/studio/olap/page.tsx`
- Create: `frontend/src/app/studio/benchmark/page.tsx`

**Interfaces:**
- Consumes: `POST /api/v1/olap/query`, `GET /api/v1/olap/employee-tree`, `GET /api/v1/olap/mdx-reference`, `POST /api/v1/benchmark/run`, `GET /api/v1/benchmark/history`.
- Produces:
  - `/studio/olap`: Full wireframe from `plan/App_flow.md` Mục 2.4 — Cube selector (`Sales`, `Inventory`, `Drill-Across`), Time Mode toggle (`Calendar` vs `Fiscal (Apr)`), SQL/OLAP Mode bar (`Standard`, `ROLLUP`, `CUBE`, `GROUPING_SETS`, `Window: MovAvg 3M & YTD`, `Emp Tree`), Dimension Palette (Rows/Cols + `Pivot <->` swap, Drill-down `[+]`, Slice/Dice filters including B2C/B2B generalized switch, Measure checkboxes), Recharts visualization, TanStack Pivot Table (with empty-slice `NON EMPTY` state), and dual `QueryInspector` (`Executed SQL/OLAP` | `Equivalent MDX` + `source_layer` & `execution_ms` badge).
  - `/studio/benchmark`: Scenario selector (`BM_CAT_REG_MONTH`, `BM_CUST_SEG_QTR`, `BM_SLICE_CHANNEL_CITY`), `Run Benchmark` button, Recharts Latency comparison bar chart (Unoptimized vs Partitioned+Indexed vs Materialized View), `Speedup Factor` card, and `Partition Pruning Proof` panel highlighting `fact_sales_2025` from `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`.

- [ ] **Step 1: Implement `QueryInspector.tsx`, `OlapChart.tsx`, `PivotTable.tsx`, `/studio/olap`, and `/studio/benchmark`**
- [ ] **Step 2: Run full frontend production build**

Run: `cd frontend; npx tsc --noEmit; npm run build`
Expected: Production Next.js build succeeds with 0 TypeScript or route errors.

- [ ] **Step 3: Boot complete Docker Compose stack & run full backend verification suite**

Run: `docker compose up -d --build; pytest backend/tests -v`
Expected: All 3 containers (`db`, `backend`, `frontend`) healthy; all `pytest` suites pass (including NFR-01 `>= 150,000` `fact_sales`, NFR-02 `< 30ms` MV & Partition Pruning `fact_sales_2025`, NFR-03 idempotency, NFR-04 bridge weight accuracy).

- [ ] **Step 4: Execute 5-minute presentation smoke test against running stack (`http://localhost:3000` & `http://localhost:8000`)**

Verify end-to-end via API/UI checks matching `plan/App_flow.md` Mục 4:
1. `/studio/schema` loads live row counts & Bus Matrix (`0:00–1:00`).
2. `/checkout` places `USD` multi-promo order → `/demo-triggers` triggers Customer SCD2 + Bad City (`Atlantis City`) → `/studio/etl` runs `INCREMENTAL` ETL showing `PARTIAL_ERROR`, 4 BPMN lanes, Customer `v1`/`v2` diff, and `meta.etl_error_log` entry (`1:00–2:15`).
3. `/studio/olap` executes Roll-up/Drill-down, `Calendar ↔ Fiscal`, `CUBE`, `MOV_AVG_3M`, `Drill-Across`, `Emp Tree`, and displays parallel SQL ↔ MDX (`2:15–3:45`).
4. `/studio/benchmark` runs `BM_SLICE_CHANNEL_CITY` showing `speedup_factor >= 3.0` and `fact_sales_2025` pruning proof (`3:45–5:00`).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/ frontend/src/app/studio/olap/ frontend/src/app/studio/benchmark/
git commit -m "feat(frontend): add interactive OLAP/MDX studio and physical benchmark lab"
```
