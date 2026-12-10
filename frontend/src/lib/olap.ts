import { formatCurrency, formatNumber, formatPercent } from "./format";
import type { OlapQueryRequest, OlapQueryResponse } from "./types";

export type OlapCube = OlapQueryRequest["cube"];
export type OlapMode = NonNullable<OlapQueryRequest["olap_mode"]>;
export type WindowFn = NonNullable<OlapQueryRequest["window_fn"]>;
export type CalendarMode = NonNullable<OlapQueryRequest["calendar_mode"]>;

export interface OlapDimensionMeta {
  key: string;
  label: string;
  group:
    | "Time"
    | "Product"
    | "Supplier"
    | "Geography"
    | "Customer"
    | "Channel"
    | "Promotion"
    | "Employee"
    | "Warehouse";
  cubes: readonly OlapCube[];
  valueType: "str" | "int";
  timeHierarchy?: "CALENDAR" | "FISCAL";
  drillDownTo?: string;
  rollUpTo?: string;
}

export interface OlapMeasureMeta {
  key: string;
  label: string;
  shortLabel: string;
  cubes: readonly OlapCube[];
  additivity: "ADDITIVE" | "SEMI_ADDITIVE" | "NON_ADDITIVE";
  unit: "vnd" | "count" | "percent" | "ratio";
}

export interface OlapStudioState {
  cube: OlapCube;
  rows: string[];
  columns: string[];
  measures: string[];
  filters: Record<string, (string | number)[]>;
  calendar_mode: CalendarMode;
  olap_mode: OlapMode;
  window_fn: WindowFn;
  limit: number;
}

export interface OlapDemoPreset {
  id: string;
  label: string;
  chapterRef: string;
  description: string;
  state: OlapStudioState;
}

const ALL_CUBES: readonly OlapCube[] = ["sales", "inventory", "drill_across"];
const SALES_ONLY: readonly OlapCube[] = ["sales"];
const INVENTORY_ONLY: readonly OlapCube[] = ["inventory"];
const SALES_DRILL: readonly OlapCube[] = ["sales", "drill_across"];
const INV_DRILL: readonly OlapCube[] = ["inventory", "drill_across"];

