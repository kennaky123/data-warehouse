"use client";

import { useEffect, useMemo, useState } from "react";
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from "@tanstack/react-table";
import { ArrowUpDown, Minus, Plus, Table2 } from "lucide-react";
import {
  buildPivotMatrix,
  formatFlatDimCellLabel,
  formatOlapCellValue,
  OLAP_DIMENSIONS,
  OLAP_MEASURES,
  type OlapMode,
} from "@/lib/olap";
import type { OlapQueryResponse } from "@/lib/types";

interface PivotTableProps {
  response: OlapQueryResponse | null;
  rowDims: string[];
  colDims: string[];
  measures: string[];
  olapMode: OlapMode;
  onDrillDown?: (dimKey: string, filterValue?: string | number) => void;
  onRollUp?: (dimKey: string) => void;
}

const DIM_META_MAP = new Map(OLAP_DIMENSIONS.map((d) => [d.key, d]));
const MEASURE_META_MAP = new Map(OLAP_MEASURES.map((m) => [m.key, m]));

function getColumnHeaderLabel(key: string): string {
  if (key === "__row_total") return "Total";
  if (key === "mov_avg_3m") return "3M Moving Avg";
  if (key === "ytd_total") return "YTD Total";
  if (key === "rank_pos") return "Rank";
  if (key === "share_of_partition") return "Share %";
  return DIM_META_MAP.get(key)?.label ?? MEASURE_META_MAP.get(key)?.shortLabel ?? key;
}

function isNumericColKey(key: string): boolean {
  if (key === "__row_total" || key === "mov_avg_3m" || key === "ytd_total" || key === "rank_pos" || key === "share_of_partition") {
    return true;
  }
  return MEASURE_META_MAP.has(key);
}

