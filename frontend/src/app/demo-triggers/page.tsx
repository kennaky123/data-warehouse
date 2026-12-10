"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  DatabaseZap,
  Flame,
  RefreshCw,
  ShieldAlert,
  UserCog,
} from "lucide-react";
import {
  ApiError,
  getDemoStatus,
  injectBadRecord,
  updateDemoCustomer,
  updateDemoProduct,
} from "@/lib/api";
import { formatCurrency, formatNumber, formatTimestamp } from "@/lib/format";
import type {
  DemoStatusResponse,
  InjectBadRecordResponse,
  LoyaltyTier,
} from "@/lib/types";

type BusyCard = "scd1" | "scd2_customer" | "scd2_product" | "bad_record" | null;

const DEMO_CITIES = [
  "Hà Nội",
  "Đà Nẵng",
  "TP. Hồ Chí Minh",
  "Hải Phòng",
  "Cần Thơ",
];

const LOYALTY_TIERS: LoyaltyTier[] = [
  "STANDARD",
  "SILVER",
  "GOLD",
  "PLATINUM",
];

function SyncPill({ inSync, versions }: { inSync: boolean; versions: number }) {
  return (
    <span
      className={`tabular-nums inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
        inSync
          ? "bg-emerald-100 text-emerald-800"
          : "bg-amber-100 text-amber-800"
      }`}
    >
      <span>{inSync ? "In Sync" : "Pending ETL"}</span>
      <span>· v{versions}</span>
    </span>
  );
}

function CompareRow({
  label,
  oltpValue,
  dwValue,
  highlightDiff = false,
}: {
  label: string;
  oltpValue: string;
  dwValue: string;
  highlightDiff?: boolean;
}) {
  const isDiff = highlightDiff && oltpValue !== dwValue;
  return (
    <tr className="border-t border-slate-100 text-xs">
      <td className="py-1.5 pr-2 font-medium text-slate-600">{label}</td>
      <td
        className={`py-1.5 pr-2 font-mono ${
          isDiff ? "rounded bg-amber-50 font-semibold text-amber-900" : "text-slate-900"
        }`}
      >
        {oltpValue}
      </td>
      <td
        className={`py-1.5 font-mono ${
          isDiff ? "rounded bg-slate-100 text-slate-700" : "text-slate-700"
        }`}
      >
        {dwValue}
      </td>
    </tr>
  );
}

