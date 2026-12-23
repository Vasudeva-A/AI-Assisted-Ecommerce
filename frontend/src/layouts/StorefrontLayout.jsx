import { Heart, Home, LogOut, ShoppingBag, User } from "lucide-react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { Avatar } from "../components/Avatar";
import { PageTransition } from "../components/PageTransition";
import { ThemeToggle } from "../components/ThemeToggle";
import { AgentChatWidget } from "../features/agent/AgentChatWidget";
import { useAuth } from "../hooks/useAuth";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";

function NavPillLink({ to, end = false, children, isActiveOverride }) {
  const location = useLocation();
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) => {
        const active =
          typeof isActiveOverride === "function" ? isActiveOverride(location) : isActive;
        return `inline-flex min-h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3.5 text-sm font-medium transition-colors ${
          active
            ? "bg-pill-active text-pill-active-ink"
            : "text-pill-ink/80 hover:bg-pill-active/10 hover:text-pill-ink"
        }`;
      }}
    >
      {children}
    </NavLink>
  );
}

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

  const isShopExact = (loc) =>
    loc.pathname === "/products" &&
    !loc.search.includes("sort=newest") &&
    !loc.search.includes("sort=featured");

  const isNewArrivals = (loc) => loc.pathname === "/products" && loc.search.includes("sort=newest");

  const isFeatured = (loc) => loc.pathname === "/products" && loc.search.includes("sort=featured");

  return (
    <div className="flex min-h-screen flex-col overflow-x-clip bg-canvas text-ink">
      <header className="sticky top-0 z-30 border-b border-line/60 bg-canvas/90 backdrop-blur-md">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="grid h-16 grid-cols-[auto_1fr_auto] items-center gap-2 md:h-20 md:grid-cols-[1fr_auto_1fr]">
            <div className="hidden md:block" aria-hidden="true" />

            <Link
              to="/"
              aria-label="Kinetix home"
              className="inline-flex min-h-9 items-center justify-center rounded-full px-1 text-lg font-extrabold uppercase tracking-[0.22em] text-ink transition-opacity hover:opacity-85 md:text-xl"
            >
              Kinetix
            </Link>

            <div className="col-start-3 flex items-center justify-end gap-1.5 sm:gap-2">
              <Link
                to="/cart"
                aria-label={cartLabel}
                className="relative mr-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink"
              >
                <ShoppingBag className="h-[18px] w-[18px]" />
                {cart.total_quantity > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 inline-flex min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-bold leading-4 text-accent-ink">
                    {cart.total_quantity > 99 ? "99+" : cart.total_quantity}
                  </span>
                )}
              </Link>

              {user && (
                <Link
                  to="/account/wishlist"
                  aria-label="Wishlist"
                  className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink"
                >
                  <Heart className="h-[18px] w-[18px]" />
                </Link>
              )}

              <ThemeToggle />

              {user ? (
                <>
                  <Link
                    to="/account"
                    aria-label="Account"
                    className="inline-flex h-9 shrink-0 items-center gap-2 rounded-full border border-line px-1 text-sm font-medium transition-colors hover:border-line-strong hover:bg-surface-muted sm:pr-3"
                  >
                    <Avatar src={user.avatar_url} name={user.full_name} size="sm" />
                    <span className="hidden max-w-24 truncate lg:inline">{user.full_name}</span>
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    aria-label="Sign out"
                    className="inline-flex h-9 w-9 shrink-0 cursor-pointer items-center justify-center rounded-full text-ink-muted transition-colors hover:bg-surface-muted hover:text-ink"
                  >
                    <LogOut className="h-[18px] w-[18px]" />
                  </button>
                </>
              ) : (
                <Link
                  to="/login"
                  aria-label="Sign in"
                  className="inline-flex h-9 items-center gap-1.5 rounded-full border border-line-strong px-2.5 text-xs font-medium text-ink transition-colors hover:border-accent hover:text-accent sm:px-3.5"
                >
                  <User className="h-4 w-4" />
                  <span className="hidden sm:inline">Sign in</span>
                </Link>
              )}
            </div>
          </div>

          <div className="flex justify-center pb-3 md:pb-4">
            <nav
              aria-label="Primary navigation"
              className="flex max-w-full items-center gap-1 overflow-x-auto rounded-full border border-line/50 bg-pill p-1 shadow-md [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
            >
              <NavPillLink to="/" end>
                <Home className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Home</span>
              </NavPillLink>
              <NavPillLink to="/products" isActiveOverride={isShopExact}>
                Shop
              </NavPillLink>
              <NavPillLink to="/products?sort=newest" isActiveOverride={isNewArrivals}>
                New Arrivals
              </NavPillLink>
              <NavPillLink to="/products?sort=featured" isActiveOverride={isFeatured}>
                Featured
              </NavPillLink>
              {user && (user.role === "admin" || user.role === "staff") && (
                <NavPillLink to="/admin">Admin</NavPillLink>
              )}
            </nav>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6">
        <PageTransition key={location.pathname}>
          <Outlet />
        </PageTransition>
      </main>

      <footer className="border-t border-line bg-surface/60">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 pb-20 pt-8 text-xs text-ink-subtle sm:flex-row sm:items-center sm:justify-between sm:px-6 sm:pb-8 sm:pr-32">
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-sm font-extrabold uppercase tracking-[0.2em] text-ink">
              Kinetix
            </span>
            <span>Smart essentials curated for everyday motion.</span>
          </div>
          <div className="flex items-center gap-2">
            <Link
              to="/products"
              className="inline-flex min-h-9 items-center rounded-full px-3 hover:text-ink"
            >
              Shop
            </Link>
            <Link
              to="/cart"
              className="inline-flex min-h-9 items-center rounded-full px-3 hover:text-ink"
            >
              Cart
            </Link>
            <Link
              to="/account"
              className="inline-flex min-h-9 items-center rounded-full px-3 hover:text-ink"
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