export const OLAP_DIMENSIONS: readonly OlapDimensionMeta[] = [
  // Time — Calendar & Fiscal alternative hierarchies
  {
    key: "calendar_year",
    label: "Calendar Year",
    group: "Time",
    cubes: ALL_CUBES,
    valueType: "int",
    timeHierarchy: "CALENDAR",
    drillDownTo: "calendar_quarter",
  },
  {
    key: "calendar_quarter",
    label: "Calendar Quarter",
    group: "Time",
    cubes: ALL_CUBES,
    valueType: "int",
    timeHierarchy: "CALENDAR",
    rollUpTo: "calendar_year",
    drillDownTo: "calendar_month",
  },
  {
    key: "calendar_month",
    label: "Calendar Month",
    group: "Time",
    cubes: ALL_CUBES,
    valueType: "int",
    timeHierarchy: "CALENDAR",
    rollUpTo: "calendar_quarter",
  },
  {
    key: "fiscal_year",
    label: "Fiscal Year (Apr)",
    group: "Time",
    cubes: ALL_CUBES,
    valueType: "int",
    timeHierarchy: "FISCAL",
    drillDownTo: "fiscal_quarter",
  },
  {
    key: "fiscal_quarter",
    label: "Fiscal Quarter (Apr)",
    group: "Time",
    cubes: ALL_CUBES,
    valueType: "int",
    timeHierarchy: "FISCAL",
    rollUpTo: "fiscal_year",
    drillDownTo: "fiscal_month",
  },
  {
    key: "fiscal_month",
    label: "Fiscal Month (Apr)",
    group: "Time",
    cubes: ALL_CUBES,
    valueType: "int",
    timeHierarchy: "FISCAL",
    rollUpTo: "fiscal_quarter",
  },

  // Product — Balanced Snowflaked Hierarchy + Brand
  {
    key: "category_name",
    label: "Category",
    group: "Product",
    cubes: ALL_CUBES,
    valueType: "str",
    drillDownTo: "subcategory_name",
  },
  {
    key: "subcategory_name",
    label: "Subcategory",
    group: "Product",
    cubes: ALL_CUBES,
    valueType: "str",
    rollUpTo: "category_name",
    drillDownTo: "product_name",
  },
  {
    key: "product_name",
    label: "Product",
    group: "Product",
    cubes: ALL_CUBES,
    valueType: "str",
    rollUpTo: "subcategory_name",
  },
  {
    key: "brand",
    label: "Brand",
    group: "Product",
    cubes: ALL_CUBES,
    valueType: "str",
  },

  // Supplier — Parallel Hierarchy
  {
    key: "origin_region",
    label: "Origin Region",
    group: "Supplier",
    cubes: ALL_CUBES,
    valueType: "str",
    drillDownTo: "origin_country",
  },
  {
    key: "origin_country",
    label: "Origin Country",
    group: "Supplier",
    cubes: ALL_CUBES,
    valueType: "str",
    rollUpTo: "origin_region",
    drillDownTo: "supplier_name",
  },
  {
    key: "supplier_name",
    label: "Supplier",
    group: "Supplier",
    cubes: ALL_CUBES,
    valueType: "str",
    rollUpTo: "origin_country",
  },

  // Geography — Conformed Balanced Hierarchy
  {
    key: "region_name",
    label: "Region",
    group: "Geography",
    cubes: ALL_CUBES,
    valueType: "str",
    drillDownTo: "province_name",
  },
  {
    key: "province_name",
    label: "Province",
    group: "Geography",
    cubes: ALL_CUBES,
    valueType: "str",
    rollUpTo: "region_name",
    drillDownTo: "city_name",
  },
  {
    key: "city_name",
    label: "City",
    group: "Geography",
    cubes: ALL_CUBES,
    valueType: "str",
    rollUpTo: "province_name",
  },

  // Customer — Generalized B2C / B2B + SCD2
  {
    key: "customer_type",
    label: "Customer Type",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
  },
  {
    key: "age_group",
    label: "Age Group (B2C)",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
    drillDownTo: "profession",
  },
  {
    key: "profession",
    label: "Profession (B2C)",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
    rollUpTo: "age_group",
  },
  {
    key: "industry",
    label: "Industry (B2B)",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
    drillDownTo: "company_size",
  },
  {
    key: "company_size",
    label: "Company Size (B2B)",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
    rollUpTo: "industry",
  },
  {
    key: "customer_segment",
    label: "Customer Segment",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
  },
  {
    key: "loyalty_tier",
    label: "Loyalty Tier",
    group: "Customer",
    cubes: SALES_ONLY,
    valueType: "str",
  },

  // Channel
  {
    key: "channel_code",
    label: "Channel",
    group: "Channel",
    cubes: SALES_ONLY,
    valueType: "str",
  },
  {
    key: "channel_group",
    label: "Channel Group",
    group: "Channel",
    cubes: SALES_ONLY,
    valueType: "str",
  },

  // Promotion M:N Bridge
  {
    key: "promo_code",
    label: "Promo Code",
    group: "Promotion",
    cubes: SALES_ONLY,
    valueType: "str",
  },
  {
    key: "promo_type",
    label: "Promo Type",
    group: "Promotion",
    cubes: SALES_ONLY,
    valueType: "str",
  },

  // Employee & Territory Bridge
  {
    key: "employee_name",
    label: "Employee",
    group: "Employee",
    cubes: SALES_ONLY,
    valueType: "str",
  },
  {
    key: "role_title",
    label: "Employee Role",
    group: "Employee",
    cubes: SALES_ONLY,
    valueType: "str",
  },
  {
    key: "territory_city",
    label: "Territory City",
    group: "Employee",
    cubes: SALES_ONLY,
    valueType: "str",
  },

  // Warehouse — Inventory Only
  {
    key: "warehouse_name",
    label: "Warehouse",
    group: "Warehouse",
    cubes: INVENTORY_ONLY,
    valueType: "str",
  },
  {
    key: "warehouse_code",
    label: "Warehouse Code",
    group: "Warehouse",
    cubes: INVENTORY_ONLY,
    valueType: "str",
  },
];

