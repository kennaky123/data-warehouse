import type {
  ChannelCode,
  CurrencyCode,
  ShopProductItem,
  ShopPromotionItem,
} from "./types";

export const CART_STORAGE_KEY = "techretail_cart_v1";
export const CUSTOMER_STORAGE_KEY = "techretail_customer_id_v1";

export const MAX_DISCOUNT_RATE = 0.8;

export const APPROX_FX_FALLBACK: Record<CurrencyCode, number> = {
  VND: 1,
  USD: 25000,
  EUR: 27000,
};

export const FREIGHT_BY_CURRENCY: Record<CurrencyCode, number> = {
  VND: 35000,
  USD: 12,
  EUR: 10,
};

export interface CartItem {
  product_id: number;
  sku: string;
  name: string;
  brand: string;
  list_price_vnd: number;
  stock_on_hand: number;
  quantity: number;
}

export interface PromoAllocationWeight {
  promotion_id: number;
  weight: number;
}

export interface CheckoutPreview {
  subtotalVnd: number;
  approxFxRate: number;
  subtotalOrig: number;
  rawDiscountRate: number;
  discountRate: number;
  isDiscountCapped: boolean;
  discountOrig: number;
  freightOrig: number;
  totalOrig: number;
  allocationWeights: PromoAllocationWeight[];
}

function roundForCurrency(amount: number, currency: CurrencyCode): number {
  if (currency === "VND") {
    return Math.round(amount);
  }
  return Math.round(amount * 100) / 100;
}

export function addToCart(
  items: CartItem[],
  product: ShopProductItem,
  delta = 1
): CartItem[] {
  if (product.is_discontinued || product.stock_on_hand <= 0) {
    return items;
  }

  const step = Math.trunc(delta);
  if (!Number.isFinite(step) || step === 0) {
    return items;
  }

  const existing = items.find((item) => item.product_id === product.id);
  if (!existing) {
    if (step < 0) {
      return items;
    }
    const clamped = Math.min(step, product.stock_on_hand);
    return [
      ...items,
      {
        product_id: product.id,
        sku: product.sku,
        name: product.name,
        brand: product.brand,
        list_price_vnd: product.list_price_vnd,
        stock_on_hand: product.stock_on_hand,
        quantity: clamped,
      },
    ];
  }

  const nextQty = existing.quantity + step;
  if (nextQty <= 0) {
    return items.filter((item) => item.product_id !== product.id);
  }

  const clampedQty = Math.min(nextQty, product.stock_on_hand);
  return items.map((item) =>
    item.product_id === product.id
      ? {
          ...item,
          sku: product.sku,
          name: product.name,
          brand: product.brand,
          list_price_vnd: product.list_price_vnd,
          stock_on_hand: product.stock_on_hand,
          quantity: clampedQty,
        }
      : item
  );
}

export function updateCartQuantity(
  items: CartItem[],
  productId: number,
  quantity: number
): CartItem[] {
  const target = Math.trunc(quantity);
  if (!Number.isFinite(target) || target <= 0) {
    return items.filter((item) => item.product_id !== productId);
  }
  return items.map((item) => {
    if (item.product_id !== productId) {
      return item;
    }
    const maxQty = Math.max(1, item.stock_on_hand);
    return {
      ...item,
      quantity: Math.min(target, maxQty),
    };
  });
}

export function removeFromCart(items: CartItem[], productId: number): CartItem[] {
  return items.filter((item) => item.product_id !== productId);
}

export function parseStoredCart(raw: string | null): CartItem[] {
  if (!raw) {
    return [];
  }
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(parsed)) {
    return [];
  }

  const valid: CartItem[] = [];
  const seenIds = new Set<number>();
  for (const entry of parsed) {
    if (!entry || typeof entry !== "object") {
      continue;
    }
    const row = entry as Record<string, unknown>;
    const productId = Number(row.product_id);
    const listPriceVnd = Number(row.list_price_vnd);
    const stockOnHand = Number(row.stock_on_hand);
    const quantity = Number(row.quantity);

    if (
      !Number.isInteger(productId) ||
      productId < 1 ||
      seenIds.has(productId) ||
      typeof row.sku !== "string" ||
      typeof row.name !== "string" ||
      typeof row.brand !== "string" ||
      !Number.isFinite(listPriceVnd) ||
      listPriceVnd < 0 ||
      !Number.isInteger(stockOnHand) ||
      stockOnHand < 1 ||
      !Number.isInteger(quantity) ||
      quantity < 1
    ) {
      continue;
    }

    seenIds.add(productId);
    valid.push({
      product_id: productId,
      sku: row.sku,
      name: row.name,
      brand: row.brand,
      list_price_vnd: listPriceVnd,
      stock_on_hand: stockOnHand,
      quantity: Math.min(quantity, stockOnHand),
    });
  }
  return valid;
}

