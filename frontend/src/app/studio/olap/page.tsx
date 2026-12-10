"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  ArrowLeftRight,
  Calendar,
  Filter,
  GitFork,
  Layers,
  Minus,
  Plus,
  RefreshCw,
  Sparkles,
  X,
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
import { OlapChart } from "@/components/OlapChart";
import { PivotTable } from "@/components/PivotTable";
import { QueryInspector } from "@/components/QueryInspector";
import {
  ApiError,
  getEmployeeTree,
  getMdxReference,
  runOlapQuery,
} from "@/lib/api";
import { formatCurrency, formatNumber } from "@/lib/format";
import {
  applyCalendarModeChange,
  applyCustomerTypePreset,
  applyOlapModeChange,
  buildOlapRequestPayload,
  clearAllOlapFilters,
  drillDownDimension,
  getDimensionsForCube,
  getMeasuresForCube,
  OLAP_DEMO_PRESETS,
  OLAP_DIMENSIONS,
  rollUpDimension,
  sanitizeOlapStateForCube,
  swapPivotAxes,
  type OlapCube,
  type OlapStudioState,
} from "@/lib/olap";
import type {
  EmployeeTreeNode,
  MdxReferenceItem,
  OlapQueryResponse,
} from "@/lib/types";

const REGION_OPTIONS = ["Miền Bắc", "Miền Trung", "Miền Nam"] as const;
const CHANNEL_OPTIONS = ["WEB", "MOBILE", "B2B_PORTAL", "POS"] as const;
const CATEGORY_OPTIONS = [
  "Laptop",
  "Smartphone",
  "Tablet & Audio",
  "Accessories",
] as const;
const YEAR_OPTIONS = [2023, 2024, 2025, 2026] as const;

const DIM_MAP = new Map(OLAP_DIMENSIONS.map((d) => [d.key, d]));

const EMP_TREE_SQL = `WITH RECURSIVE tree_nodes AS (
    SELECT e.employee_key, e.employee_id, e.employee_code, e.full_name, e.role_title, e.manager_key, 0 AS depth
    FROM dw.dim_employee e
    WHERE e.manager_key IS NULL
    UNION ALL
    SELECT c.employee_key, c.employee_id, c.employee_code, c.full_name, c.role_title, c.manager_key, tn.depth + 1 AS depth
    FROM dw.dim_employee c
    JOIN tree_nodes tn ON c.manager_key = tn.employee_key
),
emp_closure AS (
    SELECT tn.employee_key AS ancestor_key, tn.employee_key AS descendant_key FROM tree_nodes tn
    UNION ALL
    SELECT ec.ancestor_key, tn.employee_key AS descendant_key FROM emp_closure ec JOIN tree_nodes tn ON tn.manager_key = ec.descendant_key
)
SELECT tn.*, COUNT(DISTINCT ec.descendant_key) AS team_size, SUM(f.net_sales_vnd) AS team_net_sales_vnd
FROM tree_nodes tn
LEFT JOIN emp_closure ec ON ec.ancestor_key = tn.employee_key
LEFT JOIN dw.fact_sales f ON f.employee_key = ec.descendant_key
GROUP BY tn.employee_key ...
ORDER BY tn.depth ASC, team_net_sales_vnd DESC;`;

function additivityBadgeClass(
  additivity: "ADDITIVE" | "SEMI_ADDITIVE" | "NON_ADDITIVE"
): string {
  switch (additivity) {
    case "ADDITIVE":
      return "bg-emerald-100 text-emerald-800";
    case "SEMI_ADDITIVE":
      return "bg-amber-100 text-amber-800";
    case "NON_ADDITIVE":
      return "bg-violet-100 text-violet-800";
  }
}