export const OLAP_MEASURES: readonly OlapMeasureMeta[] = [
  {
    key: "net_sales_vnd",
    label: "Net Sales (VND)",
    shortLabel: "Net Sales",
    cubes: SALES_DRILL,
    additivity: "ADDITIVE",
    unit: "vnd",
  },
  {
    key: "gross_profit_vnd",
    label: "Gross Profit (VND)",
    shortLabel: "Gross Profit",
    cubes: SALES_DRILL,
    additivity: "ADDITIVE",
    unit: "vnd",
  },
  {
    key: "quantity",
    label: "Units Sold",
    shortLabel: "Units",
    cubes: SALES_DRILL,
    additivity: "ADDITIVE",
    unit: "count",
  },
  {
    key: "line_count",
    label: "Order Line Count",
    shortLabel: "Lines",
    cubes: SALES_DRILL,
    additivity: "ADDITIVE",
    unit: "count",
  },
  {
    key: "avg_order_value",
    label: "Average Order Value (VND)",
    shortLabel: "AOV",
    cubes: SALES_ONLY,
    additivity: "NON_ADDITIVE",
    unit: "vnd",
  },
  {
    key: "discount_rate",
    label: "Effective Discount Rate",
    shortLabel: "Discount %",
    cubes: SALES_ONLY,
    additivity: "NON_ADDITIVE",
    unit: "percent",
  },
  {
    key: "gross_margin_pct",
    label: "Gross Margin %",
    shortLabel: "Margin %",
    cubes: SALES_ONLY,
    additivity: "NON_ADDITIVE",
    unit: "percent",
  },
  {
    key: "ending_stock_qty",
    label: "Ending Stock Qty",
    shortLabel: "Ending Qty",
    cubes: INV_DRILL,
    additivity: "SEMI_ADDITIVE",
    unit: "count",
  },
  {
    key: "ending_stock_value_vnd",
    label: "Ending Stock Value (VND)",
    shortLabel: "Stock Value",
    cubes: INV_DRILL,
    additivity: "SEMI_ADDITIVE",
    unit: "vnd",
  },
  {
    key: "stock_turnover_ratio",
    label: "Stock Turnover Ratio",
    shortLabel: "Turnover",
    cubes: ["drill_across"],
    additivity: "NON_ADDITIVE",
    unit: "ratio",
  },
];

