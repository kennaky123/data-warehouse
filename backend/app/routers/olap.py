"""OLAP Studio, MDX Reference & Live DW Schema Metadata REST router (/api/v1/*)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
import psycopg
from psycopg import sql

from app.db import get_dw_conn
from app.olap.mdx_translator import MDX_REFERENCE_CATALOG
from app.olap.query_builder import execute_olap_query, get_employee_tree
from app.olap.whitelist import MEASURES
from app.schemas import (
    BusMatrixRow,
    EmployeeTreeNode,
    EmployeeTreeResponse,
    MdxReferenceItem,
    MdxReferenceResponse,
    OlapQueryRequest,
    OlapQueryResponse,
    SchemaColumnInfo,
    SchemaHierarchyInfo,
    SchemaMeasureInfo,
    SchemaMetadataResponse,
    SchemaPartitionInfo,
    SchemaTableInfo,
)

router = APIRouter(prefix="/api/v1", tags=["olap"])

_RELKIND_MAP: dict[str, Literal["TABLE", "PARTITIONED_TABLE", "MATERIALIZED_VIEW"]] = {
    "r": "TABLE",
    "p": "PARTITIONED_TABLE",
    "m": "MATERIALIZED_VIEW",
}

_TABLE_DESCRIPTIONS: dict[str, str] = {
    "dw.dim_time": "Conformed time dimension with Calendar and Fiscal (Apr–Mar) alternative hierarchies.",
    "dw.dim_geography": "Conformed balanced geography hierarchy (City → Province → Region → Country).",
    "dw.dim_category": "Top-level product category table in the snowflaked product hierarchy.",
    "dw.dim_subcategory": "Mid-level product subcategory table linking products to categories.",
    "dw.dim_supplier": "Parallel product supplier hierarchy (Supplier → Origin Country → Origin Region).",
    "dw.dim_product": "Product dimension tracking SCD Type 1 attributes and SCD Type 2 pricing history.",
    "dw.dim_customer": "Generalized B2C/B2B customer dimension with SCD Type 1/2 tracking and CHECK guards.",
    "dw.dim_employee": "Unbalanced recursive parent-child employee supervision hierarchy (manager_key).",
    "dw.dim_channel": "Sales channel dimension (WEB, MOBILE, B2B_PORTAL, POS) and channel groups.",
    "dw.dim_promotion": "Promotional campaign dimension (key=0 reserved for No Promotion).",
    "dw.dim_warehouse": "Physical fulfillment warehouse dimension linked to conformed geography.",
    "dw.bridge_employee_territory": "Nonstrict M:N employee-to-city territory bridge with equalized weight_factor.",
    "dw.fact_sales": "Order-line grain sales fact partitioned by year on order_date_key with BRIN/B-tree indexes.",
    "dw.bridge_order_promotion": "M:N bridge allocating order-line sales across multiple promotions without double-counting.",
    "dw.fact_inventory_snapshot": "Daily Warehouse × Product snapshot fact carrying semi-additive stock measures.",
    "mart.mv_sales_monthly_category_region": "Pre-aggregated sales mart by Month × Category × Region × Channel.",
    "mart.mv_sales_customer_segment_quarter": "Pre-aggregated sales mart by Quarter × Customer Type × Segment × Loyalty × Region.",
    "mart.mv_inventory_monthly_summary": "Pre-aggregated month-end inventory snapshot mart by Category × Warehouse × Region.",
}

_BUS_MATRIX: tuple[BusMatrixRow, ...] = (
    BusMatrixRow(
        fact_table="dw.fact_sales",
        grain="1 Order Line Item (order_no, order_line_no)",
        dimensions={
            "dim_time": "✓ (Order & Ship)",
            "dim_geography": "✓ (Shipping City)",
            "dim_product": "✓",
            "dim_customer": "✓",
            "dim_employee": "✓",
            "dim_channel": "✓",
            "dim_promotion": "✓ (via M:N Bridge)",
            "dim_warehouse": "—",
        },
    ),
    BusMatrixRow(
        fact_table="dw.fact_inventory_snapshot",
        grain="1 Snapshot Date × Product × Warehouse",
        dimensions={
            "dim_time": "✓ (Snapshot Date)",
            "dim_geography": "✓ (via Warehouse)",
            "dim_product": "✓",
            "dim_customer": "—",
            "dim_employee": "—",
            "dim_channel": "—",
            "dim_promotion": "—",
            "dim_warehouse": "✓",
        },
    ),
)

_MEASURE_DOCS: tuple[tuple[str, str, str, str, str], ...] = (
    (
        "net_sales_vnd",
        "Net Sales (VND)",
        "dw.fact_sales",
        "SUM(net_sales_vnd)",
        "Additive across all dimensions; weighted by weight_factor across M:N bridges.",
    ),
    (
        "gross_profit_vnd",
        "Gross Profit (VND)",
        "dw.fact_sales",
        "SUM(gross_profit_vnd)",
        "Additive across all dimensions; net_sales_vnd minus COGS.",
    ),
    (
        "quantity",
        "Units Sold",
        "dw.fact_sales",
        "SUM(quantity)",
        "Additive unit volume; weighted across M:N promotion/territory bridges.",
    ),
    (
        "line_count",
        "Order Line Count",
        "dw.fact_sales",
        "COUNT(*) / SUM(weight_factor)",
        "Additive line count; preserves exact line total across weighted bridge joins.",
    ),
    (
        "avg_order_value",
        "Average Order Value (VND)",
        "dw.fact_sales",
        "SUM(net_sales_vnd) / NULLIF(COUNT(DISTINCT order_no), 0)",
        "Non-additive ratio; must be recomputed from numerator and distinct order count.",
    ),
    (
        "discount_rate",
        "Effective Discount Rate",
        "dw.fact_sales",
        "SUM(discount_amount_vnd) / NULLIF(SUM(gross_amount_vnd), 0)",
        "Non-additive ratio; never average precomputed percentages across slices.",
    ),
    (
        "gross_margin_pct",
        "Gross Margin %",
        "dw.fact_sales",
        "SUM(gross_profit_vnd) / NULLIF(SUM(net_sales_vnd), 0)",
        "Non-additive ratio; computed as aggregated profit over aggregated net sales.",
    ),
    (
        "ending_stock_qty",
        "Ending Stock Quantity",
        "dw.fact_inventory_snapshot",
        "SUM(quantity_on_hand) AT MAX(snapshot_date_key)",
        "Semi-additive: summable across warehouses/products, point-in-time last snapshot over time.",
    ),
    (
        "ending_stock_value_vnd",
        "Ending Stock Value (VND)",
        "dw.fact_inventory_snapshot",
        "SUM(inventory_value_vnd) AT MAX(snapshot_date_key)",
        "Semi-additive: summable across warehouses/products, point-in-time last snapshot over time.",
    ),
    (
        "stock_turnover_ratio",
        "Stock Turnover Ratio",
        "dw.fact_sales + dw.fact_inventory_snapshot",
        "SUM(sales.quantity) / NULLIF(ending_stock_qty, 0)",
        "Non-additive drill-across ratio joining conformed sales and ending inventory.",
    ),
)

_SCHEMA_HIERARCHIES: tuple[SchemaHierarchyInfo, ...] = (
    SchemaHierarchyInfo(
        hierarchy_type="Balanced Hierarchy",
        dimension="dw.dim_product / dw.dim_geography",
        levels="Product → Subcategory → Category | City → Province → Region → Country",
        chapter_ref="Ch. 2 — Slide 7",
        description="Every leaf reaches the root through fixed, uniform intermediate levels.",
    ),
    SchemaHierarchyInfo(
        hierarchy_type="Unbalanced / Recursive Hierarchy",
        dimension="dw.dim_employee",
        levels="CEO → Regional Director → Sales Lead → Sales Rep (manager_key)",
        chapter_ref="Ch. 2 — Slides 8–10",
        description="Self-referencing parent-child management tree with varying branch depths.",
    ),
    SchemaHierarchyInfo(
        hierarchy_type="Generalized Hierarchy",
        dimension="dw.dim_customer",
        levels="B2C (Age Group → Profession) | B2B (Industry → Company Size) → Segment",
        chapter_ref="Ch. 2 — Slide 11",
        description="Disjoint subtype attributes enforced via CHECK constraints converging on segment.",
    ),
    SchemaHierarchyInfo(
        hierarchy_type="Alternative Hierarchy",
        dimension="dw.dim_time",
        levels="Full Date → Calendar (Month/Qtr/Year) vs Fiscal (Apr–Mar Month/Qtr/Year)",
        chapter_ref="Ch. 2 — Slides 12–13",
        description="Shared leaf dates rolling up along two independent calendar definitions.",
    ),
    SchemaHierarchyInfo(
        hierarchy_type="Parallel Hierarchies",
        dimension="dw.dim_product",
        levels="Category Path (Subcategory → Category) || Supplier Path (Supplier → Origin Country → Origin Region)",
        chapter_ref="Ch. 2 — Slides 14–15",
        description="Two independent analytical hierarchies rooted on the same product entity.",
    ),
    SchemaHierarchyInfo(
        hierarchy_type="Nonstrict Hierarchy (M:N)",
        dimension="dw.bridge_employee_territory / dw.bridge_order_promotion",
        levels="Employee ↔ Territory (weight_factor) | Order Line ↔ Promotion (weight_factor)",
        chapter_ref="Ch. 2 — Slides 16, 18",
        description="Many-to-many bridges with normalized weights preventing double-counting.",
    ),
)


def _classify_role(
    schema_name: str,
    table_name: str,
) -> Literal["FACT", "DIMENSION", "BRIDGE", "MART_MV"]:
    if schema_name == "mart":
        return "MART_MV"
    if table_name.startswith("fact_"):
        return "FACT"
    if table_name.startswith("bridge_"):
        return "BRIDGE"
    return "DIMENSION"


@router.post("/olap/query", response_model=OlapQueryResponse)
def run_olap_query(
    req: OlapQueryRequest,
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> OlapQueryResponse:
    """Validate and execute a whitelisted ROLAP query with equivalent Chapter 4 MDX."""
    for filter_key, filter_vals in req.filters.items():
        if not filter_vals:
            raise HTTPException(
                status_code=422,
                detail=f"Filter '{filter_key}' must contain at least one value",
            )
    try:
        return execute_olap_query(dw_conn, req)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/olap/employee-tree", response_model=EmployeeTreeResponse)
def read_employee_tree(
    manager_key: int | None = Query(default=None),
    calendar_year: int | None = Query(default=None),
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> EmployeeTreeResponse:
    """Return the recursive employee hierarchy with personal vs rolled-up team sales."""
    try:
        nodes = get_employee_tree(
            dw_conn,
            manager_key=manager_key,
            calendar_year=calendar_year,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return EmployeeTreeResponse(nodes=[EmployeeTreeNode(**node) for node in nodes])


@router.get("/olap/mdx-reference", response_model=MdxReferenceResponse)
def get_mdx_reference() -> MdxReferenceResponse:
    """Return the 10-query Chapter 4 MDX reference catalog."""
    return MdxReferenceResponse(
        queries=[MdxReferenceItem(**entry) for entry in MDX_REFERENCE_CATALOG]
    )


@router.get("/schema/metadata", response_model=SchemaMetadataResponse)
def get_schema_metadata(
    dw_conn: psycopg.Connection = Depends(get_dw_conn),
) -> SchemaMetadataResponse:
    """Introspect live dw/mart relations, columns, partitions, Bus Matrix, measures, and hierarchies."""
    rel_rows = dw_conn.execute(
        """
        SELECT c.oid, n.nspname, c.relname, c.relkind
        FROM pg_catalog.pg_class c
        JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname IN ('dw', 'mart')
          AND c.relkind IN ('r', 'p', 'm')
          AND NOT c.relispartition
        ORDER BY CASE n.nspname WHEN 'dw' THEN 0 ELSE 1 END, c.relname
        """
    ).fetchall()

    tables: list[SchemaTableInfo] = []
    for oid, schema_name, relname, relkind in rel_rows:
        fq_name = f"{schema_name}.{relname}"
        table_type = _RELKIND_MAP[str(relkind)]

        col_rows = dw_conn.execute(
            """
            SELECT a.attnum,
                   a.attname,
                   pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
                   NOT a.attnotnull AS is_nullable
            FROM pg_catalog.pg_attribute a
            WHERE a.attrelid = %s
              AND a.attnum > 0
              AND NOT a.attisdropped
            ORDER BY a.attnum ASC
            """,
            (oid,),
        ).fetchall()

        pk_rows = dw_conn.execute(
            """
            SELECT DISTINCT unnest(i.indkey)::int2
            FROM pg_catalog.pg_index i
            WHERE i.indrelid = %s
              AND i.indisprimary
            """,
            (oid,),
        ).fetchall()
        pk_attnums = {int(r[0]) for r in pk_rows}

        fk_rows = dw_conn.execute(
            """
            SELECT u.local_attnum,
                   fn.nspname || '.' || fc.relname || '(' || fa.attname || ')' AS ref_target
            FROM pg_catalog.pg_constraint con
            CROSS JOIN LATERAL unnest(con.conkey, con.confkey) AS u(local_attnum, foreign_attnum)
            JOIN pg_catalog.pg_class fc ON fc.oid = con.confrelid
            JOIN pg_catalog.pg_namespace fn ON fn.oid = fc.relnamespace
            JOIN pg_catalog.pg_attribute fa
              ON fa.attrelid = con.confrelid AND fa.attnum = u.foreign_attnum
            WHERE con.conrelid = %s
              AND con.contype = 'f'
            ORDER BY con.oid ASC, u.local_attnum ASC
            """,
            (oid,),
        ).fetchall()
        fk_map: dict[int, str] = {}
        for attnum, ref_target in fk_rows:
            fk_map.setdefault(int(attnum), str(ref_target))

        columns = [
            SchemaColumnInfo(
                column_name=str(col_name),
                data_type=str(data_type),
                is_nullable=bool(is_nullable),
                is_pk=int(attnum) in pk_attnums,
                is_fk=int(attnum) in fk_map,
                references=fk_map.get(int(attnum)),
            )
            for attnum, col_name, data_type, is_nullable in col_rows
        ]

        partitions: list[SchemaPartitionInfo] = []
        if table_type == "PARTITIONED_TABLE":
            part_rows = dw_conn.execute(
                """
                SELECT cn.nspname,
                       child.relname,
                       pg_catalog.pg_get_expr(child.relpartbound, child.oid) AS bound_expr
                FROM pg_catalog.pg_inherits inh
                JOIN pg_catalog.pg_class child ON child.oid = inh.inhrelid
                JOIN pg_catalog.pg_namespace cn ON cn.oid = child.relnamespace
                WHERE inh.inhparent = %s
                ORDER BY child.relname ASC
                """,
                (oid,),
            ).fetchall()
            for part_schema, part_name, bound_expr in part_rows:
                part_count_row = dw_conn.execute(
                    sql.SQL("SELECT COUNT(*) FROM {}").format(
                        sql.Identifier(str(part_schema), str(part_name))
                    )
                ).fetchone()
                partitions.append(
                    SchemaPartitionInfo(
                        partition_name=str(part_name),
                        bound_expr=str(bound_expr or ""),
                        row_count=int(part_count_row[0]) if part_count_row is not None else 0,
                    )
                )

        count_row = dw_conn.execute(
            sql.SQL("SELECT COUNT(*) FROM {}").format(
                sql.Identifier(str(schema_name), str(relname))
            )
        ).fetchone()
        row_count = int(count_row[0]) if count_row is not None else 0

        tables.append(
            SchemaTableInfo(
                schema_name=str(schema_name),
                table_name=str(relname),
                table_type=table_type,
                role=_classify_role(str(schema_name), str(relname)),
                description=_TABLE_DESCRIPTIONS.get(fq_name, ""),
                row_count=row_count,
                columns=columns,
                partitions=partitions,
            )
        )

    measures = [
        SchemaMeasureInfo(
            key=key,
            label=label,
            fact_table=fact_table,
            additivity=MEASURES[key].additivity,
            formula=formula,
            notes=notes,
        )
        for key, label, fact_table, formula, notes in _MEASURE_DOCS
    ]

    return SchemaMetadataResponse(
        tables=tables,
        bus_matrix=list(_BUS_MATRIX),
        measures=measures,
        hierarchies=list(_SCHEMA_HIERARCHIES),
    )
