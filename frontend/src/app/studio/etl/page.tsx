"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  Clock,
  GitBranch,
  History,
  Play,
  RefreshCw,
  RotateCcw,
  Search,
  ShieldAlert,
} from "lucide-react";
import { BpmnPipelineView } from "@/components/BpmnPipelineView";
import {
  ApiError,
  getEtlRuns,
  getScdHistory,
  triggerEtlRun,
} from "@/lib/api";
import { formatCurrency, formatNumber, formatTimestamp } from "@/lib/format";
import {
  computeScdVersionDiffRows,
  filterEtlErrorsByScope,
  getRunErrorSummaryNotice,
  isOpenEndedTimestamp,
} from "@/lib/studio";
import type {
  EtlErrorLogItem,
  EtlRunSummary,
  EtlStepLogItem,
  EtlWatermarkItem,
  ScdHistoryResponse,
} from "@/lib/types";

type ActiveTab = "scd" | "errors";
type ErrorScope = "selected" | "all";

function runStatusBadgeClass(status: string): string {
  switch (status) {
    case "SUCCESS":
      return "bg-emerald-100 text-emerald-800 border-emerald-200";
    case "PARTIAL_ERROR":
      return "bg-amber-100 text-amber-800 border-amber-200";
    case "FAILED":
      return "bg-rose-100 text-rose-800 border-rose-200";
    case "RUNNING":
      return "bg-blue-100 text-blue-800 border-blue-200";
    default:
      return "bg-slate-100 text-slate-700 border-slate-200";
  }
}

function formatAttributeValue(field: string, value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  if (
    typeof value === "number" &&
    (field === "list_price_vnd" || field === "unit_cost_vnd")
  ) {
    return formatCurrency(value);
  }
  return String(value);
}

