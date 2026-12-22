import { buildQueryString } from "../utils/format";
import { apiRequest } from "./client";

export const ordersApi = {
  previewCheckout: (couponCode = "") =>
    apiRequest("/checkout/preview/", {
      method: "POST",
      body: { coupon_code: couponCode },
    }),
  placeOrder: (payload) =>
    apiRequest("/checkout/orders/", {
      method: "POST",
      body: payload,
    }),
  listOrders: (page = 1) => apiRequest(`/orders/${buildQueryString({ page })}`),
  getOrder: (orderNumber) => apiRequest(`/orders/${encodeURIComponent(orderNumber)}/`),
  cancelOrder: (orderNumber, reason = "") =>
    apiRequest(`/orders/${encodeURIComponent(orderNumber)}/cancel/`, {
      method: "POST",
      body: { reason },
    }),
};
