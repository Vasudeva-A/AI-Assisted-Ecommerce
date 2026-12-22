import {
  ArrowLeft,
  ClipboardList,
  FolderTree,
  Image,
  LayoutDashboard,
  MessageSquare,
  Package,
  RotateCcw,
  Settings,
  ShoppingBag,
  Tag,
  Users,
} from "lucide-react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";

import { PageTransition } from "../components/PageTransition";
import { ThemeToggle } from "../components/ThemeToggle";
import { useAuth } from "../hooks/useAuth";

const NAV_ITEMS = [
  { to: "/admin", label: "Overview", icon: LayoutDashboard, end: true, adminOnly: false },
  { to: "/admin/products", label: "Products", icon: Package, end: false, adminOnly: false },
  {
    to: "/admin/categories",
    label: "Categories & Brands",
    icon: FolderTree,
    end: false,
    adminOnly: false,
  },
  { to: "/admin/orders", label: "Orders", icon: ShoppingBag, end: false, adminOnly: false },
  { to: "/admin/returns", label: "Returns", icon: RotateCcw, end: false, adminOnly: false },
  { to: "/admin/reviews", label: "Reviews", icon: MessageSquare, end: false, adminOnly: false },
  { to: "/admin/users", label: "Users & Roles", icon: Users, end: false, adminOnly: true },
  { to: "/admin/coupons", label: "Coupons", icon: Tag, end: false, adminOnly: true },
  { to: "/admin/banners", label: "Banners", icon: Image, end: false, adminOnly: true },
  { to: "/admin/settings", label: "Site Settings", icon: Settings, end: false, adminOnly: true },
  {
    to: "/admin/audit-logs",
    label: "Audit Logs",
    icon: ClipboardList,
    end: false,
    adminOnly: true,
  },
];

export function AdminLayout() {
  const { user } = useAuth();
  const location = useLocation();
  const isAdmin = user?.role === "admin";
  const visibleItems = NAV_ITEMS.filter((item) => !item.adminOnly || isAdmin);

  return (
    <div className="flex min-h-screen flex-col overflow-x-clip bg-canvas text-ink">
      <header className="sticky top-0 z-30 border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <Link
              to="/admin"
              className="text-sm font-semibold tracking-tight text-ink sm:text-base"
            >
              Kora Market Admin
            </Link>
            <span className="hidden rounded-full bg-accent-soft px-2 py-0.5 text-xs font-medium text-accent sm:inline">
              {user?.role}
            </span>
          </div>
          <div className="flex items-center gap-2">
            <ThemeToggle />
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-xs font-medium text-ink-muted hover:bg-surface-muted hover:text-ink"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              <span>Storefront</span>
            </Link>
          </div>
        </div>
      </header>

      <div className="mx-auto grid w-full max-w-7xl flex-1 grid-cols-1 content-start gap-6 px-4 py-6 sm:px-6 lg:grid-cols-[220px_1fr] lg:content-stretch">
        <aside className="min-w-0">
          <nav
            className="flex flex-row gap-1 overflow-x-auto pb-1 lg:flex-col lg:pb-0"
            aria-label="Admin menu"
          >
            {visibleItems.map((item) => {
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

        <main className="min-w-0 pb-6">
          <PageTransition key={location.pathname}>
            <Outlet />
          </PageTransition>
        </main>
      </div>
    </div>
  );
}
