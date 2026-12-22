import { MotionConfig } from "framer-motion";
import { Suspense, lazy } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { Spinner } from "./components/Spinner";
import { ToastContainer } from "./components/ToastContainer";
import { AuthProvider } from "./hooks/useAuth";
import { CartProvider } from "./hooks/useCart";
import { ThemeProvider } from "./hooks/useTheme";
import { ToastProvider } from "./hooks/useToast";
import { AccountLayout } from "./layouts/AccountLayout";
import { AdminLayout } from "./layouts/AdminLayout";
import { AuthLayout } from "./layouts/AuthLayout";
import { StorefrontLayout } from "./layouts/StorefrontLayout";
import { AdminRoute } from "./routes/AdminRoute";
import { GuestRoute } from "./routes/GuestRoute";
import { ProtectedRoute } from "./routes/ProtectedRoute";

const lazyNamed = (loader, exportName) =>
  lazy(() => loader().then((module) => ({ default: module[exportName] })));

const HomePage = lazyNamed(() => import("./pages/HomePage"), "HomePage");
const ProductsPage = lazyNamed(() => import("./pages/ProductsPage"), "ProductsPage");
const ProductDetailPage = lazyNamed(() => import("./pages/ProductDetailPage"), "ProductDetailPage");
const CartPage = lazyNamed(() => import("./pages/CartPage"), "CartPage");
const CheckoutPage = lazyNamed(() => import("./pages/CheckoutPage"), "CheckoutPage");
const ProfilePage = lazyNamed(() => import("./pages/ProfilePage"), "ProfilePage");
const OrdersPage = lazyNamed(() => import("./pages/OrdersPage"), "OrdersPage");
const OrderDetailPage = lazyNamed(() => import("./pages/OrderDetailPage"), "OrderDetailPage");
const WishlistPage = lazyNamed(() => import("./pages/WishlistPage"), "WishlistPage");
const AddressesPage = lazyNamed(() => import("./pages/AddressesPage"), "AddressesPage");
const NotFoundPage = lazyNamed(() => import("./pages/NotFoundPage"), "NotFoundPage");

const LoginPage = lazyNamed(() => import("./pages/LoginPage"), "LoginPage");
const RegisterPage = lazyNamed(() => import("./pages/RegisterPage"), "RegisterPage");
const VerifyEmailPage = lazyNamed(() => import("./pages/VerifyEmailPage"), "VerifyEmailPage");
const ForgotPasswordPage = lazyNamed(
  () => import("./pages/ForgotPasswordPage"),
  "ForgotPasswordPage"
);
const ResetPasswordPage = lazyNamed(() => import("./pages/ResetPasswordPage"), "ResetPasswordPage");

const AdminOverviewPage = lazyNamed(
  () => import("./pages/admin/AdminOverviewPage"),
  "AdminOverviewPage"
);
const AdminProductsPage = lazyNamed(
  () => import("./pages/admin/AdminProductsPage"),
  "AdminProductsPage"
);
const AdminCategoriesPage = lazyNamed(
  () => import("./pages/admin/AdminCategoriesPage"),
  "AdminCategoriesPage"
);
const AdminOrdersPage = lazyNamed(() => import("./pages/admin/AdminOrdersPage"), "AdminOrdersPage");
const AdminReturnsPage = lazyNamed(
  () => import("./pages/admin/AdminReturnsPage"),
  "AdminReturnsPage"
);
const AdminReviewsPage = lazyNamed(
  () => import("./pages/admin/AdminReviewsPage"),
  "AdminReviewsPage"
);
const AdminUsersPage = lazyNamed(() => import("./pages/admin/AdminUsersPage"), "AdminUsersPage");
const AdminCouponsPage = lazyNamed(
  () => import("./pages/admin/AdminCouponsPage"),
  "AdminCouponsPage"
);
const AdminBannersPage = lazyNamed(
  () => import("./pages/admin/AdminBannersPage"),
  "AdminBannersPage"
);
const AdminSettingsPage = lazyNamed(
  () => import("./pages/admin/AdminSettingsPage"),
  "AdminSettingsPage"
);
const AdminAuditLogsPage = lazyNamed(
  () => import("./pages/admin/AdminAuditLogsPage"),
  "AdminAuditLogsPage"
);

function RouteFallback() {
  return (
    <div className="flex min-h-[40vh] items-center justify-center">
      <Spinner label="Loading page..." />
    </div>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ThemeProvider>
        <ToastProvider>
          <AuthProvider>
            <CartProvider>
              <BrowserRouter>
                <Suspense fallback={<RouteFallback />}>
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
                      <Route
                        path="users"
                        element={
                          <AdminRoute adminOnly>
                            <AdminUsersPage />
                          </AdminRoute>
                        }
                      />
                      <Route
                        path="coupons"
                        element={
                          <AdminRoute adminOnly>
                            <AdminCouponsPage />
                          </AdminRoute>
                        }
                      />
                      <Route
                        path="banners"
                        element={
                          <AdminRoute adminOnly>
                            <AdminBannersPage />
                          </AdminRoute>
                        }
                      />
                      <Route
                        path="settings"
                        element={
                          <AdminRoute adminOnly>
                            <AdminSettingsPage />
                          </AdminRoute>
                        }
                      />
                      <Route
                        path="audit-logs"
                        element={
                          <AdminRoute adminOnly>
                            <AdminAuditLogsPage />
                          </AdminRoute>
                        }
                      />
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
                </Suspense>
              </BrowserRouter>
              <ToastContainer />
            </CartProvider>
          </AuthProvider>
        </ToastProvider>
      </ThemeProvider>
    </MotionConfig>
  );
}
