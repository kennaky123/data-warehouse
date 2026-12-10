"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  BarChart3,
  Boxes,
  Database,
  Gauge,
  GitBranch,
  Layers,
  RefreshCw,
  TrendingUp,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { getEtlRuns, getHealth, runOlapQuery } from "@/lib/api";
import { formatCurrency, formatNumber, formatPercent, formatTimestamp } from "@/lib/format";
import { extractOverviewKpis } from "@/lib/studio";
import type {
  EtlRunSummary,
  HealthResponse,
  OlapQueryResponse,
} from "@/lib/types";

interface YearlyChartRow {
  year: string;
  net_sales_vnd: number;
  gross_profit_vnd: number;
  line_count: number;
}

interface CategoryShareRow {
  category_name: string;
  net_sales_vnd: number;
  gross_profit_vnd: number;
  sharePct: number;
}

function formatCompactVnd(value: number): string {
  if (!Number.isFinite(value)) return "0";
  const abs = Math.abs(value);
  if (abs >= 1_000_000_000) {
    return `${(value / 1_000_000_000).toFixed(1)}B`;
  }
  if (abs >= 1_000_000) {
    return `${(value / 1_000_000).toFixed(0)}M`;
  }
  return formatNumber(value);
}

function runStatusBadgeClass(status: string): string {
  switch (status) {
    case "SUCCESS":
      return "bg-emerald-100 text-emerald-800";
    case "PARTIAL_ERROR":
      return "bg-amber-100 text-amber-800";
    case "FAILED":
      return "bg-rose-100 text-rose-800";
    case "RUNNING":
      return "bg-blue-100 text-blue-800";
    default:
      return "bg-slate-100 text-slate-700";
  }
}

