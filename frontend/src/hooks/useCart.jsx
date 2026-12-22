import { createContext, useCallback, useContext, useEffect, useState } from "react";

import { cartApi } from "../api/cartApi";
import { useAuth } from "./useAuth";

const CartContext = createContext(null);

const EMPTY_CART = {
  items: [],
  total_quantity: 0,
  subtotal: "0.00",
  shipping_fee: "0.00",
  free_shipping_threshold: "1999.00",
  estimated_total: "0.00",
  has_stock_issues: false,
};

export function CartProvider({ children }) {
  const { user, loading: authLoading } = useAuth();
  const [cart, setCart] = useState(EMPTY_CART);
  const [loading, setLoading] = useState(true);
  const [wishlistIds, setWishlistIds] = useState(() => new Set());

  const refreshCart = useCallback(async () => {
    try {
      const data = await cartApi.getCart();
      setCart(data);
    } catch {
      setCart(EMPTY_CART);
    } finally {
      setLoading(false);
    }
  }, []);

  const refreshWishlistIds = useCallback(async () => {
    if (!user) {
      setWishlistIds(new Set());
      return;
    }
    try {
      const res = await cartApi.listWishlist();
      setWishlistIds(new Set(res.items.map((item) => item.product_id)));
    } catch {
      setWishlistIds(new Set());
    }
  }, [user]);

  const userId = user?.id ?? null;

  useEffect(() => {
    if (authLoading) return;
    refreshCart();
    refreshWishlistIds();
  }, [authLoading, userId, refreshCart, refreshWishlistIds]);

  const addItem = async (variantId, quantity = 1) => {
    const data = await cartApi.addItem(variantId, quantity);
    setCart(data);
    return data;
  };

  const updateItem = async (itemId, quantity) => {
    const data = await cartApi.updateItem(itemId, quantity);
    setCart(data);
    return data;
  };

  const removeItem = async (itemId) => {
    const data = await cartApi.removeItem(itemId);
    setCart(data);
    return data;
  };

  const clearCart = async () => {
    const data = await cartApi.clearCart();
    setCart(data);
    return data;
  };

  const toggleWishlist = async (productId) => {
    if (wishlistIds.has(productId)) {
      await cartApi.removeWishlist(productId);
      setWishlistIds((prev) => {
        const next = new Set(prev);
        next.delete(productId);
        return next;
      });
      return false;
    }
    await cartApi.addWishlist(productId);
    setWishlistIds((prev) => {
      const next = new Set(prev);
      next.add(productId);
      return next;
    });
    return true;
  };

  return (
    <CartContext.Provider
      value={{
        cart,
        loading,
        wishlistIds,
        refreshCart,
        refreshWishlistIds,
        addItem,
        updateItem,
        removeItem,
        clearCart,
        toggleWishlist,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const context = useContext(CartContext);
  if (!context) {
    throw new Error("useCart must be used within CartProvider");
  }
  return context;
}
