import { describe, expect, test } from "vitest";
import {
  computeScdVersionDiffRows,
  extractConstellationLinks,
  extractOverviewKpis,
  filterEtlErrorsByScope,
  getConformedDimensionNames,
  getRunErrorSummaryNotice,
  groupSchemaTablesByRole,
  groupStepsByBpmnLane,
  isOpenEndedTimestamp,
  parseReferenceTarget,
} from "../studio";
import type {
  BusMatrixRow,
  EtlErrorLogItem,
  EtlRunSummary,
  EtlStepLogItem,
  ScdVersionItem,
  SchemaTableInfo,
} from "../types";

function makeStep(overrides: Partial<EtlStepLogItem>): EtlStepLogItem {
  return {
    step_log_id: 1,
    run_id: 1,
    step_name: "01_extract_sources",
    bpmn_lane: "SOURCE_EXTRACT",
    task_type: "DATA",
    status: "SUCCESS",
    started_at: "2026-12-10T01:00:00Z",
    finished_at: "2026-12-10T01:00:01Z",
    duration_ms: 120,
    input_rows: 10,
    output_rows: 10,
    rejected_rows: 0,
    detail_json: {},
    ...overrides,
  };
}

describe("studio helpers", () => {
  test("groupStepsByBpmnLane returns 4 IDLE lanes when empty and derives PARTIAL_ERROR / FAILED status", () => {
    const idleGroups = groupStepsByBpmnLane([]);
    expect(idleGroups.map((g) => g.lane.code)).toEqual([
      "SOURCE_EXTRACT",
      "STAGING",
      "DW_TRANSFORM_LOAD",
      "MART_REFRESH",
    ]);
    expect(idleGroups.every((g) => g.status === "IDLE" && g.steps.length === 0)).toBe(true);

    const groups = groupStepsByBpmnLane([
      makeStep({ step_log_id: 1, step_name: "01_extract_sources", bpmn_lane: "SOURCE_EXTRACT", duration_ms: 50, input_rows: 20, output_rows: 20 }),
      makeStep({ step_log_id: 2, step_name: "02_load_geography", bpmn_lane: "STAGING", status: "WARNING", duration_ms: 30, input_rows: 10, output_rows: 10, rejected_rows: 0 }),
      makeStep({ step_log_id: 4, step_name: "04_load_customers", bpmn_lane: "DW_TRANSFORM_LOAD", task_type: "SCD", duration_ms: 80, input_rows: 5, output_rows: 4, rejected_rows: 1 }),
      makeStep({ step_log_id: 9, step_name: "09_refresh_marts", bpmn_lane: "MART_REFRESH", task_type: "MV_REFRESH", status: "FAILED", duration_ms: 15 }),
    ]);

    expect(groups[0].status).toBe("SUCCESS");
    expect(groups[1].status).toBe("PARTIAL_ERROR");
    expect(groups[2].status).toBe("PARTIAL_ERROR");
    expect(groups[2].totalRejectedRows).toBe(1);
    expect(groups[3].status).toBe("FAILED");
  });

  test("isOpenEndedTimestamp detects 9999-12-31 sentinel and ignores historical dates", () => {
    expect(isOpenEndedTimestamp("9999-12-31T23:59:59+00:00")).toBe(true);
    expect(isOpenEndedTimestamp("9999-12-31")).toBe(true);
    expect(isOpenEndedTimestamp("2026-12-10T10:00:00Z")).toBe(false);
    expect(isOpenEndedTimestamp(null)).toBe(false);
  });

  test("computeScdVersionDiffRows handles single v1 and v1 -> v2 diff highlighting", () => {
    const v1: ScdVersionItem = {
      surrogate_key: 1,
      natural_id: 1,
      natural_code: "CUST-0001",
      version_num: 1,
      is_current: false,
      effective_from: "2023-01-01T00:00:00Z",
      effective_to: "2026-12-10T01:00:00Z",
      row_hash: "abc",
      attributes: { full_name: "Nguyễn An", city_name: "Hà Nội", loyalty_tier: "SILVER" },
      changed_from_prev: [],
    };
    const v2: ScdVersionItem = {
      surrogate_key: 42,
      natural_id: 1,
      natural_code: "CUST-0001",
      version_num: 2,
      is_current: true,
      effective_from: "2026-12-10T01:00:00Z",
      effective_to: "9999-12-31T23:59:59+00:00",
      row_hash: "def",
      attributes: { full_name: "Nguyễn An", city_name: "Đà Nẵng", loyalty_tier: "PLATINUM" },
      changed_from_prev: ["city_name", "loyalty_tier"],
    };

    const single = computeScdVersionDiffRows([v1]);
    expect(single.prevVersion).toBeNull();
    expect(single.currVersion?.version_num).toBe(1);
    expect(single.rows.every((r) => r.changed === false)).toBe(true);

    const diff = computeScdVersionDiffRows([v1, v2], 2);
    expect(diff.prevVersion?.version_num).toBe(1);
    expect(diff.currVersion?.version_num).toBe(2);
    expect(diff.rows.find((r) => r.field === "city_name")).toEqual({
      field: "city_name",
      prevValue: "Hà Nội",
      currValue: "Đà Nẵng",
      changed: true,
    });
    expect(diff.rows.find((r) => r.field === "full_name")?.changed).toBe(false);
  });

  test("extractOverviewKpis guards null/empty OLAP payloads against NaN", () => {
    const empty = extractOverviewKpis(null, null, null);
    expect(empty.netSalesVnd).toBe(0);
    expect(empty.endingStockQty).toBe(0);
    expect(empty.salesSourceLayer).toBeNull();
    expect(Number.isNaN(empty.grossMarginPct)).toBe(false);

    const populated = extractOverviewKpis(
      {
        columns: ["net_sales_vnd", "gross_profit_vnd", "line_count", "gross_margin_pct"],
        rows: [{ net_sales_vnd: 500_000_000, gross_profit_vnd: 125_000_000, line_count: 150000, gross_margin_pct: 0.25 }],
        executed_sql: "SELECT ...",
        equivalent_mdx: "SELECT ...",
        execution_ms: 8.4,
        source_layer: "mart",
      },
      {
        columns: ["ending_stock_qty", "ending_stock_value_vnd"],
        rows: [{ ending_stock_qty: 4200, ending_stock_value_vnd: 3_100_000_000 }],
        executed_sql: "WITH inv_period_end ...",
        equivalent_mdx: "SELECT ...",
        execution_ms: 11.2,
        source_layer: "dw",
      },
      { status: "ok", oltp_ok: true, dw_ok: true, fact_sales_count: 150012 }
    );
    expect(populated.netSalesVnd).toBe(500_000_000);
    expect(populated.grossMarginPct).toBe(0.25);
    expect(populated.factSalesCount).toBe(150012);
    expect(populated.endingStockQty).toBe(4200);
    expect(populated.salesSourceLayer).toBe("mart");
  });

  test("parseReferenceTarget and extractConstellationLinks safely parse FK strings and ignore null/malformed", () => {
    expect(parseReferenceTarget("dw.dim_product(product_key)")).toEqual({
      table: "dw.dim_product",
      column: "product_key",
    });
    expect(parseReferenceTarget(null)).toBeNull();
    expect(parseReferenceTarget("invalid-ref")).toBeNull();

    const tables: SchemaTableInfo[] = [
      {
        schema_name: "dw",
        table_name: "fact_sales",
        table_type: "PARTITIONED_TABLE",
        role: "FACT",
        description: "",
        row_count: 150000,
        partitions: [],
        columns: [
          { column_name: "sales_fact_key", data_type: "bigint", is_nullable: false, is_pk: true, is_fk: false, references: null },
          { column_name: "product_key", data_type: "integer", is_nullable: false, is_pk: false, is_fk: true, references: "dw.dim_product(product_key)" },
          { column_name: "broken_fk", data_type: "integer", is_nullable: false, is_pk: false, is_fk: true, references: "not-a-fk" },
        ],
      },
    ];
    expect(extractConstellationLinks(tables)).toEqual([
      {
        fromTable: "dw.fact_sales",
        toTable: "dw.dim_product",
        columnName: "product_key",
        targetColumn: "product_key",
      },
    ]);
  });

  test("getConformedDimensionNames and groupSchemaTablesByRole classify bus matrix and roles", () => {
    const busMatrix: BusMatrixRow[] = [
      {
        fact_table: "dw.fact_sales",
        grain: "Order Line",
        dimensions: { dim_time: "✓", dim_geography: "✓", dim_product: "✓", dim_customer: "✓", dim_warehouse: "—" },
      },
      {
        fact_table: "dw.fact_inventory_snapshot",
        grain: "Date x Product x Warehouse",
        dimensions: { dim_time: "✓", dim_geography: "✓", dim_product: "✓", dim_customer: "—", dim_warehouse: "✓" },
      },
    ];
    expect(getConformedDimensionNames(busMatrix)).toEqual([
      "dim_time",
      "dim_geography",
      "dim_product",
    ]);

    const grouped = groupSchemaTablesByRole([
      { schema_name: "dw", table_name: "fact_sales", table_type: "PARTITIONED_TABLE", role: "FACT", description: "", row_count: 150000, columns: [], partitions: [] },
      { schema_name: "dw", table_name: "dim_time", table_type: "TABLE", role: "DIMENSION", description: "", row_count: 1462, columns: [], partitions: [] },
      { schema_name: "dw", table_name: "bridge_order_promotion", table_type: "TABLE", role: "BRIDGE", description: "", row_count: 150000, columns: [], partitions: [] },
      { schema_name: "mart", table_name: "mv_sales_monthly_category_region", table_type: "MATERIALIZED_VIEW", role: "MART_MV", description: "", row_count: 100, columns: [], partitions: [] },
    ]);
    expect(grouped.FACT).toHaveLength(1);
    expect(grouped.DIMENSION).toHaveLength(1);
    expect(grouped.BRIDGE).toHaveLength(1);
    expect(grouped.MART_MV).toHaveLength(1);
  });

  test("filterEtlErrorsByScope scopes initial errors strictly to selectedRunId under selected mode", () => {
    const errors: EtlErrorLogItem[] = [
      {
        error_id: 11,
        run_id: 508,
        source_name: "stg_customers",
        natural_key: "CUST-99",
        error_code: "GEO_NOT_FOUND",
        error_message: "Unknown city",
        raw_payload: {},
        created_at: "2026-12-10T02:00:00Z",
      },
      {
        error_id: 10,
        run_id: 505,
        source_name: "stg_customers",
        natural_key: "CUST-88",
        error_code: "GEO_NOT_FOUND",
        error_message: "Old error",
        raw_payload: {},
        created_at: "2026-12-10T01:00:00Z",
      },
    ];

    expect(filterEtlErrorsByScope(errors, 509, "selected")).toEqual([]);
    expect(filterEtlErrorsByScope(errors, 508, "selected")).toHaveLength(1);
    expect(filterEtlErrorsByScope(errors, 509, "all")).toHaveLength(2);
    expect(filterEtlErrorsByScope(errors, null, "selected")).toEqual([]);
  });

  test("getRunErrorSummaryNotice surfaces non-empty error_summary for FAILED and PARTIAL_ERROR runs", () => {
    const failedRun: EtlRunSummary = {
      run_id: 507,
      run_mode: "INCREMENTAL",
      trigger_source: "UI",
      status: "FAILED",
      started_at: "2026-12-10T01:00:00Z",
      finished_at: "2026-12-10T01:00:02Z",
      duration_ms: 2000,
      rows_extracted: 10,
      rows_loaded: 10,
      rows_scd2_versioned: 0,
      rows_rejected: 0,
      error_summary: "Simulated Step 09 MV refresh failure",
    };

    expect(getRunErrorSummaryNotice(failedRun)).toEqual({
      severity: "error",
      message: "Simulated Step 09 MV refresh failure",
    });
    expect(
      getRunErrorSummaryNotice({
        ...failedRun,
        status: "PARTIAL_ERROR",
        rows_rejected: 1,
        error_summary: "1 record(s) quarantined in meta.etl_error_log",
      })
    ).toEqual({
      severity: "warning",
      message: "1 record(s) quarantined in meta.etl_error_log",
    });
    expect(
      getRunErrorSummaryNotice({
        ...failedRun,
        status: "SUCCESS",
        error_summary: null,
      })
    ).toBeNull();
  });
});
