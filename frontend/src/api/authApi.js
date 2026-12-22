import { apiRequest, getGoogleOAuthUrl } from "./client";

export const authApi = {
  getConfig: () => apiRequest("/auth/config/"),
  register: (data) => apiRequest("/auth/register/", { method: "POST", body: data }),
  login: (data) => apiRequest("/auth/login/", { method: "POST", body: data }),
  logout: () => apiRequest("/auth/logout/", { method: "POST" }),
  verifyEmail: (token) => apiRequest("/auth/verify-email/", { method: "POST", body: { token } }),
  resendVerification: (email) =>
    apiRequest("/auth/resend-verification/", { method: "POST", body: { email } }),
  forgotPassword: (email) =>
    apiRequest("/auth/password/forgot/", { method: "POST", body: { email } }),
  resetPassword: (data) => apiRequest("/auth/password/reset/", { method: "POST", body: data }),
  changePassword: (data) => apiRequest("/auth/password/change/", { method: "POST", body: data }),
  googleStartUrl: getGoogleOAuthUrl,
};