export default function StudioOverviewPage() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [salesKpiRes, setSalesKpiRes] = useState<OlapQueryResponse | null>(null);
  const [invKpiRes, setInvKpiRes] = useState<OlapQueryResponse | null>(null);
  const [yearlyRes, setYearlyRes] = useState<OlapQueryResponse | null>(null);
  const [categoryRes, setCategoryRes] = useState<OlapQueryResponse | null>(null);
  const [latestRun, setLatestRun] = useState<EtlRunSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [warnings, setWarnings] = useState<string[]>([]);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    const results = await Promise.allSettled([
      getHealth(),
      runOlapQuery({
        cube: "sales",
        rows: [],
        columns: [],
        measures: [
          "net_sales_vnd",
          "gross_profit_vnd",
          "line_count",
          "gross_margin_pct",
        ],
      }),
      runOlapQuery({
        cube: "inventory",
        rows: [],
        columns: [],
        measures: ["ending_stock_qty", "ending_stock_value_vnd"],
      }),
      runOlapQuery({
        cube: "sales",
        rows: ["calendar_year"],
        columns: [],
        measures: ["net_sales_vnd", "gross_profit_vnd", "line_count"],
      }),
      runOlapQuery({
        cube: "sales",
        rows: ["category_name"],
        columns: [],
        measures: ["net_sales_vnd", "gross_profit_vnd"],
      }),
      getEtlRuns({ limit: 1 }),
    ]);

    const nextWarnings: string[] = [];
    const labels = [
      "Health",
      "Sales KPI",
      "Inventory KPI",
      "Yearly Trend",
      "Category Mix",
      "Latest ETL Run",
    ];

    if (results[0].status === "fulfilled") {
      setHealth(results[0].value);
    } else {
      nextWarnings.push(`${labels[0]}: ${results[0].reason?.message ?? "Failed"}`);
    }

    if (results[1].status === "fulfilled") {
      setSalesKpiRes(results[1].value);
    } else {
      nextWarnings.push(`${labels[1]}: ${results[1].reason?.message ?? "Failed"}`);
    }

    if (results[2].status === "fulfilled") {
      setInvKpiRes(results[2].value);
    } else {
      nextWarnings.push(`${labels[2]}: ${results[2].reason?.message ?? "Failed"}`);
    }

    if (results[3].status === "fulfilled") {
      setYearlyRes(results[3].value);
    } else {
      nextWarnings.push(`${labels[3]}: ${results[3].reason?.message ?? "Failed"}`);
    }

    if (results[4].status === "fulfilled") {
      setCategoryRes(results[4].value);
    } else {
      nextWarnings.push(`${labels[4]}: ${results[4].reason?.message ?? "Failed"}`);
    }

    if (results[5].status === "fulfilled") {
      setLatestRun(results[5].value.runs[0] ?? null);
    } else {
      nextWarnings.push(`${labels[5]}: ${results[5].reason?.message ?? "Failed"}`);
    }

    setWarnings(nextWarnings);
    setLoading(false);
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  const kpis = useMemo(
    () => extractOverviewKpis(salesKpiRes, invKpiRes, health),
    [salesKpiRes, invKpiRes, health]
  );

  const yearlyData = useMemo<YearlyChartRow[]>(() => {
    const rows = yearlyRes?.rows ?? [];
    return rows
      .map((row) => ({
        year: String(row.calendar_year ?? ""),
        net_sales_vnd: Number(row.net_sales_vnd ?? 0) || 0,
        gross_profit_vnd: Number(row.gross_profit_vnd ?? 0) || 0,
        line_count: Number(row.line_count ?? 0) || 0,
      }))
      .filter((row) => row.year !== "")
      .sort((a, b) => Number(a.year) - Number(b.year));
  }, [yearlyRes]);

  const categoryRows = useMemo<CategoryShareRow[]>(() => {
    const rows = categoryRes?.rows ?? [];
    const parsed = rows
      .map((row) => ({
        category_name: String(row.category_name ?? "Unknown"),
        net_sales_vnd: Number(row.net_sales_vnd ?? 0) || 0,
        gross_profit_vnd: Number(row.gross_profit_vnd ?? 0) || 0,
      }))
      .sort((a, b) => b.net_sales_vnd - a.net_sales_vnd);
    const total = parsed.reduce((acc, item) => acc + item.net_sales_vnd, 0);
    return parsed.map((item) => ({
      ...item,
      sharePct: total > 0 ? (item.net_sales_vnd / total) * 100 : 0,
    }));
  }, [categoryRes]);

  const quickLinks = [
    {
      href: "/studio/etl",
      title: "BPMN ETL Monitor",
      chapter: "Ch. 3 & Ch. 6",
      description:
        "Trigger Incremental/Full runs, inspect 4 BPMN lanes, SCD Type 2 version diffs, and Error Quarantine.",
      icon: GitBranch,
      accent: "text-blue-600 bg-blue-50",
    },
    {
      href: "/studio/olap",
      title: "Interactive OLAP & MDX",
      chapter: "Ch. 1, 3 & 4",
      description:
        "Slice & dice facts, toggle Calendar vs Fiscal hierarchies, ROLLUP/CUBE/WINDOW & equivalent MDX.",
      icon: BarChart3,
      accent: "text-indigo-600 bg-indigo-50",
    },
    {
      href: "/studio/benchmark",
      title: "Physical Benchmark Lab",
      chapter: "Ch. 5",
      description:
        "Compare Unoptimized DW vs Partition Pruning + BRIN/B-tree vs Materialized View EXPLAIN ANALYZE.",
      icon: Gauge,
      accent: "text-emerald-600 bg-emerald-50",
    },
    {
      href: "/studio/schema",
      title: "Starflake Schema Explorer",
      chapter: "Ch. 2 & 3",
      description:
        "Inspect Fact Constellation links, Enterprise Bus Matrix, 6 hierarchy types & Measure additivity.",
      icon: Database,
      accent: "text-amber-600 bg-amber-50",
    },
  ];

  return (
    <div className="space-y-6">
      <header className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:flex-row sm:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <span className="rounded-md bg-slate-900 px-2 py-0.5 text-xs font-semibold text-white">
              DW Studio
            </span>
            <span className="text-xs font-medium text-slate-500">
              Executive Overview
            </span>
            {kpis.salesSourceLayer && (
              <span className="tabular-nums rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                {kpis.salesSourceLayer === "mart"
                  ? "mart.mv_*"
                  : "dw.fact_sales"}{" "}
                ·{" "}
                {kpis.salesExecutionMs !== null
                  ? `${kpis.salesExecutionMs.toFixed(1)} ms`
                  : "live"}
              </span>
            )}
          </div>
          <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
            TechRetail Data Warehouse Overview
          </h1>
          <p className="mt-0.5 text-sm text-slate-600">
            Live executive metrics served directly from PostgreSQL{" "}
            <code className="font-mono text-xs text-slate-800">mart.*</code>{" "}
            materialized views and{" "}
            <code className="font-mono text-xs text-slate-800">dw.*</code>{" "}
            constellation facts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {health && (
            <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700">
              <span
                className={`h-2 w-2 rounded-full ${
                  health.oltp_ok && health.dw_ok
                    ? "bg-emerald-500"
                    : "bg-amber-500"
                }`}
              />
              <span>
                OLTP {health.oltp_ok ? "OK" : "Down"} · DW{" "}
                {health.dw_ok ? "OK" : "Down"}
              </span>
            </div>
          )}
          <button
            type="button"
            onClick={() => void loadOverview()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            />
            <span>Refresh</span>
          </button>
        </div>
      </header>

      {warnings.length > 0 && (
        <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">
              Một số truy vấn chưa thể tải đầy đủ (hiển thị phần dữ liệu sẵn
              có):
            </p>
            <ul className="mt-1 list-disc pl-4">
              {warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </div>
        </div>
      )}

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Net Sales (VND)
            </span>
            <TrendingUp className="h-4 w-4 text-blue-600" />
          </div>
          <div className="tabular-nums mt-2 text-2xl font-bold text-slate-900">
            {formatCurrency(kpis.netSalesVnd)}
          </div>
          <div className="tabular-nums mt-2 flex items-center justify-between text-xs text-slate-500">
            <span>
              Source:{" "}
              <strong className="text-slate-700">
                {kpis.salesSourceLayer ?? "—"}
              </strong>
            </span>
            <span>
              {kpis.salesExecutionMs !== null
                ? `${kpis.salesExecutionMs.toFixed(1)} ms`
                : "—"}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Gross Profit (VND)
            </span>
            <Layers className="h-4 w-4 text-emerald-600" />
          </div>
          <div className="tabular-nums mt-2 text-2xl font-bold text-slate-900">
            {formatCurrency(kpis.grossProfitVnd)}
          </div>
          <div className="tabular-nums mt-2 flex items-center justify-between text-xs text-slate-500">
            <span>Gross Margin %</span>
            <span className="rounded bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-700">
              {formatPercent(kpis.grossMarginPct)}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Order Lines / Facts
            </span>
            <Database className="h-4 w-4 text-indigo-600" />
          </div>
          <div className="tabular-nums mt-2 text-2xl font-bold text-slate-900">
            {formatNumber(kpis.lineCount)}
          </div>
          <div className="tabular-nums mt-2 flex items-center justify-between text-xs text-slate-500">
            <span>fact_sales_count (Health)</span>
            <span className="font-semibold text-slate-700">
              {formatNumber(kpis.factSalesCount)}
            </span>
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Ending Stock (Semi-Additive)
            </span>
            <Boxes className="h-4 w-4 text-amber-600" />
          </div>
          <div className="tabular-nums mt-2 text-2xl font-bold text-slate-900">
            {formatNumber(kpis.endingStockQty)}{" "}
            <span className="text-sm font-medium text-slate-500">units</span>
          </div>
          <div className="tabular-nums mt-2 space-y-0.5 text-xs text-slate-500">
            <div className="flex items-center justify-between">
              <span>Stock Value</span>
              <span className="font-semibold text-slate-700">
                {formatCurrency(kpis.endingStockValueVnd)}
              </span>
            </div>
            <div className="flex items-center justify-between text-[11px] text-amber-700">
              <span>MAX(snapshot_date_key)</span>
              <span>
                {kpis.inventoryExecutionMs !== null
                  ? `${kpis.inventoryExecutionMs.toFixed(1)} ms`
                  : "—"}
              </span>
            </div>
          </div>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                Net Sales vs Gross Profit by Calendar Year
              </h2>
              <p className="text-xs text-slate-500">
                Served via{" "}
                <code className="font-mono text-slate-700">
                  {yearlyRes?.source_layer ?? "mart"}
                </code>{" "}
                {yearlyRes
                  ? `(${yearlyRes.execution_ms.toFixed(1)} ms)`
                  : ""}
              </p>
            </div>
            <Link
              href="/studio/olap"
              className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
            >
              <span>Open in OLAP Studio</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          {yearlyData.length === 0 ? (
            <div className="flex h-72 items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50 text-sm text-slate-500">
              {loading
                ? "Loading yearly sales trend..."
                : "No yearly sales data available yet."}
            </div>
          ) : (
            <div className="h-72 w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={yearlyData}
                  margin={{ top: 8, right: 16, left: 8, bottom: 4 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis
                    dataKey="year"
                    tick={{ fontSize: 12, fill: "#475569" }}
                  />
                  <YAxis
                    tickFormatter={(val: number) => formatCompactVnd(val)}
                    tick={{ fontSize: 12, fill: "#475569" }}
                    width={64}
                  />
                  <Tooltip
                    formatter={(value: unknown, name: unknown) => [
                      formatCurrency(Number(value ?? 0)),
                      name === "net_sales_vnd" ? "Net Sales" : "Gross Profit",
                    ]}
                    labelFormatter={(label) => `Year ${String(label)}`}
                    contentStyle={{
                      borderRadius: "0.5rem",
                      borderColor: "#cbd5e1",
                      fontSize: "12px",
                    }}
                  />
                  <Legend
                    formatter={(value) =>
                      value === "net_sales_vnd"
                        ? "Net Sales (VND)"
                        : "Gross Profit (VND)"
                    }
                  />
                  <Bar
                    dataKey="net_sales_vnd"
                    fill="#2563eb"
                    radius={[4, 4, 0, 0]}
                  />
                  <Bar
                    dataKey="gross_profit_vnd"
                    fill="#10b981"
                    radius={[4, 4, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="flex flex-col gap-5 lg:col-span-1">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">
                Revenue Mix by Category
              </h2>
              <span className="tabular-nums text-[11px] text-slate-500">
                {categoryRes
                  ? `${categoryRes.source_layer} · ${categoryRes.execution_ms.toFixed(1)} ms`
                  : ""}
              </span>
            </div>

            {categoryRows.length === 0 ? (
              <p className="text-xs text-slate-500">
                {loading
                  ? "Loading categories..."
                  : "No category breakdown available."}
              </p>
            ) : (
              <div className="space-y-3">
                {categoryRows.map((cat) => (
                  <div key={cat.category_name} className="space-y-1">
                    <div className="tabular-nums flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-800">
                        {cat.category_name}
                      </span>
                      <span className="text-slate-600">
                        {formatCurrency(cat.net_sales_vnd)} (
                        {cat.sharePct.toFixed(1)}%)
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-blue-600"
                        style={{
                          width: `${Math.min(100, Math.max(2, cat.sharePct))}%`,
                        }}
                      />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-semibold text-slate-900">
                Latest ETL Run
              </h2>
              <Link
                href="/studio/etl"
                className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                <span>Monitor</span>
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>

            {latestRun ? (
              <div className="tabular-nums mt-3 space-y-2 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-slate-900">
                    Run #{latestRun.run_id} · {latestRun.run_mode}
                  </span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${runStatusBadgeClass(
                      latestRun.status
                    )}`}
                  >
                    {latestRun.status}
                  </span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Finished</span>
                  <span>{formatTimestamp(latestRun.finished_at)}</span>
                </div>
                <div className="flex justify-between text-slate-600">
                  <span>Rows Loaded / Rejected</span>
                  <span>
                    <strong className="text-emerald-700">
                      {formatNumber(latestRun.rows_loaded)}
                    </strong>{" "}
                    /{" "}
                    <strong
                      className={
                        latestRun.rows_rejected > 0
                          ? "text-amber-700"
                          : "text-slate-700"
                      }
                    >
                      {formatNumber(latestRun.rows_rejected)}
                    </strong>
                  </span>
                </div>
              </div>
            ) : (
              <p className="mt-3 text-xs text-slate-500">
                No ETL runs logged yet. Trigger an Incremental or Full run in{" "}
                <Link
                  href="/studio/etl"
                  className="font-semibold text-blue-600 underline"
                >
                  ETL Monitor
                </Link>
                .
              </p>
            )}
          </div>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {quickLinks.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className="group flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-blue-300 hover:shadow-sm"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span
                    className={`inline-flex rounded-lg p-2 ${item.accent}`}
                  >
                    <Icon className="h-4 w-4" />
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-600">
                    {item.chapter}
                  </span>
                </div>
                <h3 className="mt-3 text-sm font-semibold text-slate-900 group-hover:text-blue-700">
                  {item.title}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-slate-600">
                  {item.description}
                </p>
              </div>
              <div className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-blue-600">
                <span>Explore</span>
                <ArrowRight className="h-3.5 w-3.5 transition-transform group-hover:translate-x-0.5" />
              </div>
            </Link>
          );
        })}
      </section>
    </div>
  );
}