export const OLAP_DEMO_PRESETS: readonly OlapDemoPreset[] = [
  {
    id: "sales_cat_year_mv",
    label: "Sales: Category × Year (Mart MV)",
    chapterRef: "Ch. 1 & Ch. 5",
    description: "Standard slice routed to pre-aggregated mart.mv_sales_monthly_category_region.",
    state: {
      cube: "sales",
      rows: ["category_name"],
      columns: ["calendar_year"],
      measures: ["net_sales_vnd", "gross_profit_vnd"],
      filters: {},
      calendar_mode: "CALENDAR",
      olap_mode: "STANDARD",
      window_fn: "NONE",
      limit: 200,
    },
  },
  {
    id: "fiscal_cube",
    label: "Fiscal Quarter CUBE (Ch.2 & Ch.3)",
    chapterRef: "Ch. 2 & Ch. 3",
    description: "Apr–Mar fiscal alternative hierarchy combined with multi-dimensional CUBE.",
    state: {
      cube: "sales",
      rows: ["category_name", "region_name"],
      columns: ["fiscal_quarter"],
      measures: ["net_sales_vnd", "gross_profit_vnd"],
      filters: { fiscal_year: [2025] },
      calendar_mode: "FISCAL",
      olap_mode: "CUBE",
      window_fn: "NONE",
      limit: 200,
    },
  },
  {
    id: "window_mov_avg",
    label: "3M Moving Avg (Window Ch.3 & Ch.4)",
    chapterRef: "Ch. 3 & Ch. 4",
    description: "SQL ROWS BETWEEN 2 PRECEDING AND CURRENT ROW translated to MDX Avg(LastPeriods(3)).",
    state: {
      cube: "sales",
      rows: ["category_name", "calendar_year", "calendar_month"],
      columns: [],
      measures: ["net_sales_vnd"],
      filters: { calendar_year: [2025] },
      calendar_mode: "CALENDAR",
      olap_mode: "WINDOW",
      window_fn: "MOV_AVG_3M",
      limit: 200,
    },
  },
  {
    id: "drill_across_stock",
    label: "Drill-Across: Sales vs Ending Stock",
    chapterRef: "Ch. 1 & Ch. 2",
    description: "Conformed constellation joining fact_sales and semi-additive ending inventory.",
    state: {
      cube: "drill_across",
      rows: ["calendar_year", "calendar_month", "category_name"],
      columns: [],
      measures: ["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
      filters: { calendar_year: [2025] },
      calendar_mode: "CALENDAR",
      olap_mode: "STANDARD",
      window_fn: "NONE",
      limit: 200,
    },
  },
  {
    id: "promo_bridge",
    label: "Promotion M:N Bridge (Weighted)",
    chapterRef: "Ch. 2",
    description: "Nonstrict M:N promotion bridge weighted by weight_factor to prevent double-counting.",
    state: {
      cube: "sales",
      rows: ["promo_code", "promo_type"],
      columns: [],
      measures: ["net_sales_vnd", "line_count"],
      filters: {},
      calendar_mode: "CALENDAR",
      olap_mode: "STANDARD",
      window_fn: "NONE",
      limit: 200,
    },
  },
  {
    id: "supplier_parallel",
    label: "Parallel Hierarchy: Origin × Region",
    chapterRef: "Ch. 2",
    description: "Parallel product supplier origin hierarchy cross-joined with shipping region.",
    state: {
      cube: "sales",
      rows: ["origin_country"],
      columns: ["region_name"],
      measures: ["net_sales_vnd", "gross_profit_vnd"],
      filters: {},
      calendar_mode: "CALENDAR",
      olap_mode: "STANDARD",
      window_fn: "NONE",
      limit: 200,
    },
  },
];

const DIMENSION_MAP = new Map<string, OlapDimensionMeta>(
  OLAP_DIMENSIONS.map((d) => [d.key, d])
);
const MEASURE_MAP = new Map<string, OlapMeasureMeta>(
  OLAP_MEASURES.map((m) => [m.key, m])
);

const CALENDAR_TO_FISCAL: Record<string, string> = {
  calendar_year: "fiscal_year",
  calendar_quarter: "fiscal_quarter",
  calendar_month: "fiscal_month",
};

const FISCAL_TO_CALENDAR: Record<string, string> = {
  fiscal_year: "calendar_year",
  fiscal_quarter: "calendar_quarter",
  fiscal_month: "calendar_month",
};

const B2C_SUBTYPE_DIMS = new Set(["age_group", "profession"]);
const B2B_SUBTYPE_DIMS = new Set(["industry", "company_size"]);
const ALL_SUBTYPE_DIMS = new Set(["age_group", "profession", "industry", "company_size"]);

const CUBE_DEFAULT_MEASURES: Record<OlapCube, string[]> = {
  sales: ["net_sales_vnd", "gross_profit_vnd"],
  inventory: ["ending_stock_qty", "ending_stock_value_vnd"],
  drill_across: ["net_sales_vnd", "ending_stock_qty", "stock_turnover_ratio"],
};

const TIME_DIM_KEYS = new Set([
  "calendar_year",
  "calendar_quarter",
  "calendar_month",
  "fiscal_year",
  "fiscal_quarter",
  "fiscal_month",
]);

function dedupPreserve(items: string[]): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const item of items) {
    if (!seen.has(item)) {
      seen.add(item);
      out.push(item);
    }
  }
  return out;
}

function dedupAxes(rows: string[], columns: string[]): { rows: string[]; columns: string[] } {
  const cleanRows = dedupPreserve(rows);
  const rowSet = new Set(cleanRows);
  const cleanCols = dedupPreserve(columns).filter((c) => !rowSet.has(c));
  return { rows: cleanRows, columns: cleanCols };
}

function cleanNonEmptyFilters(
  filters: Record<string, (string | number)[]>
): Record<string, (string | number)[]> {
  const out: Record<string, (string | number)[]> = {};
  for (const [k, vals] of Object.entries(filters)) {
    if (Array.isArray(vals) && vals.length > 0) {
      out[k] = vals;
    }
  }
  return out;
}

export function getDimensionsForCube(
  cube: OlapCube,
  calendarMode: CalendarMode
): OlapDimensionMeta[] {
  return OLAP_DIMENSIONS.filter(
    (d) =>
      d.cubes.includes(cube) &&
      (d.timeHierarchy === undefined || d.timeHierarchy === calendarMode)
  );
}

export function getMeasuresForCube(cube: OlapCube): OlapMeasureMeta[] {
  return OLAP_MEASURES.filter((m) => m.cubes.includes(cube));
}

