import type {
  BusMatrixRow,
  EtlErrorLogItem,
  EtlRunSummary,
  EtlStepLogItem,
  HealthResponse,
  OlapQueryResponse,
  ScdVersionItem,
  SchemaTableInfo,
} from "./types";

export type BpmnLaneCode =
  | "SOURCE_EXTRACT"
  | "STAGING"
  | "DW_TRANSFORM_LOAD"
  | "MART_REFRESH";

export interface BpmnLaneMeta {
  code: BpmnLaneCode;
  order: number;
  title: string;
  subtitle: string;
  expectedSteps: readonly string[];
}

export const BPMN_LANES: readonly BpmnLaneMeta[] = [
  {
    code: "SOURCE_EXTRACT",
    order: 1,
    title: "1. Source Extract",
    subtitle: "OLTP + CSV/JSON Feeds",
    expectedSteps: ["01_extract_sources"],
  },
  {
    code: "STAGING",
    order: 2,
    title: "2. Staging & Geo",
    subtitle: "stg.* + Conformed Geography",
    expectedSteps: ["02_load_geography"],
  },
  {
    code: "DW_TRANSFORM_LOAD",
    order: 3,
    title: "3. DW Transform & Load",
    subtitle: "SCD1/2 + Facts + M:N Bridges",
    expectedSteps: [
      "03_load_product_hierarchy",
      "04_load_customers",
      "05_load_employees_bridge",
      "06_load_fact_sales",
      "07_load_bridge_promotions",
      "08_load_fact_inventory",
    ],
  },
  {
    code: "MART_REFRESH",
    order: 4,
    title: "4. Mart MV Refresh",
    subtitle: "REFRESH CONCURRENTLY",
    expectedSteps: ["09_refresh_marts"],
  },
] as const;

export type BpmnLaneStatus =
  | "IDLE"
  | "RUNNING"
  | "SUCCESS"
  | "PARTIAL_ERROR"
  | "FAILED";

export interface BpmnLaneGroup {
  lane: BpmnLaneMeta;
  status: BpmnLaneStatus;
  steps: EtlStepLogItem[];
  totalDurationMs: number;
  totalInputRows: number;
  totalOutputRows: number;
  totalRejectedRows: number;
}

function deriveLaneStatus(
  steps: EtlStepLogItem[],
  totalRejectedRows: number
): BpmnLaneStatus {
  if (steps.length === 0) {
    return "IDLE";
  }
  if (steps.some((step) => step.status === "FAILED")) {
    return "FAILED";
  }
  if (steps.some((step) => step.status === "RUNNING")) {
    return "RUNNING";
  }
  if (
    steps.some(
      (step) => step.status === "PARTIAL_ERROR" || step.status === "WARNING"
    ) ||
    totalRejectedRows > 0
  ) {
    return "PARTIAL_ERROR";
  }
  return "SUCCESS";
}

export function groupStepsByBpmnLane(steps: EtlStepLogItem[]): BpmnLaneGroup[] {
  const byLane = new Map<string, EtlStepLogItem[]>();
  for (const step of steps) {
    const bucket = byLane.get(step.bpmn_lane) ?? [];
    bucket.push(step);
    byLane.set(step.bpmn_lane, bucket);
  }

  return BPMN_LANES.map((lane) => {
    const laneSteps = [...(byLane.get(lane.code) ?? [])].sort(
      (a, b) => a.step_log_id - b.step_log_id
    );
    let totalDurationMs = 0;
    let totalInputRows = 0;
    let totalOutputRows = 0;
    let totalRejectedRows = 0;

    for (const step of laneSteps) {
      totalDurationMs += step.duration_ms ?? 0;
      totalInputRows += step.input_rows;
      totalOutputRows += step.output_rows;
      totalRejectedRows += step.rejected_rows;
    }

    return {
      lane,
      status: deriveLaneStatus(laneSteps, totalRejectedRows),
      steps: laneSteps,
      totalDurationMs,
      totalInputRows,
      totalOutputRows,
      totalRejectedRows,
    };
  });
}

export function isOpenEndedTimestamp(iso: string | null | undefined): boolean {
  if (!iso) {
    return false;
  }
  return iso.trim().startsWith("9999-12-31");
}

export interface ScdDiffRow {
  field: string;
  prevValue: unknown;
  currValue: unknown;
  changed: boolean;
}

export function computeScdVersionDiffRows(
  versions: ScdVersionItem[],
  targetVersionNum?: number
): {
  prevVersion: ScdVersionItem | null;
  currVersion: ScdVersionItem | null;
  rows: ScdDiffRow[];
} {
  if (versions.length === 0) {
    return { prevVersion: null, currVersion: null, rows: [] };
  }

  const sorted = [...versions].sort((a, b) => a.version_num - b.version_num);
  let currIndex =
    targetVersionNum !== undefined
      ? sorted.findIndex((item) => item.version_num === targetVersionNum)
      : sorted.length - 1;
  if (currIndex < 0) {
    currIndex = sorted.length - 1;
  }

  const currVersion = sorted[currIndex];
  const prevVersion = currIndex > 0 ? sorted[currIndex - 1] : null;

  const fieldOrder: string[] = [];
  const seenFields = new Set<string>();
  const addKeys = (attrs?: Record<string, unknown>) => {
    if (!attrs) return;
    for (const key of Object.keys(attrs)) {
      if (!seenFields.has(key)) {
        seenFields.add(key);
        fieldOrder.push(key);
      }
    }
  };
  addKeys(prevVersion?.attributes);
  addKeys(currVersion.attributes);

  const changedSet = new Set(currVersion.changed_from_prev);
  const rows: ScdDiffRow[] = fieldOrder.map((field) => {
    const prevValue = prevVersion ? prevVersion.attributes[field] ?? null : null;
    const currValue = currVersion.attributes[field] ?? null;
    const changed =
      prevVersion !== null &&
      (changedSet.has(field) || prevValue !== currValue);
    return {
      field,
      prevValue,
      currValue,
      changed,
    };
  });

  return {
    prevVersion,
    currVersion,
    rows,
  };
}

