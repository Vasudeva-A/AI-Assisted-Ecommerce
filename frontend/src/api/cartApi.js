import { apiRequest } from "./client";

export const cartApi = {
  getCart: () => apiRequest("/cart/"),
  addItem: (variantId, quantity = 1) =>
    apiRequest("/cart/items/", {
      method: "POST",
      body: { variant_id: variantId, quantity },
    }),
  updateItem: (itemId, quantity) =>
    apiRequest(`/cart/items/${itemId}/`, {
      method: "PATCH",
      body: { quantity },
    }),
  removeItem: (itemId) => apiRequest(`/cart/items/${itemId}/`, { method: "DELETE" }),
  clearCart: () => apiRequest("/cart/clear/", { method: "DELETE" }),
  listWishlist: () => apiRequest("/wishlist/"),
  addWishlist: (productId) =>
    apiRequest("/wishlist/", {
      method: "POST",
      body: { product_id: productId },
    }),
  removeWishlist: (productId) => apiRequest(`/wishlist/${productId}/`, { method: "DELETE" }),
};