function enforceModeInvariants(state: OlapStudioState): OlapStudioState {
  let { rows, columns, olap_mode, window_fn } = state;

  if (olap_mode === "WINDOW") {
    if (window_fn === "NONE") {
      window_fn = "RANK";
    }
    if (window_fn === "MOV_AVG_3M" || window_fn === "YTD") {
      const hasTime = [...rows, ...columns].some((d) => TIME_DIM_KEYS.has(d));
      if (!hasTime) {
        const yearKey = state.calendar_mode === "FISCAL" ? "fiscal_year" : "calendar_year";
        const monthKey = state.calendar_mode === "FISCAL" ? "fiscal_month" : "calendar_month";
        rows = dedupPreserve([...rows, yearKey, monthKey]);
        columns = columns.filter((c) => c !== yearKey && c !== monthKey);
      }
    }
  } else {
    window_fn = "NONE";
  }

  if (olap_mode === "ROLLUP" || olap_mode === "CUBE" || olap_mode === "GROUPING_SETS") {
    if (rows.length + columns.length === 0) {
      rows = ["category_name"];
    }
    if (olap_mode === "CUBE" && rows.length + columns.length > 6) {
      const merged = [...rows, ...columns].slice(0, 6);
      rows = merged.slice(0, Math.min(rows.length, 6));
      columns = merged.slice(rows.length);
    }
  }

  return {
    ...state,
    rows,
    columns,
    olap_mode,
    window_fn,
  };
}

export function sanitizeOlapStateForCube(
  prev: OlapStudioState,
  nextCube: OlapCube
): OlapStudioState {
  const allowedDims = new Set(
    OLAP_DIMENSIONS.filter((d) => d.cubes.includes(nextCube)).map((d) => d.key)
  );
  const allowedMeasures = new Set(
    OLAP_MEASURES.filter((m) => m.cubes.includes(nextCube)).map((m) => m.key)
  );

  const filteredRows = prev.rows.filter((d) => allowedDims.has(d));
  const filteredCols = prev.columns.filter((d) => allowedDims.has(d));
  const axes = dedupAxes(filteredRows, filteredCols);

  let measures = dedupPreserve(prev.measures).filter((m) => allowedMeasures.has(m));
  if (measures.length === 0) {
    measures = [...CUBE_DEFAULT_MEASURES[nextCube]];
  }

  const nextFilters: Record<string, (string | number)[]> = {};
  for (const [k, vals] of Object.entries(prev.filters)) {
    if (allowedDims.has(k) && Array.isArray(vals) && vals.length > 0) {
      nextFilters[k] = vals;
    }
  }

  return enforceModeInvariants({
    ...prev,
    cube: nextCube,
    rows: axes.rows,
    columns: axes.columns,
    measures,
    filters: nextFilters,
  });
}

export function applyCalendarModeChange(
  prev: OlapStudioState,
  nextMode: CalendarMode
): OlapStudioState {
  const map = nextMode === "FISCAL" ? CALENDAR_TO_FISCAL : FISCAL_TO_CALENDAR;
  const remapKey = (k: string): string => map[k] ?? k;

  const axes = dedupAxes(prev.rows.map(remapKey), prev.columns.map(remapKey));

  const nextFilters: Record<string, (string | number)[]> = {};
  for (const [rawKey, vals] of Object.entries(prev.filters)) {
    if (!Array.isArray(vals) || vals.length === 0) continue;
    const mapped = remapKey(rawKey);
    if (!nextFilters[mapped]) {
      nextFilters[mapped] = vals;
    }
  }

  return enforceModeInvariants({
    ...prev,
    calendar_mode: nextMode,
    rows: axes.rows,
    columns: axes.columns,
    filters: nextFilters,
  });
}

export function applyOlapModeChange(
  prev: OlapStudioState,
  nextMode: OlapMode,
  nextWindowFn?: WindowFn
): OlapStudioState {
  const resolvedWindowFn: WindowFn =
    nextMode === "WINDOW"
      ? nextWindowFn && nextWindowFn !== "NONE"
        ? nextWindowFn
        : prev.window_fn !== "NONE"
          ? prev.window_fn
          : "RANK"
      : "NONE";

  return enforceModeInvariants({
    ...prev,
    olap_mode: nextMode,
    window_fn: resolvedWindowFn,
  });
}

