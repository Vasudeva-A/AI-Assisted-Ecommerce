import { ShoppingBag } from "lucide-react";
import { Link, Outlet, useLocation } from "react-router-dom";

import { PageTransition } from "../components/PageTransition";
import { ThemeToggle } from "../components/ThemeToggle";

export function AuthLayout() {
  const location = useLocation();

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink">
      <header className="mx-auto flex w-full max-w-5xl items-center justify-between px-4 py-5 sm:px-6">
        <Link
          to="/"
          aria-label="Kora Market home"
          className="inline-flex min-h-9 items-center gap-2 rounded-lg text-base font-semibold tracking-tight"
        >
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-accent text-accent-ink">
            <ShoppingBag className="h-4 w-4" aria-hidden="true" />
          </span>
          <span>Kora Market</span>
        </Link>
        <div className="flex items-center gap-2">
          <Link
            to="/products"
            className="inline-flex min-h-9 items-center rounded-lg px-3 text-sm font-medium text-ink-muted hover:bg-surface-muted hover:text-ink"
          >
            Shop
          </Link>
          <ThemeToggle />
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 pb-12 pt-4">
        <div className="w-full max-w-md">
          <PageTransition key={location.pathname}>
            <Outlet />
          </PageTransition>
        </div>
      </main>
    </div>
  );
}
