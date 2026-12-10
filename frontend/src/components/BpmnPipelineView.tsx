"use client";

import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Loader2,
  XCircle,
} from "lucide-react";
import { formatNumber } from "@/lib/format";
import { type BpmnLaneStatus, groupStepsByBpmnLane } from "@/lib/studio";
import type { EtlStepLogItem } from "@/lib/types";

interface BpmnPipelineViewProps {
  steps: EtlStepLogItem[];
  runStatus?: string | null;
  isRunning?: boolean;
}

const STEP_LABELS: Record<string, string> = {
  "01_extract_sources": "Extract OLTP & CSV/JSON",
  "02_load_geography": "Conformed Geography",
  "03_load_product_hierarchy": "Product & Supplier SCD1/2",
  "04_load_customers": "Customer SCD1/2",
  "05_load_employees_bridge": "Employees & Territory Bridge",
  "06_load_fact_sales": "Fact Sales Lookup & Load",
  "07_load_bridge_promotions": "Order Promotion Bridge",
  "08_load_fact_inventory": "Inventory Snapshot Fact",
  "09_refresh_marts": "Refresh Materialized Views",
};

function formatStepTitle(stepName: string): string {
  if (STEP_LABELS[stepName]) {
    return STEP_LABELS[stepName];
  }
  return stepName
    .replace(/^\d+_/, "")
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

function laneBadgeClass(status: BpmnLaneStatus): string {
  switch (status) {
    case "RUNNING":
      return "bg-blue-100 text-blue-800 border-blue-200 animate-pulse";
    case "SUCCESS":
      return "bg-emerald-100 text-emerald-800 border-emerald-200";
    case "PARTIAL_ERROR":
      return "bg-amber-100 text-amber-800 border-amber-200";
    case "FAILED":
      return "bg-rose-100 text-rose-800 border-rose-200";
    case "IDLE":
    default:
      return "bg-slate-100 text-slate-600 border-slate-200";
  }
}

function laneCardBorderClass(status: BpmnLaneStatus): string {
  switch (status) {
    case "RUNNING":
      return "border-blue-300 bg-blue-50/30";
    case "SUCCESS":
      return "border-emerald-200 bg-white";
    case "PARTIAL_ERROR":
      return "border-amber-300 bg-amber-50/30";
    case "FAILED":
      return "border-rose-300 bg-rose-50/30";
    case "IDLE":
    default:
      return "border-slate-200 bg-slate-50/50";
  }
}

function taskTypeBadgeClass(taskType: string): string {
  switch (taskType) {
    case "DATA":
      return "bg-blue-50 text-blue-700 border-blue-200";
    case "SCD":
      return "bg-indigo-50 text-indigo-700 border-indigo-200";
    case "LOOKUP":
      return "bg-violet-50 text-violet-700 border-violet-200";
    case "MV_REFRESH":
      return "bg-emerald-50 text-emerald-700 border-emerald-200";
    case "CONTROL":
    default:
      return "bg-slate-100 text-slate-700 border-slate-200";
  }
}

function stepStatusIcon(status: string, rejectedRows: number) {
  if (status === "FAILED") {
    return <XCircle className="h-4 w-4 shrink-0 text-rose-600" />;
  }
  if (status === "RUNNING") {
    return <Loader2 className="h-4 w-4 shrink-0 animate-spin text-blue-600" />;
  }
  if (status === "WARNING" || status === "PARTIAL_ERROR" || rejectedRows > 0) {
    return <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />;
  }
  if (status === "SUCCESS") {
    return <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />;
  }
  return <Clock className="h-4 w-4 shrink-0 text-slate-400" />;
}

function stepStatusBadgeClass(status: string, rejectedRows: number): string {
  if (status === "FAILED") {
    return "bg-rose-100 text-rose-800";
  }
  if (status === "RUNNING") {
    return "bg-blue-100 text-blue-800";
  }
  if (status === "WARNING" || status === "PARTIAL_ERROR" || rejectedRows > 0) {
    return "bg-amber-100 text-amber-800";
  }
  if (status === "SUCCESS") {
    return "bg-emerald-100 text-emerald-800";
  }
  return "bg-slate-100 text-slate-600";
}

export function BpmnPipelineView({
  steps,
  runStatus,
  isRunning = false,
}: BpmnPipelineViewProps) {
  const [expandedSteps, setExpandedSteps] = useState<Record<number, boolean>>({});
  const laneGroups = groupStepsByBpmnLane(steps);

  const toggleDetails = (stepLogId: number) => {
    setExpandedSteps((prev) => ({
      ...prev,
      [stepLogId]: !prev[stepLogId],
    }));
  };

  return (
    <div className="space-y-3">
      {isRunning && (
        <div className="flex items-center gap-2.5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-sm font-medium text-blue-800">
          <Loader2 className="h-4 w-4 shrink-0 animate-spin text-blue-600" />
          <span>Đang thực thi 9 bước BPMN ETL...</span>
        </div>
      )}

      <div className="flex items-center justify-between text-xs text-slate-500">
        <div className="flex items-center gap-1.5 font-medium">
          <span>BPMN 2.0 4-Lane Swimlane Pipeline</span>
          <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
          <span>9 Canonical ETL Tasks</span>
        </div>
        {runStatus && (
          <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
            Run Status: {runStatus}
          </span>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-4">
        {laneGroups.map((group) => (
          <section
            key={group.lane.code}
            className={`flex flex-col rounded-xl border p-4 shadow-xs transition ${laneCardBorderClass(
              group.status
            )}`}
          >
            <header className="mb-3 border-b border-slate-200/80 pb-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-slate-900">
                    {group.lane.title}
                  </h3>
                  <p className="text-xs text-slate-500">{group.lane.subtitle}</p>
                </div>
                <span
                  className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${laneBadgeClass(
                    group.status
                  )}`}
                >
                  {group.status}
                </span>
              </div>

              <div className="tabular-nums mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                <span>
                  Duration:{" "}
                  <strong className="text-slate-900">
                    {formatNumber(group.totalDurationMs)} ms
                  </strong>
                </span>
                <span>
                  In {formatNumber(group.totalInputRows)} / Out{" "}
                  {formatNumber(group.totalOutputRows)}
                  {group.totalRejectedRows > 0 && (
                    <span className="ml-1 font-semibold text-amber-700">
                      / Rej {formatNumber(group.totalRejectedRows)}
                    </span>
                  )}
                </span>
              </div>
            </header>

            <div className="flex-1 space-y-2.5">
              {group.steps.length === 0 ? (
                group.lane.expectedSteps.map((expectedStep) => (
                  <div
                    key={expectedStep}
                    className="rounded-lg border border-dashed border-slate-200 bg-white/70 p-2.5 opacity-75"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-slate-700">
                        {formatStepTitle(expectedStep)}
                      </span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-500">
                        IDLE
                      </span>
                    </div>
                    <div className="mt-1 font-mono text-[11px] text-slate-400">
                      {expectedStep}
                    </div>
                  </div>
                ))
              ) : (
                group.steps.map((step) => {
                  const expanded = Boolean(expandedSteps[step.step_log_id]);
                  const hasRejected = step.rejected_rows > 0;
                  return (
                    <div
                      key={step.step_log_id}
                      className={`rounded-lg border p-3 transition ${
                        hasRejected || step.status === "WARNING"
                          ? "border-amber-300 bg-amber-50/50"
                          : step.status === "FAILED"
                          ? "border-rose-300 bg-rose-50/50"
                          : "border-slate-200 bg-slate-50/40"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex min-w-0 items-start gap-1.5">
                          {stepStatusIcon(step.status, step.rejected_rows)}
                          <div className="min-w-0">
                            <p className="truncate text-xs font-semibold text-slate-900">
                              {formatStepTitle(step.step_name)}
                            </p>
                            <p className="truncate font-mono text-[11px] text-slate-500">
                              {step.step_name}
                            </p>
                          </div>
                        </div>
                        <span
                          className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-semibold ${taskTypeBadgeClass(
                            step.task_type
                          )}`}
                        >
                          {step.task_type}
                        </span>
                      </div>

                      <div className="tabular-nums mt-2 flex items-center justify-between text-[11px]">
                        <span
                          className={`rounded px-1.5 py-0.5 font-semibold ${stepStatusBadgeClass(
                            step.status,
                            step.rejected_rows
                          )}`}
                        >
                          {step.status}
                        </span>
                        <span className="text-slate-600">
                          {step.duration_ms !== null
                            ? `${formatNumber(step.duration_ms)} ms`
                            : "—"}
                        </span>
                      </div>

                      <div className="tabular-nums mt-2 grid grid-cols-3 gap-1 rounded bg-white px-2 py-1.5 text-center text-[11px] ring-1 ring-slate-200/80">
                        <div>
                          <div className="text-[10px] text-slate-400">In</div>
                          <div className="font-semibold text-slate-800">
                            {formatNumber(step.input_rows)}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] text-slate-400">Out</div>
                          <div className="font-semibold text-emerald-700">
                            {formatNumber(step.output_rows)}
                          </div>
                        </div>
                        <div>
                          <div className="text-[10px] text-slate-400">Rej</div>
                          <div
                            className={`font-semibold ${
                              hasRejected ? "text-rose-600" : "text-slate-500"
                            }`}
                          >
                            {formatNumber(step.rejected_rows)}
                          </div>
                        </div>
                      </div>

                      <button
                        type="button"
                        onClick={() => toggleDetails(step.step_log_id)}
                        className="mt-2 inline-flex items-center gap-1 text-[11px] font-medium text-slate-600 hover:text-slate-900"
                      >
                        {expanded ? (
                          <ChevronDown className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronRight className="h-3.5 w-3.5" />
                        )}
                        <span>Detail JSON</span>
                      </button>

                      {expanded && (
                        <pre className="mt-1.5 max-h-40 overflow-auto rounded bg-slate-900 p-2 font-mono text-[10px] leading-relaxed text-slate-100">
                          {JSON.stringify(step.detail_json ?? {}, null, 2)}
                        </pre>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
