"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Code2,
  Database,
  Gauge,
  HardDrive,
  History,
  Layers,
  Play,
  RefreshCw,
  ShieldCheck,
  Zap,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ApiError, getBenchmarkHistory, runBenchmark } from "@/lib/api";
import {
  buildBenchmarkComparisonData,
  flattenExplainPlan,
  getBufferReductionPct,
} from "@/lib/benchmark";
import { formatNumber, formatTimestamp } from "@/lib/format";
import type {
  BenchmarkRunRequest,
  BenchmarkRunResponse,
  BenchmarkScenarioSummary,
} from "@/lib/types";

type ScenarioCode = BenchmarkRunRequest["scenario_code"];

const DEFAULT_PARTITIONS = [
  "fact_sales_2023",
  "fact_sales_2024",
  "fact_sales_2025",
  "fact_sales_2026",
  "fact_sales_default",
];

const FALLBACK_SCENARIOS: BenchmarkScenarioSummary[] = [
  {
    scenario_code: "BM_CAT_REG_MONTH",
    query_label: "2025 Monthly Sales & Profit by Category, Region & Channel",
    description:
      "Full-year 2025 multi-join aggregation comparing unoptimized full scan vs partitioned DW vs pre-aggregated MV.",
    chapter_ref: "Ch. 5 — Slides 4, 7–10, 20–28",
    target_mv: "mart.mv_sales_monthly_category_region",
  },
  {
    scenario_code: "BM_CUST_SEG_QTR",
    query_label: "2025 Quarterly Sales by Customer Type, Segment, Loyalty & Region",
    description:
      "Full-year 2025 quarterly customer segmentation and distinct order count matching customer-segment MV.",
    chapter_ref: "Ch. 5 — Slides 4, 23–28",
    target_mv: "mart.mv_sales_customer_segment_quarter",
  },
  {
    scenario_code: "BM_SLICE_CHANNEL_CITY",
    query_label:
      "Q1 2025 WEB Channel Sales Slice in Miền Nam (Partition Pruning + Bitmap Scan)",
    description:
      "Selective Q1 2025 slice demonstrating static Partition Pruning (fact_sales_2025) and Bitmap/Index Scan.",
    chapter_ref: "Ch. 5 — Slides 5–6, 16–24, 27–28",
    target_mv: "mart.mv_sales_monthly_category_region",
  },
];

const TIER_COLORS: Record<"unoptimized" | "optimized" | "mv", string> = {
  unoptimized: "#e11d48",
  optimized: "#2563eb",
  mv: "#059669",
};

type ExplainTab = "optimized" | "unoptimized" | "mv" | "sql";

