"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Database,
  Flame,
  Gauge,
  GitBranch,
  LayoutDashboard,
  ShoppingBag,
  ShoppingCart,
} from "lucide-react";
import { useCart } from "@/components/CartProvider";
import { getHealth } from "@/lib/api";
import { formatNumber } from "@/lib/format";
import type { HealthResponse } from "@/lib/types";

interface NavLinkItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  showCartBadge?: boolean;
}

const STOREFRONT_LINKS: NavLinkItem[] = [
  { href: "/", label: "Catalog", icon: ShoppingBag },
  { href: "/checkout", label: "Checkout", icon: ShoppingCart, showCartBadge: true },
  { href: "/demo-triggers", label: "Demo Triggers", icon: Flame },
];

const STUDIO_LINKS: NavLinkItem[] = [
  { href: "/studio", label: "Overview", icon: LayoutDashboard },
  { href: "/studio/etl", label: "ETL BPMN", icon: GitBranch },
  { href: "/studio/olap", label: "OLAP Studio", icon: BarChart3 },
  { href: "/studio/benchmark", label: "Benchmark", icon: Gauge },
  { href: "/studio/schema", label: "Schema", icon: Database },
];

function isLinkActive(pathname: string, href: string): boolean {
  if (href === "/") {
    return pathname === "/";
  }
  if (href === "/studio") {
    return pathname === "/studio";
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

export function Navbar() {
  const pathname = usePathname() ?? "/";
  const { itemCount, hydrated } = useCart();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  useEffect(() => {
    let active = true;
    getHealth()
      .then((res) => {
        if (!active) return;
        setHealth(res);
        setHealthError(false);
      })
      .catch(() => {
        if (!active) return;
        setHealth(null);
        setHealthError(true);
      });
    return () => {
      active = false;
    };
  }, []);

  let healthPillClass = "border-slate-200 bg-slate-100 text-slate-600";
  let healthText = "Checking API...";

  if (healthError) {
    healthPillClass = "border-rose-200 bg-rose-50 text-rose-700";
    healthText = "API Offline";
  } else if (health) {
    if (health.status === "ok") {
      healthPillClass = "border-emerald-200 bg-emerald-50 text-emerald-700";
      healthText = `API OK · ${formatNumber(health.fact_sales_count)} facts`;
    } else {
      healthPillClass = "border-amber-200 bg-amber-50 text-amber-800";
      healthText = "Degraded";
    }
  }

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-3 px-4 py-2.5 sm:px-6 lg:px-8">
        <div className="flex min-w-0 items-center gap-4 overflow-x-auto">
          <Link
            href="/"
            className="flex shrink-0 items-center gap-2 rounded-md pr-2 text-slate-900"
          >
            <span className="text-base font-bold tracking-tight">TechRetail</span>
            <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[11px] font-semibold tracking-wide text-white">
              OLTP → DW
            </span>
          </Link>

          <nav
            aria-label="Primary Navigation"
            className="flex items-center gap-3 text-sm"
          >
            <div className="flex items-center gap-1 rounded-lg bg-slate-100/80 p-1">
              <span className="hidden px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 xl:inline">
                Mini Storefront
              </span>
              {STOREFRONT_LINKS.map((item) => {
                const Icon = item.icon;
                const active = isLinkActive(pathname, item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition ${
                      active
                        ? "bg-white text-blue-700 shadow-xs ring-1 ring-slate-200"
                        : "text-slate-600 hover:bg-white/70 hover:text-slate-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{item.label}</span>
                    {item.showCartBadge && hydrated && itemCount > 0 && (
                      <span className="tabular-nums rounded-full bg-blue-600 px-1.5 py-0.5 text-[10px] font-semibold leading-none text-white">
                        {itemCount}
                      </span>
                    )}
                  </Link>
                );
              })}
            </div>

            <div className="h-5 w-px shrink-0 bg-slate-200" />

            <div className="flex items-center gap-1 rounded-lg bg-slate-100/80 p-1">
              <span className="hidden px-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500 xl:inline">
                DW Studio
              </span>
              {STUDIO_LINKS.map((item) => {
                const Icon = item.icon;
                const active = isLinkActive(pathname, item.href);
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1.5 text-xs font-medium transition ${
                      active
                        ? "bg-slate-900 text-white shadow-xs"
                        : "text-slate-600 hover:bg-white/70 hover:text-slate-900"
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </div>
          </nav>
        </div>

        <div
          className={`tabular-nums inline-flex shrink-0 items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium ${healthPillClass}`}
          title={
            health
              ? `OLTP: ${health.oltp_ok ? "OK" : "Down"} | DW: ${health.dw_ok ? "OK" : "Down"}`
              : "Backend health status"
          }
        >
          <Activity className="h-3.5 w-3.5" />
          <span>{healthText}</span>
        </div>
      </div>
    </header>
  );
}
