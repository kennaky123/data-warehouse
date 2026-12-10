"use client";

import { useState } from "react";
import { Check, Code2, Copy, Database, Zap } from "lucide-react";
import type { MdxReferenceItem } from "@/lib/types";

interface QueryInspectorProps {
  executedSql: string;
  equivalentMdx: string;
  sourceLayer: "mart" | "dw";
  executionMs: number;
  mdxReference?: MdxReferenceItem[];
  title?: string;
}

type InspectorTab = "sql" | "mdx" | "catalog";

export function QueryInspector({
  executedSql,
  equivalentMdx,
  sourceLayer,
  executionMs,
  mdxReference = [],
  title = "Dual Query Inspector (SQL / OLAP ↔ Equivalent MDX)",
}: QueryInspectorProps) {
  const [activeTab, setActiveTab] = useState<InspectorTab>("sql");
  const [selectedRefId, setSelectedRefId] = useState<string>("");
  const [copied, setCopied] = useState(false);

  const hasCatalog = mdxReference.length > 0;
  const activeCatalogItem =
    mdxReference.find((q) => q.id === selectedRefId) ?? mdxReference[0] ?? null;

  const currentCode =
    activeTab === "sql"
      ? executedSql || "-- No SQL executed yet"
      : activeTab === "mdx"
        ? equivalentMdx || "-- No MDX translation available"
        : activeCatalogItem?.mdx ?? "-- MDX reference catalog empty";

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(currentCode);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
        <div className="flex items-center gap-2">
          <Code2 className="h-4 w-4 text-slate-600" />
          <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              sourceLayer === "mart"
                ? "bg-emerald-100 text-emerald-800"
                : "bg-indigo-100 text-indigo-800"
            }`}
          >
            {sourceLayer === "mart" ? (
              <Zap className="h-3 w-3" />
            ) : (
              <Database className="h-3 w-3" />
            )}
            {sourceLayer === "mart" ? "mart.mv_*" : "dw.fact_*"}
          </span>

          <span
            className={`tabular-nums rounded-full px-2.5 py-0.5 text-xs font-semibold ${
              executionMs > 0 && executionMs < 30
                ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                : "bg-slate-100 text-slate-700"
            }`}
          >
            {executionMs.toFixed(1)} ms
          </span>

          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-emerald-600" />
                <span className="text-emerald-700">Copied!</span>
              </>
            ) : (
              <>
                <Copy className="h-3.5 w-3.5" />
                <span>Copy</span>
              </>
            )}
          </button>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-1.5">
        <button
          type="button"
          onClick={() => setActiveTab("sql")}
          className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
            activeTab === "sql"
              ? "bg-slate-900 text-white"
              : "bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900"
          }`}
        >
          Executed SQL / OLAP
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("mdx")}
          className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
            activeTab === "mdx"
              ? "bg-slate-900 text-white"
              : "bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900"
          }`}
        >
          Equivalent MDX (Ch. 4)
        </button>
        {hasCatalog && (
          <button
            type="button"
            onClick={() => setActiveTab("catalog")}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
              activeTab === "catalog"
                ? "bg-slate-900 text-white"
                : "bg-slate-100 text-slate-600 hover:bg-slate-200 hover:text-slate-900"
            }`}
          >
            MDX Catalog ({mdxReference.length} Queries)
          </button>
        )}
      </div>

      {activeTab === "mdx" && (
        <p className="mt-2.5 text-xs text-slate-500">
          Live translation aligning PostgreSQL 16 ROLAP execution with Chapter 4 MDX syntax
          (Crossjoin, Descendants, LastPeriods, TopCount, DrilldownLevel).
        </p>
      )}

      {activeTab === "catalog" && activeCatalogItem && (
        <div className="mt-3 space-y-2.5">
          <div className="flex flex-wrap gap-1.5">
            {mdxReference.map((item, idx) => {
              const selected = item.id === activeCatalogItem.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setSelectedRefId(item.id)}
                  className={`rounded-md border px-2.5 py-1 text-left text-xs transition ${
                    selected
                      ? "border-slate-900 bg-slate-900 font-semibold text-white"
                      : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  #{idx + 1} {item.concept}
                </button>
              );
            })}
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold text-slate-900">
                {activeCatalogItem.title}
              </span>
              <span className="rounded bg-violet-100 px-2 py-0.5 text-[11px] font-medium text-violet-800">
                {activeCatalogItem.chapter_ref}
              </span>
            </div>
            <p className="mt-1 text-slate-600">{activeCatalogItem.description}</p>
          </div>
        </div>
      )}

      <pre className="mt-3 max-h-80 overflow-x-auto rounded-lg bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">
        <code>{currentCode}</code>
      </pre>
    </section>
  );
}
