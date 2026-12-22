import { buildQueryString } from "../utils/format";
import { apiRequest } from "./client";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

export const ordersApi = {
  getCheckoutConfig: () => apiRequest("/checkout/config/"),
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
  verifyRazorpayPayment: (payload) =>
    apiRequest("/payments/razorpay/verify/", {
      method: "POST",
      body: payload,
    }),
  failRazorpayPayment: (payload) =>
    apiRequest("/payments/razorpay/fail/", {
      method: "POST",
      body: payload,
    }),
  retryPayment: (orderNumber) =>
    apiRequest(`/orders/${encodeURIComponent(orderNumber)}/retry-payment/`, {
      method: "POST",
    }),
  listOrders: (page = 1) => apiRequest(`/orders/${buildQueryString({ page })}`),
  getOrder: (orderNumber) => apiRequest(`/orders/${encodeURIComponent(orderNumber)}/`),
  cancelOrder: (orderNumber, reason = "") =>
    apiRequest(`/orders/${encodeURIComponent(orderNumber)}/cancel/`, {
      method: "POST",
      body: { reason },
    }),
  requestReturn: (orderNumber, payload) =>
    apiRequest(`/orders/${encodeURIComponent(orderNumber)}/returns/`, {
      method: "POST",
      body: payload,
    }),
  getInvoiceUrl: (orderNumber) => `${API_BASE}/orders/${encodeURIComponent(orderNumber)}/invoice/`,
};
