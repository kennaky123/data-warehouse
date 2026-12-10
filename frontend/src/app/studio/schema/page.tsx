"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  Check,
  Database,
  GitFork,
  Layers,
  Link2,
  RefreshCw,
  Table2,
} from "lucide-react";
import { ApiError, getSchemaMetadata } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import {
  extractConstellationLinks,
  getConformedDimensionNames,
  groupSchemaTablesByRole,
  parseReferenceTarget,
} from "@/lib/studio";
import type {
  SchemaMeasureInfo,
  SchemaMetadataResponse,
  SchemaTableInfo,
} from "@/lib/types";

type AdditivityFilter = "ALL" | SchemaMeasureInfo["additivity"];

const CONFORMED_AND_SNOWFLAKE_ORDER = [
  "dim_time",
  "dim_geography",
  "dim_product",
  "dim_subcategory",
  "dim_category",
  "dim_supplier",
];

function fullTableName(table: SchemaTableInfo): string {
  return `${table.schema_name}.${table.table_name}`;
}

function roleBadgeClass(role: SchemaTableInfo["role"]): string {
  switch (role) {
    case "FACT":
      return "bg-blue-100 text-blue-800 border-blue-200";
    case "DIMENSION":
      return "bg-indigo-100 text-indigo-800 border-indigo-200";
    case "BRIDGE":
      return "bg-violet-100 text-violet-800 border-violet-200";
    case "MART_MV":
      return "bg-emerald-100 text-emerald-800 border-emerald-200";
  }
}

function additivityBadgeClass(
  additivity: SchemaMeasureInfo["additivity"]
): string {
  switch (additivity) {
    case "ADDITIVE":
      return "bg-emerald-100 text-emerald-800";
    case "SEMI_ADDITIVE":
      return "bg-amber-100 text-amber-800";
    case "NON_ADDITIVE":
      return "bg-purple-100 text-purple-800";
  }
}

