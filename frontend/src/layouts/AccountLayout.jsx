import { Heart, MapPin, Package, User } from "lucide-react";
import { NavLink, Outlet, useLocation } from "react-router-dom";

import { PageTransition } from "../components/PageTransition";

const NAV_ITEMS = [
  { to: "/account", label: "Profile & Security", icon: User, end: true },
  { to: "/account/orders", label: "Orders", icon: Package, end: false },
  { to: "/account/wishlist", label: "Wishlist", icon: Heart, end: false },
  { to: "/account/addresses", label: "Addresses", icon: MapPin, end: false },
];

export function AccountLayout() {
  const location = useLocation();
  return (
    <div className="grid grid-cols-1 content-start gap-6 lg:grid-cols-[240px_1fr]">
      <aside className="min-w-0 space-y-1">
        <h1 className="mb-3 px-3 text-xs font-semibold uppercase tracking-wider text-ink-subtle">
          Account
        </h1>
        <nav className="flex flex-row gap-1 overflow-x-auto lg:flex-col" aria-label="Account menu">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `inline-flex items-center gap-2.5 whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? "bg-accent-soft text-accent"
                      : "text-ink-muted hover:bg-surface-muted hover:text-ink"
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </aside>

      <div className="min-w-0">
        <PageTransition key={location.pathname}>
          <Outlet />
        </PageTransition>
      </div>
    </div>
  );
}
