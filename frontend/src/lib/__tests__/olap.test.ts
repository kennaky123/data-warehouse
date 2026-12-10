import { describe, expect, test } from "vitest";
import {
  applyCalendarModeChange,
  applyCustomerTypePreset,
  applyOlapModeChange,
  buildOlapChartData,
  buildOlapRequestPayload,
  buildPivotMatrix,
  clearAllOlapFilters,
  drillDownDimension,
  formatFlatDimCellLabel,
  formatOlapCellValue,
  rollUpDimension,
  sanitizeOlapStateForCube,
  swapPivotAxes,
  type OlapStudioState,
} from "../olap";
import type { OlapQueryResponse } from "../types";

const BASE_STATE: OlapStudioState = {
  cube: "sales",
  rows: ["category_name"],
  columns: ["calendar_year"],
  measures: ["net_sales_vnd", "gross_profit_vnd"],
  filters: { region_name: ["Miền Nam"], channel_code: [] },
  calendar_mode: "CALENDAR",
  olap_mode: "STANDARD",
  window_fn: "NONE",
  limit: 200,
};

describe("olap helpers", () => {
  test("sanitizeOlapStateForCube drops incompatible dims/measures/filters and restores cube defaults", () => {
    const salesWithExtra: OlapStudioState = {
      ...BASE_STATE,
      rows: ["customer_type", "category_name"],
      measures: ["avg_order_value", "gross_margin_pct"],
      filters: { channel_code: ["WEB"], region_name: ["Miền Nam"] },
    };

    const drill = sanitizeOlapStateForCube(salesWithExtra, "drill_across");
    expect(drill.cube).toBe("drill_across");
    expect(drill.rows).toEqual(["category_name"]);
    expect(drill.filters).toEqual({ region_name: ["Miền Nam"] });
    expect(drill.measures).toEqual([
      "net_sales_vnd",
      "ending_stock_qty",
      "stock_turnover_ratio",
    ]);

    const inv = sanitizeOlapStateForCube(salesWithExtra, "inventory");
    expect(inv.cube).toBe("inventory");
    expect(inv.measures).toEqual(["ending_stock_qty", "ending_stock_value_vnd"]);
    expect(inv.filters.channel_code).toBeUndefined();
  });

  test("applyCalendarModeChange remaps rows, columns, and filters without conflicting keys", () => {
    const withFilter: OlapStudioState = {
      ...BASE_STATE,
      rows: ["category_name", "calendar_month"],
      columns: ["calendar_year"],
      filters: { calendar_year: [2025], region_name: ["Miền Bắc"] },
    };
    const fiscal = applyCalendarModeChange(withFilter, "FISCAL");
    expect(fiscal.calendar_mode).toBe("FISCAL");
    expect(fiscal.rows).toEqual(["category_name", "fiscal_month"]);
    expect(fiscal.columns).toEqual(["fiscal_year"]);
    expect(fiscal.filters).toEqual({ fiscal_year: [2025], region_name: ["Miền Bắc"] });

    const backToCal = applyCalendarModeChange(fiscal, "CALENDAR");
    expect(backToCal.rows).toEqual(["category_name", "calendar_month"]);
    expect(backToCal.filters).toEqual({ calendar_year: [2025], region_name: ["Miền Bắc"] });
  });

  test("applyOlapModeChange enforces time dim for MOV_AVG_3M/YTD and >=1 dim (<=6 for CUBE) for grouping modes", () => {
    const noTime: OlapStudioState = {
      ...BASE_STATE,
      rows: ["category_name"],
      columns: [],
    };
    const movAvg = applyOlapModeChange(noTime, "WINDOW", "MOV_AVG_3M");
    expect(movAvg.olap_mode).toBe("WINDOW");
    expect(movAvg.window_fn).toBe("MOV_AVG_3M");
    expect(movAvg.rows).toContain("calendar_year");
    expect(movAvg.rows).toContain("calendar_month");

    const emptyDims: OlapStudioState = { ...BASE_STATE, rows: [], columns: [] };
    const cubeMode = applyOlapModeChange(emptyDims, "CUBE");
    expect(cubeMode.olap_mode).toBe("CUBE");
    expect(cubeMode.window_fn).toBe("NONE");
    expect(cubeMode.rows.length + cubeMode.columns.length).toBeGreaterThanOrEqual(1);
  });

  test("applyCustomerTypePreset switches generalized B2C/B2B hierarchies and clears subtype dims on ALL", () => {
    const b2c = applyCustomerTypePreset(BASE_STATE, "B2C");
    expect(b2c.filters.customer_type).toEqual(["B2C"]);
    expect(b2c.rows).toEqual(["age_group", "profession"]);

    const b2b = applyCustomerTypePreset(b2c, "B2B");
    expect(b2b.filters.customer_type).toEqual(["B2B"]);
    expect(b2b.rows).toEqual(["industry", "company_size"]);

    const all = applyCustomerTypePreset(b2b, "ALL");
    expect(all.filters.customer_type).toBeUndefined();
    expect(all.rows).toEqual(["category_name"]);
  });

  test("drillDownDimension, rollUpDimension, swapPivotAxes, and buildOlapRequestPayload omit empty filters", () => {
    const drilled = drillDownDimension(BASE_STATE, "category_name", "Laptop");
    expect(drilled.rows).toEqual(["subcategory_name"]);
    expect(drilled.filters.category_name).toEqual(["Laptop"]);

    const rolled = rollUpDimension(drilled, "subcategory_name");
    expect(rolled.rows).toEqual(["category_name"]);
    expect(rolled.filters.category_name).toBeUndefined();

    const swapped = swapPivotAxes(BASE_STATE);
    expect(swapped.rows).toEqual(["calendar_year"]);
    expect(swapped.columns).toEqual(["category_name"]);

    const payload = buildOlapRequestPayload(BASE_STATE);
    expect(payload.filters).toEqual({ region_name: ["Miền Nam"] });
    expect("channel_code" in (payload.filters ?? {})).toBe(false);
  });

  test("buildPivotMatrix cross-tabs column values with row/column totals and handles empty slice", () => {
    const res: OlapQueryResponse = {
      columns: ["category_name", "calendar_year", "net_sales_vnd"],
      rows: [
        { category_name: "Laptop", calendar_year: 2024, net_sales_vnd: 100 },
        { category_name: "Laptop", calendar_year: 2025, net_sales_vnd: 250 },
        { category_name: "Smartphone", calendar_year: 2025, net_sales_vnd: 150 },
      ],
      executed_sql: "SELECT ...",
      equivalent_mdx: "SELECT ...",
      execution_ms: 8.1,
      source_layer: "mart",
    };

    const matrix = buildPivotMatrix(res, ["category_name"], ["calendar_year"], "net_sales_vnd");
    expect(matrix.colKeys).toEqual(["2024", "2025"]);
    expect(matrix.rows).toHaveLength(2);
    expect(matrix.rows[0]).toMatchObject({ category_name: "Laptop", "2024": 100, "2025": 250, __row_total: 350 });
    expect(matrix.columnTotals).toEqual({ "2024": 100, "2025": 400 });
    expect(matrix.grandTotal).toBe(500);

    const empty = buildPivotMatrix({ ...res, rows: [] }, ["category_name"], ["calendar_year"], "net_sales_vnd");
    expect(empty.rows).toEqual([]);
    expect(empty.grandTotal).toBe(0);
  });

  test("buildOlapChartData excludes grouping_bitmask subtotals and formatOlapCellValue guards null ratios", () => {
    const res: OlapQueryResponse = {
      columns: ["category_name", "net_sales_vnd", "stock_turnover_ratio", "grouping_bitmask"],
      rows: [
        { category_name: "Laptop", net_sales_vnd: 500_000_000, stock_turnover_ratio: 2.4, grouping_bitmask: 0 },
        { category_name: null, net_sales_vnd: 500_000_000, stock_turnover_ratio: 2.4, grouping_bitmask: 1 },
      ],
      executed_sql: "SELECT ...",
      equivalent_mdx: "SELECT ...",
      execution_ms: 14.5,
      source_layer: "dw",
    };

    const chart = buildOlapChartData(res, ["category_name"], [], ["net_sales_vnd", "stock_turnover_ratio"], "NONE");
    expect(chart.excludedSubtotalCount).toBe(1);
    expect(chart.data).toHaveLength(1);
    expect(chart.seriesKeys.find((s) => s.key === "net_sales_vnd")?.yAxisId).toBe("left");
    expect(chart.seriesKeys.find((s) => s.key === "stock_turnover_ratio")?.yAxisId).toBe("right");

    expect(formatOlapCellValue("gross_margin_pct", null)).toBe("—");
    expect(formatOlapCellValue("gross_margin_pct", 0.254)).toBe("25.4%");
    expect(formatOlapCellValue("stock_turnover_ratio", 3.5)).toBe("3.50x");
  });

  test("applyCustomerTypePreset ALL deduplicates category_name across axes and clearAllOlapFilters strips subtype dims", () => {
    const b2cWithCategoryInCols: OlapStudioState = {
      ...BASE_STATE,
      rows: ["age_group", "profession"],
      columns: ["category_name"],
      filters: { customer_type: ["B2C"], region_name: ["Miền Nam"] },
    };

    const all = applyCustomerTypePreset(b2cWithCategoryInCols, "ALL");
    expect(all.rows).toEqual(["category_name"]);
    expect(all.columns).toEqual([]);
    expect(all.filters.customer_type).toBeUndefined();

    const cleared = clearAllOlapFilters(b2cWithCategoryInCols);
    expect(cleared.filters).toEqual({});
    expect(cleared.rows).toEqual(["category_name"]);
    expect(cleared.columns).toEqual([]);

    const normalCleared = clearAllOlapFilters({
      ...BASE_STATE,
      rows: ["region_name"],
      columns: ["calendar_year"],
      filters: { region_name: ["Miền Nam"] },
    });
    expect(normalCleared.rows).toEqual(["region_name"]);
    expect(normalCleared.filters).toEqual({});
  });

  test("buildPivotMatrix preserves null ratios and suppresses totals for non-additive and time-crossed semi-additive measures", () => {
    const marginRes: OlapQueryResponse = {
      columns: ["category_name", "calendar_year", "gross_margin_pct"],
      rows: [
        { category_name: "Laptop", calendar_year: 2024, gross_margin_pct: null },
        { category_name: "Laptop", calendar_year: 2025, gross_margin_pct: 0.24 },
      ],
      executed_sql: "SELECT ...",
      equivalent_mdx: "SELECT ...",
      execution_ms: 5.0,
      source_layer: "mart",
    };

    const marginMatrix = buildPivotMatrix(
      marginRes,
      ["category_name"],
      ["calendar_year"],
      "gross_margin_pct"
    );
    expect(marginMatrix.rows[0]["2024"]).toBeNull();
    expect(marginMatrix.rows[0]["2025"]).toBe(0.24);
    expect(marginMatrix.rows[0].__row_total).toBeNull();
    expect(marginMatrix.columnTotals["2024"]).toBeNull();
    expect(marginMatrix.grandTotal).toBeNull();

    const invRes: OlapQueryResponse = {
      columns: ["category_name", "calendar_year", "ending_stock_qty"],
      rows: [
        { category_name: "Laptop", calendar_year: 2024, ending_stock_qty: 100 },
        { category_name: "Laptop", calendar_year: 2025, ending_stock_qty: 120 },
      ],
      executed_sql: "SELECT ...",
      equivalent_mdx: "SELECT ...",
      execution_ms: 5.0,
      source_layer: "dw",
    };

    const invMatrix = buildPivotMatrix(
      invRes,
      ["category_name"],
      ["calendar_year"],
      "ending_stock_qty"
    );
    expect(invMatrix.rows[0].__row_total).toBeNull();
    expect(invMatrix.columnTotals["2024"]).toBe(100);
    expect(invMatrix.grandTotal).toBeNull();
  });

  test("formatFlatDimCellLabel distinguishes null detail dimensions from grouping_bitmask subtotals", () => {
    expect(formatFlatDimCellLabel(null, 0, true)).toBe("—");
    expect(formatFlatDimCellLabel(null, 0, false)).toBe("—");
    expect(formatFlatDimCellLabel(null, 1, false)).toBe("All (Subtotal)");
    expect(formatFlatDimCellLabel(null, 3, true)).toBe("Grand Total");
  });
});
