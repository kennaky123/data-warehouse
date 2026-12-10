import { describe, expect, test } from "vitest";
import {
  addToCart,
  computeAllocationWeights,
  computeCheckoutPreview,
  parseStoredCart,
  selectPromotionsInOrder,
  syncCatalogProducts,
  updateCartQuantity,
} from "../cart";
import { DEMO_CITIES } from "../demo";
import { formatPercent } from "../format";
import type { ShopProductItem, ShopPromotionItem } from "../types";

const sampleProduct: ShopProductItem = {
  id: 1,
  sku: "LAP-001",
  name: "ThinkPad X1",
  brand: "Lenovo",
  category_name: "Laptop",
  subcategory_name: "Ultrabook",
  supplier_name: "Lenovo VN",
  list_price_vnd: 25000000,
  unit_cost_vnd: 20000000,
  is_discontinued: false,
  stock_on_hand: 3,
};

const samplePromos: ShopPromotionItem[] = [
  {
    id: 1,
    promo_code: "FLASH10",
    promo_name: "Flash Sale",
    promo_type: "PERCENT",
    discount_pct: 0.5,
    start_date: "2025-01-01",
    end_date: "2026-12-31",
    is_active: true,
  },
  {
    id: 2,
    promo_code: "VIP25",
    promo_name: "VIP Voucher",
    promo_type: "VOUCHER",
    discount_pct: 0.25,
    start_date: "2025-01-01",
    end_date: "2026-12-31",
    is_active: true,
  },
  {
    id: 3,
    promo_code: "EXTRA20",
    promo_name: "Extra Bonus",
    promo_type: "BUNDLE",
    discount_pct: 0.2,
    start_date: "2025-01-01",
    end_date: "2026-12-31",
    is_active: true,
  },
];

