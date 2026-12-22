import { Heart, LogOut, ShoppingBag, ShoppingCart, User } from "lucide-react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { Avatar } from "../components/Avatar";
import { Button } from "../components/Button";
import { PageTransition } from "../components/PageTransition";
import { ThemeToggle } from "../components/ThemeToggle";
import { AgentChatWidget } from "../features/agent/AgentChatWidget";
import { useAuth } from "../hooks/useAuth";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";

export function StorefrontLayout() {
  const { user, logout } = useAuth();
  const { cart } = useCart();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();

  const handleLogout = async () => {
    await logout();
    showToast("Signed out.", "info");
    navigate("/");
  };

  const cartLabel =
    cart.total_quantity === 1 ? "Cart (1 item)" : `Cart (${cart.total_quantity} items)`;

  return (
    <div className="flex min-h-screen flex-col overflow-x-clip bg-canvas text-ink">
      <header className="sticky top-0 z-30 border-b border-line bg-surface/95 backdrop-blur-xs">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-2 px-3 sm:gap-4 sm:px-6">
          <Link
            to="/"
            aria-label="Kora Market home"
            className="inline-flex min-h-9 shrink-0 items-center gap-2 whitespace-nowrap rounded-lg pr-1 text-sm font-semibold tracking-tight sm:text-base"
          >
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent text-accent-ink">
              <ShoppingBag className="h-4 w-4" aria-hidden="true" />
            </span>
            <span className="hidden min-[390px]:inline">Kora Market</span>
          </Link>

          <nav
            className="flex min-w-0 items-center gap-1.5 sm:gap-2"
            aria-label="Primary navigation"
          >
            <Link
              to="/products"
              className="inline-flex min-h-9 items-center whitespace-nowrap rounded-lg px-2.5 text-sm font-medium text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink sm:px-3"
            >
              Shop
            </Link>

            {user && (user.role === "admin" || user.role === "staff") && (
              <Link
                to="/admin"
                className="inline-flex min-h-9 items-center whitespace-nowrap rounded-lg px-2.5 text-sm font-medium text-accent transition-colors hover:bg-accent-soft sm:px-3"
              >
                Admin
              </Link>
            )}
            {user && (
              <Link
                to="/account/wishlist"
                aria-label="Wishlist"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink"
              >
                <Heart className="h-4 w-4" />
              </Link>
            )}

            <Link
              to="/cart"
              aria-label={cartLabel}
              className="relative mr-1 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink"
            >
              <ShoppingCart className="h-4 w-4" />
              {cart.total_quantity > 0 && (
                <span className="absolute -right-1 -top-1 inline-flex min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold leading-4 text-accent-ink">
                  {cart.total_quantity > 99 ? "99+" : cart.total_quantity}
                </span>
              )}
            </Link>

            <ThemeToggle />

            {user ? (
              <>
                <Link
                  to="/account"
                  className="inline-flex min-h-9 shrink-0 items-center gap-2 rounded-lg border border-line px-1.5 py-1 text-sm font-medium transition-colors hover:bg-surface-muted sm:px-2.5"
                >
                  <Avatar src={user.avatar_url} name={user.full_name} size="sm" />
                  <span className="hidden max-w-28 truncate sm:inline">{user.full_name}</span>
                </Link>
                <Button variant="ghost" size="sm" onClick={handleLogout} aria-label="Sign out">
                  <LogOut className="h-4 w-4" />
                  <span className="hidden sm:inline">Sign out</span>
                </Button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="inline-flex min-h-9 items-center whitespace-nowrap rounded-lg px-2 text-sm font-medium text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink sm:px-3"
                >
                  Sign in
                </Link>
                <Link
                  to="/register"
                  className="inline-flex min-h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg bg-accent px-2.5 text-sm font-medium text-accent-ink transition-colors hover:bg-accent-hover sm:px-3.5"
                >
                  <User className="h-4 w-4" />
                  <span className="hidden sm:inline">Create account</span>
                  <span className="sm:hidden">Join</span>
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6">
        <PageTransition key={location.pathname}>
          <Outlet />
        </PageTransition>
      </main>

      <footer className="border-t border-line bg-surface">
        <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 pb-20 pt-6 text-xs text-ink-subtle sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:pb-6 sm:pr-32">
          <span>Kora Market. Built with React, Django, and SQLite.</span>
          <div className="flex items-center gap-2">
            <Link
              to="/products"
              className="inline-flex min-h-9 items-center rounded-md px-2 hover:text-ink"
            >
              Shop
            </Link>
            <Link
              to="/cart"
              className="inline-flex min-h-9 items-center rounded-md px-2 hover:text-ink"
            >
              Cart
            </Link>
            <Link
              to="/account"
              className="inline-flex min-h-9 items-center rounded-md px-2 hover:text-ink"
            >
              Account
            </Link>
          </div>
        </div>
      </footer>

      <AgentChatWidget />
    </div>
  );
}
