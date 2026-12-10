"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  Flame,
  LayoutDashboard,
  Minus,
  Package,
  Plus,
  RefreshCw,
  Search,
  ShoppingCart,
  Trash2,
  UserCheck,
} from "lucide-react";
import { useCart } from "@/components/CartProvider";
import { ApiError, getShopCatalog } from "@/lib/api";
import { formatCurrency, formatNumber } from "@/lib/format";
import type { ShopCatalogResponse, ShopCustomerItem } from "@/lib/types";

export default function HomePage() {
  const {
    items,
    selectedCustomerId,
    itemCount,
    subtotalVnd,
    hydrated,
    addItem,
    updateQuantity,
    removeItem,
    clearCart,
    setSelectedCustomerId,
    syncCatalogProducts,
  } = useCart();

  const [selectedCategory, setSelectedCategory] = useState<string>("");
  const [searchInput, setSearchInput] = useState<string>("");
  const [debouncedSearch, setDebouncedSearch] = useState<string>("");
  const [catalog, setCatalog] = useState<ShopCatalogResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const loadCatalog = useCallback(
    async (category: string, search: string, signal?: { cancelled: boolean }) => {
      setLoading(true);
      setError(null);
      try {
        const res = await getShopCatalog({
          category: category || undefined,
          search: search || undefined,
        });
        if (signal?.cancelled) return;
        setCatalog(res);
        syncCatalogProducts(res.products);
      } catch (err) {
        if (signal?.cancelled) return;
        if (err instanceof ApiError) {
          setError(err.detail);
        } else if (err instanceof Error) {
          setError(err.message);
        } else {
          setError("Không thể tải danh mục sản phẩm từ API.");
        }
      } finally {
        if (!signal?.cancelled) {
          setLoading(false);
        }
      }
    },
    [syncCatalogProducts]
  );

  useEffect(() => {
    const signal = { cancelled: false };
    void loadCatalog(selectedCategory, debouncedSearch, signal);
    return () => {
      signal.cancelled = true;
    };
  }, [selectedCategory, debouncedSearch, loadCatalog]);

  useEffect(() => {
    if (
      hydrated &&
      selectedCustomerId === null &&
      catalog &&
      catalog.customers.length > 0
    ) {
      setSelectedCustomerId(catalog.customers[0].id);
    }
  }, [hydrated, selectedCustomerId, catalog, setSelectedCustomerId]);

  const cartQtyMap = useMemo(() => {
    const map = new Map<number, number>();
    for (const item of items) {
      map.set(item.product_id, item.quantity);
    }
    return map;
  }, [items]);

  const activeCustomer: ShopCustomerItem | null = useMemo(() => {
    if (!catalog || catalog.customers.length === 0) {
      return null;
    }
    return (
      catalog.customers.find((c) => c.id === selectedCustomerId) ??
      catalog.customers[0]
    );
  }, [catalog, selectedCustomerId]);

  return (
    <div className="space-y-6">
      {/* Header & Customer Quick Selector */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
                OLTP Mini Storefront
              </span>
              <span className="text-xs text-slate-500">
                Nguồn: <code className="font-mono">techretail_oltp</code>
              </span>
            </div>
            <h1 className="mt-1.5 text-2xl font-bold tracking-tight text-slate-900">
              Danh mục Sản phẩm &amp; Đặt hàng Nhanh
            </h1>
            <p className="mt-1 text-sm text-slate-600">
              Chọn khách hàng B2C/B2B, thêm sản phẩm vào giỏ và tạo đơn hàng giao dịch thực vào OLTP trước khi nạp ETL sang Data Warehouse.
            </p>
          </div>

          <div className="w-full rounded-lg border border-slate-200 bg-slate-50 p-3 lg:w-96">
            <label
              htmlFor="quick-customer-select"
              className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600"
            >
              <UserCheck className="h-3.5 w-3.5 text-blue-600" />
              <span>Khách hàng đang chọn</span>
            </label>
            <select
              id="quick-customer-select"
              className="mt-1.5 w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:border-blue-500 focus:outline-none"
              value={activeCustomer?.id ?? ""}
              disabled={!catalog || catalog.customers.length === 0}
              onChange={(e) => {
                const nextId = Number(e.target.value);
                if (Number.isInteger(nextId) && nextId >= 1) {
                  setSelectedCustomerId(nextId);
                }
              }}
            >
              {(catalog?.customers ?? []).map((cust) => (
                <option key={cust.id} value={cust.id}>
                  #{cust.id} · {cust.full_name} ({cust.customer_type} · {cust.city_name})
                </option>
              ))}
            </select>
            {activeCustomer && (
              <div className="mt-2 flex flex-wrap items-center gap-1.5 text-xs">
                <span
                  className={`rounded-full px-2 py-0.5 font-semibold ${
                    activeCustomer.customer_type === "B2B"
                      ? "bg-purple-100 text-purple-800"
                      : "bg-blue-100 text-blue-800"
                  }`}
                >
                  {activeCustomer.customer_type}
                </span>
                <span className="rounded-full bg-amber-100 px-2 py-0.5 font-medium text-amber-800">
                  {activeCustomer.loyalty_tier}
                </span>
                <span className="rounded-full bg-slate-200 px-2 py-0.5 text-slate-700">
                  {activeCustomer.city_name}
                </span>
              </div>
            )}
          </div>
        </div>

        {/* Category Pills & Search */}
        <div className="mt-5 flex flex-col gap-3 border-t border-slate-100 pt-4 md:flex-row md:items-center md:justify-between">
          <div className="flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              onClick={() => setSelectedCategory("")}
              className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${
                selectedCategory === ""
                  ? "bg-slate-900 text-white"
                  : "bg-slate-100 text-slate-700 hover:bg-slate-200"
              }`}
            >
              All
            </button>
            {(catalog?.categories ?? []).map((cat) => (
              <button
                key={cat}
                type="button"
                onClick={() => setSelectedCategory(cat)}
                className={`rounded-full px-3 py-1.5 text-xs font-medium transition ${
                  selectedCategory === cat
                    ? "bg-slate-900 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="relative w-full md:w-72">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Tìm theo SKU, tên hoặc hãng..."
              className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-slate-900 placeholder:text-slate-400 focus:border-blue-500 focus:outline-none"
            />
          </div>
        </div>
      </section>

      {error && (
        <div className="flex items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadCatalog(selectedCategory, debouncedSearch)}
            className="inline-flex shrink-0 items-center gap-1 rounded-md border border-rose-300 bg-white px-3 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Thử lại
          </button>
        </div>
      )}

      {/* Main Grid: Product Catalog + Quick Cart */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          {loading && !catalog ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {Array.from({ length: 6 }).map((_, idx) => (
                <div
                  key={idx}
                  className="h-48 animate-pulse rounded-xl border border-slate-200 bg-white p-4"
                />
              ))}
            </div>
          ) : catalog && catalog.products.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
              <Package className="mx-auto h-8 w-8 text-slate-400" />
              <p className="mt-2 text-sm font-medium text-slate-700">
                Không tìm thấy sản phẩm phù hợp bộ lọc hiện tại.
              </p>
              <button
                type="button"
                onClick={() => {
                  setSelectedCategory("");
                  setSearchInput("");
                }}
                className="mt-3 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
              >
                Xóa bộ lọc
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              {(catalog?.products ?? []).map((product) => {
                const qtyInCart = cartQtyMap.get(product.id) ?? 0;
                const outOfStock =
                  product.is_discontinued || product.stock_on_hand <= 0;
                const atMaxStock = qtyInCart >= product.stock_on_hand;

                return (
                  <article
                    key={product.id}
                    className="flex flex-col justify-between rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition hover:border-slate-300"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                          {product.sku}
                        </span>
                        <span
                          className={`tabular-nums rounded-full px-2 py-0.5 text-[11px] font-semibold ${
                            outOfStock
                              ? "bg-rose-100 text-rose-700"
                              : product.stock_on_hand <= 5
                                ? "bg-amber-100 text-amber-800"
                                : "bg-emerald-100 text-emerald-700"
                          }`}
                        >
                          {outOfStock
                            ? "Hết hàng"
                            : `Tồn: ${formatNumber(product.stock_on_hand)}`}
                        </span>
                      </div>

                      <h2 className="mt-2 line-clamp-2 text-base font-semibold text-slate-900">
                        {product.name}
                      </h2>

                      <p className="mt-1 text-xs text-slate-500">
                        {product.brand} · {product.category_name} →{" "}
                        {product.subcategory_name}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-400">
                        NCC: {product.supplier_name}
                      </p>
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3">
                      <div>
                        <div className="tabular-nums text-base font-bold text-slate-900">
                          {formatCurrency(product.list_price_vnd, "VND")}
                        </div>
                      </div>

                      {qtyInCart === 0 ? (
                        <button
                          type="button"
                          disabled={outOfStock}
                          onClick={() => addItem(product, 1)}
                          className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-500"
                        >
                          <Plus className="h-3.5 w-3.5" />
                          Thêm vào giỏ
                        </button>
                      ) : (
                        <div className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 p-1">
                          <button
                            type="button"
                            aria-label={`Giảm số lượng ${product.name}`}
                            onClick={() =>
                              updateQuantity(product.id, qtyInCart - 1)
                            }
                            className="rounded p-1 text-slate-700 hover:bg-white"
                          >
                            <Minus className="h-3.5 w-3.5" />
                          </button>
                          <span className="tabular-nums min-w-[1.5rem] text-center text-xs font-semibold text-slate-900">
                            {qtyInCart}
                          </span>
                          <button
                            type="button"
                            aria-label={`Tăng số lượng ${product.name}`}
                            disabled={atMaxStock}
                            onClick={() => addItem(product, 1)}
                            className="rounded p-1 text-slate-700 hover:bg-white disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            <Plus className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </div>

        {/* Sticky Quick Cart */}
        <aside className="lg:col-span-1">
          <div className="sticky top-20 space-y-4">
            <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <ShoppingCart className="h-4 w-4 text-blue-600" />
                  <h2 className="text-base font-bold text-slate-900">
                    Quick Cart
                  </h2>
                </div>
                <span className="tabular-nums rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                  {hydrated ? `${itemCount} SP` : "..."}
                </span>
              </div>

              {!hydrated ? (
                <p className="py-8 text-center text-xs text-slate-500">
                  Đang khôi phục giỏ hàng...
                </p>
              ) : items.length === 0 ? (
                <p className="py-8 text-center text-sm text-slate-500">
                  Giỏ hàng đang trống. Chọn sản phẩm bên trái để thêm vào đơn.
                </p>
              ) : (
                <ul className="divide-y divide-slate-100 py-2">
                  {items.map((item) => (
                    <li key={item.product_id} className="py-3">
                      <div className="flex items-start justify-between gap-2">
                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-slate-900">
                            {item.name}
                          </p>
                          <p className="tabular-nums text-xs text-slate-500">
                            {formatCurrency(item.list_price_vnd, "VND")} ×{" "}
                            {item.quantity}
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
                          <span className="tabular-nums min-w-[1.25rem] text-center text-xs font-semibold">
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
                        <span className="tabular-nums text-xs font-semibold text-slate-900">
                          {formatCurrency(
                            item.list_price_vnd * item.quantity,
                            "VND"
                          )}
                        </span>
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              <div className="mt-3 border-t border-slate-100 pt-3">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-slate-600">Tạm tính (VND)</span>
                  <span className="tabular-nums text-base font-bold text-slate-900">
                    {formatCurrency(subtotalVnd, "VND")}
                  </span>
                </div>

                <div className="mt-4 flex flex-col gap-2">
                  {items.length === 0 ? (
                    <button
                      type="button"
                      disabled
                      className="inline-flex w-full cursor-not-allowed items-center justify-center gap-1.5 rounded-lg bg-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-500"
                    >
                      <span>Tiếp tục Checkout</span>
                      <ArrowRight className="h-4 w-4" />
                    </button>
                  ) : (
                    <Link
                      href="/checkout"
                      className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700"
                    >
                      <span>Tiếp tục Checkout</span>
                      <ArrowRight className="h-4 w-4" />
                    </Link>
                  )}

                  {items.length > 0 && (
                    <button
                      type="button"
                      onClick={clearCart}
                      className="w-full rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-50"
                    >
                      Xóa giỏ
                    </button>
                  )}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Lối tắt Demo &amp; DW
              </p>
              <div className="mt-2.5 flex flex-col gap-2 text-xs">
                <Link
                  href="/demo-triggers"
                  className="inline-flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 font-medium text-slate-700 hover:bg-slate-50"
                >
                  <span className="inline-flex items-center gap-1.5">
                    <Flame className="h-3.5 w-3.5 text-amber-600" />
                    <span>Kích hoạt SCD1 / SCD2 / Quarantine</span>
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
                </Link>
                <Link
                  href="/studio"
                  className="inline-flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 font-medium text-slate-700 hover:bg-slate-50"
                >
                  <span className="inline-flex items-center gap-1.5">
                    <LayoutDashboard className="h-3.5 w-3.5 text-slate-700" />
                    <span>Mở DW Studio (ETL · OLAP · Benchmark)</span>
                  </span>
                  <ArrowRight className="h-3.5 w-3.5 text-slate-400" />
                </Link>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
