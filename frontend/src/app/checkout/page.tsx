"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  CreditCard,
  Minus,
  Plus,
  ShoppingCart,
  Tag,
  Trash2,
  Truck,
} from "lucide-react";
import { useCart } from "@/components/CartProvider";
import { ApiError, createShopOrder, getShopCatalog } from "@/lib/api";
import { computeCheckoutPreview, selectPromotionsInOrder } from "@/lib/cart";
import { formatCurrency, formatPercent, formatTimestamp } from "@/lib/format";
import type {
  ChannelCode,
  CreateOrderResponse,
  CurrencyCode,
  OrderStatus,
  ShopCatalogResponse,
} from "@/lib/types";

const CHANNELS: { code: ChannelCode; label: string; hint: string }[] = [
  { code: "WEB", label: "WEB", hint: "Phí ship chuẩn" },
  { code: "MOBILE", label: "MOBILE", hint: "Phí ship chuẩn" },
  { code: "B2B_PORTAL", label: "B2B_PORTAL", hint: "Phí ship chuẩn" },
  { code: "POS", label: "POS", hint: "Miễn phí ship" },
];

const CURRENCIES: CurrencyCode[] = ["VND", "USD", "EUR"];
const ORDER_STATUSES: OrderStatus[] = ["PAID", "SHIPPED", "COMPLETED", "PENDING"];

