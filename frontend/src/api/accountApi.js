import { apiRequest } from "./client";

export const accountApi = {
  getProfile: () => apiRequest("/account/profile/"),
  updateProfile: (data) => apiRequest("/account/profile/", { method: "PATCH", body: data }),
  deactivateAccount: (data) => apiRequest("/account/deactivate/", { method: "POST", body: data }),
  listAddresses: () => apiRequest("/account/addresses/"),
  createAddress: (data) => apiRequest("/account/addresses/", { method: "POST", body: data }),
  updateAddress: (id, data) =>
    apiRequest(`/account/addresses/${id}/`, { method: "PATCH", body: data }),
  deleteAddress: (id) => apiRequest(`/account/addresses/${id}/`, { method: "DELETE" }),
  setDefaultAddress: (id) =>
    apiRequest(`/account/addresses/${id}/set-default/`, { method: "POST" }),
};
