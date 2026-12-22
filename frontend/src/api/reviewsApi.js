import { buildQueryString } from "../utils/format";
import { apiRequest } from "./client";

export const reviewsApi = {
  listForProduct: (slug, page = 1) =>
    apiRequest(
      `/catalog/products/${encodeURIComponent(slug)}/reviews/${buildQueryString({ page })}`
    ),
  create: (slug, data) =>
    apiRequest(`/catalog/products/${encodeURIComponent(slug)}/reviews/`, {
      method: "POST",
      body: data,
    }),
  update: (reviewId, data) =>
    apiRequest(`/reviews/${reviewId}/`, {
      method: "PATCH",
      body: data,
    }),
  remove: (reviewId) => apiRequest(`/reviews/${reviewId}/`, { method: "DELETE" }),
};