export function applyCustomerTypePreset(
  prev: OlapStudioState,
  customerType: "ALL" | "B2C" | "B2B"
): OlapStudioState {
  const nextFilters = { ...cleanNonEmptyFilters(prev.filters) };

  if (customerType === "B2C") {
    nextFilters.customer_type = ["B2C"];
    const nextCols = prev.columns.filter(
      (c) => !ALL_SUBTYPE_DIMS.has(c) && !B2C_SUBTYPE_DIMS.has(c)
    );
    return enforceModeInvariants({
      ...prev,
      rows: ["age_group", "profession"],
      columns: nextCols,
      filters: nextFilters,
    });
  }

  if (customerType === "B2B") {
    nextFilters.customer_type = ["B2B"];
    const nextCols = prev.columns.filter(
      (c) => !ALL_SUBTYPE_DIMS.has(c) && !B2B_SUBTYPE_DIMS.has(c)
    );
    return enforceModeInvariants({
      ...prev,
      rows: ["industry", "company_size"],
      columns: nextCols,
      filters: nextFilters,
    });
  }

  delete nextFilters.customer_type;
  const cleanedRows = prev.rows.filter((d) => !ALL_SUBTYPE_DIMS.has(d));
  const cleanedCols = prev.columns.filter((d) => !ALL_SUBTYPE_DIMS.has(d));
  const axes = dedupAxes(
    cleanedRows.length > 0 ? cleanedRows : ["category_name"],
    cleanedCols
  );

  return enforceModeInvariants({
    ...prev,
    rows: axes.rows,
    columns: axes.columns,
    filters: nextFilters,
  });
}

export function clearAllOlapFilters(prev: OlapStudioState): OlapStudioState {
  const hadSubtypeDims =
    prev.rows.some((d) => ALL_SUBTYPE_DIMS.has(d)) ||
    prev.columns.some((d) => ALL_SUBTYPE_DIMS.has(d));
  if (hadSubtypeDims) {
    return applyCustomerTypePreset({ ...prev, filters: {} }, "ALL");
  }
  return { ...prev, filters: {} };
}

export function formatFlatDimCellLabel(
  rawVal: unknown,
  bitmask: number,
  allDimsNull: boolean
): string {
  if (rawVal === null || rawVal === undefined) {
    if (bitmask <= 0) {
      return "—";
    }
    return allDimsNull ? "Grand Total" : "All (Subtotal)";
  }
  return String(rawVal);
}

export function swapPivotAxes(prev: OlapStudioState): OlapStudioState {
  const axes = dedupAxes(prev.columns, prev.rows);
  return {
    ...prev,
    rows: axes.rows,
    columns: axes.columns,
  };
}

export function drillDownDimension(
  prev: OlapStudioState,
  dimKey: string,
  filterValue?: string | number
): OlapStudioState {
  const meta = DIMENSION_MAP.get(dimKey);
  if (!meta?.drillDownTo) {
    return prev;
  }
  const target = meta.drillDownTo;
  const replaceFn = (k: string) => (k === dimKey ? target : k);
  const axes = dedupAxes(prev.rows.map(replaceFn), prev.columns.map(replaceFn));

  const nextFilters = { ...cleanNonEmptyFilters(prev.filters) };
  if (filterValue !== undefined && filterValue !== null) {
    nextFilters[dimKey] = [filterValue];
  }

  return enforceModeInvariants({
    ...prev,
    rows: axes.rows,
    columns: axes.columns,
    filters: nextFilters,
  });
}

export function rollUpDimension(
  prev: OlapStudioState,
  dimKey: string
): OlapStudioState {
  const meta = DIMENSION_MAP.get(dimKey);
  if (!meta?.rollUpTo) {
    return prev;
  }
  const target = meta.rollUpTo;
  const replaceFn = (k: string) => (k === dimKey ? target : k);
  const axes = dedupAxes(prev.rows.map(replaceFn), prev.columns.map(replaceFn));

  const nextFilters = { ...cleanNonEmptyFilters(prev.filters) };
  delete nextFilters[target];
  delete nextFilters[dimKey];

  return enforceModeInvariants({
    ...prev,
    rows: axes.rows,
    columns: axes.columns,
    filters: nextFilters,
  });
}

export function buildOlapRequestPayload(state: OlapStudioState): OlapQueryRequest {
  const filters = cleanNonEmptyFilters(state.filters);
  return {
    cube: state.cube,
    rows: state.rows,
    columns: state.columns,
    measures: state.measures,
    filters,
    calendar_mode: state.calendar_mode,
    olap_mode: state.olap_mode,
    window_fn: state.window_fn,
    limit: state.limit,
  };
}