export default function CheckoutPage() {
  const {
    items,
    selectedCustomerId,
    hydrated,
    updateQuantity,
    removeItem,
    clearCart,
    setSelectedCustomerId,
    syncCatalogProducts,
  } = useCart();

  const [catalog, setCatalog] = useState<ShopCatalogResponse | null>(null);
  const [loadingCatalog, setLoadingCatalog] = useState(true);
  const [catalogError, setCatalogError] = useState<string | null>(null);

  const [customerId, setCustomerId] = useState<number | null>(null);
  const [employeeId, setEmployeeId] = useState<number | null>(null);
  const [channelCode, setChannelCode] = useState<ChannelCode>("WEB");
  const [currencyCode, setCurrencyCode] = useState<CurrencyCode>("VND");
  const [orderStatus, setOrderStatus] = useState<OrderStatus>("PAID");
  const [selectedPromoIds, setSelectedPromoIds] = useState<number[]>([]);

  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [orderReceipt, setOrderReceipt] = useState<CreateOrderResponse | null>(
    null
  );

  useEffect(() => {
    let active = true;
    setLoadingCatalog(true);
    setCatalogError(null);
    getShopCatalog()
      .then((res) => {
        if (!active) return;
        setCatalog(res);
        syncCatalogProducts(res.products);
        setEmployeeId((prev) => prev ?? res.employees[0]?.id ?? null);
      })
      .catch((err) => {
        if (!active) return;
        setCatalogError(
          err instanceof ApiError
            ? err.detail
            : "Không thể tải danh sách khách hàng, nhân viên và khuyến mãi."
        );
      })
      .finally(() => {
        if (active) setLoadingCatalog(false);
      });

    return () => {
      active = false;
    };
  }, [syncCatalogProducts]);

  useEffect(() => {
    if (!catalog || catalog.customers.length === 0) return;
    setCustomerId((prev) => {
      if (prev && catalog.customers.some((c) => c.id === prev)) {
        return prev;
      }
      if (
        selectedCustomerId &&
        catalog.customers.some((c) => c.id === selectedCustomerId)
      ) {
        return selectedCustomerId;
      }
      return catalog.customers[0].id;
    });
  }, [catalog, selectedCustomerId]);

  const activeCustomer = useMemo(() => {
    if (!catalog || customerId === null) return null;
    return catalog.customers.find((c) => c.id === customerId) ?? null;
  }, [catalog, customerId]);

  const activeEmployee = useMemo(() => {
    if (!catalog || employeeId === null) return null;
    return catalog.employees.find((e) => e.id === employeeId) ?? null;
  }, [catalog, employeeId]);

  const selectedPromotions = useMemo(() => {
    if (!catalog) return [];
    return selectPromotionsInOrder(catalog.promotions, selectedPromoIds);
  }, [catalog, selectedPromoIds]);

  const preview = useMemo(
    () =>
      computeCheckoutPreview(
        items,
        selectedPromotions,
        currencyCode,
        channelCode
      ),
    [items, selectedPromotions, currencyCode, channelCode]
  );

  const weightMap = useMemo(() => {
    const map = new Map<number, number>();
    for (const w of preview.allocationWeights) {
      map.set(w.promotion_id, w.weight);
    }
    return map;
  }, [preview.allocationWeights]);

  function togglePromotion(promoId: number) {
    setSelectedPromoIds((prev) =>
      prev.includes(promoId)
        ? prev.filter((id) => id !== promoId)
        : [...prev, promoId]
    );
  }

  async function handlePlaceOrder(e: React.FormEvent) {
    e.preventDefault();
    if (submitting || items.length === 0 || !customerId || !employeeId) {
      return;
    }

    setSubmitting(true);
    setSubmitError(null);

    try {
      const receipt = await createShopOrder({
        customer_id: customerId,
        employee_id: employeeId,
        channel_code: channelCode,
        currency_code: currencyCode,
        status: orderStatus,
        items: items.map((item) => ({
          product_id: item.product_id,
          quantity: item.quantity,
        })),
        promotion_ids: selectedPromoIds,
      });
      setOrderReceipt(receipt);
      clearCart();
    } catch (err) {
      if (err instanceof ApiError) {
        setSubmitError(err.detail);
      } else if (err instanceof Error) {
        setSubmitError(err.message);
      } else {
        setSubmitError("Đặt hàng thất bại. Vui lòng thử lại.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  if (orderReceipt) {
    const receiptCurrency =
      (orderReceipt.currency_code as CurrencyCode) ?? "VND";
    return (
      <div className="mx-auto max-w-2xl space-y-6">
        <div className="rounded-xl border border-emerald-200 bg-white p-6 shadow-xs">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="mt-0.5 h-7 w-7 shrink-0 text-emerald-600" />
            <div>
              <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
                OLTP Transaction Committed
              </span>
              <h1 className="mt-2 text-2xl font-bold text-slate-900">
                Đơn hàng {orderReceipt.order_no} đã được tạo!
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                Đơn hàng đã ghi nhận vào <code className="font-mono">techretail_oltp</code>. Chạy Incremental ETL để đồng bộ vào <code className="font-mono">dw.fact_sales</code> và <code className="font-mono">dw.bridge_order_promotion</code>.
              </p>
            </div>
          </div>

          <dl className="mt-6 grid grid-cols-2 gap-4 rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm sm:grid-cols-3">
            <div>
              <dt className="text-xs text-slate-500">Mã đơn (order_no)</dt>
              <dd className="mt-0.5 font-mono font-semibold text-slate-900">
                {orderReceipt.order_no}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Trạng thái</dt>
              <dd className="mt-0.5 font-semibold text-slate-900">
                {orderReceipt.status}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Thời gian đặt</dt>
              <dd className="mt-0.5 text-slate-900">
                {formatTimestamp(orderReceipt.order_date)}
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Tiền tệ &amp; Tỷ giá</dt>
              <dd className="tabular-nums mt-0.5 font-medium text-slate-900">
                {orderReceipt.currency_code} (1 ={" "}
                {formatCurrency(orderReceipt.exchange_rate_to_vnd, "VND")})
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Số dòng / Khuyến mãi</dt>
              <dd className="tabular-nums mt-0.5 font-medium text-slate-900">
                {orderReceipt.line_count} dòng · {orderReceipt.promotion_count}{" "}
                KM
              </dd>
            </div>
            <div>
              <dt className="text-xs text-slate-500">Tổng thanh toán</dt>
              <dd className="tabular-nums mt-0.5 text-base font-bold text-blue-700">
                {formatCurrency(orderReceipt.total_orig, receiptCurrency)}
              </dd>
            </div>
          </dl>

          <div className="mt-4 space-y-1.5 rounded-lg border border-slate-100 px-4 py-3 text-xs text-slate-600">
            <div className="flex justify-between">
              <span>Tạm tính (Subtotal)</span>
              <span className="tabular-nums font-medium text-slate-900">
                {formatCurrency(orderReceipt.subtotal_orig, receiptCurrency)}
              </span>
            </div>
            <div className="flex justify-between">
              <span>Giảm giá (Discount)</span>
              <span className="tabular-nums font-medium text-emerald-700">
                -{formatCurrency(orderReceipt.discount_orig, receiptCurrency)}
              </span>
            </div>
            <div className="flex justify-between">
              <span>Phí vận chuyển (Freight)</span>
              <span className="tabular-nums font-medium text-slate-900">
                {formatCurrency(
                  orderReceipt.freight_amount_orig,
                  receiptCurrency
                )}
              </span>
            </div>
          </div>

          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/studio/etl"
              className="inline-flex flex-1 items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-3 text-sm font-semibold text-white transition hover:bg-slate-800"
            >
              <span>Đi tới ETL Studio để nạp vào DW</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              href="/"
              className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-4 py-3 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              <ArrowLeft className="h-4 w-4" />
              <span>Đặt thêm đơn mới</span>
            </Link>
          </div>
        </div>
      </div>
    );
  }

  if (hydrated && items.length === 0) {
    return (
      <div className="mx-auto max-w-xl rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
        <ShoppingCart className="mx-auto h-10 w-10 text-slate-400" />
        <h1 className="mt-3 text-xl font-bold text-slate-900">
          Giỏ hàng của bạn đang trống
        </h1>
        <p className="mt-1 text-sm text-slate-600">
          Hãy chọn ít nhất 1 sản phẩm từ Catalog để cấu hình đơn hàng đa tiền tệ và đa khuyến mãi.
        </p>
        <Link
          href="/"
          className="mt-5 inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-blue-700"
        >
          <ArrowLeft className="h-4 w-4" />
          <span>Quay lại Catalog</span>
        </Link>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-900">
            Checkout Đa tiền tệ &amp; Đa khuyến mãi (M:N)
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Cấu hình khách hàng, nhân viên phụ trách, kênh bán, tiền tệ và bộ khuyến mãi phân bổ trọng số <code className="font-mono">1/k</code>.
          </p>
        </div>
        <Link
          href="/"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Tiếp tục chọn sản phẩm</span>
        </Link>
      </div>

      {catalogError && (
        <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0" />
          <span>{catalogError}</span>
        </div>
      )}

      <form
        onSubmit={handlePlaceOrder}
        className="grid grid-cols-1 gap-6 lg:grid-cols-3"
      >
        {/* Left: Order Configuration */}
        <div className="space-y-5 lg:col-span-2">
          {/* Customer & Employee */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-bold text-slate-900">
              1. Khách hàng &amp; Nhân viên Bán hàng
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div>
                <label
                  htmlFor="checkout-customer"
                  className="block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Khách hàng (B2C / B2B)
                </label>
                <select
                  id="checkout-customer"
                  disabled={loadingCatalog || !catalog}
                  value={customerId ?? ""}
                  onChange={(e) => {
                    const nextId = Number(e.target.value);
                    if (Number.isInteger(nextId) && nextId >= 1) {
                      setCustomerId(nextId);
                      setSelectedCustomerId(nextId);
                    }
                  }}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                >
                  {(catalog?.customers ?? []).map((cust) => (
                    <option key={cust.id} value={cust.id}>
                      #{cust.id} · {cust.full_name} ({cust.customer_type})
                    </option>
                  ))}
                </select>
                {activeCustomer && (
                  <div className="mt-2 rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs text-slate-600">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span
                        className={`rounded-full px-2 py-0.5 font-semibold ${
                          activeCustomer.customer_type === "B2B"
                            ? "bg-purple-100 text-purple-800"
                            : "bg-blue-100 text-blue-800"
                        }`}
                      >
                        {activeCustomer.customer_type}
                      </span>
                      <span className="font-medium text-slate-800">
                        {activeCustomer.customer_segment} ·{" "}
                        {activeCustomer.loyalty_tier}
                      </span>
                    </div>
                    <p className="mt-1">
                      {activeCustomer.customer_type === "B2C"
                        ? `Nhóm tuổi: ${activeCustomer.age_group ?? "—"} · Nghề nghiệp: ${activeCustomer.profession ?? "—"}`
                        : `Ngành: ${activeCustomer.industry ?? "—"} · Quy mô: ${activeCustomer.company_size ?? "—"}`}
                    </p>
                    <p className="mt-0.5 text-slate-500">
                      Giao tới: {activeCustomer.city_name},{" "}
                      {activeCustomer.province_name},{" "}
                      {activeCustomer.country_name}
                    </p>
                  </div>
                )}
              </div>

              <div>
                <label
                  htmlFor="checkout-employee"
                  className="block text-xs font-semibold uppercase tracking-wide text-slate-600"
                >
                  Nhân viên bán hàng (Employee)
                </label>
                <select
                  id="checkout-employee"
                  disabled={loadingCatalog || !catalog}
                  value={employeeId ?? ""}
                  onChange={(e) => {
                    const nextId = Number(e.target.value);
                    if (Number.isInteger(nextId) && nextId >= 1) {
                      setEmployeeId(nextId);
                    }
                  }}
                  className="mt-1.5 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                >
                  {(catalog?.employees ?? []).map((emp) => (
                    <option key={emp.id} value={emp.id}>
                      {emp.employee_code} · {emp.full_name} ({emp.role_title})
                    </option>
                  ))}
                </select>
                {activeEmployee && (
                  <div className="mt-2 rounded-lg border border-slate-100 bg-slate-50 p-2.5 text-xs text-slate-600">
                    <p className="font-medium text-slate-800">
                      Chức danh: {activeEmployee.role_title}
                    </p>
                    <p className="mt-1">
                      Nonstrict M:N Territory:{" "}
                      <span className="font-semibold text-slate-900">
                        {activeEmployee.assigned_cities.length} thành phố
                      </span>{" "}
                      ({activeEmployee.assigned_cities.join(", ") || "Không có"})
                    </p>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Channel, Currency & Status */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="text-base font-bold text-slate-900">
              2. Kênh bán, Tiền tệ &amp; Trạng thái Đơn
            </h2>

            <div className="mt-4 space-y-4">
              <div>
                <span className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                  Kênh bán hàng (channel_code)
                </span>
                <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {CHANNELS.map((ch) => (
                    <button
                      key={ch.code}
                      type="button"
                      onClick={() => setChannelCode(ch.code)}
                      className={`rounded-lg border px-3 py-2 text-left transition ${
                        channelCode === ch.code
                          ? "border-blue-600 bg-blue-50 text-blue-900 ring-1 ring-blue-600"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <div className="text-xs font-bold">{ch.label}</div>
                      <div className="text-[11px] text-slate-500">{ch.hint}</div>
                    </button>
                  ))}
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <span className="block text-xs font-semibold uppercase tracking-wide text-slate-600">
                    Tiền tệ giao dịch (currency_code)
                  </span>
                  <div className="mt-2 flex gap-2">
                    {CURRENCIES.map((ccy) => (
                      <button
                        key={ccy}
                        type="button"
                        onClick={() => setCurrencyCode(ccy)}
                        className={`flex-1 rounded-lg border px-3 py-2 text-xs font-bold transition ${
                          currencyCode === ccy
                            ? "border-slate-900 bg-slate-900 text-white"
                            : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        {ccy}
                      </button>
                    ))}
                  </div>
                  <p className="mt-1.5 text-[11px] text-slate-500">
                    Tỷ giá chính thức được tra cứu từ <code className="font-mono">exchange_rates.csv</code> theo ngày đặt hàng.
                  </p>
                </div>

                <div>
                  <label
                    htmlFor="checkout-status"
                    className="block text-xs font-semibold uppercase tracking-wide text-slate-600"
                  >
                    Trạng thái đơn (status)
                  </label>
                  <select
                    id="checkout-status"
                    value={orderStatus}
                    onChange={(e) =>
                      setOrderStatus(e.target.value as OrderStatus)
                    }
                    className="mt-2 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
                  >
                    {ORDER_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {st}
                      </option>
                    ))}
                  </select>
                  <p className="mt-1.5 text-[11px] text-slate-500">
                    <code className="font-mono">PAID</code> /{" "}
                    <code className="font-mono">PENDING</code> chưa có{" "}
                    <code className="font-mono">ship_date</code> → ETL ánh xạ{" "}
                    <code className="font-mono">ship_date_key = 0</code> (Unknown Member).
                  </p>
                </div>
              </div>
            </div>
          </div>

          {/* Multi-Select Promotions */}
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Tag className="h-4 w-4 text-blue-600" />
                <h2 className="text-base font-bold text-slate-900">
                  3. Khuyến mãi M:N (Bridge Weight 1/k)
                </h2>
              </div>
              <span className="tabular-nums rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                Đã chọn {selectedPromoIds.length} mã
              </span>
            </div>
            <p className="mt-1 text-xs text-slate-600">
              Chọn nhiều khuyến mãi cùng lúc để kiểm chứng trọng số chống đếm trùng trên <code className="font-mono">dw.bridge_order_promotion</code> (tổng trọng số luôn bằng <code className="font-mono">1.0000</code>, trần giảm giá <code className="font-mono">80%</code>).
            </p>

            <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              {(catalog?.promotions ?? []).map((promo) => {
                const checked = selectedPromoIds.includes(promo.id);
                const weight = weightMap.get(promo.id);
                return (
                  <label
                    key={promo.id}
                    className={`flex cursor-pointer items-start justify-between gap-3 rounded-lg border p-3 transition ${
                      checked
                        ? "border-blue-600 bg-blue-50/70"
                        : "border-slate-200 bg-white hover:bg-slate-50"
                    }`}
                  >
                    <div className="flex items-start gap-2.5">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => togglePromotion(promo.id)}
                        className="mt-0.5 h-4 w-4 rounded border-slate-300 text-blue-600"
                      />
                      <div>
                        <div className="flex items-center gap-1.5">
                          <span className="font-mono text-xs font-bold text-slate-900">
                            {promo.promo_code}
                          </span>
                          <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                            -{formatPercent(promo.discount_pct)}
                          </span>
                        </div>
                        <p className="mt-0.5 text-xs text-slate-600">
                          {promo.promo_name}
                        </p>
                      </div>
                    </div>

                    {checked && weight !== undefined && (
                      <span className="tabular-nums shrink-0 rounded-full bg-blue-600 px-2 py-0.5 font-mono text-[11px] font-semibold text-white">
                        w: {weight.toFixed(4)}
                      </span>
                    )}
                  </label>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right: Line Items & Preview Summary */}
        <div className="lg:col-span-1">
          <div className="sticky top-20 space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
            <h2 className="border-b border-slate-100 pb-3 text-base font-bold text-slate-900">
              Chi tiết Đơn hàng
            </h2>

            <ul className="divide-y divide-slate-100">
              {items.map((item) => (
                <li key={item.product_id} className="py-3">
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-slate-900">
                        {item.name}
                      </p>
                      <p className="text-xs text-slate-500">
                        {item.sku} · Tồn {item.stock_on_hand}
                      </p>
                    </div>
                    <button
                      type="button"
                      aria-label={`Xóa ${item.name}`}
                      onClick={() => removeItem(item.product_id)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>

                  <div className="mt-2 flex items-center justify-between">
                    <div className="inline-flex items-center gap-1 rounded border border-slate-200 bg-slate-50 px-1 py-0.5">
                      <button
                        type="button"
                        onClick={() =>
                          updateQuantity(item.product_id, item.quantity - 1)
                        }
                        className="rounded p-0.5 text-slate-600 hover:bg-white"
                      >
                        <Minus className="h-3 w-3" />
                      </button>
                      <span className="tabular-nums min-w-[1.5rem] text-center text-xs font-semibold">
                        {item.quantity}
                      </span>
                      <button
                        type="button"
                        disabled={item.quantity >= item.stock_on_hand}
                        onClick={() =>
                          updateQuantity(item.product_id, item.quantity + 1)
                        }
                        className="rounded p-0.5 text-slate-600 hover:bg-white disabled:opacity-40"
                      >
                        <Plus className="h-3 w-3" />
                      </button>
                    </div>
                    <span className="tabular-nums text-xs font-semibold text-slate-800">
                      {formatCurrency(
                        item.list_price_vnd * item.quantity,
                        "VND"
                      )}
                    </span>
                  </div>
                </li>
              ))}
            </ul>

            <div className="space-y-2 border-t border-slate-100 pt-3 text-sm">
              <div className="flex justify-between text-slate-600">
                <span>Subtotal ({currencyCode})</span>
                <span className="tabular-nums font-medium text-slate-900">
                  {formatCurrency(preview.subtotalOrig, currencyCode)}
                </span>
              </div>
              <div className="flex justify-between text-slate-600">
                <span>
                  Discount ({formatPercent(preview.discountRate)})
                </span>
                <span className="tabular-nums font-medium text-emerald-700">
                  -{formatCurrency(preview.discountOrig, currencyCode)}
                </span>
              </div>

              {preview.isDiscountCapped && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-2 text-xs text-amber-800">
                  Tổng KM gốc đạt {formatPercent(preview.rawDiscountRate)} — đã kẹp theo trần tối đa <strong>80%</strong>.
                </div>
              )}

              <div className="flex items-center justify-between text-slate-600">
                <span className="inline-flex items-center gap-1">
                  <Truck className="h-3.5 w-3.5" />
                  <span>Freight ({channelCode})</span>
                </span>
                <span className="tabular-nums font-medium text-slate-900">
                  {formatCurrency(preview.freightOrig, currencyCode)}
                </span>
              </div>

              <div className="flex justify-between border-t border-slate-100 pt-2 text-base font-bold text-slate-900">
                <span>Estimated Total</span>
                <span className="tabular-nums text-blue-700">
                  {formatCurrency(preview.totalOrig, currencyCode)}
                </span>
              </div>

              {currencyCode !== "VND" && (
                <p className="text-[11px] text-slate-500">
                  * Ước tính dùng tỷ giá tham khảo 1 {currencyCode} ≈{" "}
                  {formatCurrency(preview.approxFxRate, "VND")}. Hóa đơn chính thức lấy theo tỷ giá server khi commit.
                </p>
              )}
            </div>

            {submitError && (
              <div className="flex items-start gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{submitError}</span>
              </div>
            )}

            <button
              type="submit"
              disabled={
                submitting ||
                items.length === 0 ||
                !customerId ||
                !employeeId
              }
              className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-3 text-sm font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
            >
              <CreditCard className="h-4 w-4" />
              <span>{submitting ? "Đang tạo đơn..." : "Place Order"}</span>
            </button>
          </div>
        </div>
      </form>
    </div>
  );
}
