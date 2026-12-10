import { describe, expect, test } from "vitest";
import {
  buildBenchmarkComparisonData,
  flattenExplainPlan,
  getBufferReductionPct,
} from "../benchmark";
import type { BenchmarkRunResponse } from "../types";

const SAMPLE_RUN: BenchmarkRunResponse = {
  benchmark_id: 1,
  scenario_code: "BM_SLICE_CHANNEL_CITY",
  query_label: "Q1 2025 WEB Channel Sales Slice in Miền Nam",
  description: "Selective slice",
  chapter_ref: "Ch. 5",
  target_mv: "mart.mv_sales_monthly_category_region",
  dw_sql: "SELECT ...",
  mv_sql: "SELECT ...",
  unoptimized_ms: 120.5,
  indexed_partitioned_ms: 18.2,
  mv_ms: 1.4,
  speedup_factor: 86.07,
  partition_speedup_factor: 6.62,
  scanned_partitions: ["fact_sales_2025"],
  pruning_proof: {
    all_partitions: ["fact_sales_2023", "fact_sales_2024", "fact_sales_2025", "fact_sales_2026", "fact_sales_default"],
    unoptimized_scanned_partitions: ["fact_sales_2023", "fact_sales_2024", "fact_sales_2025", "fact_sales_2026"],
    optimized_scanned_partitions: ["fact_sales_2025"],
    pruned_partitions: ["fact_sales_2023", "fact_sales_2024", "fact_sales_2026", "fact_sales_default"],
    pruning_verified: true,
    optimized_scan_types: ["Bitmap Heap Scan", "Bitmap Index Scan"],
    optimized_indexes_used: ["idx_fact_sales_channel"],
    buffers: {
      unoptimized: { shared_hit: 2000, shared_read: 500, total_blocks: 2500, temp_read: 0, temp_written: 0 },
      optimized: { shared_hit: 320, shared_read: 0, total_blocks: 320, temp_read: 0, temp_written: 0 },
      mv: { shared_hit: 12, shared_read: 0, total_blocks: 12, temp_read: 0, temp_written: 0 },
    },
    summary: "Scanned 1/5 partitions (fact_sales_2025); pruned 4 partition(s).",
  },
  explain_unoptimized: {},
  explain_optimized: {
    Plan: {
      "Node Type": "HashAggregate",
      "Actual Total Time": 17.9,
      "Actual Rows": 12,
      "Shared Hit Blocks": 320,
      "Shared Read Blocks": 0,
      Plans: [
        {
          "Node Type": "Bitmap Heap Scan",
          "Relation Name": "fact_sales_2025",
          "Actual Total Time": 10.2,
          "Actual Rows": 2100,
          "Shared Hit Blocks": 180,
          "Shared Read Blocks": 0,
          Plans: [
            {
              "Node Type": "Bitmap Index Scan",
              "Index Name": "idx_fact_sales_channel",
              "Actual Total Time": 1.8,
              "Actual Rows": 2100,
              "Shared Hit Blocks": 15,
              "Shared Read Blocks": 0,
            },
          ],
        },
      ],
    },
  },
  explain_mv: {},
  created_at: "2026-12-10T08:00:00Z",
};

describe("benchmark helpers", () => {
  test("buildBenchmarkComparisonData maps all 3 tiers with latency and buffer totals", () => {
    const tiers = buildBenchmarkComparisonData(SAMPLE_RUN);
    expect(tiers).toHaveLength(3);
    expect(tiers.map((t) => t.tierKey)).toEqual(["unoptimized", "optimized", "mv"]);
    expect(tiers[0]).toMatchObject({ latencyMs: 120.5, totalBlocks: 2500 });
    expect(tiers[1]).toMatchObject({ latencyMs: 18.2, totalBlocks: 320 });
    expect(tiers[2]).toMatchObject({ latencyMs: 1.4, totalBlocks: 12 });
  });

  test("flattenExplainPlan traverses nested Plans depth-first and flags partition/index nodes", () => {
    const nodes = flattenExplainPlan(SAMPLE_RUN.explain_optimized);
    expect(nodes).toHaveLength(3);
    expect(nodes.map((n) => n.depth)).toEqual([0, 1, 2]);
    expect(nodes[1]).toMatchObject({ relationName: "fact_sales_2025", isPartitionScan: true });
    expect(nodes[2]).toMatchObject({ indexName: "idx_fact_sales_channel", isIndexScan: true });
  });

  test("flattenExplainPlan returns empty array for null or malformed explain document", () => {
    expect(flattenExplainPlan(null)).toEqual([]);
    expect(flattenExplainPlan({})).toEqual([]);
  });

  test("getBufferReductionPct computes block reduction from unoptimized to MV safely", () => {
    expect(getBufferReductionPct(SAMPLE_RUN)).toBeCloseTo(99.5, 1);
    expect(
      getBufferReductionPct({
        ...SAMPLE_RUN,
        pruning_proof: {
          ...SAMPLE_RUN.pruning_proof,
          buffers: {
            unoptimized: { shared_hit: 0, shared_read: 0, total_blocks: 0, temp_read: 0, temp_written: 0 },
            optimized: { shared_hit: 0, shared_read: 0, total_blocks: 0, temp_read: 0, temp_written: 0 },
            mv: { shared_hit: 0, shared_read: 0, total_blocks: 0, temp_read: 0, temp_written: 0 },
          },
        },
      })
    ).toBe(0);
  });
});
