import { MotionConfig } from "framer-motion";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { ToastContainer } from "./components/ToastContainer";
import { AuthProvider } from "./hooks/useAuth";
import { CartProvider } from "./hooks/useCart";
import { ThemeProvider } from "./hooks/useTheme";
import { ToastProvider } from "./hooks/useToast";
import { AccountLayout } from "./layouts/AccountLayout";
import { AdminLayout } from "./layouts/AdminLayout";
import { AuthLayout } from "./layouts/AuthLayout";
import { StorefrontLayout } from "./layouts/StorefrontLayout";
import { AddressesPage } from "./pages/AddressesPage";
import { AdminAuditLogsPage } from "./pages/admin/AdminAuditLogsPage";
import { AdminBannersPage } from "./pages/admin/AdminBannersPage";
import { AdminCategoriesPage } from "./pages/admin/AdminCategoriesPage";
import { AdminCouponsPage } from "./pages/admin/AdminCouponsPage";
import { AdminOrdersPage } from "./pages/admin/AdminOrdersPage";
import { AdminOverviewPage } from "./pages/admin/AdminOverviewPage";
import { AdminProductsPage } from "./pages/admin/AdminProductsPage";
import { AdminReturnsPage } from "./pages/admin/AdminReturnsPage";
import { AdminReviewsPage } from "./pages/admin/AdminReviewsPage";
import { AdminSettingsPage } from "./pages/admin/AdminSettingsPage";
import { AdminUsersPage } from "./pages/admin/AdminUsersPage";
import { CartPage } from "./pages/CartPage";
import { CheckoutPage } from "./pages/CheckoutPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage } from "./pages/LoginPage";
import { NotFoundPage } from "./pages/NotFoundPage";
import { OrderDetailPage } from "./pages/OrderDetailPage";
import { OrdersPage } from "./pages/OrdersPage";
import { ProductDetailPage } from "./pages/ProductDetailPage";
import { ProductsPage } from "./pages/ProductsPage";
import { ProfilePage } from "./pages/ProfilePage";
import { RegisterPage } from "./pages/RegisterPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { WishlistPage } from "./pages/WishlistPage";
import { AdminRoute } from "./routes/AdminRoute";
import { GuestRoute } from "./routes/GuestRoute";
import { ProtectedRoute } from "./routes/ProtectedRoute";

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <CartProvider>
              <BrowserRouter>
                <Routes>
                  <Route element={<StorefrontLayout />}>
                    <Route index element={<HomePage />} />
                    <Route path="products" element={<ProductsPage />} />
                    <Route path="products/:slug" element={<ProductDetailPage />} />
                    <Route path="cart" element={<CartPage />} />
                    <Route
                      path="checkout"
                      element={
                        <ProtectedRoute>
                          <CheckoutPage />
                        </ProtectedRoute>
                      }
                    />
                    <Route
                      path="account"
                      element={
                        <ProtectedRoute>
                          <AccountLayout />
                        </ProtectedRoute>
                      }
                    >
                      <Route index element={<ProfilePage />} />
                      <Route path="orders" element={<OrdersPage />} />
                      <Route path="orders/:orderNumber" element={<OrderDetailPage />} />
                      <Route path="wishlist" element={<WishlistPage />} />
                      <Route path="addresses" element={<AddressesPage />} />
                    </Route>
                    <Route path="*" element={<NotFoundPage />} />
                  </Route>

                  <Route
                    path="admin"
                    element={
                      <AdminRoute>
                        <AdminLayout />
                      </AdminRoute>
                    }
                  >
                    <Route index element={<AdminOverviewPage />} />
                    <Route path="products" element={<AdminProductsPage />} />
                    <Route path="categories" element={<AdminCategoriesPage />} />
                    <Route path="orders" element={<AdminOrdersPage />} />
                    <Route path="returns" element={<AdminReturnsPage />} />
                    <Route path="reviews" element={<AdminReviewsPage />} />
                    <Route path="users" element={<AdminUsersPage />} />
                    <Route path="coupons" element={<AdminCouponsPage />} />
                    <Route path="banners" element={<AdminBannersPage />} />
                    <Route path="settings" element={<AdminSettingsPage />} />
                    <Route path="audit-logs" element={<AdminAuditLogsPage />} />
                  </Route>

                  <Route element={<AuthLayout />}>
                    <Route
                      path="login"
                      element={
                        <GuestRoute>
                          <LoginPage />
                        </GuestRoute>
                      }
                    />
                    <Route
                      path="register"
                      element={
                        <GuestRoute>
                          <RegisterPage />
                        </GuestRoute>
                      }
                    />
                    <Route path="verify-email" element={<VerifyEmailPage />} />
                    <Route path="forgot-password" element={<ForgotPasswordPage />} />
                    <Route path="reset-password" element={<ResetPasswordPage />} />
                  </Route>
                </Routes>
              </BrowserRouter>
              <ToastContainer />
            </CartProvider>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </MotionConfig>
  );
}
