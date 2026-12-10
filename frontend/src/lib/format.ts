import type { CurrencyCode } from "./types";

const vndFormatter = new Intl.NumberFormat("vi-VN", {
  style: "currency",
  currency: "VND",
  maximumFractionDigits: 0,
});

const usdFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "USD",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const eurFormatter = new Intl.NumberFormat("en-US", {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const timestampFormatter = new Intl.DateTimeFormat("vi-VN", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  second: "2-digit",
});

export function formatCurrency(amount: number, currency: CurrencyCode = "VND"): string {
  const safe = Number.isFinite(amount) ? amount : 0;
  if (currency === "USD") {
    return usdFormatter.format(safe);
  }
  if (currency === "EUR") {
    return eurFormatter.format(safe);
  }
  return vndFormatter.format(safe);
}

export function formatNumber(value: number, maximumFractionDigits = 0): string {
  const safe = Number.isFinite(value) ? value : 0;
  return new Intl.NumberFormat("en-US", {
    maximumFractionDigits,
  }).format(safe);
}

export function formatPercent(ratio: number, isAlreadyPercent = false): string {
  const safe = Number.isFinite(ratio) ? ratio : 0;
  const rawPct = isAlreadyPercent ? safe : safe * 100;
  const pct = Math.round(rawPct * 100) / 100;
  return `${pct.toFixed(pct % 1 === 0 ? 0 : 1)}%`;
}

export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) {
    return "—";
  }
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) {
    return "—";
  }
  return timestampFormatter.format(date);
}