describe("cart helpers", () => {
  test("addToCart and updateCartQuantity clamp to stock_on_hand and remove at 0", () => {
    let cart = addToCart([], sampleProduct, 2);
    expect(cart).toHaveLength(1);
    expect(cart[0].quantity).toBe(2);

    cart = addToCart(cart, sampleProduct, 5);
    expect(cart[0].quantity).toBe(3);

    cart = updateCartQuantity(cart, 1, 0);
    expect(cart).toEqual([]);
  });

  test("computeAllocationWeights normalizes 3 promotions to sum exactly 1.0000", () => {
    const weights = computeAllocationWeights([10, 20, 10, 30]);
    expect(weights).toEqual([
      { promotion_id: 10, weight: 0.3333 },
      { promotion_id: 20, weight: 0.3333 },
      { promotion_id: 30, weight: 0.3334 },
    ]);
    const total = weights.reduce((acc, w) => acc + w.weight, 0);
    expect(Math.abs(total - 1)).toBeLessThan(1e-9);
  });

  test("computeCheckoutPreview caps stacked discount at 80% and zeroes freight for POS", () => {
    const cart = addToCart([], sampleProduct, 1);
    const previewPos = computeCheckoutPreview(cart, samplePromos, "USD", "POS");
    expect(previewPos.discountRate).toBe(0.8);
    expect(previewPos.isDiscountCapped).toBe(true);
    expect(previewPos.freightOrig).toBe(0);
    expect(previewPos.approxFxRate).toBe(25000);
    expect(previewPos.subtotalOrig).toBe(1000);
    expect(previewPos.discountOrig).toBe(800);
    expect(previewPos.totalOrig).toBe(200);

    const previewWeb = computeCheckoutPreview(cart, [], "USD", "WEB");
    expect(previewWeb.freightOrig).toBe(12);
    expect(previewWeb.totalOrig).toBe(1012);
  });

  test("parseStoredCart recovers safely from corrupted JSON and invalid entries", () => {
    expect(parseStoredCart("{bad json")).toEqual([]);
    expect(parseStoredCart('{"not":"array"}')).toEqual([]);
    const parsed = parseStoredCart(
      JSON.stringify([
        { product_id: 1, sku: "A", name: "Valid", brand: "B", list_price_vnd: 1000, stock_on_hand: 5, quantity: 2 },
        { product_id: -1, quantity: 2 },
        { product_id: 2, quantity: 0 },
      ])
    );
    expect(parsed).toHaveLength(1);
    expect(parsed[0].product_id).toBe(1);
  });

  test("parseStoredCart deduplicates duplicate product_id entries", () => {
    const parsed = parseStoredCart(
      JSON.stringify([
        { product_id: 1, sku: "A", name: "First", brand: "B", list_price_vnd: 1000, stock_on_hand: 5, quantity: 2 },
        { product_id: 1, sku: "A", name: "Dup", brand: "B", list_price_vnd: 1000, stock_on_hand: 5, quantity: 4 },
      ])
    );
    expect(parsed).toHaveLength(1);
    expect(parsed[0].name).toBe("First");
    expect(parsed[0].quantity).toBe(2);
  });

  test("addToCart ignores discontinued products and computeCheckoutPreview handles EUR", () => {
    const discontinued: ShopProductItem = { ...sampleProduct, id: 2, is_discontinued: true };
    expect(addToCart([], discontinued, 1)).toEqual([]);

    const cart = addToCart([], { ...sampleProduct, list_price_vnd: 27000000 }, 1);
    const previewEur = computeCheckoutPreview(cart, [], "EUR", "WEB");
    expect(previewEur.approxFxRate).toBe(27000);
    expect(previewEur.subtotalOrig).toBe(1000);
    expect(previewEur.freightOrig).toBe(10);
    expect(previewEur.totalOrig).toBe(1010);
  });

  test("discount summation avoids IEEE-754 overshoot and formatPercent formats 30% cleanly", () => {
    const cart = addToCart([], sampleProduct, 1);
    const promos80: ShopPromotionItem[] = [
      { ...samplePromos[0], id: 10, discount_pct: 0.1 },
      { ...samplePromos[0], id: 20, discount_pct: 0.2 },
      { ...samplePromos[0], id: 30, discount_pct: 0.3 },
      { ...samplePromos[0], id: 40, discount_pct: 0.2 },
    ];
    const preview = computeCheckoutPreview(cart, promos80, "VND", "POS");
    expect(preview.rawDiscountRate).toBe(0.8);
    expect(preview.discountRate).toBe(0.8);
    expect(preview.isDiscountCapped).toBe(false);
    expect(formatPercent(0.1 + 0.05 + 0.15)).toBe("30%");
  });

  test("selectPromotionsInOrder preserves click order for 1/k remainder alignment", () => {
    const ordered = selectPromotionsInOrder(samplePromos, [3, 1, 2]);
    expect(ordered.map((p) => p.id)).toEqual([3, 1, 2]);
    const weights = computeAllocationWeights(ordered.map((p) => p.id));
    expect(weights[2]).toEqual({ promotion_id: 2, weight: 0.3334 });
  });

  test("syncCatalogProducts refreshes price/stock and clamps or drops unavailable items", () => {
    const initial = [
      {
        product_id: 1,
        sku: "LAP-001",
        name: "Old Name",
        brand: "Lenovo",
        list_price_vnd: 25000000,
        stock_on_hand: 5,
        quantity: 4,
      },
      {
        product_id: 99,
        sku: "OTH-99",
        name: "Other Category Item",
        brand: "Dell",
        list_price_vnd: 1000000,
        stock_on_hand: 2,
        quantity: 1,
      },
    ];
    const updated = syncCatalogProducts(initial, [
      { ...sampleProduct, id: 1, name: "New Name", list_price_vnd: 26000000, stock_on_hand: 2 },
    ]);
    expect(updated).toEqual([
      {
        product_id: 1,
        sku: "LAP-001",
        name: "New Name",
        brand: "Lenovo",
        list_price_vnd: 26000000,
        stock_on_hand: 2,
        quantity: 2,
      },
      initial[1],
    ]);

    const afterDiscontinued = syncCatalogProducts(updated, [
      { ...sampleProduct, id: 1, is_discontinued: true },
    ]);
    expect(afterDiscontinued).toEqual([initial[1]]);
  });

  test("DEMO_CITIES uses canonical dw.dim_geography city name 'Hồ Chí Minh'", () => {
    expect(DEMO_CITIES).toContain("Hồ Chí Minh");
    expect(DEMO_CITIES).not.toContain("TP. Hồ Chí Minh");
  });
});
