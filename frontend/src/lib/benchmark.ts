import type { BenchmarkBufferStats, BenchmarkRunResponse } from "./types";

export interface BenchmarkTierDatum {
  tierKey: "unoptimized" | "optimized" | "mv";
  label: string;
  shortLabel: string;
  latencyMs: number;
  sharedHit: number;
  sharedRead: number;
  totalBlocks: number;
}

export interface ExplainPlanFlatNode {
  id: string;
  depth: number;
  nodeType: string;
  relationName: string | null;
  indexName: string | null;
  actualTotalTimeMs: number | null;
  actualRows: number | null;
  sharedHitBlocks: number;
  sharedReadBlocks: number;
  filterExpr: string | null;
  isPartitionScan: boolean;
  isIndexScan: boolean;
}

function readBufferStats(
  buffers: Record<string, BenchmarkBufferStats> | undefined,
  key: "unoptimized" | "optimized" | "mv"
): BenchmarkBufferStats {
  const stats = buffers?.[key];
  return {
    shared_hit: typeof stats?.shared_hit === "number" ? stats.shared_hit : 0,
    shared_read: typeof stats?.shared_read === "number" ? stats.shared_read : 0,
    total_blocks: typeof stats?.total_blocks === "number" ? stats.total_blocks : 0,
    temp_read: typeof stats?.temp_read === "number" ? stats.temp_read : 0,
    temp_written: typeof stats?.temp_written === "number" ? stats.temp_written : 0,
  };
}

export function buildBenchmarkComparisonData(
  run: BenchmarkRunResponse
): BenchmarkTierDatum[] {
  const buffers = run.pruning_proof?.buffers;
  const unoptBuf = readBufferStats(buffers, "unoptimized");
  const optBuf = readBufferStats(buffers, "optimized");
  const mvBuf = readBufferStats(buffers, "mv");

  return [
    {
      tierKey: "unoptimized",
      label: "Tier 1: Unoptimized Full Scan",
      shortLabel: "Tier 1: Unoptimized",
      latencyMs: run.unoptimized_ms,
      sharedHit: unoptBuf.shared_hit,
      sharedRead: unoptBuf.shared_read,
      totalBlocks: unoptBuf.total_blocks,
    },
    {
      tierKey: "optimized",
      label: "Tier 2: Partitioned + Indexed DW",
      shortLabel: "Tier 2: Partitioned DW",
      latencyMs: run.indexed_partitioned_ms,
      sharedHit: optBuf.shared_hit,
      sharedRead: optBuf.shared_read,
      totalBlocks: optBuf.total_blocks,
    },
    {
      tierKey: "mv",
      label: "Tier 3: Materialized View (mart)",
      shortLabel: "Tier 3: Mart MV",
      latencyMs: run.mv_ms,
      sharedHit: mvBuf.shared_hit,
      sharedRead: mvBuf.shared_read,
      totalBlocks: mvBuf.total_blocks,
    },
  ];
}

function asNullableString(val: unknown): string | null {
  return typeof val === "string" && val.length > 0 ? val : null;
}

function asNullableNumber(val: unknown): number | null {
  return typeof val === "number" && Number.isFinite(val) ? val : null;
}

function asNonNegInt(val: unknown): number {
  return typeof val === "number" && Number.isFinite(val) ? val : 0;
}

export function flattenExplainPlan(
  explainDoc: Record<string, unknown> | null | undefined
): ExplainPlanFlatNode[] {
  if (!explainDoc || typeof explainDoc !== "object") {
    return [];
  }
  const root = explainDoc.Plan;
  if (!root || typeof root !== "object") {
    return [];
  }

  const out: ExplainPlanFlatNode[] = [];
  let counter = 0;

  function visit(nodeObj: Record<string, unknown>, depth: number): void {
    const nodeType = asNullableString(nodeObj["Node Type"]) ?? "Unknown";
    const relationName = asNullableString(nodeObj["Relation Name"]);
    const indexName = asNullableString(nodeObj["Index Name"]);
    const filterExpr =
      asNullableString(nodeObj["Filter"]) ??
      asNullableString(nodeObj["Index Cond"]) ??
      asNullableString(nodeObj["Recheck Cond"]);

    const isPartitionScan = Boolean(relationName?.startsWith("fact_sales_"));
    const isIndexScan = Boolean(indexName) || nodeType.includes("Index");

    out.push({
      id: `plan-${counter++}`,
      depth,
      nodeType,
      relationName,
      indexName,
      actualTotalTimeMs: asNullableNumber(nodeObj["Actual Total Time"]),
      actualRows: asNullableNumber(nodeObj["Actual Rows"]),
      sharedHitBlocks: asNonNegInt(nodeObj["Shared Hit Blocks"]),
      sharedReadBlocks: asNonNegInt(nodeObj["Shared Read Blocks"]),
      filterExpr,
      isPartitionScan,
      isIndexScan,
    });

    const children = nodeObj.Plans;
    if (Array.isArray(children)) {
      for (const child of children) {
        if (child && typeof child === "object") {
          visit(child as Record<string, unknown>, depth + 1);
        }
      }
    }
  }

  visit(root as Record<string, unknown>, 0);
  return out;
}

export function getBufferReductionPct(run: BenchmarkRunResponse): number {
  const unopt = run.pruning_proof?.buffers?.unoptimized?.total_blocks ?? 0;
  const mv = run.pruning_proof?.buffers?.mv?.total_blocks ?? 0;
  if (unopt <= 0) {
    return 0;
  }
  return Math.round(((unopt - mv) / unopt) * 1000) / 10;
}