export function selectPromotionsInOrder(
  promotions: ShopPromotionItem[],
  promoIds: number[]
): ShopPromotionItem[] {
  const byId = new Map<number, ShopPromotionItem>();
  for (const promo of promotions) {
    byId.set(promo.id, promo);
  }
  const seen = new Set<number>();
  const ordered: ShopPromotionItem[] = [];
  for (const id of promoIds) {
    if (seen.has(id)) continue;
    const promo = byId.get(id);
    if (promo) {
      seen.add(id);
      ordered.push(promo);
    }
  }
  return ordered;
}

export function syncCatalogProducts(
  items: CartItem[],
  products: ShopProductItem[]
): CartItem[] {
  if (items.length === 0 || products.length === 0) {
    return items;
  }
  const byId = new Map<number, ShopProductItem>();
  for (const product of products) {
    byId.set(product.id, product);
  }

  let changed = false;
  const next: CartItem[] = [];

  for (const item of items) {
    const live = byId.get(item.product_id);
    if (!live) {
      next.push(item);
      continue;
    }
    if (live.is_discontinued || live.stock_on_hand <= 0) {
      changed = true;
      continue;
    }
    const clampedQty = Math.min(item.quantity, live.stock_on_hand);
    if (
      item.sku !== live.sku ||
      item.name !== live.name ||
      item.brand !== live.brand ||
      item.list_price_vnd !== live.list_price_vnd ||
      item.stock_on_hand !== live.stock_on_hand ||
      item.quantity !== clampedQty
    ) {
      changed = true;
      next.push({
        product_id: item.product_id,
        sku: live.sku,
        name: live.name,
        brand: live.brand,
        list_price_vnd: live.list_price_vnd,
        stock_on_hand: live.stock_on_hand,
        quantity: clampedQty,
      });
    } else {
      next.push(item);
    }
  }

  return changed ? next : items;
}

export function computeAllocationWeights(
  promoIds: number[]
): PromoAllocationWeight[] {
  const uniqueIds = Array.from(new Set(promoIds));
  const k = uniqueIds.length;
  if (k === 0) {
    return [];
  }

  const baseTenThousandths = Math.floor(10000 / k);
  const baseWeight = baseTenThousandths / 10000;
  const lastWeight = (10000 - baseTenThousandths * (k - 1)) / 10000;

  return uniqueIds.map((promotionId, idx) => ({
    promotion_id: promotionId,
    weight: idx === k - 1 ? lastWeight : baseWeight,
  }));
}

export function computeCheckoutPreview(
  items: CartItem[],
  selectedPromotions: ShopPromotionItem[],
  currency: CurrencyCode,
  channel: ChannelCode
): CheckoutPreview {
  const approxFxRate = APPROX_FX_FALLBACK[currency];
  const rawDiscountRate =
    Math.round(
      selectedPromotions.reduce(
        (sum, promo) =>
          sum + (Number.isFinite(promo.discount_pct) ? promo.discount_pct : 0),
        0
      ) * 10000
    ) / 10000;
  const isDiscountCapped = rawDiscountRate > MAX_DISCOUNT_RATE;
  const discountRate = Math.min(MAX_DISCOUNT_RATE, rawDiscountRate);

  let subtotalVnd = 0;
  let subtotalOrig = 0;
  let discountOrig = 0;

  for (const item of items) {
    const lineVnd = item.list_price_vnd * item.quantity;
    subtotalVnd += lineVnd;

    const unitPriceOrig =
      currency === "VND"
        ? item.list_price_vnd
        : roundForCurrency(item.list_price_vnd / approxFxRate, currency);
    const lineGrossOrig = roundForCurrency(unitPriceOrig * item.quantity, currency);
    const lineDiscountOrig = roundForCurrency(lineGrossOrig * discountRate, currency);

    subtotalOrig = roundForCurrency(subtotalOrig + lineGrossOrig, currency);
    discountOrig = roundForCurrency(discountOrig + lineDiscountOrig, currency);
  }

  const freightOrig =
    items.length === 0 || channel === "POS" ? 0 : FREIGHT_BY_CURRENCY[currency];
  const totalOrig = roundForCurrency(
    subtotalOrig - discountOrig + freightOrig,
    currency
  );

  return {
    subtotalVnd,
    approxFxRate,
    subtotalOrig,
    rawDiscountRate,
    discountRate,
    isDiscountCapped,
    discountOrig,
    freightOrig,
    totalOrig,
    allocationWeights: computeAllocationWeights(
      selectedPromotions.map((promo) => promo.id)
    ),
  };
}
