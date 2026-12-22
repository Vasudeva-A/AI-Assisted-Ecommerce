import { buildQueryString } from "../utils/format";
import { apiRequest } from "./client";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

export const adminApi = {
  getOverview: (params = {}) => apiRequest(`/dashboard/overview/${buildQueryString(params)}`),

  listProducts: (params = {}) => apiRequest(`/dashboard/products/${buildQueryString(params)}`),
  getProduct: (id) => apiRequest(`/dashboard/products/${id}/`),
  createProduct: (data) => apiRequest("/dashboard/products/", { method: "POST", body: data }),
  updateProduct: (id, data) =>
    apiRequest(`/dashboard/products/${id}/`, { method: "PATCH", body: data }),
  deleteProduct: (id) => apiRequest(`/dashboard/products/${id}/`, { method: "DELETE" }),

  createVariant: (productId, data) =>
    apiRequest(`/dashboard/products/${productId}/variants/`, { method: "POST", body: data }),
  updateVariant: (variantId, data) =>
    apiRequest(`/dashboard/variants/${variantId}/`, { method: "PATCH", body: data }),
  deleteVariant: (variantId) =>
    apiRequest(`/dashboard/variants/${variantId}/`, { method: "DELETE" }),

  uploadProductImage: (productId, formData) =>
    apiRequest(`/dashboard/products/${productId}/images/`, { method: "POST", body: formData }),
  deleteProductImage: (imageId) =>
    apiRequest(`/dashboard/images/${imageId}/`, { method: "DELETE" }),

  listCategories: () => apiRequest("/dashboard/categories/"),
  createCategory: (data) => apiRequest("/dashboard/categories/", { method: "POST", body: data }),
  updateCategory: (id, data) =>
    apiRequest(`/dashboard/categories/${id}/`, { method: "PATCH", body: data }),
  deleteCategory: (id) => apiRequest(`/dashboard/categories/${id}/`, { method: "DELETE" }),

  listBrands: () => apiRequest("/dashboard/brands/"),
  createBrand: (data) => apiRequest("/dashboard/brands/", { method: "POST", body: data }),
  updateBrand: (id, data) =>
    apiRequest(`/dashboard/brands/${id}/`, { method: "PATCH", body: data }),
  deleteBrand: (id) => apiRequest(`/dashboard/brands/${id}/`, { method: "DELETE" }),

  listOrders: (params = {}) => apiRequest(`/dashboard/orders/${buildQueryString(params)}`),
  getOrder: (orderNumber) => apiRequest(`/dashboard/orders/${encodeURIComponent(orderNumber)}/`),
  updateOrder: (orderNumber, data) =>
    apiRequest(`/dashboard/orders/${encodeURIComponent(orderNumber)}/`, {
      method: "PATCH",
      body: data,
    }),
  getOrdersCsvUrl: (params = {}) =>
    `${API_BASE}/dashboard/orders/${buildQueryString({ ...params, export: "csv" })}`,

  listReturns: (params = {}) => apiRequest(`/dashboard/returns/${buildQueryString(params)}`),
  updateReturn: (id, data) =>
    apiRequest(`/dashboard/returns/${id}/`, { method: "PATCH", body: data }),

  listAuditLogs: (params = {}) => apiRequest(`/dashboard/audit-logs/${buildQueryString(params)}`),
  getAuditLogsCsvUrl: (params = {}) =>
    `${API_BASE}/dashboard/audit-logs/${buildQueryString({ ...params, export: "csv" })}`,

  listUsers: (params = {}) => apiRequest(`/dashboard/users/${buildQueryString(params)}`),
  updateUser: (id, data) => apiRequest(`/dashboard/users/${id}/`, { method: "PATCH", body: data }),

  listCoupons: (params = {}) => apiRequest(`/dashboard/coupons/${buildQueryString(params)}`),
  createCoupon: (data) => apiRequest("/dashboard/coupons/", { method: "POST", body: data }),
  updateCoupon: (id, data) =>
    apiRequest(`/dashboard/coupons/${id}/`, { method: "PATCH", body: data }),

  listReviews: (params = {}) => apiRequest(`/dashboard/reviews/${buildQueryString(params)}`),
  moderateReview: (id, data) =>
    apiRequest(`/dashboard/reviews/${id}/`, { method: "PATCH", body: data }),

  listBanners: () => apiRequest("/dashboard/banners/"),
  createBanner: (formData) => apiRequest("/dashboard/banners/", { method: "POST", body: formData }),
  updateBanner: (id, data) =>
    apiRequest(`/dashboard/banners/${id}/`, { method: "PATCH", body: data }),
  deleteBanner: (id) => apiRequest(`/dashboard/banners/${id}/`, { method: "DELETE" }),

  getSettings: () => apiRequest("/dashboard/settings/"),
  updateSettings: (data) => apiRequest("/dashboard/settings/", { method: "PATCH", body: data }),
};