export default function StudioEtlPage() {
  const [runs, setRuns] = useState<EtlRunSummary[]>([]);
  const [selectedRunId, setSelectedRunId] = useState<number | null>(null);
  const [latestSteps, setLatestSteps] = useState<EtlStepLogItem[]>([]);
  const [errors, setErrors] = useState<EtlErrorLogItem[]>([]);
  const [watermarks, setWatermarks] = useState<EtlWatermarkItem[]>([]);

  const [loadingRuns, setLoadingRuns] = useState(true);
  const [runningMode, setRunningMode] = useState<"INCREMENTAL" | "FULL" | null>(
    null
  );
  const [runsBanner, setRunsBanner] = useState<{
    kind: "success" | "warning" | "error";
    text: string;
  } | null>(null);

  const [activeTab, setActiveTab] = useState<ActiveTab>("scd");
  const [errorScope, setErrorScope] = useState<ErrorScope>("selected");
  const [expandedErrors, setExpandedErrors] = useState<Record<number, boolean>>(
    {}
  );

  // SCD2 Version Diff state
  const [scdEntity, setScdEntity] = useState<"customer" | "product">(
    "customer"
  );
  const [scdIdInput, setScdIdInput] = useState("1");
  const [activeScdId, setActiveScdId] = useState(1);
  const [scdHistory, setScdHistory] = useState<ScdHistoryResponse | null>(null);
  const [scdLoading, setScdLoading] = useState(true);
  const [scdError, setScdError] = useState<string | null>(null);
  const [targetVersionNum, setTargetVersionNum] = useState<number | undefined>(
    undefined
  );

  const loadRunsData = useCallback(
    async (opts?: { runId?: number | null; scope?: ErrorScope }) => {
      setLoadingRuns(true);
      const effectiveScope = opts?.scope ?? errorScope;
      try {
        const targetRunId =
          opts?.runId !== undefined ? opts.runId : selectedRunId;
        const mainRes = await getEtlRuns({
          limit: 20,
          run_id: targetRunId ?? undefined,
        });
        setRuns(mainRes.runs);
        setSelectedRunId(mainRes.selected_run_id);
        setLatestSteps(mainRes.latest_steps);
        setWatermarks(mainRes.watermarks);

        if (effectiveScope === "all" && mainRes.selected_run_id !== null) {
          const allRes = await getEtlRuns({ limit: 20 });
          setErrors(filterEtlErrorsByScope(allRes.errors, mainRes.selected_run_id, "all"));
        } else {
          setErrors(
            filterEtlErrorsByScope(
              mainRes.errors,
              mainRes.selected_run_id,
              effectiveScope
            )
          );
        }
      } catch (err) {
        const msg =
          err instanceof ApiError
            ? err.detail
            : "Không thể tải dữ liệu ETL runs.";
        setRunsBanner({ kind: "error", text: msg });
      } finally {
        setLoadingRuns(false);
      }
    },
    [errorScope, selectedRunId]
  );

  const loadScd = useCallback(
    async (entity: "customer" | "product", id: number) => {
      setScdLoading(true);
      setScdError(null);
      try {
        const res = await getScdHistory(entity, id);
        setScdHistory(res);
        setTargetVersionNum(res.versions[res.versions.length - 1]?.version_num);
      } catch (err) {
        setScdHistory(null);
        setTargetVersionNum(undefined);
        if (err instanceof ApiError) {
          setScdError(
            err.status === 404
              ? `Chưa tìm thấy ${entity} #${id} trong DW (${err.detail}). Hãy chạy ETL hoặc thử ID khác.`
              : err.detail
          );
        } else {
          setScdError("Không thể tải lịch sử SCD Type 2.");
        }
      } finally {
        setScdLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadRunsData({ runId: null, scope: "selected" });
    void loadScd("customer", 1);
    // Initial mount load only
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const selectedRun = useMemo(
    () => runs.find((r) => r.run_id === selectedRunId) ?? runs[0] ?? null,
    [runs, selectedRunId]
  );

  const selectedRunErrorNotice = useMemo(
    () => getRunErrorSummaryNotice(selectedRun),
    [selectedRun]
  );

  const scdDiff = useMemo(
    () =>
      computeScdVersionDiffRows(scdHistory?.versions ?? [], targetVersionNum),
    [scdHistory, targetVersionNum]
  );

  const handleTriggerEtl = async (mode: "INCREMENTAL" | "FULL") => {
    if (runningMode !== null) return;
    setRunningMode(mode);
    setRunsBanner(null);

    try {
      const result = await triggerEtlRun({ mode, trigger_source: "UI" });
      setRunsBanner({
        kind: result.rows_rejected > 0 ? "warning" : "success",
        text: `ETL Run #${result.run_id} (${result.run_mode}) hoàn tất với trạng thái ${result.status}: nạp ${formatNumber(
          result.rows_loaded
        )} dòng, SCD2 ${formatNumber(
          result.rows_scd2_versioned
        )}, từ chối ${formatNumber(result.rows_rejected)}.`,
      });
      await Promise.all([
        loadRunsData({ runId: result.run_id, scope: errorScope }),
        loadScd(scdEntity, activeScdId),
      ]);
    } catch (err) {
      const msg =
        err instanceof ApiError
          ? `HTTP ${err.status}: ${err.detail}`
          : "Kích hoạt ETL thất bại.";
      setRunsBanner({ kind: "error", text: msg });
    } finally {
      setRunningMode(null);
    }
  };

  const handleSelectRun = async (runId: number) => {
    await loadRunsData({ runId, scope: errorScope });
  };

  const handleSwitchErrorScope = async (nextScope: ErrorScope) => {
    setErrorScope(nextScope);
    if (nextScope === "all") {
      try {
        const allRes = await getEtlRuns({ limit: 20 });
        setErrors(allRes.errors);
      } catch (err) {
        if (err instanceof ApiError) {
          setRunsBanner({ kind: "error", text: err.detail });
        }
      }
    } else {
      await loadRunsData({ runId: selectedRunId, scope: "selected" });
    }
  };

  const handleInspectScd = async (e: FormEvent) => {
    e.preventDefault();
    const parsed = Number.parseInt(scdIdInput, 10);
    if (!Number.isFinite(parsed) || parsed < 1) {
      setScdError("Vui lòng nhập ID nguyên dương (>= 1).");
      return;
    }
    setActiveScdId(parsed);
    await loadScd(scdEntity, parsed);
  };

  const handleScdPreset = async (entity: "customer" | "product", id: number) => {
    setScdEntity(entity);
    setScdIdInput(String(id));
    setActiveScdId(id);
    await loadScd(entity, id);
  };

  return (
    <div className="space-y-6">
      {/* Top Control Bar */}
      <header className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:flex-row lg:items-center">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/demo-triggers"
              className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Kích hoạt thay đổi OLTP</span>
            </Link>
            <span className="rounded bg-blue-50 px-2 py-0.5 text-xs font-semibold text-blue-700">
              FR-08 · FR-09 · FR-10 · FR-11
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
            BPMN ETL Monitor & SCD Type 2 Inspector
          </h1>
          <p className="mt-0.5 text-sm text-slate-600">
            Execute Incremental or Full 9-step BPMN pipelines, monitor watermarks,
            audit SCD Type 2 versions, and inspect quarantined rows.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onClick={() => void loadRunsData({ runId: selectedRunId })}
            disabled={loadingRuns || runningMode !== null}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loadingRuns ? "animate-spin" : ""}`}
            />
            <span>Refresh</span>
          </button>

          <button
            type="button"
            onClick={() => void handleTriggerEtl("INCREMENTAL")}
            disabled={runningMode !== null}
            className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Play className="h-3.5 w-3.5" />
            <span>
              {runningMode === "INCREMENTAL"
                ? "Running Incremental..."
                : "Run Incremental ETL"}
            </span>
          </button>

          <button
            type="button"
            onClick={() => void handleTriggerEtl("FULL")}
            disabled={runningMode !== null}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-xs transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-60"
          >
            <RotateCcw className="h-3.5 w-3.5" />
            <span>
              {runningMode === "FULL" ? "Running Full..." : "Run Full ETL"}
            </span>
          </button>
        </div>
      </header>

      {runsBanner && (
        <div
          role="alert"
          className={`flex items-start gap-2.5 rounded-xl border p-4 text-xs font-medium ${
            runsBanner.kind === "error"
              ? "border-rose-200 bg-rose-50 text-rose-900"
              : runsBanner.kind === "warning"
              ? "border-amber-200 bg-amber-50 text-amber-900"
              : "border-emerald-200 bg-emerald-50 text-emerald-900"
          }`}
        >
          {runsBanner.kind === "error" ? (
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
          ) : runsBanner.kind === "warning" ? (
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          ) : (
            <GitBranch className="mt-0.5 h-4 w-4 shrink-0 text-emerald-600" />
          )}
          <span>{runsBanner.text}</span>
        </div>
      )}

      {/* Selected Run Metadata + 4 KPI Strip */}
      <section className="space-y-3">
        {selectedRun ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-5 py-3.5 text-xs shadow-xs">
            <div className="flex flex-wrap items-center gap-3">
              <span className="font-mono text-sm font-bold text-slate-900">
                Run #{selectedRun.run_id}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                {selectedRun.run_mode}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-600">
                trigger: {selectedRun.trigger_source}
              </span>
              <span
                className={`rounded-full border px-2.5 py-0.5 font-semibold ${runStatusBadgeClass(
                  selectedRun.status
                )}`}
              >
                {selectedRun.status}
              </span>
            </div>
            <div className="tabular-nums flex flex-wrap items-center gap-4 text-slate-600">
              <span>Started: {formatTimestamp(selectedRun.started_at)}</span>
              <span>
                Duration:{" "}
                <strong className="text-slate-900">
                  {selectedRun.duration_ms !== null
                    ? `${formatNumber(selectedRun.duration_ms)} ms`
                    : "—"}
                </strong>
              </span>
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white p-4 text-xs text-slate-600">
            Chưa có ETL run nào được ghi nhận trong{" "}
            <code className="font-mono">meta.etl_runs</code>. Pipeline bên dưới
            hiển thị sẵn 4 lane BPMN ở trạng thái{" "}
            <span className="font-semibold">IDLE</span>.
          </div>
        )}

        {selectedRunErrorNotice && (
          <div
            role="status"
            className={`flex items-start gap-2.5 rounded-xl border px-4 py-3 text-xs font-medium ${
              selectedRunErrorNotice.severity === "error"
                ? "border-rose-200 bg-rose-50 text-rose-900"
                : "border-amber-200 bg-amber-50 text-amber-900"
            }`}
          >
            {selectedRunErrorNotice.severity === "error" ? (
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-rose-600" />
            ) : (
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
            )}
            <div>
              <span className="font-semibold">
                Run #{selectedRun?.run_id} Summary:{" "}
              </span>
              <span>{selectedRunErrorNotice.message}</span>
            </div>
          </div>
        )}

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="text-xs font-medium text-slate-500">Extracted</div>
            <div className="tabular-nums mt-1 text-2xl font-bold text-slate-900">
              {formatNumber(selectedRun?.rows_extracted ?? 0)}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="text-xs font-medium text-slate-500">Loaded</div>
            <div className="tabular-nums mt-1 text-2xl font-bold text-emerald-700">
              {formatNumber(selectedRun?.rows_loaded ?? 0)}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="text-xs font-medium text-slate-500">
              SCD2 Versioned
            </div>
            <div className="tabular-nums mt-1 text-2xl font-bold text-indigo-700">
              {formatNumber(selectedRun?.rows_scd2_versioned ?? 0)}
            </div>
          </div>
          <div
            className={`rounded-xl border p-4 shadow-xs ${
              (selectedRun?.rows_rejected ?? 0) > 0
                ? "border-amber-300 bg-amber-50/70"
                : "border-slate-200 bg-white"
            }`}
          >
            <div className="text-xs font-medium text-slate-500">Rejected</div>
            <div
              className={`tabular-nums mt-1 text-2xl font-bold ${
                (selectedRun?.rows_rejected ?? 0) > 0
                  ? "text-rose-700"
                  : "text-slate-900"
              }`}
            >
              {formatNumber(selectedRun?.rows_rejected ?? 0)}
            </div>
          </div>
        </div>
      </section>

      {/* 4-Lane BPMN Pipeline */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <BpmnPipelineView
          steps={latestSteps}
          runStatus={selectedRun?.status ?? null}
          isRunning={runningMode !== null}
        />
      </section>

      {/* Watermarks + Recent Runs Strip */}
      <section className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-900">
              Recent ETL Runs ({runs.length})
            </h2>
            <span className="text-xs text-slate-500">
              Click any run to inspect its 9 BPMN step logs
            </span>
          </div>

          {runs.length === 0 ? (
            <p className="text-xs text-slate-500">
              No historical ETL runs yet.
            </p>
          ) : (
            <div className="max-h-56 overflow-auto rounded-lg border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
                  <tr>
                    <th className="px-3 py-2">Run</th>
                    <th className="px-3 py-2">Mode</th>
                    <th className="px-3 py-2">Status</th>
                    <th className="px-3 py-2 text-right">Loaded</th>
                    <th className="px-3 py-2 text-right">SCD2</th>
                    <th className="px-3 py-2 text-right">Rej</th>
                    <th className="px-3 py-2 text-right">Duration</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {runs.map((run) => {
                    const active = run.run_id === selectedRun?.run_id;
                    return (
                      <tr
                        key={run.run_id}
                        onClick={() => void handleSelectRun(run.run_id)}
                        className={`cursor-pointer transition ${
                          active ? "bg-blue-50/80" : "hover:bg-slate-50"
                        }`}
                      >
                        <td className="tabular-nums px-3 py-2 font-mono font-semibold text-slate-900">
                          #{run.run_id}
                        </td>
                        <td className="px-3 py-2 font-medium text-slate-700">
                          {run.run_mode}
                        </td>
                        <td className="px-3 py-2">
                          <span
                            className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${runStatusBadgeClass(
                              run.status
                            )}`}
                          >
                            {run.status}
                          </span>
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right text-slate-700">
                          {formatNumber(run.rows_loaded)}
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right text-indigo-700">
                          {formatNumber(run.rows_scd2_versioned)}
                        </td>
                        <td
                          className={`tabular-nums px-3 py-2 text-right font-semibold ${
                            run.rows_rejected > 0
                              ? "text-rose-600"
                              : "text-slate-500"
                          }`}
                        >
                          {formatNumber(run.rows_rejected)}
                        </td>
                        <td className="tabular-nums px-3 py-2 text-right text-slate-600">
                          {run.duration_ms !== null
                            ? `${formatNumber(run.duration_ms)} ms`
                            : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-1">
          <div className="mb-3 flex items-center gap-1.5">
            <Clock className="h-4 w-4 text-slate-500" />
            <h2 className="text-sm font-semibold text-slate-900">
              Incremental Watermarks
            </h2>
          </div>
          {watermarks.length === 0 ? (
            <p className="text-xs text-slate-500">
              No watermarks recorded yet.
            </p>
          ) : (
            <div className="space-y-2">
              {watermarks.map((wm) => (
                <div
                  key={wm.source_name}
                  className="rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-2 text-xs"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-mono font-semibold text-slate-800">
                      {wm.source_name}
                    </span>
                    {wm.last_run_id !== null && (
                      <span className="tabular-nums text-[11px] text-slate-500">
                        Run #{wm.last_run_id}
                      </span>
                    )}
                  </div>
                  <div className="tabular-nums mt-0.5 text-[11px] text-slate-600">
                    {formatTimestamp(wm.last_extracted_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      {/* Bottom 2 Tabs: SCD2 Version Diff | Error Quarantine */}
      <section className="rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 px-5 pt-4">
          <button
            type="button"
            onClick={() => setActiveTab("scd")}
            className={`inline-flex items-center gap-1.5 border-b-2 px-3 pb-3 text-xs font-semibold transition ${
              activeTab === "scd"
                ? "border-blue-600 text-blue-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            <History className="h-3.5 w-3.5" />
            <span>SCD2 Version Diff</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("errors")}
            className={`inline-flex items-center gap-1.5 border-b-2 px-3 pb-3 text-xs font-semibold transition ${
              activeTab === "errors"
                ? "border-blue-600 text-blue-700"
                : "border-transparent text-slate-600 hover:text-slate-900"
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            <span>Error Quarantine</span>
            <span
              className={`tabular-nums rounded-full px-1.5 py-0.5 text-[10px] font-bold ${
                errors.length > 0
                  ? "bg-rose-100 text-rose-800"
                  : "bg-slate-100 text-slate-600"
              }`}
            >
              {errors.length}
            </span>
          </button>
        </div>

        <div className="p-5">
          {activeTab === "scd" ? (
            <div className="space-y-5">
              {/* Filter Bar */}
              <form
                onSubmit={(e) => void handleInspectScd(e)}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-slate-200 bg-slate-50/70 p-3"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <div className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5">
                    {(["customer", "product"] as const).map((entity) => (
                      <button
                        key={entity}
                        type="button"
                        onClick={() => setScdEntity(entity)}
                        className={`rounded-md px-3 py-1 text-xs font-semibold capitalize transition ${
                          scdEntity === entity
                            ? "bg-slate-900 text-white"
                            : "text-slate-600 hover:text-slate-900"
                        }`}
                      >
                        {entity}
                      </button>
                    ))}
                  </div>

                  <input
                    type="number"
                    min={1}
                    value={scdIdInput}
                    onChange={(e) => setScdIdInput(e.target.value)}
                    aria-label="Entity ID"
                    className="tabular-nums w-24 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-900 focus:border-blue-500 focus:outline-none"
                  />

                  <button
                    type="submit"
                    disabled={scdLoading}
                    className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:opacity-60"
                  >
                    <Search className="h-3.5 w-3.5" />
                    <span>Inspect</span>
                  </button>
                </div>

                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span className="text-slate-500">Presets:</span>
                  <button
                    type="button"
                    onClick={() => void handleScdPreset("customer", 1)}
                    className="rounded-md border border-slate-200 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
                  >
                    Customer #1
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleScdPreset("product", 1)}
                    className="rounded-md border border-slate-200 bg-white px-2.5 py-1 font-medium text-slate-700 hover:bg-slate-100"
                  >
                    Product #1
                  </button>
                </div>
              </form>

              {scdError && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                  {scdError}
                </div>
              )}

              {scdHistory && (
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-sm font-semibold text-slate-900">
                        {scdHistory.display_name}{" "}
                        <span className="font-mono text-xs text-slate-500">
                          ({scdHistory.natural_code} · id={scdHistory.natural_id})
                        </span>
                      </h3>
                      <p className="text-xs text-slate-500">
                        Total versions: {scdHistory.version_count} · Current: v
                        {scdHistory.current_version ?? "—"}
                      </p>
                    </div>
                  </div>

                  {/* Version Timeline */}
                  <div className="overflow-x-auto rounded-lg border border-slate-200">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                        <tr>
                          <th className="px-3 py-2">Version</th>
                          <th className="px-3 py-2">Surrogate Key</th>
                          <th className="px-3 py-2">Status</th>
                          <th className="px-3 py-2">Effective From</th>
                          <th className="px-3 py-2">Effective To</th>
                          <th className="px-3 py-2">Row Hash</th>
                          <th className="px-3 py-2">Changed Attributes</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {scdHistory.versions.map((ver) => {
                          const selected =
                            scdDiff.currVersion?.version_num === ver.version_num;
                          return (
                            <tr
                              key={ver.surrogate_key}
                              onClick={() => setTargetVersionNum(ver.version_num)}
                              className={`cursor-pointer transition ${
                                selected ? "bg-indigo-50/70" : "hover:bg-slate-50"
                              }`}
                            >
                              <td className="tabular-nums px-3 py-2 font-mono font-semibold text-slate-900">
                                v{ver.version_num}
                              </td>
                              <td className="tabular-nums px-3 py-2 font-mono text-slate-700">
                                {ver.surrogate_key}
                              </td>
                              <td className="px-3 py-2">
                                <span
                                  className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                                    ver.is_current
                                      ? "bg-emerald-100 text-emerald-800"
                                      : "bg-slate-100 text-slate-600"
                                  }`}
                                >
                                  {ver.is_current ? "ACTIVE" : "EXPIRED"}
                                </span>
                              </td>
                              <td className="tabular-nums px-3 py-2 text-slate-600">
                                {formatTimestamp(ver.effective_from)}
                              </td>
                              <td className="tabular-nums px-3 py-2 text-slate-700">
                                {isOpenEndedTimestamp(ver.effective_to) ? (
                                  <span className="font-semibold text-emerald-700">
                                    ∞ (Hiện hành)
                                  </span>
                                ) : (
                                  formatTimestamp(ver.effective_to)
                                )}
                              </td>
                              <td
                                className="px-3 py-2 font-mono text-[11px] text-slate-500"
                                title={ver.row_hash}
                              >
                                {ver.row_hash.slice(0, 10)}...
                              </td>
                              <td className="px-3 py-2">
                                {ver.changed_from_prev.length === 0 ? (
                                  <span className="text-slate-400">
                                    Initial load
                                  </span>
                                ) : (
                                  <div className="flex flex-wrap gap-1">
                                    {ver.changed_from_prev.map((attr) => (
                                      <span
                                        key={attr}
                                        className="rounded bg-amber-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-amber-900"
                                      >
                                        {attr}
                                      </span>
                                    ))}
                                  </div>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  {/* Side-by-Side Diff */}
                  {scdDiff.prevVersion === null && (
                    <div className="rounded-lg border border-blue-200 bg-blue-50/70 p-3 text-xs text-blue-900">
                      Thực thể này mới có phiên bản <strong>v1</strong> nên chưa
                      có phiên bản trước để đối chiếu diff. Hãy vào{" "}
                      <Link
                        href="/demo-triggers"
                        className="font-semibold underline"
                      >
                        Demo Triggers
                      </Link>{" "}
                      để cập nhật SCD Type 2 rồi chạy Incremental ETL.
                    </div>
                  )}

                  {scdDiff.currVersion && (
                    <div className="overflow-x-auto rounded-lg border border-slate-200">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                          <tr>
                            <th className="px-3 py-2">Attribute</th>
                            <th className="px-3 py-2">
                              {scdDiff.prevVersion
                                ? `Previous (v${scdDiff.prevVersion.version_num})`
                                : "Previous"}
                            </th>
                            <th className="px-3 py-2">
                              Selected (v{scdDiff.currVersion.version_num})
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100">
                          {scdDiff.rows.map((row) => (
                            <tr
                              key={row.field}
                              className={row.changed ? "bg-amber-50/80" : ""}
                            >
                              <td className="px-3 py-2 font-mono font-medium text-slate-700">
                                {row.field}
                              </td>
                              <td className="px-3 py-2 text-slate-600">
                                {formatAttributeValue(row.field, row.prevValue)}
                              </td>
                              <td
                                className={`px-3 py-2 ${
                                  row.changed
                                    ? "font-semibold text-amber-900"
                                    : "text-slate-900"
                                }`}
                              >
                                {formatAttributeValue(row.field, row.currValue)}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <p className="text-xs text-slate-600">
                  Quarantined source rows persisted in{" "}
                  <code className="font-mono text-slate-800">
                    meta.etl_error_log
                  </code>
                  .
                </p>

                <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
                  <button
                    type="button"
                    onClick={() => void handleSwitchErrorScope("selected")}
                    className={`rounded-md px-3 py-1 font-semibold transition ${
                      errorScope === "selected"
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    Selected Run{" "}
                    {selectedRun ? `(#${selectedRun.run_id})` : ""}
                  </button>
                  <button
                    type="button"
                    onClick={() => void handleSwitchErrorScope("all")}
                    className={`rounded-md px-3 py-1 font-semibold transition ${
                      errorScope === "all"
                        ? "bg-white text-slate-900 shadow-xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    All Recent Errors
                  </button>
                </div>
              </div>

              {errors.length === 0 ? (
                <div className="rounded-lg border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-xs text-slate-600">
                  Không có bản ghi lỗi nào trong phạm vi đang chọn. Bạn có thể
                  bơm bản ghi địa lý lỗi từ{" "}
                  <Link
                    href="/demo-triggers"
                    className="font-semibold text-blue-600 underline"
                  >
                    Demo Triggers
                  </Link>{" "}
                  rồi chạy Incremental ETL để kiểm thử Error Quarantine.
                </div>
              ) : (
                <div className="overflow-x-auto rounded-lg border border-slate-200">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                      <tr>
                        <th className="px-3 py-2">Error ID</th>
                        <th className="px-3 py-2">Run</th>
                        <th className="px-3 py-2">Source</th>
                        <th className="px-3 py-2">Natural Key</th>
                        <th className="px-3 py-2">Code</th>
                        <th className="px-3 py-2">Message</th>
                        <th className="px-3 py-2">Created At</th>
                        <th className="px-3 py-2">Payload</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {errors.map((err) => {
                        const isOpen = Boolean(expandedErrors[err.error_id]);
                        return (
                          <tr key={err.error_id} className="align-top">
                            <td className="tabular-nums px-3 py-2 font-mono text-slate-700">
                              #{err.error_id}
                            </td>
                            <td className="tabular-nums px-3 py-2 font-mono text-slate-700">
                              #{err.run_id}
                            </td>
                            <td className="px-3 py-2 font-mono text-slate-800">
                              {err.source_name}
                            </td>
                            <td className="px-3 py-2 font-mono text-slate-800">
                              {err.natural_key}
                            </td>
                            <td className="px-3 py-2">
                              <span className="rounded bg-rose-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-rose-800">
                                {err.error_code}
                              </span>
                            </td>
                            <td className="max-w-xs px-3 py-2 text-slate-700">
                              {err.error_message}
                            </td>
                            <td className="tabular-nums whitespace-nowrap px-3 py-2 text-slate-500">
                              {formatTimestamp(err.created_at)}
                            </td>
                            <td className="px-3 py-2">
                              <button
                                type="button"
                                onClick={() =>
                                  setExpandedErrors((prev) => ({
                                    ...prev,
                                    [err.error_id]: !prev[err.error_id],
                                  }))
                                }
                                className="inline-flex items-center gap-1 font-medium text-blue-600 hover:text-blue-700"
                              >
                                {isOpen ? (
                                  <ChevronDown className="h-3.5 w-3.5" />
                                ) : (
                                  <ChevronRight className="h-3.5 w-3.5" />
                                )}
                                <span>JSON</span>
                              </button>
                              {isOpen && (
                                <pre className="mt-1.5 max-h-40 max-w-sm overflow-auto rounded bg-slate-900 p-2 font-mono text-[10px] text-slate-100">
                                  {JSON.stringify(err.raw_payload, null, 2)}
                                </pre>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