export interface PivotMatrixResult {
  rowDims: string[];
  colKeys: string[];
  primaryMeasure: string;
  rows: Array<Record<string, unknown>>;
  columnTotals: Record<string, number | null>;
  grandTotal: number | null;
}

function toNullableFiniteNumber(val: unknown): number | null {
  if (typeof val === "number" && Number.isFinite(val)) return val;
  if (typeof val === "string" && val.trim() !== "") {
    const parsed = Number(val);
    if (Number.isFinite(parsed)) return parsed;
  }
  return null;
}

function isDetailRow(row: Record<string, unknown>): boolean {
  const bitmask = row.grouping_bitmask;
  return bitmask === undefined || bitmask === null || Number(bitmask) === 0;
}

export function buildPivotMatrix(
  res: OlapQueryResponse,
  rowDims: string[],
  colDims: string[],
  primaryMeasure: string
): PivotMatrixResult {
  const detailRows = res.rows.filter(isDetailRow);
  if (detailRows.length === 0) {
    return {
      rowDims,
      colKeys: [],
      primaryMeasure,
      rows: [],
      columnTotals: {},
      grandTotal: 0,
    };
  }

  const additivity = MEASURE_MAP.get(primaryMeasure)?.additivity ?? "ADDITIVE";
  const suppressAllTotals = additivity === "NON_ADDITIVE";
  const suppressTimeRowTotals =
    additivity === "SEMI_ADDITIVE" &&
    colDims.some((d) => TIME_DIM_KEYS.has(d));

  const colKeySet = new Set<string>();
  const colKeys: string[] = [];
  const rowMap = new Map<string, Record<string, unknown>>();
  const columnTotals: Record<string, number | null> = {};
  let grandTotal: number | null = null;

  for (const r of detailRows) {
    const colKey =
      colDims.length > 0
        ? colDims.map((c) => (r[c] === null || r[c] === undefined ? "—" : String(r[c]))).join(" / ")
        : primaryMeasure;

    if (!colKeySet.has(colKey)) {
      colKeySet.add(colKey);
      colKeys.push(colKey);
      columnTotals[colKey] = null;
    }

    const rowKey =
      rowDims.length > 0
        ? JSON.stringify(rowDims.map((d) => r[d] ?? null))
        : "__total_row";

    let pivotRow = rowMap.get(rowKey);
    if (!pivotRow) {
      pivotRow = {};
      for (const d of rowDims) {
        pivotRow[d] = r[d] ?? null;
      }
      pivotRow.__row_total = null;
      rowMap.set(rowKey, pivotRow);
    }

    const val = toNullableFiniteNumber(r[primaryMeasure]);
    if (val === null) {
      if (pivotRow[colKey] === undefined) {
        pivotRow[colKey] = null;
      }
      continue;
    }

    const existingCell =
      typeof pivotRow[colKey] === "number" ? (pivotRow[colKey] as number) : 0;
    pivotRow[colKey] = existingCell + val;

    if (!suppressAllTotals) {
      const existingColTotal = columnTotals[colKey];
      columnTotals[colKey] = (existingColTotal ?? 0) + val;

      if (!suppressTimeRowTotals) {
        const existingRowTotal =
          typeof pivotRow.__row_total === "number"
            ? (pivotRow.__row_total as number)
            : 0;
        pivotRow.__row_total = existingRowTotal + val;
        grandTotal = (grandTotal ?? 0) + val;
      }
    }
  }

  return {
    rowDims,
    colKeys,
    primaryMeasure,
    rows: Array.from(rowMap.values()),
    columnTotals,
    grandTotal,
  };
}

export interface OlapChartDataset {
  data: Array<Record<string, string | number | null>>;
  seriesKeys: Array<{
    key: string;
    label: string;
    unit: OlapMeasureMeta["unit"];
    yAxisId: "left" | "right";
  }>;
  preferredChart: "bar" | "line";
  excludedSubtotalCount: number;
}

const WINDOW_EXTRA_SERIES: Record<
  string,
  { label: string; unit?: OlapMeasureMeta["unit"] }
> = {
  mov_avg_3m: { label: "3M Moving Avg" },
  ytd_total: { label: "YTD Cumulative" },
  share_of_partition: { label: "Share of Partition", unit: "percent" },
};