export interface OverviewKpiSummary {
  netSalesVnd: number;
  grossProfitVnd: number;
  grossMarginPct: number;
  lineCount: number;
  factSalesCount: number;
  endingStockQty: number;
  endingStockValueVnd: number;
  salesSourceLayer: "mart" | "dw" | null;
  salesExecutionMs: number | null;
  inventoryExecutionMs: number | null;
}

function toSafeNumber(value: unknown): number {
  if (typeof value === "number") {
    return Number.isFinite(value) ? value : 0;
  }
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : 0;
  }
  return 0;
}

export function extractOverviewKpis(
  salesRes: OlapQueryResponse | null,
  invRes: OlapQueryResponse | null,
  health: HealthResponse | null
): OverviewKpiSummary {
  const salesRow = salesRes?.rows?.[0];
  const invRow = invRes?.rows?.[0];

  return {
    netSalesVnd: toSafeNumber(salesRow?.net_sales_vnd),
    grossProfitVnd: toSafeNumber(salesRow?.gross_profit_vnd),
    grossMarginPct: toSafeNumber(salesRow?.gross_margin_pct),
    lineCount: toSafeNumber(salesRow?.line_count),
    factSalesCount: toSafeNumber(health?.fact_sales_count),
    endingStockQty: toSafeNumber(invRow?.ending_stock_qty),
    endingStockValueVnd: toSafeNumber(invRow?.ending_stock_value_vnd),
    salesSourceLayer: salesRes?.source_layer ?? null,
    salesExecutionMs: salesRes?.execution_ms ?? null,
    inventoryExecutionMs: invRes?.execution_ms ?? null,
  };
}

export interface ConstellationLink {
  fromTable: string;
  toTable: string;
  columnName: string;
  targetColumn: string;
}

const REFERENCE_TARGET_RE = /^([a-zA-Z0-9_]+\.[a-zA-Z0-9_]+)\(([^)]+)\)$/;

export function parseReferenceTarget(
  references: string | null
): { table: string; column: string } | null {
  if (!references) {
    return null;
  }
  const match = REFERENCE_TARGET_RE.exec(references.trim());
  if (!match) {
    return null;
  }
  return {
    table: match[1],
    column: match[2],
  };
}

export function extractConstellationLinks(
  tables: SchemaTableInfo[]
): ConstellationLink[] {
  const links: ConstellationLink[] = [];
  for (const table of tables) {
    const fromTable = `${table.schema_name}.${table.table_name}`;
    for (const col of table.columns) {
      if (!col.is_fk || !col.references) {
        continue;
      }
      const target = parseReferenceTarget(col.references);
      if (!target) {
        continue;
      }
      links.push({
        fromTable,
        toTable: target.table,
        columnName: col.column_name,
        targetColumn: target.column,
      });
    }
  }
  return links;
}

export function getConformedDimensionNames(busMatrix: BusMatrixRow[]): string[] {
  if (busMatrix.length === 0) {
    return [];
  }
  const dimNames = Object.keys(busMatrix[0].dimensions);
  return dimNames.filter((dimName) =>
    busMatrix.every((row) =>
      String(row.dimensions[dimName] ?? "").trim().startsWith("✓")
    )
  );
}

export function groupSchemaTablesByRole(
  tables: SchemaTableInfo[]
): Record<SchemaTableInfo["role"], SchemaTableInfo[]> {
  const grouped: Record<SchemaTableInfo["role"], SchemaTableInfo[]> = {
    FACT: [],
    DIMENSION: [],
    BRIDGE: [],
    MART_MV: [],
  };
  for (const table of tables) {
    grouped[table.role].push(table);
  }
  return grouped;
}

export function filterEtlErrorsByScope(
  errors: EtlErrorLogItem[],
  selectedRunId: number | null,
  scope: "selected" | "all"
): EtlErrorLogItem[] {
  if (scope === "all") {
    return errors;
  }
  if (selectedRunId === null) {
    return [];
  }
  return errors.filter((err) => err.run_id === selectedRunId);
}

export interface RunErrorSummaryNotice {
  severity: "error" | "warning";
  message: string;
}

export function getRunErrorSummaryNotice(
  run: EtlRunSummary | null | undefined
): RunErrorSummaryNotice | null {
  if (!run || !run.error_summary || !run.error_summary.trim()) {
    return null;
  }
  return {
    severity: run.status === "FAILED" ? "error" : "warning",
    message: run.error_summary.trim(),
  };
}