export default function StudioSchemaPage() {
  const [metadata, setMetadata] = useState<SchemaMetadataResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedTableKey, setSelectedTableKey] =
    useState<string>("dw.fact_sales");
  const [additivityFilter, setAdditivityFilter] =
    useState<AdditivityFilter>("ALL");

  const loadMetadata = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getSchemaMetadata();
      setMetadata(res);
      setSelectedTableKey((prev) => {
        const hasPrev = res.tables.some((t) => fullTableName(t) === prev);
        if (hasPrev) return prev;
        const factSales = res.tables.find(
          (t) => fullTableName(t) === "dw.fact_sales"
        );
        if (factSales) return fullTableName(factSales);
        return res.tables[0] ? fullTableName(res.tables[0]) : "";
      });
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Không thể tải metadata lược đồ từ backend."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadMetadata();
  }, [loadMetadata]);

  const grouped = useMemo(
    () => groupSchemaTablesByRole(metadata?.tables ?? []),
    [metadata]
  );

  const links = useMemo(
    () => extractConstellationLinks(metadata?.tables ?? []),
    [metadata]
  );

  const conformedDimNames = useMemo(
    () => new Set(getConformedDimensionNames(metadata?.bus_matrix ?? [])),
    [metadata]
  );

  const selectedTable = useMemo(() => {
    if (!metadata) return null;
    return (
      metadata.tables.find((t) => fullTableName(t) === selectedTableKey) ??
      metadata.tables[0] ??
      null
    );
  }, [metadata, selectedTableKey]);

  const connectedTables = useMemo(() => {
    const related = new Set<string>();
    if (!selectedTable) return related;
    const key = fullTableName(selectedTable);
    for (const link of links) {
      if (link.fromTable === key) {
        related.add(link.toTable);
      } else if (link.toTable === key) {
        related.add(link.fromTable);
      }
    }
    return related;
  }, [links, selectedTable]);

  const factSalesTable = useMemo(
    () =>
      metadata?.tables.find((t) => fullTableName(t) === "dw.fact_sales") ??
      null,
    [metadata]
  );

  const conformedAndSnowflakeDims = useMemo(() => {
    const orderMap = new Map(
      CONFORMED_AND_SNOWFLAKE_ORDER.map((name, idx) => [name, idx])
    );
    return grouped.DIMENSION.filter((t) => orderMap.has(t.table_name)).sort(
      (a, b) =>
        (orderMap.get(a.table_name) ?? 99) - (orderMap.get(b.table_name) ?? 99)
    );
  }, [grouped.DIMENSION]);

  const salesAndInventoryDimsAndBridges = useMemo(() => {
    const topSet = new Set(CONFORMED_AND_SNOWFLAKE_ORDER);
    const remainingDims = grouped.DIMENSION.filter(
      (t) => !topSet.has(t.table_name)
    );
    return [...remainingDims, ...grouped.BRIDGE];
  }, [grouped.DIMENSION, grouped.BRIDGE]);

  const filteredMeasures = useMemo(() => {
    const all = metadata?.measures ?? [];
    if (additivityFilter === "ALL") return all;
    return all.filter((m) => m.additivity === additivityFilter);
  }, [metadata, additivityFilter]);

  const busMatrixDimColumns = useMemo(() => {
    const first = metadata?.bus_matrix?.[0];
    return first ? Object.keys(first.dimensions) : [];
  }, [metadata]);

  const linkCountByTable = useMemo(() => {
    const counts = new Map<string, number>();
    for (const link of links) {
      counts.set(link.fromTable, (counts.get(link.fromTable) ?? 0) + 1);
      counts.set(link.toTable, (counts.get(link.toTable) ?? 0) + 1);
    }
    return counts;
  }, [links]);

  const renderTableNode = (table: SchemaTableInfo) => {
    const fqName = fullTableName(table);
    const isSelected = selectedTable && fullTableName(selectedTable) === fqName;
    const isNeighbor = !isSelected && connectedTables.has(fqName);
    const isConformed = conformedDimNames.has(table.table_name);
    const fkDegree = linkCountByTable.get(fqName) ?? 0;

    return (
      <button
        key={fqName}
        type="button"
        onClick={() => setSelectedTableKey(fqName)}
        className={`flex flex-col justify-between rounded-lg border p-3 text-left transition ${
          isSelected
            ? "border-blue-600 bg-blue-50/70 ring-2 ring-blue-500/30"
            : isNeighbor
            ? "border-indigo-300 bg-indigo-50/40 ring-1 ring-indigo-200"
            : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
        }`}
      >
        <div className="flex items-start justify-between gap-1.5">
          <span className="truncate font-mono text-xs font-semibold text-slate-900">
            {fqName}
          </span>
          <span
            className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-semibold ${roleBadgeClass(
              table.role
            )}`}
          >
            {table.role}
          </span>
        </div>

        <div className="mt-2 flex flex-wrap items-center justify-between gap-1.5 text-[11px]">
          <span className="tabular-nums text-slate-600">
            {formatNumber(table.row_count)} rows
          </span>
          <div className="flex flex-wrap items-center gap-1">
            {isConformed && (
              <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                Conformed
              </span>
            )}
            {table.partitions.length > 0 && (
              <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-800">
                {table.partitions.length} Partitions
              </span>
            )}
            {fkDegree > 0 && (
              <span className="tabular-nums rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                {fkDegree} FK
              </span>
            )}
          </div>
        </div>
      </button>
    );
  };

  return (
    <div className="space-y-6">
      {/* Header & Summary Strip */}
      <header className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-800">
                Ch. 2 & Ch. 3 Architecture
              </span>
              <span className="text-xs font-medium text-slate-500">
                Live Introspection from pg_catalog
              </span>
            </div>
            <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
              Starflake Fact Constellation Explorer
            </h1>
            <p className="mt-0.5 text-sm text-slate-600">
              Inspect live DW tables, range partitions, foreign-key lineage,
              Enterprise Bus Matrix, 6 hierarchy patterns, and measure
              additivity.
            </p>
          </div>

          <button
            type="button"
            onClick={() => void loadMetadata()}
            disabled={loading}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50 disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            />
            <span>Refresh</span>
          </button>
        </div>

        {metadata && (
          <div className="tabular-nums flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 text-xs">
            <span className="rounded-full bg-slate-100 px-3 py-1 font-semibold text-slate-800">
              {metadata.tables.length} Live Tables/MVs
            </span>
            <span className="rounded-full bg-blue-50 px-3 py-1 font-semibold text-blue-700">
              {grouped.FACT.length} Facts
            </span>
            <span className="rounded-full bg-indigo-50 px-3 py-1 font-semibold text-indigo-700">
              {grouped.DIMENSION.length} Dimensions
            </span>
            <span className="rounded-full bg-violet-50 px-3 py-1 font-semibold text-violet-700">
              {grouped.BRIDGE.length} M:N Bridges
            </span>
            <span className="rounded-full bg-emerald-50 px-3 py-1 font-semibold text-emerald-700">
              {grouped.MART_MV.length} Materialized Views
            </span>
            {factSalesTable && (
              <>
                <span className="rounded-full border border-slate-200 bg-white px-3 py-1 font-medium text-slate-700">
                  dw.fact_sales: {formatNumber(factSalesTable.row_count)} rows
                </span>
                <span className="rounded-full bg-amber-100 px-3 py-1 font-semibold text-amber-800">
                  {factSalesTable.partitions.length} Range Partitions
                </span>
              </>
            )}
          </div>
        )}
      </header>

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-900">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadMetadata()}
            className="rounded-md bg-rose-600 px-3 py-1 font-semibold text-white hover:bg-rose-700"
          >
            Thử lại
          </button>
        </div>
      )}

      {loading && !metadata ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading live DW &amp; Mart schema metadata...
        </div>
      ) : (
        metadata && (
          <>
            {/* Section 1: Interactive Starflake Constellation Explorer */}
            <section className="grid grid-cols-1 gap-6 lg:grid-cols-12">
              {/* Left: Constellation Tiers */}
              <div className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-7">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <GitFork className="h-4 w-4 text-blue-600" />
                    <h2 className="text-base font-semibold text-slate-900">
                      Starflake Fact Constellation
                    </h2>
                  </div>
                  <span className="tabular-nums text-xs text-slate-500">
                    {links.length} FK relationships · Click any table to inspect
                  </span>
                </div>

                {/* Tier 1: Conformed & Snowflaked Dimensions */}
                <div className="space-y-2 rounded-lg border border-emerald-200/80 bg-emerald-50/20 p-3">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-emerald-800">
                    Conformed &amp; Snowflaked Dimensions
                  </div>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
                    {conformedAndSnowflakeDims.map(renderTableNode)}
                  </div>
                </div>

                {/* Tier 2: Central Fact Constellation */}
                <div className="space-y-2 rounded-lg border border-blue-200 bg-blue-50/30 p-3">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-800">
                    Central Fact Constellation
                  </div>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                    {grouped.FACT.map(renderTableNode)}
                  </div>
                </div>

                {/* Tier 3: Other Dimensions & M:N Bridges */}
                <div className="space-y-2 rounded-lg border border-indigo-200/80 bg-indigo-50/20 p-3">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-800">
                    Sales / Inventory Dimensions &amp; M:N Bridges
                  </div>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 xl:grid-cols-3">
                    {salesAndInventoryDimsAndBridges.map(renderTableNode)}
                  </div>
                </div>

                {/* Tier 4: Materialized Views */}
                <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50/60 p-3">
                  <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-700">
                    Mart Materialized Views (mart.mv_*)
                  </div>
                  <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                    {grouped.MART_MV.map(renderTableNode)}
                  </div>
                </div>
              </div>

              {/* Right: Live Table Inspector Panel */}
              <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5">
                {selectedTable ? (
                  <div className="space-y-4">
                    <div className="border-b border-slate-100 pb-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h2 className="font-mono text-base font-bold text-slate-900">
                          {fullTableName(selectedTable)}
                        </h2>
                        <div className="flex items-center gap-1.5">
                          <span
                            className={`rounded border px-2 py-0.5 text-[10px] font-semibold ${roleBadgeClass(
                              selectedTable.role
                            )}`}
                          >
                            {selectedTable.role}
                          </span>
                          <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                            {selectedTable.table_type}
                          </span>
                        </div>
                      </div>
                      <p className="mt-1.5 text-xs leading-relaxed text-slate-600">
                        {selectedTable.description ||
                          "Live catalog table introspected from PostgreSQL."}
                      </p>
                      <div className="tabular-nums mt-2 flex items-center gap-4 text-xs text-slate-600">
                        <span>
                          Row count:{" "}
                          <strong className="text-slate-900">
                            {formatNumber(selectedTable.row_count)}
                          </strong>
                        </span>
                        <span>
                          Columns:{" "}
                          <strong className="text-slate-900">
                            {selectedTable.columns.length}
                          </strong>
                        </span>
                      </div>
                    </div>

                    {/* Partition Breakdown */}
                    {selectedTable.partitions.length > 0 && (
                      <div className="space-y-2">
                        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                          Range Partitions Breakdown (
                          {selectedTable.partitions.length})
                        </h3>
                        <div className="overflow-x-auto rounded-lg border border-slate-200">
                          <table className="w-full text-left text-xs">
                            <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                              <tr>
                                <th className="px-2.5 py-1.5">Partition</th>
                                <th className="px-2.5 py-1.5">Bound</th>
                                <th className="px-2.5 py-1.5 text-right">
                                  Rows
                                </th>
                              </tr>
                            </thead>
                            <tbody className="divide-y divide-slate-100">
                              {selectedTable.partitions.map((part) => {
                                const pct =
                                  selectedTable.row_count > 0
                                    ? (part.row_count /
                                        selectedTable.row_count) *
                                      100
                                    : 0;
                                return (
                                  <tr key={part.partition_name}>
                                    <td className="px-2.5 py-1.5 font-mono text-[11px] font-semibold text-slate-800">
                                      {part.partition_name}
                                    </td>
                                    <td className="px-2.5 py-1.5 font-mono text-[10px] text-slate-500">
                                      {part.bound_expr}
                                    </td>
                                    <td className="tabular-nums px-2.5 py-1.5 text-right">
                                      <div className="font-semibold text-slate-900">
                                        {formatNumber(part.row_count)}
                                      </div>
                                      <div className="mt-0.5 h-1.5 w-20 overflow-hidden rounded-full bg-slate-100 ml-auto">
                                        <div
                                          className="h-full bg-amber-500"
                                          style={{
                                            width: `${Math.min(
                                              100,
                                              Math.max(2, pct)
                                            )}%`,
                                          }}
                                        />
                                      </div>
                                    </td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        </div>
                      </div>
                    )}

                    {/* Column Dictionary */}
                    <div className="space-y-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-700">
                        Column Dictionary
                      </h3>
                      <div className="max-h-96 overflow-auto rounded-lg border border-slate-200">
                        <table className="w-full text-left text-xs">
                          <thead className="sticky top-0 bg-slate-50 text-[11px] uppercase text-slate-500">
                            <tr>
                              <th className="px-2.5 py-1.5">Column</th>
                              <th className="px-2.5 py-1.5">Type</th>
                              <th className="px-2.5 py-1.5">Keys / Lineage</th>
                              <th className="px-2.5 py-1.5">Null</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100">
                            {selectedTable.columns.map((col) => {
                              const refTarget = parseReferenceTarget(
                                col.references
                              );
                              return (
                                <tr key={col.column_name}>
                                  <td className="px-2.5 py-1.5 font-mono font-medium text-slate-900">
                                    {col.column_name}
                                  </td>
                                  <td className="px-2.5 py-1.5 font-mono text-[11px] text-slate-600">
                                    {col.data_type}
                                  </td>
                                  <td className="px-2.5 py-1.5">
                                    <div className="flex flex-wrap items-center gap-1">
                                      {col.is_pk && (
                                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold text-amber-800">
                                          PK
                                        </span>
                                      )}
                                      {col.is_fk && refTarget && (
                                        <button
                                          type="button"
                                          onClick={() =>
                                            setSelectedTableKey(refTarget.table)
                                          }
                                          title={`Jump to ${refTarget.table}(${refTarget.column})`}
                                          className="inline-flex items-center gap-1 rounded bg-blue-100 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-blue-800 hover:bg-blue-200"
                                        >
                                          <Link2 className="h-2.5 w-2.5" />
                                          <span>FK → {refTarget.table}</span>
                                        </button>
                                      )}
                                      {col.is_fk && !refTarget && (
                                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-700">
                                          FK
                                        </span>
                                      )}
                                    </div>
                                  </td>
                                  <td className="px-2.5 py-1.5 text-[10px] font-medium text-slate-500">
                                    {col.is_nullable ? "NULL" : "NOT NULL"}
                                  </td>
                                </tr>
                              );
                            })}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="text-xs text-slate-500">
                    Select a table node to inspect its structure.
                  </p>
                )}
              </div>
            </section>

            {/* Section 2: Enterprise Bus Matrix */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-3 flex items-center gap-2">
                <Table2 className="h-4 w-4 text-emerald-600" />
                <h2 className="text-base font-semibold text-slate-900">
                  Kimball Enterprise Bus Matrix
                </h2>
              </div>
              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Fact Table</th>
                      <th className="px-3 py-2">Grain</th>
                      {busMatrixDimColumns.map((dim) => (
                        <th key={dim} className="px-3 py-2 font-mono">
                          {dim}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {metadata.bus_matrix.map((row) => (
                      <tr key={row.fact_table}>
                        <td className="px-3 py-2.5 font-mono font-semibold text-slate-900">
                          {row.fact_table}
                        </td>
                        <td className="px-3 py-2.5 text-slate-600">
                          {row.grain}
                        </td>
                        {busMatrixDimColumns.map((dim) => {
                          const cell = String(row.dimensions[dim] ?? "—");
                          const supported = cell.trim().startsWith("✓");
                          return (
                            <td key={dim} className="px-3 py-2.5">
                              {supported ? (
                                <span className="inline-flex items-center gap-1 rounded bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                                  <Check className="h-3 w-3" />
                                  <span>{cell.replace(/^✓\s*/, "") || "Conformed"}</span>
                                </span>
                              ) : (
                                <span className="text-slate-400">{cell}</span>
                              )}
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* Section 3: 6 Chapter 2 Hierarchy Types */}
            <section className="space-y-3">
              <div className="flex items-center gap-2">
                <Layers className="h-4 w-4 text-indigo-600" />
                <h2 className="text-base font-semibold text-slate-900">
                  6 Chapter 2 Dimensional Hierarchy Patterns
                </h2>
              </div>
              <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
                {metadata.hierarchies.map((h) => (
                  <div
                    key={h.hierarchy_type}
                    className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="text-sm font-semibold text-slate-900">
                        {h.hierarchy_type}
                      </h3>
                      <span className="shrink-0 rounded bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                        {h.chapter_ref}
                      </span>
                    </div>
                    <p className="mt-1 font-mono text-xs text-blue-700">
                      {h.dimension}
                    </p>
                    <p className="mt-2 rounded bg-slate-50 px-2.5 py-1.5 font-mono text-[11px] text-slate-700">
                      {h.levels}
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-slate-600">
                      {h.description}
                    </p>
                  </div>
                ))}
              </div>
            </section>

            {/* Section 4: Measure Additivity Dictionary */}
            <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <BookOpen className="h-4 w-4 text-blue-600" />
                  <h2 className="text-base font-semibold text-slate-900">
                    Measure Additivity Dictionary ({filteredMeasures.length})
                  </h2>
                </div>

                <div className="flex flex-wrap items-center gap-1.5 text-xs">
                  {(
                    [
                      "ALL",
                      "ADDITIVE",
                      "SEMI_ADDITIVE",
                      "NON_ADDITIVE",
                    ] as const
                  ).map((mode) => (
                    <button
                      key={mode}
                      type="button"
                      onClick={() => setAdditivityFilter(mode)}
                      className={`rounded-full px-3 py-1 font-semibold transition ${
                        additivityFilter === mode
                          ? "bg-slate-900 text-white"
                          : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                      }`}
                    >
                      {mode}
                    </button>
                  ))}
                </div>
              </div>

              <div className="overflow-x-auto rounded-lg border border-slate-200">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] uppercase text-slate-500">
                    <tr>
                      <th className="px-3 py-2">Measure</th>
                      <th className="px-3 py-2">Key</th>
                      <th className="px-3 py-2">Fact Table</th>
                      <th className="px-3 py-2">Additivity</th>
                      <th className="px-3 py-2">Formula</th>
                      <th className="px-3 py-2">Notes</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredMeasures.map((m) => (
                      <tr key={m.key}>
                        <td className="px-3 py-2.5 font-semibold text-slate-900">
                          {m.label}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-slate-700">
                          {m.key}
                        </td>
                        <td className="px-3 py-2.5 font-mono text-slate-600">
                          {m.fact_table}
                        </td>
                        <td className="px-3 py-2.5">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${additivityBadgeClass(
                              m.additivity
                            )}`}
                          >
                            {m.additivity}
                          </span>
                        </td>
                        <td className="px-3 py-2.5 font-mono text-[11px] text-slate-800">
                          {m.formula}
                        </td>
                        <td className="px-3 py-2.5 text-slate-600">
                          {m.notes}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          </>
        )
      )}
    </div>
  );
}