export default function DemoTriggersPage() {
  const [status, setStatus] = useState<DemoStatusResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [busyCard, setBusyCard] = useState<BusyCard>(null);

  // Card 1: SCD1 Customer #1 inputs
  const [scd1Name, setScd1Name] = useState("");
  const [scd1Phone, setScd1Phone] = useState("");
  const [scd1Msg, setScd1Msg] = useState<{ ok: boolean; text: string } | null>(
    null
  );

  // Card 2: SCD2 Customer #1 inputs
  const [scd2City, setScd2City] = useState("Đà Nẵng");
  const [scd2Tier, setScd2Tier] = useState<LoyaltyTier>("PLATINUM");
  const [scd2Msg, setScd2Msg] = useState<{ ok: boolean; text: string } | null>(
    null
  );

  // Card 3: SCD2 Product #1 inputs
  const [prodPrice, setProdPrice] = useState("");
  const [prodCost, setProdCost] = useState("");
  const [prodMsg, setProdMsg] = useState<{ ok: boolean; text: string } | null>(
    null
  );

  // Card 4: Bad Record Quarantine
  const [lastInjected, setLastInjected] =
    useState<InjectBadRecordResponse | null>(null);
  const [badMsg, setBadMsg] = useState<{ ok: boolean; text: string } | null>(
    null
  );

  const refreshStatus = useCallback(async () => {
    setLoading(true);
    setLoadError(null);
    try {
      const res = await getDemoStatus({ customer_id: 1, product_id: 1 });
      setStatus(res);
    } catch (err) {
      setLoadError(
        err instanceof ApiError
          ? err.detail
          : "Không thể tải trạng thái đồng bộ OLTP vs DW."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshStatus();
  }, [refreshStatus]);

  async function handleScd1Toggle() {
    if (busyCard) return;
    setBusyCard("scd1");
    setScd1Msg(null);
    try {
      const res = await updateDemoCustomer(1, { mode: "SCD1" });
      setScd1Msg({
        ok: true,
        text: `SCD1 đã cập nhật (${res.changed_fields.join(", ")}). Chạy ETL để ghi đè trên DW.`,
      });
      await refreshStatus();
    } catch (err) {
      setScd1Msg({
        ok: false,
        text: err instanceof ApiError ? err.detail : "Cập nhật SCD1 thất bại.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  async function handleScd1Custom(e: React.FormEvent) {
    e.preventDefault();
    if (busyCard) return;
    const cleanName = scd1Name.trim();
    const cleanPhone = scd1Phone.trim();
    if (!cleanName && !cleanPhone) {
      setScd1Msg({
        ok: false,
        text: "Nhập họ tên hoặc SĐT mới, hoặc dùng nút Toggle Phone (SCD1).",
      });
      return;
    }

    setBusyCard("scd1");
    setScd1Msg(null);
    try {
      const res = await updateDemoCustomer(1, {
        mode: "SCD1",
        ...(cleanName ? { full_name: cleanName } : {}),
        ...(cleanPhone ? { phone: cleanPhone } : {}),
      });
      setScd1Msg({
        ok: true,
        text: `Đã cập nhật SCD1: ${res.changed_fields.join(", ")}.`,
      });
      setScd1Name("");
      setScd1Phone("");
      await refreshStatus();
    } catch (err) {
      setScd1Msg({
        ok: false,
        text: err instanceof ApiError ? err.detail : "Cập nhật SCD1 thất bại.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  async function handleScd2CustomerToggle() {
    if (busyCard) return;
    setBusyCard("scd2_customer");
    setScd2Msg(null);
    try {
      const res = await updateDemoCustomer(1, { mode: "SCD2" });
      setScd2Msg({
        ok: true,
        text: `SCD2 Customer đã đổi (${res.changed_fields.join(", ")}). Chạy ETL để mở version mới.`,
      });
      await refreshStatus();
    } catch (err) {
      setScd2Msg({
        ok: false,
        text:
          err instanceof ApiError
            ? err.detail
            : "Cập nhật SCD2 Customer thất bại.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  async function handleScd2CustomerCustom(e: React.FormEvent) {
    e.preventDefault();
    if (busyCard) return;
    setBusyCard("scd2_customer");
    setScd2Msg(null);
    try {
      const res = await updateDemoCustomer(1, {
        mode: "SCD2",
        city_name: scd2City,
        loyalty_tier: scd2Tier,
      });
      setScd2Msg({
        ok: true,
        text: `Đã cập nhật SCD2 Customer: ${res.changed_fields.join(", ")}.`,
      });
      await refreshStatus();
    } catch (err) {
      setScd2Msg({
        ok: false,
        text:
          err instanceof ApiError
            ? err.detail
            : "Cập nhật SCD2 Customer thất bại.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  async function handleScd2ProductBump() {
    if (busyCard) return;
    setBusyCard("scd2_product");
    setProdMsg(null);
    try {
      const res = await updateDemoProduct(1, {});
      setProdMsg({
        ok: true,
        text: `Đã tăng giá Product #1 (${res.changed_fields.join(", ")}). Chạy ETL để tạo version SCD2 mới.`,
      });
      await refreshStatus();
    } catch (err) {
      setProdMsg({
        ok: false,
        text:
          err instanceof ApiError
            ? err.detail
            : "Cập nhật giá Product #1 thất bại.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  async function handleScd2ProductCustom(e: React.FormEvent) {
    e.preventDefault();
    if (busyCard) return;
    const rawPrice = prodPrice.trim();
    const rawCost = prodCost.trim();
    if (!rawPrice && !rawCost) {
      setProdMsg({
        ok: false,
        text: "Nhập giá bán hoặc giá vốn mới, hoặc bấm nút tăng nhanh +1M/+500k.",
      });
      return;
    }

    const parsedPrice = rawPrice ? Number(rawPrice) : undefined;
    const parsedCost = rawCost ? Number(rawCost) : undefined;
    if (
      (parsedPrice !== undefined && (!Number.isFinite(parsedPrice) || parsedPrice <= 0)) ||
      (parsedCost !== undefined && (!Number.isFinite(parsedCost) || parsedCost < 0))
    ) {
      setProdMsg({
        ok: false,
        text: "Giá bán phải > 0 và giá vốn phải >= 0.",
      });
      return;
    }

    setBusyCard("scd2_product");
    setProdMsg(null);
    try {
      const res = await updateDemoProduct(1, {
        ...(parsedPrice !== undefined ? { list_price_vnd: parsedPrice } : {}),
        ...(parsedCost !== undefined ? { unit_cost_vnd: parsedCost } : {}),
      });
      setProdMsg({
        ok: true,
        text: `Đã cập nhật Product #1: ${res.changed_fields.join(", ")}.`,
      });
      setProdPrice("");
      setProdCost("");
      await refreshStatus();
    } catch (err) {
      setProdMsg({
        ok: false,
        text:
          err instanceof ApiError
            ? err.detail
            : "Cập nhật giá Product #1 thất bại.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  async function handleInjectBadRecord() {
    if (busyCard) return;
    setBusyCard("bad_record");
    setBadMsg(null);
    try {
      const res = await injectBadRecord();
      setLastInjected(res);
      setBadMsg({
        ok: true,
        text: `Đã chèn bản ghi lỗi ${res.customer_code} (${res.bad_city_name}) vào OLTP. Chạy ETL để cách ly vào meta.etl_error_log.`,
      });
      await refreshStatus();
    } catch (err) {
      setBadMsg({
        ok: false,
        text:
          err instanceof ApiError ? err.detail : "Không thể chèn bản ghi lỗi.",
      });
    } finally {
      setBusyCard(null);
    }
  }

  const custOltp = status?.customer_oltp;
  const custDw = status?.customer_dw_current;
  const prodOltp = status?.product_oltp;
  const prodDw = status?.product_dw_current;

  return (
    <div className="space-y-6">
      {/* Top Sync Overview Bar */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
                <Flame className="h-3.5 w-3.5" />
                <span>Live OLTP → DW Demo Controls</span>
              </span>
            </div>
            <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
              Demo Triggers: SCD Type 1, SCD Type 2 &amp; Error Quarantine
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Thay đổi trực tiếp bản ghi OLTP (<code className="font-mono">customer_id=1</code>, <code className="font-mono">product_id=1</code>) hoặc bơm dữ liệu địa danh lỗi, sau đó chuyển sang ETL Studio để quan sát pipeline xử lý.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => void refreshStatus()}
              disabled={loading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              />
              <span>Refresh Status</span>
            </button>
            <Link
              href="/studio/etl"
              className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
            >
              <span>Đi tới /studio/etl để chạy Incremental ETL</span>
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-100 pt-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
            <span className="text-xs font-semibold text-slate-700">
              Customer #1
            </span>
            {status ? (
              <SyncPill
                inSync={status.customer_in_sync}
                versions={status.customer_dw_version_count}
              />
            ) : (
              <span className="text-xs text-slate-400">...</span>
            )}
          </div>

          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
            <span className="text-xs font-semibold text-slate-700">
              Product #1
            </span>
            {status ? (
              <SyncPill
                inSync={status.product_in_sync}
                versions={status.product_dw_version_count}
              />
            ) : (
              <span className="text-xs text-slate-400">...</span>
            )}
          </div>

          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
            <span className="text-xs font-semibold text-slate-700">
              Bad City in OLTP
            </span>
            <span className="tabular-nums rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
              {status ? formatNumber(status.bad_city_oltp_count) : "..."}
            </span>
          </div>

          <div className="flex items-center justify-between rounded-lg border border-slate-200 bg-slate-50 px-3 py-2.5">
            <span className="text-xs font-semibold text-slate-700">
              Quarantined Errors
            </span>
            <span className="tabular-nums rounded-full bg-slate-200 px-2.5 py-0.5 text-xs font-semibold text-slate-800">
              {status ? formatNumber(status.error_log_count) : "..."}
            </span>
          </div>
        </div>
      </section>

      {loadError && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{loadError}</span>
        </div>
      )}

      {/* 2x2 Grid of 4 Demo Trigger Cards */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Card 1: SCD Type 1 */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <UserCog className="h-5 w-5 text-blue-600" />
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    1. SCD Type 1 — Ghi đè Liên hệ Customer #1
                  </h2>
                  <p className="text-xs text-slate-500">
                    Đổi SĐT / Họ tên / Email không tạo version mới trên DW
                  </p>
                </div>
              </div>
              {status && (
                <SyncPill
                  inSync={status.customer_in_sync}
                  versions={status.customer_dw_version_count}
                />
              )}
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    <th className="pb-1.5 pr-2">Thuộc tính</th>
                    <th className="pb-1.5 pr-2">OLTP (customers)</th>
                    <th className="pb-1.5">DW Current</th>
                  </tr>
                </thead>
                <tbody>
                  <CompareRow
                    label="full_name"
                    oltpValue={custOltp?.full_name ?? "—"}
                    dwValue={custDw?.full_name ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="phone"
                    oltpValue={custOltp?.phone ?? "—"}
                    dwValue={custDw?.phone ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="email"
                    oltpValue={custOltp?.email ?? "—"}
                    dwValue={custDw?.email ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="version_num"
                    oltpValue="OLTP (live)"
                    dwValue={custDw ? `v${custDw.version_num}` : "—"}
                  />
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              disabled={busyCard !== null}
              onClick={handleScd1Toggle}
              className="w-full rounded-lg bg-blue-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyCard === "scd1"
                ? "Đang cập nhật..."
                : "Toggle Phone (SCD1)"}
            </button>

            <form
              onSubmit={handleScd1Custom}
              className="grid grid-cols-1 gap-2 sm:grid-cols-3"
            >
              <input
                type="text"
                placeholder="Họ tên mới (tùy chọn)"
                value={scd1Name}
                onChange={(e) => setScd1Name(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
              />
              <input
                type="text"
                placeholder="SĐT mới (tùy chọn)"
                value={scd1Phone}
                onChange={(e) => setScd1Phone(e.target.value)}
                className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-blue-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={busyCard !== null}
                className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
              >
                Áp dụng SCD1
              </button>
            </form>

            {scd1Msg && (
              <div
                className={`flex items-start gap-2 rounded-lg px-3 py-2 text-xs ${
                  scd1Msg.ok
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-rose-50 text-rose-800"
                }`}
              >
                {scd1Msg.ok ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                ) : (
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                )}
                <span>{scd1Msg.text}</span>
              </div>
            )}
          </div>
        </section>

        {/* Card 2: SCD Type 2 Customer */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <DatabaseZap className="h-5 w-5 text-indigo-600" />
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    2. SCD Type 2 — Thành phố &amp; Hạng Customer #1
                  </h2>
                  <p className="text-xs text-slate-500">
                    Đổi vùng địa lý / loyalty_tier tạo dòng lịch sử mới trên DW
                  </p>
                </div>
              </div>
              {status && (
                <SyncPill
                  inSync={status.customer_in_sync}
                  versions={status.customer_dw_version_count}
                />
              )}
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    <th className="pb-1.5 pr-2">Thuộc tính</th>
                    <th className="pb-1.5 pr-2">OLTP (customers)</th>
                    <th className="pb-1.5">DW Current</th>
                  </tr>
                </thead>
                <tbody>
                  <CompareRow
                    label="city_name"
                    oltpValue={custOltp?.city_name ?? "—"}
                    dwValue={custDw?.city_name ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="province_name"
                    oltpValue={custOltp?.province_name ?? "—"}
                    dwValue={custDw?.province_name ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="loyalty_tier"
                    oltpValue={custOltp?.loyalty_tier ?? "—"}
                    dwValue={custDw?.loyalty_tier ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="customer_segment"
                    oltpValue={custOltp?.customer_segment ?? "—"}
                    dwValue={custDw?.customer_segment ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="version / effective"
                    oltpValue={formatTimestamp(custOltp?.updated_at)}
                    dwValue={
                      custDw
                        ? `v${custDw.version_num} · ${formatTimestamp(custDw.effective_from)}`
                        : "—"
                    }
                  />
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              disabled={busyCard !== null}
              onClick={handleScd2CustomerToggle}
              className="w-full rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyCard === "scd2_customer"
                ? "Đang cập nhật..."
                : "Toggle Hà Nội ↔ Đà Nẵng & Loyalty (SCD2)"}
            </button>

            <form
              onSubmit={handleScd2CustomerCustom}
              className="grid grid-cols-1 gap-2 sm:grid-cols-3"
            >
              <select
                value={scd2City}
                onChange={(e) => setScd2City(e.target.value)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              >
                {DEMO_CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <select
                value={scd2Tier}
                onChange={(e) => setScd2Tier(e.target.value as LoyaltyTier)}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
              >
                {LOYALTY_TIERS.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={busyCard !== null}
                className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
              >
                Áp dụng SCD2
              </button>
            </form>

            {scd2Msg && (
              <div
                className={`flex items-start gap-2 rounded-lg px-3 py-2 text-xs ${
                  scd2Msg.ok
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-rose-50 text-rose-800"
                }`}
              >
                {scd2Msg.ok ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                ) : (
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                )}
                <span>{scd2Msg.text}</span>
              </div>
            )}
          </div>
        </section>

        {/* Card 3: SCD Type 2 Product */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <DatabaseZap className="h-5 w-5 text-emerald-600" />
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    3. SCD Type 2 — Giá bán &amp; Giá vốn Product #1
                  </h2>
                  <p className="text-xs text-slate-500">
                    Cập nhật bảng giá sản phẩm để lưu vết lịch sử biên lợi nhuận
                  </p>
                </div>
              </div>
              {status && (
                <SyncPill
                  inSync={status.product_in_sync}
                  versions={status.product_dw_version_count}
                />
              )}
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full text-left">
                <thead>
                  <tr className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                    <th className="pb-1.5 pr-2">Thuộc tính</th>
                    <th className="pb-1.5 pr-2">OLTP (products)</th>
                    <th className="pb-1.5">DW Current</th>
                  </tr>
                </thead>
                <tbody>
                  <CompareRow
                    label="sku"
                    oltpValue={prodOltp?.sku ?? "—"}
                    dwValue={prodDw?.sku ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="name"
                    oltpValue={prodOltp?.name ?? "—"}
                    dwValue={prodDw?.product_name ?? "Chưa nạp DW"}
                    highlightDiff
                  />
                  <CompareRow
                    label="list_price_vnd"
                    oltpValue={
                      prodOltp
                        ? formatCurrency(prodOltp.list_price_vnd, "VND")
                        : "—"
                    }
                    dwValue={
                      prodDw
                        ? formatCurrency(prodDw.list_price_vnd, "VND")
                        : "Chưa nạp DW"
                    }
                    highlightDiff
                  />
                  <CompareRow
                    label="unit_cost_vnd"
                    oltpValue={
                      prodOltp
                        ? formatCurrency(prodOltp.unit_cost_vnd, "VND")
                        : "—"
                    }
                    dwValue={
                      prodDw
                        ? formatCurrency(prodDw.unit_cost_vnd, "VND")
                        : "Chưa nạp DW"
                    }
                    highlightDiff
                  />
                  <CompareRow
                    label="version_num"
                    oltpValue="OLTP (live)"
                    dwValue={prodDw ? `v${prodDw.version_num}` : "—"}
                  />
                </tbody>
              </table>
            </div>
          </div>

          <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              disabled={busyCard !== null}
              onClick={handleScd2ProductBump}
              className="w-full rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyCard === "scd2_product"
                ? "Đang cập nhật..."
                : "+1,000,000₫ Price / +500,000₫ Cost"}
            </button>

            <form
              onSubmit={handleScd2ProductCustom}
              className="grid grid-cols-1 gap-2 sm:grid-cols-3"
            >
              <input
                type="number"
                min={1}
                step={1000}
                placeholder="Giá bán mới (VND)"
                value={prodPrice}
                onChange={(e) => setProdPrice(e.target.value)}
                className="tabular-nums rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <input
                type="number"
                min={0}
                step={1000}
                placeholder="Giá vốn mới (VND)"
                value={prodCost}
                onChange={(e) => setProdCost(e.target.value)}
                className="tabular-nums rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={busyCard !== null}
                className="rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
              >
                Cập nhật giá
              </button>
            </form>

            {prodMsg && (
              <div
                className={`flex items-start gap-2 rounded-lg px-3 py-2 text-xs ${
                  prodMsg.ok
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-rose-50 text-rose-800"
                }`}
              >
                {prodMsg.ok ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                ) : (
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                )}
                <span>{prodMsg.text}</span>
              </div>
            )}
          </div>
        </section>

        {/* Card 4: Error Quarantine Injection */}
        <section className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div>
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2">
                <ShieldAlert className="h-5 w-5 text-rose-600" />
                <div>
                  <h2 className="text-base font-bold text-slate-900">
                    4. Error Quarantine — Bơm Địa danh Lỗi
                  </h2>
                  <p className="text-xs text-slate-500">
                    Chèn khách hàng có <code className="font-mono">city_name = &quot;Atlantis City&quot;</code> vào OLTP để ETL cách ly
                  </p>
                </div>
              </div>
            </div>

            <div className="mt-4 grid grid-cols-2 gap-3">
              <div className="rounded-lg border border-rose-200 bg-rose-50/70 p-3">
                <div className="text-[11px] font-semibold uppercase text-rose-700">
                  Bad City trong OLTP
                </div>
                <div className="tabular-nums mt-1 text-2xl font-bold text-rose-900">
                  {status ? formatNumber(status.bad_city_oltp_count) : "—"}
                </div>
              </div>

              <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                <div className="text-[11px] font-semibold uppercase text-slate-600">
                  meta.etl_error_log
                </div>
                <div className="tabular-nums mt-1 text-2xl font-bold text-slate-900">
                  {status ? formatNumber(status.error_log_count) : "—"}
                </div>
              </div>
            </div>

            {lastInjected && (
              <div className="mt-4 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
                <div className="font-semibold text-slate-900">
                  Bản ghi vừa chèn vào OLTP:
                </div>
                <div className="mt-1 space-y-0.5 font-mono">
                  <div>customer_id: {lastInjected.injected_customer_id}</div>
                  <div>customer_code: {lastInjected.customer_code}</div>
                  <div>bad_city_name: {lastInjected.bad_city_name}</div>
                </div>
              </div>
            )}
          </div>

          <div className="mt-4 space-y-3 border-t border-slate-100 pt-4">
            <button
              type="button"
              disabled={busyCard !== null}
              onClick={handleInjectBadRecord}
              className="w-full rounded-lg bg-rose-600 px-3.5 py-2.5 text-xs font-semibold text-white hover:bg-rose-700 disabled:cursor-not-allowed disabled:bg-slate-300"
            >
              {busyCard === "bad_record"
                ? "Đang chèn bản ghi lỗi..."
                : "Inject Unknown City Customer (Atlantis City)"}
            </button>

            {badMsg && (
              <div
                className={`flex items-start gap-2 rounded-lg px-3 py-2 text-xs ${
                  badMsg.ok
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-rose-50 text-rose-800"
                }`}
              >
                {badMsg.ok ? (
                  <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                ) : (
                  <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                )}
                <span>{badMsg.text}</span>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
