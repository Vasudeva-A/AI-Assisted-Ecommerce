import { buildQueryString } from "../utils/format";
import { apiRequest } from "./client";

export const catalogApi = {
  getHome: () => apiRequest("/catalog/home/"),
  getCategories: () => apiRequest("/catalog/categories/"),
  getBrands: () => apiRequest("/catalog/brands/"),
  listProducts: (params = {}) => apiRequest(`/catalog/products/${buildQueryString(params)}`),
  getProduct: (slug) => apiRequest(`/catalog/products/${encodeURIComponent(slug)}/`),
};
