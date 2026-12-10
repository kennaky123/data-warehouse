"use client";

import { useEffect, useMemo, useState } from "react";
import { BarChart3, Info, TrendingUp } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  buildOlapChartData,
  formatOlapCellValue,
  OLAP_MEASURES,
  type WindowFn,
} from "@/lib/olap";
import type { OlapQueryResponse } from "@/lib/types";

interface OlapChartProps {
  response: OlapQueryResponse | null;
  rowDims: string[];
  colDims: string[];
  measures: string[];
  windowFn: WindowFn;
}

const SERIES_COLORS = [
  "#0f172a",
  "#2563eb",
  "#059669",
  "#d97706",
  "#7c3aed",
  "#db2777",
];

function formatCompactAxis(value: number, unit: string): string {
  if (!Number.isFinite(value)) return "0";
  if (unit === "percent") {
    return `${(value * 100).toFixed(0)}%`;
  }
  if (unit === "ratio") {
    return `${value.toFixed(1)}x`;
  }
  const abs = Math.abs(value);
  if (abs >= 1_000_000_000) return `${(value / 1_000_000_000).toFixed(1)}B`;
  if (abs >= 1_000_000) return `${(value / 1_000_000).toFixed(0)}M`;
  if (abs >= 1_000) return `${(value / 1_000).toFixed(0)}K`;
  return String(Math.round(value));
}

export function OlapChart({
  response,
  rowDims,
  colDims,
  measures,
  windowFn,
}: OlapChartProps) {
  const dataset = useMemo(() => {
    if (!response) {
      return null;
    }
    return buildOlapChartData(response, rowDims, colDims, measures, windowFn);
  }, [response, rowDims, colDims, measures, windowFn]);

  const [chartType, setChartType] = useState<"bar" | "line">(
    dataset?.preferredChart ?? "bar"
  );

  useEffect(() => {
    if (dataset) {
      setChartType(dataset.preferredChart);
    }
  }, [dataset?.preferredChart]);

  const primaryMeasureUnit =
    OLAP_MEASURES.find((m) => m.key === measures[0])?.unit ?? "vnd";

  if (!response || !dataset || dataset.data.length === 0 || dataset.seriesKeys.length === 0) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold text-slate-900">OLAP Visualization</h3>
        </div>
        <div className="mt-4 flex h-56 flex-col items-center justify-center rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 text-center">
          <BarChart3 className="h-7 w-7 text-slate-400" />
          <p className="mt-2 text-sm font-medium text-slate-700">
            Empty Slice (NON EMPTY)
          </p>
          <p className="mt-1 max-w-md text-xs text-slate-500">
            No detail rows matched the current Slice/Dice selection to plot on the chart.
          </p>
        </div>
      </section>
    );
  }

  const leftSeries = dataset.seriesKeys.find((s) => s.yAxisId === "left");
  const rightSeries = dataset.seriesKeys.find((s) => s.yAxisId === "right");
  const chartData = dataset.data.slice(0, 40);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="text-sm font-semibold text-slate-900">
            OLAP Visualization
          </h3>
          {dataset.excludedSubtotalCount > 0 && (
            <p className="mt-0.5 inline-flex items-center gap-1 text-xs text-amber-700">
              <Info className="h-3.5 w-3.5" />
              Đã ẩn {dataset.excludedSubtotalCount} dòng Subtotal/Grand Total để giữ tỷ lệ biểu đồ
            </p>
          )}
        </div>

        <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
          <button
            type="button"
            onClick={() => setChartType("bar")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition ${
              chartType === "bar"
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <BarChart3 className="h-3.5 w-3.5" />
            <span>Bar</span>
          </button>
          <button
            type="button"
            onClick={() => setChartType("line")}
            className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition ${
              chartType === "line"
                ? "bg-white text-slate-900 shadow-xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            <TrendingUp className="h-3.5 w-3.5" />
            <span>Line</span>
          </button>
        </div>
      </div>

      <div className="mt-4 h-80 w-full min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          {chartType === "line" ? (
            <LineChart data={chartData} margin={{ top: 8, right: 16, left: 8, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 11, fill: "#475569" }}
                interval="preserveStartEnd"
                angle={chartData.length > 8 ? -20 : 0}
                textAnchor={chartData.length > 8 ? "end" : "middle"}
                height={chartData.length > 8 ? 50 : 30}
              />
              <YAxis
                yAxisId="left"
                tick={{ fontSize: 11, fill: "#475569" }}
                tickFormatter={(v: number) =>
                  formatCompactAxis(v, leftSeries?.unit ?? "vnd")
                }
              />
              {rightSeries && (
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  tick={{ fontSize: 11, fill: "#475569" }}
                  tickFormatter={(v: number) => formatCompactAxis(v, rightSeries.unit)}
                />
              )}
              <Tooltip
                formatter={(value: unknown, name: unknown) => {
                  const key = String(name ?? "");
                  const match = dataset.seriesKeys.find(
                    (s) => s.label === key || s.key === key
                  );
                  return [
                    formatOlapCellValue(
                      match?.key ?? key,
                      value,
                      primaryMeasureUnit
                    ),
                    match?.label ?? key,
                  ];
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              {dataset.seriesKeys.map((series, idx) => (
                <Line
                  key={series.key}
                  yAxisId={series.yAxisId}
                  type="monotone"
                  dataKey={series.key}
                  name={series.label}
                  stroke={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  strokeWidth={2}
                  dot={{ r: 3 }}
                  activeDot={{ r: 5 }}
                />
              ))}
            </LineChart>
          ) : (
            <BarChart data={chartData} margin={{ top: 8, right: 16, left: 8, bottom: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
              <XAxis
                dataKey="label"
                tick={{ fontSize: 11, fill: "#475569" }}
                interval="preserveStartEnd"
                angle={chartData.length > 8 ? -20 : 0}
                textAnchor={chartData.length > 8 ? "end" : "middle"}
                height={chartData.length > 8 ? 50 : 30}
              />
              <YAxis
                yAxisId="left"
                tick={{ fontSize: 11, fill: "#475569" }}
                tickFormatter={(v: number) =>
                  formatCompactAxis(v, leftSeries?.unit ?? "vnd")
                }
              />
              {rightSeries && (
                <YAxis
                  yAxisId="right"
                  orientation="right"
                  tick={{ fontSize: 11, fill: "#475569" }}
                  tickFormatter={(v: number) => formatCompactAxis(v, rightSeries.unit)}
                />
              )}
              <Tooltip
                formatter={(value: unknown, name: unknown) => {
                  const key = String(name ?? "");
                  const match = dataset.seriesKeys.find(
                    (s) => s.label === key || s.key === key
                  );
                  return [
                    formatOlapCellValue(
                      match?.key ?? key,
                      value,
                      primaryMeasureUnit
                    ),
                    match?.label ?? key,
                  ];
                }}
              />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              {dataset.seriesKeys.map((series, idx) => (
                <Bar
                  key={series.key}
                  yAxisId={series.yAxisId}
                  dataKey={series.key}
                  name={series.label}
                  fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                  radius={[4, 4, 0, 0]}
                />
              ))}
            </BarChart>
          )}
        </ResponsiveContainer>
      </div>
    </section>
  );
}