export default function StudioBenchmarkPage() {
  const [scenarios, setScenarios] =
    useState<BenchmarkScenarioSummary[]>(FALLBACK_SCENARIOS);
  const [runs, setRuns] = useState<BenchmarkRunResponse[]>([]);
  const [selectedScenario, setSelectedScenario] = useState<ScenarioCode>(
    "BM_SLICE_CHANNEL_CITY"
  );
  const [activeRun, setActiveRun] = useState<BenchmarkRunResponse | null>(null);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [chartMetric, setChartMetric] = useState<"latency" | "buffers">("latency");
  const [explainTab, setExplainTab] = useState<ExplainTab>("optimized");
  const [showRawExplain, setShowRawExplain] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoadingHistory(true);
    setError(null);
    try {
      const res = await getBenchmarkHistory(20);
      if (res.scenarios.length > 0) {
        setScenarios(res.scenarios);
      }
      setRuns(res.runs);
      setActiveRun((prev) => prev ?? res.runs[0] ?? null);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : err instanceof Error
            ? err.message
            : "Failed to load benchmark history"
      );
    } finally {
      setLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  async function handleRunBenchmark(code: ScenarioCode) {
    if (running) return;
    setRunning(true);
    setError(null);
    setSelectedScenario(code);
    try {
      const res = await runBenchmark({ scenario_code: code });
      setActiveRun(res);
      setRuns((prev) => [
        res,
        ...prev.filter((r) => r.benchmark_id !== res.benchmark_id),
      ]);
      setExplainTab("optimized");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : err instanceof Error
            ? err.message
            : "Benchmark run failed"
      );
    } finally {
      setRunning(false);
    }
  }

  const comparisonData = useMemo(
    () => (activeRun ? buildBenchmarkComparisonData(activeRun) : []),
    [activeRun]
  );

  const bufferReductionPct = useMemo(
    () => (activeRun ? getBufferReductionPct(activeRun) : 0),
    [activeRun]
  );

  const activeExplainDoc = useMemo(() => {
    if (!activeRun || explainTab === "sql") return null;
    if (explainTab === "unoptimized") return activeRun.explain_unoptimized;
    if (explainTab === "mv") return activeRun.explain_mv;
    return activeRun.explain_optimized;
  }, [activeRun, explainTab]);

  const flattenedNodes = useMemo(
    () => flattenExplainPlan(activeExplainDoc),
    [activeExplainDoc]
  );

  const allPartitions =
    activeRun?.pruning_proof?.all_partitions?.length
      ? activeRun.pruning_proof.all_partitions
      : DEFAULT_PARTITIONS;
  const scannedSet = new Set(
    activeRun?.pruning_proof?.optimized_scanned_partitions ??
      activeRun?.scanned_partitions ??
      []
  );
  const prunedSet = new Set(activeRun?.pruning_proof?.pruned_partitions ?? []);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            DW Studio · Ch. 5 Physical Optimization
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
            Physical Optimization Benchmark Lab
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Live PostgreSQL 16 <code className="font-mono">EXPLAIN (ANALYZE, BUFFERS)</code>{" "}
            across 3 tiers: Unoptimized Full Scan vs Partitioned + Indexed DW vs{" "}
            <code className="font-mono">mart.mv_*</code> Materialized View.
          </p>
        </div>

        <button
          type="button"
          disabled={running}
          onClick={() => void handleRunBenchmark(selectedScenario)}
          className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {running ? (
            <>
              <RefreshCw className="h-4 w-4 animate-spin" />
              <span>Running EXPLAIN ANALYZE...</span>
            </>
          ) : (
            <>
              <Play className="h-4 w-4" />
              <span>Run Benchmark ({selectedScenario})</span>
            </>
          )}
        </button>
      </div>

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadHistory()}
            className="rounded-md bg-rose-700 px-3 py-1 text-xs font-semibold text-white hover:bg-rose-800"
          >
            Refresh
          </button>
        </div>
      )}

      {/* Scenario Selector (3 Cards) */}
      <section className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {scenarios.map((sc) => {
          const code = sc.scenario_code as ScenarioCode;
          const isSelected = selectedScenario === code;
          return (
            <button
              key={sc.scenario_code}
              type="button"
              onClick={() => setSelectedScenario(code)}
              className={`rounded-xl border bg-white p-4 text-left shadow-xs transition ${
                isSelected
                  ? "border-slate-900 ring-2 ring-slate-900"
                  : "border-slate-200 hover:border-slate-300"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-semibold text-slate-800">
                  {sc.scenario_code}
                </span>
                <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-700">
                  {sc.chapter_ref}
                </span>
              </div>
              <h2 className="mt-2.5 text-sm font-semibold text-slate-900">
                {sc.query_label}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-slate-600">
                {sc.description}
              </p>
              <div className="mt-3 flex items-center gap-1.5 text-[11px] text-emerald-700">
                <Zap className="h-3.5 w-3.5 shrink-0" />
                <span className="truncate font-mono font-medium">
                  {sc.target_mv}
                </span>
              </div>
            </button>
          );
        })}
      </section>

      {/* Active Benchmark Results or Empty CTA */}
      {!activeRun ? (
        <section className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center shadow-xs">
          <Gauge className="mx-auto h-9 w-9 text-slate-400" />
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            {loadingHistory
              ? "Loading persisted benchmark runs..."
              : "No Benchmark Runs Recorded Yet"}
          </h2>
          <p className="mx-auto mt-1 max-w-lg text-sm text-slate-600">
            Run <code className="font-mono font-semibold">BM_SLICE_CHANNEL_CITY</code>{" "}
            to capture live PostgreSQL 16 execution timings, 8KB buffer hits, and{" "}
            <code className="font-mono font-semibold">fact_sales_2025</code> partition
            pruning proof.
          </p>
          {!loadingHistory && (
            <button
              type="button"
              disabled={running}
              onClick={() => void handleRunBenchmark("BM_SLICE_CHANNEL_CITY")}
              className="mt-4 inline-flex items-center gap-2 rounded-lg bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:opacity-60"
            >
              <Play className="h-4 w-4" />
              <span>Run BM_SLICE_CHANNEL_CITY Now</span>
            </button>
          )}
        </section>
      ) : (
        <>
          {/* 4 KPI Cards */}
          <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  MV Speedup Factor
                </span>
                <Zap className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="tabular-nums text-2xl font-bold text-slate-900">
                  {activeRun.speedup_factor.toFixed(1)}x
                </span>
                {activeRun.speedup_factor >= 3.0 && (
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                    NFR-02 ≥ 3.0x
                  </span>
                )}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Unoptimized → {activeRun.target_mv}
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Partition + Index Speedup
                </span>
                <Layers className="h-4 w-4 text-blue-600" />
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="tabular-nums text-2xl font-bold text-slate-900">
                  {activeRun.partition_speedup_factor.toFixed(1)}x
                </span>
                <span className="rounded-full bg-blue-100 px-2 py-0.5 text-[11px] font-semibold text-blue-800">
                  Tier 2 DW
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                Unoptimized → Partitioned & Indexed DW
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  MV Latency
                </span>
                <Gauge className="h-4 w-4 text-emerald-600" />
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="tabular-nums text-2xl font-bold text-slate-900">
                  {activeRun.mv_ms.toFixed(2)} ms
                </span>
                {activeRun.mv_ms < 30 && (
                  <span className="rounded-full bg-emerald-100 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                    NFR-02 &lt; 30ms
                  </span>
                )}
              </div>
              <p className="mt-1 text-xs text-slate-500">
                vs {activeRun.unoptimized_ms.toFixed(1)} ms full scan
              </p>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Buffer Reduction
                </span>
                <HardDrive className="h-4 w-4 text-violet-600" />
              </div>
              <div className="mt-2 flex items-baseline gap-2">
                <span className="tabular-nums text-2xl font-bold text-slate-900">
                  -{bufferReductionPct.toFixed(1)}%
                </span>
                <span className="rounded-full bg-violet-100 px-2 py-0.5 text-[11px] font-semibold text-violet-800">
                  8KB Blocks
                </span>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {formatNumber(comparisonData[0]?.totalBlocks ?? 0)} →{" "}
                {formatNumber(comparisonData[2]?.totalBlocks ?? 0)} blocks
              </p>
            </div>
          </section>

          {/* 2-Column Comparison: 3-Tier Chart + Partition Pruning Proof */}
          <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left: 3-Tier Recharts & Metrics Table */}
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-sm font-semibold text-slate-900">
                    3-Tier Physical Comparison ({activeRun.scenario_code})
                  </h2>
                  <p className="text-xs text-slate-500">{activeRun.query_label}</p>
                </div>

                <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
                  <button
                    type="button"
                    onClick={() => setChartMetric("latency")}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                      chartMetric === "latency"
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    Latency (ms)
                  </button>
                  <button
                    type="button"
                    onClick={() => setChartMetric("buffers")}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                      chartMetric === "buffers"
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    Buffers (8KB Blocks)
                  </button>
                </div>
              </div>

              <div className="mt-4 h-72 w-full min-w-0">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={comparisonData}
                    margin={{ top: 8, right: 16, left: 8, bottom: 8 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis
                      dataKey="shortLabel"
                      tick={{ fontSize: 11, fill: "#475569" }}
                    />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip
                      formatter={(value: unknown) =>
                        chartMetric === "latency"
                          ? `${Number(value ?? 0).toFixed(2)} ms`
                          : `${formatNumber(Number(value ?? 0))} blocks`
                      }
                    />
                    <Bar
                      dataKey={chartMetric === "latency" ? "latencyMs" : "totalBlocks"}
                      name={
                        chartMetric === "latency"
                          ? "Execution Time (ms)"
                          : "Total 8KB Blocks"
                      }
                      radius={[6, 6, 0, 0]}
                    >
                      {comparisonData.map((entry) => (
                        <Cell
                          key={entry.tierKey}
                          fill={TIER_COLORS[entry.tierKey]}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>

              {/* 3-Tier Detail Table */}
              <div className="mt-4 overflow-x-auto rounded-lg border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="px-3 py-2 text-left font-semibold text-slate-700">
                        Tier
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Execution Time
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Shared Hit
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Shared Read
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Total Blocks
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {comparisonData.map((tier) => (
                      <tr key={tier.tierKey}>
                        <td className="px-3 py-2 font-medium text-slate-900">
                          <span className="inline-flex items-center gap-2">
                            <span
                              className="h-2.5 w-2.5 rounded-full"
                              style={{ backgroundColor: TIER_COLORS[tier.tierKey] }}
                            />
                            {tier.label}
                          </span>
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right font-semibold text-slate-900">
                          {tier.latencyMs.toFixed(2)} ms
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right text-slate-700">
                          {formatNumber(tier.sharedHit)}
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right text-slate-700">
                          {formatNumber(tier.sharedRead)}
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right font-semibold text-slate-900">
                          {formatNumber(tier.totalBlocks)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Right: Partition Pruning Proof Panel */}
            <div className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
              <div className="space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Database className="h-4 w-4 text-blue-600" />
                    <h2 className="text-sm font-semibold text-slate-900">
                      Partition Pruning Proof
                    </h2>
                  </div>
                  {activeRun.pruning_proof?.pruning_verified ? (
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                      <ShieldCheck className="h-3.5 w-3.5" />
                      Partition Pruning Verified
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                      Full Scan
                    </span>
                  )}
                </div>

                <div className="space-y-2">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    dw.fact_sales Partitions (RANGE order_date_key)
                  </span>
                  <div className="grid grid-cols-1 gap-2">
                    {allPartitions.map((part) => {
                      const isScanned = scannedSet.has(part);
                      const isPruned = prunedSet.has(part) && !isScanned;
                      return (
                        <div
                          key={part}
                          className={`flex items-center justify-between rounded-lg border px-3 py-2 text-xs ${
                            isScanned
                              ? "border-emerald-300 bg-emerald-50 font-semibold text-emerald-950"
                              : isPruned
                                ? "border-slate-200 bg-slate-50 text-slate-400"
                                : "border-slate-200 bg-white text-slate-700"
                          }`}
                        >
                          <span
                            className={`font-mono ${isPruned ? "line-through" : ""}`}
                          >
                            {part}
                          </span>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                              isScanned
                                ? "bg-emerald-600 text-white"
                                : "bg-slate-200 text-slate-600"
                            }`}
                          >
                            {isScanned ? "SCANNED" : "PRUNED"}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </div>

                <div className="space-y-2 border-t border-slate-100 pt-3 text-xs">
                  <div>
                    <span className="font-semibold text-slate-700">Scan Types: </span>
                    <span className="text-slate-600">
                      {activeRun.pruning_proof?.optimized_scan_types?.length
                        ? activeRun.pruning_proof.optimized_scan_types.join(", ")
                        : "—"}
                    </span>
                  </div>
                  <div>
                    <span className="font-semibold text-slate-700">
                      Indexes Used:{" "}
                    </span>
                    <span className="font-mono text-blue-700">
                      {activeRun.pruning_proof?.optimized_indexes_used?.length
                        ? activeRun.pruning_proof.optimized_indexes_used.join(", ")
                        : "None"}
                    </span>
                  </div>
                </div>
              </div>

              <div className="mt-4 rounded-lg border border-blue-100 bg-blue-50/70 px-3 py-2.5 text-xs text-blue-900">
                <div className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-blue-700" />
                  <span>{activeRun.pruning_proof?.summary ?? "—"}</span>
                </div>
              </div>
            </div>
          </section>

          {/* EXPLAIN (ANALYZE, BUFFERS) Plan Tree & SQL Inspector */}
          <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Code2 className="h-4 w-4 text-slate-600" />
                <h2 className="text-sm font-semibold text-slate-900">
                  EXPLAIN (ANALYZE, BUFFERS) Plan Tree & SQL Inspector
                </h2>
              </div>

              {explainTab !== "sql" && (
                <button
                  type="button"
                  onClick={() => setShowRawExplain((prev) => !prev)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  {showRawExplain ? "Show Plan Tree" : "Show Raw EXPLAIN JSON"}
                </button>
              )}
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {(
                [
                  {
                    id: "optimized",
                    label: "Tier 2: Partitioned+Indexed Plan",
                  },
                  { id: "unoptimized", label: "Tier 1: Unoptimized Plan" },
                  { id: "mv", label: "Tier 3: Materialized View Plan" },
                  { id: "sql", label: "DW vs MV SQL" },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setExplainTab(tab.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                    explainTab === tab.id
                      ? "bg-slate-900 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {explainTab === "sql" ? (
              <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div>
                  <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-indigo-700">
                    DW Query SQL (dw.fact_sales)
                  </h3>
                  <pre className="max-h-80 overflow-x-auto rounded-lg bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">
                    <code>{activeRun.dw_sql}</code>
                  </pre>
                </div>
                <div>
                  <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-emerald-700">
                    Materialized View SQL ({activeRun.target_mv})
                  </h3>
                  <pre className="max-h-80 overflow-x-auto rounded-lg bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">
                    <code>{activeRun.mv_sql}</code>
                  </pre>
                </div>
              </div>
            ) : showRawExplain ? (
              <pre className="mt-4 max-h-96 overflow-x-auto rounded-lg bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">
                <code>{JSON.stringify(activeExplainDoc, null, 2)}</code>
              </pre>
            ) : (
              <div className="mt-4 overflow-x-auto rounded-lg border border-slate-200">
                <table className="min-w-full divide-y divide-slate-200 text-xs">
                  <thead className="bg-slate-50">
                    <tr>
                      <th className="px-3 py-2 text-left font-semibold text-slate-700">
                        Plan Node
                      </th>
                      <th className="px-3 py-2 text-left font-semibold text-slate-700">
                        Relation / Index
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Actual Time (ms)
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Rows
                      </th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-700">
                        Shared Hit / Read
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 bg-white">
                    {flattenedNodes.length === 0 ? (
                      <tr>
                        <td
                          colSpan={5}
                          className="px-3 py-4 text-center text-slate-500"
                        >
                          No plan nodes found in EXPLAIN JSON.
                        </td>
                      </tr>
                    ) : (
                      flattenedNodes.map((node) => (
                        <tr
                          key={node.id}
                          className={
                            node.isPartitionScan
                              ? "bg-emerald-50/70"
                              : node.isIndexScan
                                ? "bg-blue-50/70"
                                : "hover:bg-slate-50"
                          }
                        >
                          <td className="px-3 py-2 font-medium text-slate-900">
                            <span
                              style={{ paddingLeft: `${node.depth * 18}px` }}
                              className="inline-flex items-center gap-1.5"
                            >
                              {node.depth > 0 && (
                                <span className="text-slate-400">└─</span>
                              )}
                              <span>{node.nodeType}</span>
                            </span>
                            {node.filterExpr && (
                              <div
                                style={{ paddingLeft: `${node.depth * 18}px` }}
                                className="mt-0.5 truncate font-mono text-[10px] text-slate-500"
                                title={node.filterExpr}
                              >
                                {node.filterExpr}
                              </div>
                            )}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-700">
                            {node.relationName && (
                              <span
                                className={
                                  node.isPartitionScan
                                    ? "rounded bg-emerald-100 px-1.5 py-0.5 font-semibold text-emerald-900"
                                    : ""
                                }
                              >
                                {node.relationName}
                              </span>
                            )}
                            {node.indexName && (
                              <span className="ml-1 rounded bg-blue-100 px-1.5 py-0.5 font-semibold text-blue-900">
                                {node.indexName}
                              </span>
                            )}
                            {!node.relationName && !node.indexName && "—"}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-slate-900">
                            {node.actualTotalTimeMs !== null
                              ? node.actualTotalTimeMs.toFixed(2)
                              : "—"}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-slate-700">
                            {node.actualRows !== null
                              ? formatNumber(node.actualRows)
                              : "—"}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-slate-700">
                            {formatNumber(node.sharedHitBlocks)} /{" "}
                            {formatNumber(node.sharedReadBlocks)}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}

      {/* Persisted Benchmark History Table */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between pb-3">
          <div className="flex items-center gap-2">
            <History className="h-4 w-4 text-slate-600" />
            <h2 className="text-sm font-semibold text-slate-900">
              Persisted Benchmark History (meta.benchmark_runs)
            </h2>
          </div>
          <span className="tabular-nums rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-600">
            {runs.length} runs
          </span>
        </div>

        {runs.length === 0 ? (
          <p className="text-xs text-slate-500">
            No historical benchmark runs recorded yet.
          </p>
        ) : (
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <table className="min-w-full divide-y divide-slate-200 text-xs">
              <thead className="bg-slate-50">
                <tr>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">
                    Run #
                  </th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">
                    Scenario
                  </th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-700">
                    Tier 1 (ms)
                  </th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-700">
                    Tier 2 (ms)
                  </th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-700">
                    Tier 3 MV (ms)
                  </th>
                  <th className="px-3 py-2 text-right font-semibold text-slate-700">
                    Speedup
                  </th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">
                    Scanned Partitions
                  </th>
                  <th className="px-3 py-2 text-left font-semibold text-slate-700">
                    Created At
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {runs.map((run) => {
                  const selected = activeRun?.benchmark_id === run.benchmark_id;
                  return (
                    <tr
                      key={run.benchmark_id}
                      onClick={() => {
                        setActiveRun(run);
                        setSelectedScenario(run.scenario_code as ScenarioCode);
                      }}
                      className={`cursor-pointer transition ${
                        selected
                          ? "bg-blue-50/80 font-medium"
                          : "hover:bg-slate-50"
                      }`}
                    >
                      <td className="tabular-nums whitespace-nowrap px-3 py-2 font-mono text-slate-900">
                        #{run.benchmark_id}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-800">
                        {run.scenario_code}
                      </td>
                      <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-rose-700">
                        {run.unoptimized_ms.toFixed(1)}
                      </td>
                      <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-blue-700">
                        {run.indexed_partitioned_ms.toFixed(1)}
                      </td>
                      <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right font-semibold text-emerald-700">
                        {run.mv_ms.toFixed(2)}
                      </td>
                      <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right font-semibold text-slate-900">
                        {run.speedup_factor.toFixed(1)}x
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-600">
                        {run.scanned_partitions.join(", ") || "—"}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2 text-slate-600">
                        {formatTimestamp(run.created_at)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