export function buildOlapChartData(
  res: OlapQueryResponse,
  rowDims: string[],
  colDims: string[],
  measures: string[],
  windowFn: WindowFn
): OlapChartDataset {
  const preferredChart: "bar" | "line" =
    windowFn === "MOV_AVG_3M" || windowFn === "YTD" ? "line" : "bar";

  let excludedSubtotalCount = 0;
  const detailRows: Record<string, unknown>[] = [];
  for (const row of res.rows) {
    if (!isDetailRow(row)) {
      excludedSubtotalCount += 1;
    } else {
      detailRows.push(row);
    }
  }

  const labelDims = [...rowDims, ...colDims].filter((d) => res.columns.includes(d));
  const data: Array<Record<string, string | number | null>> = detailRows.map((row, idx) => {
    const label =
      labelDims.length > 0
        ? labelDims
            .map((d) => {
              const v = row[d];
              return v === null || v === undefined ? "—" : String(v);
            })
            .join(" · ")
        : `All (#${idx + 1})`;

    const entry: Record<string, string | number | null> = { label };
    for (const col of res.columns) {
      if (col === "grouping_bitmask") continue;
      if (labelDims.includes(col)) continue;
      const raw = row[col];
      entry[col] =
        typeof raw === "number" && Number.isFinite(raw)
          ? raw
          : typeof raw === "string" && raw.trim() !== "" && Number.isFinite(Number(raw))
            ? Number(raw)
            : null;
    }
    return entry;
  });

  const primaryUnit = MEASURE_MAP.get(measures[0] ?? "")?.unit ?? "vnd";
  const candidateKeys: string[] = [...measures.filter((m) => res.columns.includes(m))];
  for (const extraKey of Object.keys(WINDOW_EXTRA_SERIES)) {
    if (res.columns.includes(extraKey) && !candidateKeys.includes(extraKey)) {
      candidateKeys.push(extraKey);
    }
  }

  const baseUnit =
    MEASURE_MAP.get(candidateKeys[0] ?? "")?.unit ?? primaryUnit;

  const seriesKeys = candidateKeys.map((key) => {
    const mMeta = MEASURE_MAP.get(key);
    const wMeta = WINDOW_EXTRA_SERIES[key];
    const unit: OlapMeasureMeta["unit"] = mMeta?.unit ?? wMeta?.unit ?? primaryUnit;
    const label = mMeta?.shortLabel ?? wMeta?.label ?? key;
    const isLeftUnit =
      unit === baseUnit ||
      (unit === "vnd" && baseUnit === "vnd") ||
      ((unit === "percent" || unit === "ratio") &&
        (baseUnit === "percent" || baseUnit === "ratio"));
    return {
      key,
      label,
      unit,
      yAxisId: (isLeftUnit ? "left" : "right") as "left" | "right",
    };
  });

  return {
    data,
    seriesKeys,
    preferredChart,
    excludedSubtotalCount,
  };
}

export function formatOlapCellValue(
  columnKey: string,
  value: unknown,
  unitOverride?: OlapMeasureMeta["unit"]
): string {
  if (value === null || value === undefined) {
    return "—";
  }

  if (TIME_DIM_KEYS.has(columnKey)) {
    return String(value);
  }

  if (columnKey === "rank_pos") {
    const num = typeof value === "number" ? value : Number(value);
    return Number.isFinite(num) ? `#${Math.round(num)}` : "—";
  }

  const mMeta = MEASURE_MAP.get(columnKey);
  const resolvedUnit =
    mMeta?.unit ??
    (columnKey === "share_of_partition"
      ? "percent"
      : columnKey === "mov_avg_3m" || columnKey === "ytd_total"
        ? (unitOverride ?? "vnd")
        : undefined);

  if (resolvedUnit) {
    const num = typeof value === "number" ? value : Number(value);
    if (!Number.isFinite(num)) {
      return "—";
    }
    if (resolvedUnit === "percent") {
      return formatPercent(num);
    }
    if (resolvedUnit === "ratio") {
      return `${num.toFixed(2)}x`;
    }
    if (resolvedUnit === "vnd") {
      return formatCurrency(num, "VND");
    }
    return formatNumber(num, num % 1 === 0 ? 0 : 2);
  }

  if (typeof value === "number") {
    return Number.isFinite(value)
      ? formatNumber(value, value % 1 === 0 ? 0 : 2)
      : "—";
  }

  return String(value);
}
