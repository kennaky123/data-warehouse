"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import {
  addToCart,
  CART_STORAGE_KEY,
  CUSTOMER_STORAGE_KEY,
  parseStoredCart,
  removeFromCart,
  syncCatalogProducts as syncCartWithCatalog,
  updateCartQuantity,
  type CartItem,
} from "@/lib/cart";
import type { ShopProductItem } from "@/lib/types";

export interface CartContextValue {
  items: CartItem[];
  selectedCustomerId: number | null;
  itemCount: number;
  subtotalVnd: number;
  hydrated: boolean;
  addItem: (product: ShopProductItem, delta?: number) => void;
  updateQuantity: (productId: number, quantity: number) => void;
  removeItem: (productId: number) => void;
  clearCart: () => void;
  setSelectedCustomerId: (customerId: number | null) => void;
  syncCatalogProducts: (products: ShopProductItem[]) => void;
}

const CartContext = createContext<CartContextValue | null>(null);

export function CartProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<CartItem[]>([]);
  const [selectedCustomerId, setSelectedCustomerIdState] = useState<number | null>(
    null
  );
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    try {
      const rawCart = window.localStorage.getItem(CART_STORAGE_KEY);
      setItems(parseStoredCart(rawCart));

      const rawCustomer = window.localStorage.getItem(CUSTOMER_STORAGE_KEY);
      if (rawCustomer) {
        const parsedId = Number(rawCustomer);
        if (Number.isInteger(parsedId) && parsedId >= 1) {
          setSelectedCustomerIdState(parsedId);
        }
      }
    } catch {
      // Ignore storage access errors in restricted browsing contexts
    } finally {
      setHydrated(true);
    }
  }, []);

  useEffect(() => {
    if (!hydrated) {
      return;
    }
    try {
      window.localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(items));
    } catch {
      // Ignore storage quota errors
    }
  }, [items, hydrated]);

  useEffect(() => {
    if (!hydrated) {
      return;
    }
    try {
      if (selectedCustomerId === null) {
        window.localStorage.removeItem(CUSTOMER_STORAGE_KEY);
      } else {
        window.localStorage.setItem(
          CUSTOMER_STORAGE_KEY,
          String(selectedCustomerId)
        );
      }
    } catch {
      // Ignore storage quota errors
    }
  }, [selectedCustomerId, hydrated]);

  const addItem = useCallback((product: ShopProductItem, delta = 1) => {
    setItems((prev) => addToCart(prev, product, delta));
  }, []);

  const updateQuantity = useCallback((productId: number, quantity: number) => {
    setItems((prev) => updateCartQuantity(prev, productId, quantity));
  }, []);

  const removeItem = useCallback((productId: number) => {
    setItems((prev) => removeFromCart(prev, productId));
  }, []);

  const clearCart = useCallback(() => {
    setItems([]);
  }, []);

  const syncCatalogProducts = useCallback((products: ShopProductItem[]) => {
    setItems((prev) => syncCartWithCatalog(prev, products));
  }, []);

  const setSelectedCustomerId = useCallback((customerId: number | null) => {
    if (customerId === null) {
      setSelectedCustomerIdState(null);
      return;
    }
    if (Number.isInteger(customerId) && customerId >= 1) {
      setSelectedCustomerIdState(customerId);
    }
  }, []);

  const itemCount = useMemo(
    () => items.reduce((sum, item) => sum + item.quantity, 0),
    [items]
  );

  const subtotalVnd = useMemo(
    () =>
      items.reduce(
        (sum, item) => sum + item.list_price_vnd * item.quantity,
        0
      ),
    [items]
  );

  const value = useMemo<CartContextValue>(
    () => ({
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
    }),
    [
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
    ]
  );

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
}

export function useCart(): CartContextValue {
  const ctx = useContext(CartContext);
  if (!ctx) {
    throw new Error("useCart must be used within a <CartProvider>");
  }
  return ctx;
}