export function PivotTable({
  response,
  rowDims,
  colDims,
  measures,
  olapMode,
  onDrillDown,
  onRollUp,
}: PivotTableProps) {
  const canMatrix = colDims.length > 0 && olapMode === "STANDARD";
  const [viewMode, setViewMode] = useState<"matrix" | "flat">(
    canMatrix ? "matrix" : "flat"
  );
  const [primaryMeasure, setPrimaryMeasure] = useState<string>(
    measures[0] ?? "net_sales_vnd"
  );
  const [sorting, setSorting] = useState<SortingState>([]);

  useEffect(() => {
    setViewMode(canMatrix ? "matrix" : "flat");
  }, [canMatrix]);

  useEffect(() => {
    if (!measures.includes(primaryMeasure)) {
      setPrimaryMeasure(measures[0] ?? "net_sales_vnd");
    }
  }, [measures, primaryMeasure]);

  const effectiveMode = canMatrix ? viewMode : "flat";
  const primaryUnit = MEASURE_META_MAP.get(measures[0] ?? "")?.unit ?? "vnd";

  const matrix = useMemo(() => {
    if (!response || effectiveMode !== "matrix") return null;
    return buildPivotMatrix(response, rowDims, colDims, primaryMeasure);
  }, [response, effectiveMode, rowDims, colDims, primaryMeasure]);

  const flatRows = useMemo(() => response?.rows ?? [], [response]);

  const flatColumns = useMemo<ColumnDef<Record<string, unknown>>[]>(() => {
    if (!response) return [];
    const visibleCols = response.columns.filter((c) => c !== "grouping_bitmask");
    const dimKeysInRes = visibleCols.filter((c) => DIM_META_MAP.has(c));

    return visibleCols.map((colKey) => {
      const dimMeta = DIM_META_MAP.get(colKey);
      const numeric = isNumericColKey(colKey);
      return {
        id: colKey,
        accessorFn: (row) => row[colKey] ?? null,
        header: () => (
          <div className={`flex items-center gap-1 ${numeric ? "justify-end" : ""}`}>
            <span>{getColumnHeaderLabel(colKey)}</span>
            {dimMeta?.rollUpTo && onRollUp && (
              <button
                type="button"
                title={`Roll up to ${DIM_META_MAP.get(dimMeta.rollUpTo)?.label ?? dimMeta.rollUpTo}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onRollUp(colKey);
                }}
                className="rounded border border-slate-300 bg-white px-1 py-0.5 text-[10px] font-semibold text-slate-700 hover:bg-slate-100"
              >
                <Minus className="h-2.5 w-2.5" />
              </button>
            )}
            {dimMeta?.drillDownTo && onDrillDown && (
              <button
                type="button"
                title={`Drill down to ${DIM_META_MAP.get(dimMeta.drillDownTo)?.label ?? dimMeta.drillDownTo}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onDrillDown(colKey);
                }}
                className="rounded border border-slate-300 bg-white px-1 py-0.5 text-[10px] font-semibold text-slate-700 hover:bg-slate-100"
              >
                <Plus className="h-2.5 w-2.5" />
              </button>
            )}
          </div>
        ),
        cell: (ctx) => {
          const row = ctx.row.original;
          const bitmask = Number(row.grouping_bitmask ?? 0);
          const rawVal = ctx.getValue();

          if (dimMeta) {
            if (rawVal === null || rawVal === undefined) {
              const allDimsNull = dimKeysInRes.every(
                (dk) => row[dk] === null || row[dk] === undefined
              );
              const label = formatFlatDimCellLabel(rawVal, bitmask, allDimsNull);
              return (
                <span
                  className={
                    bitmask > 0 ? "italic text-slate-600" : "text-slate-400"
                  }
                >
                  {label}
                </span>
              );
            }
            const canCellDrill =
              Boolean(dimMeta.drillDownTo) &&
              Boolean(onDrillDown) &&
              bitmask === 0 &&
              (typeof rawVal === "string" || typeof rawVal === "number");

            return (
              <div className="inline-flex items-center gap-1.5">
                <span className="font-medium text-slate-900">
                  {formatOlapCellValue(colKey, rawVal, primaryUnit)}
                </span>
                {canCellDrill && (
                  <button
                    type="button"
                    title={`Drill down ${String(rawVal)}`}
                    onClick={() => onDrillDown?.(colKey, rawVal as string | number)}
                    className="rounded border border-slate-200 bg-slate-50 px-1 py-0.5 text-[10px] font-semibold text-slate-600 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                  >
                    +
                  </button>
                )}
              </div>
            );
          }

          return (
            <span className="tabular-nums">
              {formatOlapCellValue(colKey, rawVal, primaryUnit)}
            </span>
          );
        },
      };
    });
  }, [response, onDrillDown, onRollUp, primaryUnit]);

  const matrixColumns = useMemo<ColumnDef<Record<string, unknown>>[]>(() => {
    if (!matrix) return [];
    const dimCols: ColumnDef<Record<string, unknown>>[] = matrix.rowDims.map((dimKey) => {
      const dimMeta = DIM_META_MAP.get(dimKey);
      return {
        id: dimKey,
        accessorFn: (row) => row[dimKey] ?? null,
        header: () => (
          <div className="flex items-center gap-1">
            <span>{getColumnHeaderLabel(dimKey)}</span>
            {dimMeta?.rollUpTo && onRollUp && (
              <button
                type="button"
                title={`Roll up to ${DIM_META_MAP.get(dimMeta.rollUpTo)?.label ?? dimMeta.rollUpTo}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onRollUp(dimKey);
                }}
                className="rounded border border-slate-300 bg-white px-1 py-0.5 text-[10px] text-slate-700 hover:bg-slate-100"
              >
                <Minus className="h-2.5 w-2.5" />
              </button>
            )}
            {dimMeta?.drillDownTo && onDrillDown && (
              <button
                type="button"
                title={`Drill down to ${DIM_META_MAP.get(dimMeta.drillDownTo)?.label ?? dimMeta.drillDownTo}`}
                onClick={(e) => {
                  e.stopPropagation();
                  onDrillDown(dimKey);
                }}
                className="rounded border border-slate-300 bg-white px-1 py-0.5 text-[10px] text-slate-700 hover:bg-slate-100"
              >
                <Plus className="h-2.5 w-2.5" />
              </button>
            )}
          </div>
        ),
        cell: (ctx) => {
          const val = ctx.getValue();
          const canCellDrill =
            Boolean(dimMeta?.drillDownTo) &&
            Boolean(onDrillDown) &&
            (typeof val === "string" || typeof val === "number");
          return (
            <div className="inline-flex items-center gap-1.5">
              <span className="font-medium text-slate-900">
                {formatOlapCellValue(dimKey, val, primaryUnit)}
              </span>
              {canCellDrill && (
                <button
                  type="button"
                  title={`Drill down ${String(val)}`}
                  onClick={() => onDrillDown?.(dimKey, val as string | number)}
                  className="rounded border border-slate-200 bg-slate-50 px-1 py-0.5 text-[10px] font-semibold text-slate-600 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-700"
                >
                  +
                </button>
              )}
            </div>
          );
        },
      };
    });

    const valueCols: ColumnDef<Record<string, unknown>>[] = matrix.colKeys.map(
      (colValKey) => ({
        id: `col_${colValKey}`,
        accessorFn: (row) => row[colValKey] ?? null,
        header: () => <div className="text-right">{colValKey}</div>,
        cell: (ctx) => (
          <span className="tabular-nums">
            {formatOlapCellValue(matrix.primaryMeasure, ctx.getValue())}
          </span>
        ),
      })
    );

    const totalCol: ColumnDef<Record<string, unknown>> = {
      id: "__row_total",
      accessorFn: (row) => row.__row_total ?? 0,
      header: () => <div className="text-right font-semibold">Total</div>,
      cell: (ctx) => (
        <span className="tabular-nums font-semibold text-slate-900">
          {formatOlapCellValue(matrix.primaryMeasure, ctx.getValue())}
        </span>
      ),
    };

    return [...dimCols, ...valueCols, totalCol];
  }, [matrix, onDrillDown, onRollUp, primaryUnit]);

  const tableData = effectiveMode === "matrix" ? (matrix?.rows ?? []) : flatRows;
  const tableColumns = effectiveMode === "matrix" ? matrixColumns : flatColumns;

  const table = useReactTable({
    data: tableData,
    columns: tableColumns,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  if (!response) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <h3 className="text-sm font-semibold text-slate-900">Pivot Results Grid</h3>
        <p className="mt-2 text-xs text-slate-500">Waiting for first OLAP query...</p>
      </section>
    );
  }

  if (response.rows.length === 0) {
    return (
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex items-center gap-2">
          <Table2 className="h-4 w-4 text-slate-600" />
          <h3 className="text-sm font-semibold text-slate-900">Pivot Results Grid</h3>
        </div>
        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Không có bản ghi khớp bộ lọc (Empty Slice — tương đương{" "}
          <code className="font-mono font-semibold">NON EMPTY</code> trong MDX).
        </div>
      </section>
    );
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3">
        <div className="flex items-center gap-2">
          <Table2 className="h-4 w-4 text-slate-600" />
          <h3 className="text-sm font-semibold text-slate-900">
            {effectiveMode === "matrix" ? "Cross-Tab Pivot Matrix" : "Analytical Result Grid"}
          </h3>
          <span className="tabular-nums rounded-full bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-600">
            {tableData.length} rows
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {effectiveMode === "matrix" && measures.length > 1 && (
            <label className="flex items-center gap-1.5 text-xs text-slate-600">
              <span>Matrix Measure:</span>
              <select
                value={primaryMeasure}
                onChange={(e) => setPrimaryMeasure(e.target.value)}
                className="rounded-md border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-800"
              >
                {measures.map((m) => (
                  <option key={m} value={m}>
                    {MEASURE_META_MAP.get(m)?.shortLabel ?? m}
                  </option>
                ))}
              </select>
            </label>
          )}

          {canMatrix && (
            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
              <button
                type="button"
                onClick={() => setViewMode("matrix")}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  effectiveMode === "matrix"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Matrix Pivot
              </button>
              <button
                type="button"
                onClick={() => setViewMode("flat")}
                className={`rounded-md px-2.5 py-1 text-xs font-medium transition ${
                  effectiveMode === "flat"
                    ? "bg-white text-slate-900 shadow-xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Flat Table
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-slate-200">
        <table className="min-w-full divide-y divide-slate-200 text-xs">
          <thead className="bg-slate-50">
            {table.getHeaderGroups().map((hg) => (
              <tr key={hg.id}>
                {hg.headers.map((header) => (
                  <th
                    key={header.id}
                    onClick={header.column.getToggleSortingHandler()}
                    className="cursor-pointer select-none whitespace-nowrap px-3 py-2.5 text-left font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    <div className="flex items-center justify-between gap-1">
                      {flexRender(header.column.columnDef.header, header.getContext())}
                      <ArrowUpDown className="h-3 w-3 shrink-0 text-slate-400" />
                    </div>
                  </th>
                ))}
                {effectiveMode === "flat" &&
                  response.columns.includes("grouping_bitmask") && (
                    <th className="whitespace-nowrap px-3 py-2.5 text-left font-semibold text-slate-700">
                      Rollup Level
                    </th>
                  )}
              </tr>
            ))}
          </thead>

          <tbody className="divide-y divide-slate-100 bg-white">
            {table.getRowModel().rows.map((row) => {
              const bitmask = Number(row.original.grouping_bitmask ?? 0);
              const isGrandTotal =
                effectiveMode === "flat" &&
                bitmask > 0 &&
                rowDims
                  .concat(colDims)
                  .every(
                    (d) =>
                      row.original[d] === null || row.original[d] === undefined
                  );
              const isSubtotal = effectiveMode === "flat" && bitmask > 0 && !isGrandTotal;

              return (
                <tr
                  key={row.id}
                  className={
                    isGrandTotal
                      ? "bg-slate-100 font-semibold text-slate-900"
                      : isSubtotal
                        ? "bg-amber-50/70 font-medium text-slate-900"
                        : "hover:bg-slate-50/70"
                  }
                >
                  {row.getVisibleCells().map((cell) => {
                    const colId = cell.column.id;
                    const numeric =
                      colId.startsWith("col_") || isNumericColKey(colId);
                    return (
                      <td
                        key={cell.id}
                        className={`whitespace-nowrap px-3 py-2 ${
                          numeric ? "text-right" : "text-left"
                        }`}
                      >
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    );
                  })}
                  {effectiveMode === "flat" &&
                    response.columns.includes("grouping_bitmask") && (
                      <td className="whitespace-nowrap px-3 py-2">
                        {isGrandTotal ? (
                          <span className="rounded bg-slate-900 px-2 py-0.5 text-[10px] font-semibold text-white">
                            Grand Total
                          </span>
                        ) : isSubtotal ? (
                          <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            Subtotal
                          </span>
                        ) : (
                          <span className="text-slate-400">Detail</span>
                        )}
                      </td>
                    )}
                </tr>
              );
            })}
          </tbody>

          {effectiveMode === "matrix" && matrix && matrix.rows.length > 0 && (
            <tfoot className="border-t-2 border-slate-200 bg-slate-100 font-semibold text-slate-900">
              <tr>
                {matrix.rowDims.map((dimKey, idx) => (
                  <td key={dimKey} className="whitespace-nowrap px-3 py-2.5">
                    {idx === 0 ? "Grand Total" : ""}
                  </td>
                ))}
                {matrix.colKeys.map((colValKey) => (
                  <td
                    key={colValKey}
                    className="tabular-nums whitespace-nowrap px-3 py-2.5 text-right"
                  >
                    {formatOlapCellValue(
                      matrix.primaryMeasure,
                      matrix.columnTotals[colValKey] ?? null
                    )}
                  </td>
                ))}
                <td className="tabular-nums whitespace-nowrap px-3 py-2.5 text-right">
                  {formatOlapCellValue(matrix.primaryMeasure, matrix.grandTotal)}
                </td>
              </tr>
            </tfoot>
          )}
        </table>
      </div>
    </section>
  );
}