export default function StudioOlapPage() {
  const [state, setState] = useState<OlapStudioState>(
    () => OLAP_DEMO_PRESETS[0].state
  );
  const [activeTab, setActiveTab] = useState<"olap" | "emp_tree">("olap");
  const [response, setResponse] = useState<OlapQueryResponse | null>(null);
  const [olapLoading, setOlapLoading] = useState(true);
  const [olapError, setOlapError] = useState<string | null>(null);

  const [empYear, setEmpYear] = useState<number | undefined>(undefined);
  const [empNodes, setEmpNodes] = useState<EmployeeTreeNode[]>([]);
  const [empLoading, setEmpLoading] = useState(false);
  const [empError, setEmpError] = useState<string | null>(null);
  const [empDurationMs, setEmpDurationMs] = useState<number>(0);

  const [mdxReference, setMdxReference] = useState<MdxReferenceItem[]>([]);
  const [addRowDimKey, setAddRowDimKey] = useState<string>("");
  const [addColDimKey, setAddColDimKey] = useState<string>("");

  const requestIdRef = useRef(0);
  const empReqIdRef = useRef(0);

  useEffect(() => {
    let active = true;
    getMdxReference()
      .then((res) => {
        if (active) {
          setMdxReference(res.queries);
        }
      })
      .catch(() => {
        if (active) {
          setMdxReference([]);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const executeOlap = useCallback(async (nextState: OlapStudioState) => {
    const reqId = ++requestIdRef.current;
    setOlapLoading(true);
    setOlapError(null);
    try {
      const payload = buildOlapRequestPayload(nextState);
      const res = await runOlapQuery(payload);
      if (reqId === requestIdRef.current) {
        setResponse(res);
      }
    } catch (err) {
      if (reqId === requestIdRef.current) {
        const msg =
          err instanceof ApiError
            ? `HTTP ${err.status}: ${err.detail}`
            : err instanceof Error
              ? err.message
              : "Failed to execute OLAP query";
        setOlapError(msg);
      }
    } finally {
      if (reqId === requestIdRef.current) {
        setOlapLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    if (activeTab === "olap") {
      void executeOlap(state);
    }
  }, [activeTab, state, executeOlap]);

  const loadEmployeeTree = useCallback(async (year?: number) => {
    const reqId = ++empReqIdRef.current;
    setEmpLoading(true);
    setEmpError(null);
    const t0 = performance.now();
    try {
      const res = await getEmployeeTree(
        year !== undefined ? { calendar_year: year } : undefined
      );
      if (reqId === empReqIdRef.current) {
        setEmpNodes(res.nodes);
        setEmpDurationMs(Math.round((performance.now() - t0) * 10) / 10);
      }
    } catch (err) {
      if (reqId === empReqIdRef.current) {
        setEmpError(
          err instanceof ApiError
            ? `HTTP ${err.status}: ${err.detail}`
            : err instanceof Error
              ? err.message
              : "Failed to load employee tree"
        );
      }
    } finally {
      if (reqId === empReqIdRef.current) {
        setEmpLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    if (activeTab === "emp_tree") {
      void loadEmployeeTree(empYear);
    }
  }, [activeTab, empYear, loadEmployeeTree]);

  const availableDims = useMemo(
    () => getDimensionsForCube(state.cube, state.calendar_mode),
    [state.cube, state.calendar_mode]
  );

  const unusedDims = useMemo(() => {
    const used = new Set([...state.rows, ...state.columns]);
    return availableDims.filter((d) => !used.has(d.key));
  }, [availableDims, state.rows, state.columns]);

  const availableMeasures = useMemo(
    () => getMeasuresForCube(state.cube),
    [state.cube]
  );

  const activeCustomerType: "ALL" | "B2C" | "B2B" = useMemo(() => {
    const ct = state.filters.customer_type;
    if (Array.isArray(ct) && ct.length === 1) {
      if (ct[0] === "B2C") return "B2C";
      if (ct[0] === "B2B") return "B2B";
    }
    return "ALL";
  }, [state.filters.customer_type]);

  const yearFilterKey =
    state.calendar_mode === "FISCAL" ? "fiscal_year" : "calendar_year";

  function toggleFilterValue(dimKey: string, val: string | number) {
    setState((prev) => {
      const current = prev.filters[dimKey] ?? [];
      const exists = current.includes(val);
      const nextVals = exists
        ? current.filter((v) => v !== val)
        : [...current, val];
      const nextFilters = { ...prev.filters };
      if (nextVals.length === 0) {
        delete nextFilters[dimKey];
      } else {
        nextFilters[dimKey] = nextVals;
      }
      return { ...prev, filters: nextFilters };
    });
  }

  function addDimensionToAxis(axis: "rows" | "columns", dimKey: string) {
    if (!dimKey) return;
    setState((prev) => {
      const otherAxis = axis === "rows" ? "columns" : "rows";
      const nextTarget = prev[axis].includes(dimKey)
        ? prev[axis]
        : [...prev[axis], dimKey];
      const nextOther = prev[otherAxis].filter((d) => d !== dimKey);
      const nextState = {
        ...prev,
        [axis]: nextTarget,
        [otherAxis]: nextOther,
      };
      return applyOlapModeChange(
        nextState,
        nextState.olap_mode,
        nextState.window_fn
      );
    });
    if (axis === "rows") setAddRowDimKey("");
    else setAddColDimKey("");
  }

  function removeDimensionFromAxis(axis: "rows" | "columns", dimKey: string) {
    setState((prev) => {
      const nextState = {
        ...prev,
        [axis]: prev[axis].filter((d) => d !== dimKey),
      };
      return applyOlapModeChange(
        nextState,
        nextState.olap_mode,
        nextState.window_fn
      );
    });
  }

  function toggleMeasure(measureKey: string) {
    setState((prev) => {
      const exists = prev.measures.includes(measureKey);
      if (exists && prev.measures.length === 1) {
        return prev;
      }
      const nextMeasures = exists
        ? prev.measures.filter((m) => m !== measureKey)
        : [...prev.measures, measureKey];
      return { ...prev, measures: nextMeasures };
    });
  }

  const activeFilterCount = Object.values(state.filters).reduce(
    (acc, arr) => acc + (arr?.length ?? 0),
    0
  );

  const empDatamemberMdx = useMemo(() => {
    const found = mdxReference.find(
      (q) => q.id.includes("10") || q.mdx.includes("DATAMEMBER")
    );
    return (
      found?.mdx ??
      `-- Chapter 4 Slide 33-34: Parent-Child .DATAMEMBER
SELECT
  {[Measures].[Personal Net Sales], [Measures].[Team Net Sales]} ON COLUMNS,
  DESCENDANTS([Employee].[Manager Hierarchy].[CEO], 3, SELF_AND_BEFORE) ON ROWS
FROM [TechRetailSales];`
    );
  }, [mdxReference]);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-blue-700">
            DW Studio · Ch. 1, 2, 3 & 4
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-slate-900">
            Interactive OLAP & MDX Studio
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            7 OLAP operations (Slice, Dice, Roll-up, Drill-down, Pivot, Drill-Across),
            ROLLUP/CUBE/GROUPING SETS, Window Analytics, Calendar/Fiscal hierarchies, and
            live SQL ↔ MDX translation.
          </p>
        </div>
      </div>

      {/* Top Toolbar (2 Strips) */}
      <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        {/* Strip 1: Cube, Time Mode, Demo Presets */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Cube:
            </span>
            {(
              [
                { id: "sales", label: "Sales" },
                { id: "inventory", label: "Inventory" },
                { id: "drill_across", label: "Drill-Across: Sales vs Inventory" },
              ] as Array<{ id: OlapCube; label: string }>
            ).map((c) => {
              const selected = activeTab === "olap" && state.cube === c.id;
              return (
                <button
                  key={c.id}
                  type="button"
                  onClick={() => {
                    setActiveTab("olap");
                    setState((prev) => sanitizeOlapStateForCube(prev, c.id));
                  }}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    selected
                      ? "bg-slate-900 text-white shadow-xs"
                      : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                  }`}
                >
                  {c.label}
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <Calendar className="h-3.5 w-3.5 text-slate-500" />
            <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
              Time:
            </span>
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
              <button
                type="button"
                onClick={() => {
                  setActiveTab("olap");
                  setState((prev) => applyCalendarModeChange(prev, "CALENDAR"));
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  state.calendar_mode === "CALENDAR"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Calendar
              </button>
              <button
                type="button"
                onClick={() => {
                  setActiveTab("olap");
                  setState((prev) => applyCalendarModeChange(prev, "FISCAL"));
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  state.calendar_mode === "FISCAL"
                    ? "bg-white text-indigo-700 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Fiscal (Apr)
              </button>
            </div>
          </div>
        </div>

        {/* Demo Presets Bar */}
        <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2.5">
          <span className="inline-flex items-center gap-1 pr-1 text-xs font-semibold text-slate-500">
            <Sparkles className="h-3.5 w-3.5 text-amber-500" />
            Presets:
          </span>
          {OLAP_DEMO_PRESETS.map((preset) => (
            <button
              key={preset.id}
              type="button"
              title={preset.description}
              onClick={() => {
                setActiveTab("olap");
                setState(preset.state);
              }}
              className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800"
            >
              {preset.label}
            </button>
          ))}
        </div>

        {/* Strip 2: OLAP / Window / Emp Tree Modes */}
        <div className="flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2.5">
          <span className="inline-flex items-center gap-1 pr-1 text-xs font-semibold text-slate-500">
            <Layers className="h-3.5 w-3.5 text-slate-500" />
            SQL / OLAP Mode:
          </span>
          {(
            [
              { key: "STANDARD", label: "Standard", mode: "STANDARD", win: "NONE" },
              { key: "ROLLUP", label: "ROLLUP", mode: "ROLLUP", win: "NONE" },
              { key: "CUBE", label: "CUBE", mode: "CUBE", win: "NONE" },
              {
                key: "GROUPING_SETS",
                label: "GROUPING SETS",
                mode: "GROUPING_SETS",
                win: "NONE",
              },
              {
                key: "WIN_RANK",
                label: "Window: Rank",
                mode: "WINDOW",
                win: "RANK",
              },
              {
                key: "WIN_MOV",
                label: "Window: MovAvg 3M",
                mode: "WINDOW",
                win: "MOV_AVG_3M",
              },
              {
                key: "WIN_YTD",
                label: "Window: YTD",
                mode: "WINDOW",
                win: "YTD",
              },
            ] as const
          ).map((item) => {
            const active =
              activeTab === "olap" &&
              state.olap_mode === item.mode &&
              (item.mode !== "WINDOW" || state.window_fn === item.win);
            return (
              <button
                key={item.key}
                type="button"
                onClick={() => {
                  setActiveTab("olap");
                  setState((prev) =>
                    applyOlapModeChange(prev, item.mode, item.win)
                  );
                }}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  active
                    ? "bg-blue-600 text-white shadow-xs"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                {item.label}
              </button>
            );
          })}

          <button
            type="button"
            onClick={() => setActiveTab("emp_tree")}
            className={`ml-auto inline-flex items-center gap-1.5 rounded-md px-3 py-1 text-xs font-semibold transition ${
              activeTab === "emp_tree"
                ? "bg-violet-700 text-white shadow-xs"
                : "border border-violet-200 bg-violet-50 text-violet-800 hover:bg-violet-100"
            }`}
          >
            <GitFork className="h-3.5 w-3.5" />
            <span>Emp Tree (Recursive)</span>
          </button>
        </div>
      </section>

      {/* Main 2-Column Workspace */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Dimension Palette OR Employee Tree Controls */}
        <aside className="space-y-4 lg:col-span-3">
          {activeTab === "emp_tree" ? (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="flex items-center gap-2">
                <GitFork className="h-4 w-4 text-violet-700" />
                <h2 className="text-sm font-semibold text-slate-900">
                  Employee Tree Controls
                </h2>
              </div>
              <p className="text-xs text-slate-600">
                Unbalanced parent-child hierarchy via{" "}
                <code className="font-mono">dw.dim_employee.manager_key</code>{" "}
                rolling up personal and team sales using PostgreSQL{" "}
                <code className="font-mono">WITH RECURSIVE</code>.
              </p>
              <div>
                <label className="text-xs font-semibold text-slate-700">
                  Filter by Calendar Year
                </label>
                <div className="mt-2 flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => setEmpYear(undefined)}
                    className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                      empYear === undefined
                        ? "bg-slate-900 text-white"
                        : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                    }`}
                  >
                    All Years
                  </button>
                  {YEAR_OPTIONS.map((yr) => (
                    <button
                      key={yr}
                      type="button"
                      onClick={() => setEmpYear(yr)}
                      className={`tabular-nums rounded-md px-2.5 py-1 text-xs font-medium ${
                        empYear === yr
                          ? "bg-slate-900 text-white"
                          : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                      }`}
                    >
                      {yr}
                    </button>
                  ))}
                </div>
              </div>
              <div className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
                <div className="flex justify-between">
                  <span className="text-slate-600">Nodes in Tree:</span>
                  <span className="tabular-nums font-semibold text-slate-900">
                    {empNodes.length}
                  </span>
                </div>
                <div className="mt-1 flex justify-between">
                  <span className="text-slate-600">Max Depth:</span>
                  <span className="tabular-nums font-semibold text-slate-900">
                    {empNodes.reduce((m, n) => Math.max(m, n.depth), 0)}
                  </span>
                </div>
                <div className="mt-1 flex justify-between">
                  <span className="text-slate-600">CEO Team Sales:</span>
                  <span className="tabular-nums font-semibold text-emerald-700">
                    {empNodes[0]
                      ? formatCurrency(empNodes[0].team_net_sales_vnd, "VND")
                      : "—"}
                  </span>
                </div>
              </div>
            </div>
          ) : (
            <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-900">
                  Dimension Palette
                </h2>
                <button
                  type="button"
                  onClick={() => setState((prev) => swapPivotAxes(prev))}
                  className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100"
                >
                  <ArrowLeftRight className="h-3 w-3" />
                  <span>Pivot</span>
                </button>
              </div>

              {/* Rows */}
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Rows ({state.rows.length})
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {state.rows.map((dimKey) => {
                    const meta = DIM_MAP.get(dimKey);
                    return (
                      <div
                        key={dimKey}
                        className="inline-flex items-center gap-1 rounded-md border border-blue-200 bg-blue-50 px-2 py-1 text-xs font-medium text-blue-900"
                      >
                        <span>{meta?.label ?? dimKey}</span>
                        {meta?.rollUpTo && (
                          <button
                            type="button"
                            title="Roll up"
                            onClick={() =>
                              setState((prev) => rollUpDimension(prev, dimKey))
                            }
                            className="rounded p-0.5 hover:bg-blue-200"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                        )}
                        {meta?.drillDownTo && (
                          <button
                            type="button"
                            title="Drill down"
                            onClick={() =>
                              setState((prev) => drillDownDimension(prev, dimKey))
                            }
                            className="rounded p-0.5 hover:bg-blue-200"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        )}
                        <button
                          type="button"
                          title="Remove from Rows"
                          onClick={() => removeDimensionFromAxis("rows", dimKey)}
                          className="rounded p-0.5 text-blue-700 hover:bg-blue-200"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    );
                  })}
                </div>
                <select
                  value={addRowDimKey}
                  onChange={(e) => addDimensionToAxis("rows", e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700"
                >
                  <option value="">+ Add Row Dimension...</option>
                  {unusedDims.map((d) => (
                    <option key={d.key} value={d.key}>
                      [{d.group}] {d.label}
                    </option>
                  ))}
                </select>
              </div>

              {/* Columns */}
              <div className="space-y-2 border-t border-slate-100 pt-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Columns ({state.columns.length})
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {state.columns.map((dimKey) => {
                    const meta = DIM_MAP.get(dimKey);
                    return (
                      <div
                        key={dimKey}
                        className="inline-flex items-center gap-1 rounded-md border border-emerald-200 bg-emerald-50 px-2 py-1 text-xs font-medium text-emerald-900"
                      >
                        <span>{meta?.label ?? dimKey}</span>
                        {meta?.rollUpTo && (
                          <button
                            type="button"
                            title="Roll up"
                            onClick={() =>
                              setState((prev) => rollUpDimension(prev, dimKey))
                            }
                            className="rounded p-0.5 hover:bg-emerald-200"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                        )}
                        {meta?.drillDownTo && (
                          <button
                            type="button"
                            title="Drill down"
                            onClick={() =>
                              setState((prev) => drillDownDimension(prev, dimKey))
                            }
                            className="rounded p-0.5 hover:bg-emerald-200"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        )}
                        <button
                          type="button"
                          title="Remove from Columns"
                          onClick={() => removeDimensionFromAxis("columns", dimKey)}
                          className="rounded p-0.5 text-emerald-700 hover:bg-emerald-200"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </div>
                    );
                  })}
                </div>
                <select
                  value={addColDimKey}
                  onChange={(e) => addDimensionToAxis("columns", e.target.value)}
                  className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs text-slate-700"
                >
                  <option value="">+ Add Column Dimension...</option>
                  {unusedDims.map((d) => (
                    <option key={d.key} value={d.key}>
                      [{d.group}] {d.label}
                    </option>
                  ))}
                </select>
              </div>

              {/* Filters (Dice) */}
              <div className="space-y-3 border-t border-slate-100 pt-3">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <Filter className="h-3 w-3" />
                    Filters (Dice)
                  </span>
                  {activeFilterCount > 0 && (
                    <button
                      type="button"
                      onClick={() => setState((prev) => clearAllOlapFilters(prev))}
                      className="text-[11px] font-medium text-rose-600 hover:underline"
                    >
                      Clear Filters ({activeFilterCount})
                    </button>
                  )}
                </div>

                {/* Active Drill-Down / Extra Filters */}
                {Object.entries(state.filters)
                  .filter(
                    ([k, vals]) =>
                      vals.length > 0 &&
                      ![
                        "calendar_year",
                        "fiscal_year",
                        "region_name",
                        "channel_code",
                        "category_name",
                        "customer_type",
                      ].includes(k)
                  )
                  .map(([dimKey, vals]) => (
                    <div
                      key={dimKey}
                      className="flex flex-wrap items-center gap-1 rounded-lg border border-blue-200 bg-blue-50/70 px-2.5 py-1.5 text-xs"
                    >
                      <span className="font-semibold text-blue-900">
                        {DIM_MAP.get(dimKey)?.label ?? dimKey}:
                      </span>
                      {vals.map((val) => (
                        <button
                          key={String(val)}
                          type="button"
                          onClick={() => toggleFilterValue(dimKey, val)}
                          className="inline-flex items-center gap-1 rounded bg-white px-1.5 py-0.5 text-[11px] font-medium text-blue-800 ring-1 ring-blue-200 hover:bg-rose-50 hover:text-rose-700"
                        >
                          <span>{String(val)}</span>
                          <X className="h-3 w-3" />
                        </button>
                      ))}
                    </div>
                  ))}

                {/* Generalized B2C / B2B Switch */}
                {state.cube === "sales" && (
                  <div className="rounded-lg border border-slate-200 bg-slate-50 p-2.5">
                    <div className="flex items-center justify-between">
                      <span className="text-[11px] font-semibold text-slate-700">
                        Customer Type (Generalized)
                      </span>
                    </div>
                    <div className="mt-1.5 grid grid-cols-3 gap-1">
                      {(["ALL", "B2C", "B2B"] as const).map((ct) => (
                        <button
                          key={ct}
                          type="button"
                          onClick={() =>
                            setState((prev) => applyCustomerTypePreset(prev, ct))
                          }
                          className={`rounded px-2 py-1 text-xs font-semibold transition ${
                            activeCustomerType === ct
                              ? "bg-slate-900 text-white"
                              : "bg-white text-slate-700 ring-1 ring-slate-200 hover:bg-slate-100"
                          }`}
                        >
                          {ct === "ALL" ? "All" : ct}
                        </button>
                      ))}
                    </div>
                    <p className="mt-1.5 text-[10px] leading-snug text-slate-500">
                      B2C → Age Group / Profession · B2B → Industry / Company Size
                    </p>
                  </div>
                )}

                {/* Year Chips */}
                <div>
                  <span className="text-[11px] font-medium text-slate-600">
                    {state.calendar_mode === "FISCAL" ? "Fiscal Year" : "Calendar Year"}
                  </span>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {YEAR_OPTIONS.map((yr) => {
                      const active = (state.filters[yearFilterKey] ?? []).includes(yr);
                      return (
                        <button
                          key={yr}
                          type="button"
                          onClick={() => toggleFilterValue(yearFilterKey, yr)}
                          className={`tabular-nums rounded px-2 py-0.5 text-xs font-medium ${
                            active
                              ? "bg-slate-900 text-white"
                              : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                          }`}
                        >
                          {yr}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Region Chips */}
                <div>
                  <span className="text-[11px] font-medium text-slate-600">Region</span>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {REGION_OPTIONS.map((reg) => {
                      const active = (state.filters.region_name ?? []).includes(reg);
                      return (
                        <button
                          key={reg}
                          type="button"
                          onClick={() => toggleFilterValue("region_name", reg)}
                          className={`rounded px-2 py-0.5 text-xs font-medium ${
                            active
                              ? "bg-slate-900 text-white"
                              : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                          }`}
                        >
                          {reg}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Channel Chips (Sales Only) */}
                {state.cube === "sales" && (
                  <div>
                    <span className="text-[11px] font-medium text-slate-600">
                      Channel
                    </span>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {CHANNEL_OPTIONS.map((ch) => {
                        const active = (state.filters.channel_code ?? []).includes(ch);
                        return (
                          <button
                            key={ch}
                            type="button"
                            onClick={() => toggleFilterValue("channel_code", ch)}
                            className={`rounded px-2 py-0.5 text-xs font-medium ${
                              active
                                ? "bg-slate-900 text-white"
                                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                            }`}
                          >
                            {ch}
                          </button>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Category Chips */}
                <div>
                  <span className="text-[11px] font-medium text-slate-600">
                    Category
                  </span>
                  <div className="mt-1 flex flex-wrap gap-1">
                    {CATEGORY_OPTIONS.map((cat) => {
                      const active = (state.filters.category_name ?? []).includes(cat);
                      return (
                        <button
                          key={cat}
                          type="button"
                          onClick={() => toggleFilterValue("category_name", cat)}
                          className={`rounded px-2 py-0.5 text-xs font-medium ${
                            active
                              ? "bg-slate-900 text-white"
                              : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                          }`}
                        >
                          {cat}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Measures */}
              <div className="space-y-2 border-t border-slate-100 pt-3">
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                  Measures ({state.measures.length})
                </span>
                <div className="space-y-1.5">
                  {availableMeasures.map((m) => {
                    const checked = state.measures.includes(m.key);
                    const disabled = checked && state.measures.length === 1;
                    return (
                      <label
                        key={m.key}
                        className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs ${
                          checked
                            ? "border-slate-300 bg-slate-50"
                            : "border-slate-100 bg-white hover:bg-slate-50"
                        }`}
                      >
                        <span className="flex items-center gap-2">
                          <input
                            type="checkbox"
                            checked={checked}
                            disabled={disabled}
                            onChange={() => toggleMeasure(m.key)}
                            className="h-3.5 w-3.5 rounded border-slate-300 text-slate-900"
                          />
                          <span className="font-medium text-slate-800">{m.label}</span>
                        </span>
                        <span
                          className={`shrink-0 rounded px-1.5 py-0.5 text-[9px] font-semibold ${additivityBadgeClass(
                            m.additivity
                          )}`}
                        >
                          {m.additivity === "ADDITIVE"
                            ? "ADD"
                            : m.additivity === "SEMI_ADDITIVE"
                              ? "SEMI"
                              : "NON-ADD"}
                        </span>
                      </label>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </aside>

        {/* Right Column: Chart, Pivot/Tree, Query Inspector */}
        <main className="space-y-6 lg:col-span-9">
          {activeTab === "emp_tree" ? (
            <>
              {empError && (
                <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                  <div className="flex items-center gap-2">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    <span>{empError}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => void loadEmployeeTree(empYear)}
                    className="rounded-md bg-rose-700 px-3 py-1 text-xs font-semibold text-white hover:bg-rose-800"
                  >
                    Retry
                  </button>
                </div>
              )}

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-sm font-semibold text-slate-900">
                      Personal vs Rolled-up Team Net Sales (VND)
                    </h3>
                    <p className="text-xs text-slate-500">
                      Each manager&apos;s team total aggregates all recursive descendants via{" "}
                      <code className="font-mono">emp_closure</code>.
                    </p>
                  </div>
                  {empLoading && (
                    <span className="inline-flex items-center gap-1 text-xs text-slate-500">
                      <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                      Loading...
                    </span>
                  )}
                </div>

                <div className="mt-4 h-72 w-full min-w-0">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart
                      data={empNodes}
                      margin={{ top: 8, right: 16, left: 8, bottom: 24 }}
                    >
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis
                        dataKey="full_name"
                        tick={{ fontSize: 11, fill: "#475569" }}
                        interval={0}
                        angle={-15}
                        textAnchor="end"
                        height={52}
                      />
                      <YAxis
                        tick={{ fontSize: 11, fill: "#475569" }}
                        tickFormatter={(v: number) =>
                          v >= 1_000_000_000
                            ? `${(v / 1_000_000_000).toFixed(1)}B`
                            : `${(v / 1_000_000).toFixed(0)}M`
                        }
                      />
                      <Tooltip
                        formatter={(val: unknown) =>
                          formatCurrency(Number(val ?? 0), "VND")
                        }
                      />
                      <Legend wrapperStyle={{ fontSize: "12px" }} />
                      <Bar
                        dataKey="personal_net_sales_vnd"
                        name="Personal Sales"
                        fill="#2563eb"
                        radius={[4, 4, 0, 0]}
                      />
                      <Bar
                        dataKey="team_net_sales_vnd"
                        name="Rolled-up Team Sales"
                        fill="#0f172a"
                        radius={[4, 4, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </section>

              <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
                <h3 className="text-sm font-semibold text-slate-900">
                  Unbalanced Recursive Employee Tree (WITH RECURSIVE)
                </h3>
                <div className="mt-3 overflow-x-auto rounded-lg border border-slate-200">
                  <table className="min-w-full divide-y divide-slate-200 text-xs">
                    <thead className="bg-slate-50">
                      <tr>
                        <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                          Employee Hierarchy
                        </th>
                        <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                          Code
                        </th>
                        <th className="px-3 py-2.5 text-left font-semibold text-slate-700">
                          Role
                        </th>
                        <th className="px-3 py-2.5 text-right font-semibold text-slate-700">
                          Team Size
                        </th>
                        <th className="px-3 py-2.5 text-right font-semibold text-slate-700">
                          Territories
                        </th>
                        <th className="px-3 py-2.5 text-right font-semibold text-slate-700">
                          Personal Sales
                        </th>
                        <th className="px-3 py-2.5 text-right font-semibold text-slate-700">
                          Team Sales (Roll-up)
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 bg-white">
                      {empNodes.map((node) => (
                        <tr key={node.employee_key} className="hover:bg-slate-50">
                          <td className="whitespace-nowrap px-3 py-2 font-medium text-slate-900">
                            <span
                              style={{ paddingLeft: `${node.depth * 20}px` }}
                              className="inline-flex items-center gap-1.5"
                            >
                              {node.depth > 0 && (
                                <span className="text-slate-400">└─</span>
                              )}
                              <span>{node.full_name}</span>
                            </span>
                          </td>
                          <td className="whitespace-nowrap px-3 py-2 font-mono text-slate-600">
                            {node.employee_code}
                          </td>
                          <td className="whitespace-nowrap px-3 py-2 text-slate-700">
                            {node.role_title}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-slate-700">
                            {formatNumber(node.team_size)}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-slate-700">
                            {formatNumber(node.territory_count)}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right text-slate-700">
                            {formatCurrency(node.personal_net_sales_vnd, "VND")}
                          </td>
                          <td className="tabular-nums whitespace-nowrap px-3 py-2 text-right font-semibold text-slate-900">
                            {formatCurrency(node.team_net_sales_vnd, "VND")}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </section>

              <QueryInspector
                executedSql={EMP_TREE_SQL}
                equivalentMdx={empDatamemberMdx}
                sourceLayer="dw"
                executionMs={empDurationMs}
                mdxReference={mdxReference}
                title="Recursive Hierarchy SQL ↔ MDX .DATAMEMBER Inspector"
              />
            </>
          ) : (
            <>
              {olapError && (
                <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
                  <div className="flex items-center gap-2">
                    <AlertCircle className="h-4 w-4 shrink-0" />
                    <span>{olapError}</span>
                  </div>
                  <button
                    type="button"
                    onClick={() => setState(OLAP_DEMO_PRESETS[0].state)}
                    className="rounded-md bg-rose-700 px-3 py-1 text-xs font-semibold text-white hover:bg-rose-800"
                  >
                    Reset Preset
                  </button>
                </div>
              )}

              {olapLoading && (
                <div className="flex items-center gap-2 text-xs font-medium text-slate-500">
                  <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                  <span>Running live OLAP query on PostgreSQL 16...</span>
                </div>
              )}

              <OlapChart
                response={response}
                rowDims={state.rows}
                colDims={state.columns}
                measures={state.measures}
                windowFn={state.window_fn}
              />

              <PivotTable
                response={response}
                rowDims={state.rows}
                colDims={state.columns}
                measures={state.measures}
                olapMode={state.olap_mode}
                onDrillDown={(dimKey, filterVal) =>
                  setState((prev) => drillDownDimension(prev, dimKey, filterVal))
                }
                onRollUp={(dimKey) =>
                  setState((prev) => rollUpDimension(prev, dimKey))
                }
              />

              <QueryInspector
                executedSql={response?.executed_sql ?? ""}
                equivalentMdx={response?.equivalent_mdx ?? ""}
                sourceLayer={response?.source_layer ?? "dw"}
                executionMs={response?.execution_ms ?? 0}
                mdxReference={mdxReference}
              />
            </>
          )}
        </main>
      </div>
    </div>
  );
}
