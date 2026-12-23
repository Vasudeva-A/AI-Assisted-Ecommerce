import { motion } from "framer-motion";
import { ArrowRight, Leaf, Lock, PackageOpen, Play, ShieldCheck, Truck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { catalogApi } from "../api/catalogApi";
import heroImage from "../assets/kinetix-hero.jpg";
import spotlightImage from "../assets/kinetix-spotlight.jpg";
import { Alert } from "../components/Alert";
import { EmptyState } from "../components/EmptyState";
import { ProductGridSkeleton, Skeleton } from "../components/Skeleton";
import { ProductCard } from "../components/catalog/ProductCard";
import { formatPrice } from "../utils/format";

export function HomePage() {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    catalogApi
      .getHome()
      .then((res) => {
        if (active) setData(res);
      })
      .catch((err) => {
        if (active) setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const site = data?.site_settings;
  const freeShippingText = site?.free_shipping_threshold
    ? `Over ${formatPrice(site.free_shipping_threshold)}`
    : "Fast Dispatch";
  const returnText = site?.return_window_days ? `${site.return_window_days}-Day Easy` : "Easy";

  const trustItems = [
    { icon: Leaf, title: "Premium", subtitle: "Quality" },
    { icon: ShieldCheck, title: returnText, subtitle: "Returns" },
    { icon: Truck, title: "Free Shipping", subtitle: freeShippingText },
    { icon: Lock, title: "Secure", subtitle: "Payments" },
  ];

  return (
    <div className="space-y-14">
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.32 }}
        className="kinetix-hero-surface relative overflow-hidden rounded-[2rem] border border-line/80 shadow-2xl"
      >
        <div className="grid items-center gap-8 px-6 py-10 sm:px-10 sm:py-12 lg:grid-cols-[1.08fr_0.92fr] lg:px-14 lg:py-10">
          <div className="relative z-10 space-y-6">
            <div className="flex items-center gap-3">
              <span className="text-xs font-semibold uppercase tracking-[0.22em] text-[#c6f758]">
                Next-Gen Essentials
              </span>
              <span className="h-px w-14 bg-[#c6f758]/40" aria-hidden="true" />
            </div>

            <h1 className="text-4xl font-extrabold leading-[1.03] tracking-tight text-[#f5f8f2] sm:text-6xl">
              Power Up
              <br />
              Your{" "}
              <span className="relative inline-block font-script text-[1.26em] font-bold leading-none text-[#c6f758]">
                World.
                <svg
                  viewBox="0 0 180 14"
                  fill="none"
                  aria-hidden="true"
                  className="absolute -bottom-1 left-0 w-full"
                >
                  <path
                    d="M3 10.5C45 4 128 2.5 177 7"
                    stroke="#c6f758"
                    strokeWidth="4"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
            </h1>

            <p className="max-w-md text-sm leading-relaxed text-[#b2c4bb] sm:text-base">
              Smart. Sleek. Reliable. Curated essentials with live stock visibility and instant AI
              shopping guidance.
            </p>

            <div className="flex flex-wrap items-center gap-4 pt-1">
              <Link
                to="/products"
                className="inline-flex min-h-12 items-center gap-2.5 rounded-full bg-[#c6f758] px-7 text-xs font-bold uppercase tracking-wider text-[#081511] shadow-lg transition-all hover:bg-[#d3fb78]"
              >
                <span>Shop Now</span>
                <ArrowRight className="h-4 w-4" />
              </Link>

              <Link
                to="/products?sort=featured"
                className="group inline-flex min-h-12 items-center gap-3 rounded-full pr-3 text-left transition-opacity hover:opacity-90"
              >
                <span className="inline-flex h-11 w-11 items-center justify-center rounded-full bg-[#f4f7f1] text-[#081511] transition-transform group-hover:scale-105">
                  <Play className="ml-0.5 h-4 w-4 fill-current" />
                </span>
                <span className="leading-tight">
                  <span className="block text-sm font-semibold text-[#f4f7f1]">Explore Picks</span>
                  <span className="block text-xs text-[#9cb2a7]">Featured collection</span>
                </span>
              </Link>
            </div>

            <div className="grid grid-cols-2 gap-x-4 gap-y-3 border-t border-white/10 pt-6 sm:grid-cols-4">
              {trustItems.map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.title} className="flex items-center gap-2.5">
                    <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full border border-[#c6f758]/30 bg-white/5 text-[#c6f758]">
                      <Icon className="h-4 w-4" aria-hidden="true" />
                    </span>
                    <div className="leading-tight">
                      <p className="text-xs font-semibold text-[#f2f6ef]">{item.title}</p>
                      <p className="text-[11px] text-[#9ab0a5]">{item.subtitle}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="relative mx-auto w-full max-w-md lg:max-w-none">
            <div className="kinetix-spotlight-ring overflow-hidden rounded-[1.75rem] border border-[#c6f758]/20 bg-[#091813]">
              <img
                src={heroImage}
                alt="Matte black and bronze wireless headphones on an emerald pedestal"
                className="aspect-square w-full object-cover"
              />
            </div>
          </div>
        </div>
      </motion.section>

      {error && <Alert variant="danger">{error}</Alert>}

      {!loading && data?.banners?.length > 0 && (
        <section className="grid gap-4 md:grid-cols-2">
          {data.banners.map((banner) => {
            const isExternal = /^https?:\/\//i.test(banner.link_url || "");
            const cardBody = (
              <div className="group relative overflow-hidden rounded-3xl border border-line bg-surface">
                <img
                  src={banner.image_url}
                  alt={banner.title}
                  loading="lazy"
                  decoding="async"
                  className="h-52 w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                />
                <div className="absolute inset-0 flex flex-col justify-end bg-gradient-to-t from-[#081511]/90 via-[#081511]/35 to-transparent p-6 text-[#f5f8f2]">
                  <h2 className="text-lg font-semibold">{banner.title}</h2>
                  {banner.subtitle && <p className="text-sm text-[#c4d5cc]">{banner.subtitle}</p>}
                </div>
              </div>
            );
            if (!banner.link_url) return <div key={banner.id}>{cardBody}</div>;
            return isExternal ? (
              <a key={banner.id} href={banner.link_url} rel="noopener noreferrer" className="block">
                {cardBody}
              </a>
            ) : (
              <Link key={banner.id} to={banner.link_url} className="block">
                {cardBody}
              </Link>
            );
          })}
        </section>
      )}

      <section className="space-y-5">
        <div className="flex items-center gap-4">
          <h2 className="shrink-0 text-xl font-bold tracking-tight text-ink sm:text-2xl">
            Shop By Category
          </h2>
          <span className="hidden h-px flex-1 bg-line sm:block" aria-hidden="true" />
          <Link
            to="/products"
            className="ml-auto inline-flex min-h-9 shrink-0 items-center gap-2 text-xs font-semibold text-ink-muted transition-colors hover:text-ink sm:text-sm"
          >
            <span>View All Categories</span>
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-accent text-accent-ink">
              <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </Link>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="aspect-[4/5] w-full rounded-2xl" />
            ))}
          </div>
        ) : (
          <div
            className={`grid grid-cols-2 gap-4 sm:grid-cols-2 ${
              (data?.categories || []).length >= 5 ? "lg:grid-cols-5" : "lg:grid-cols-4"
            }`}
          >
            {(data?.categories || []).slice(0, 5).map((category) => (
              <Link
                key={category.id}
                to={`/products?category=${encodeURIComponent(category.slug)}`}
                className="group relative flex aspect-[4/5] flex-col justify-end overflow-hidden rounded-2xl border border-line bg-[#0e221b] transition-all hover:border-accent/50"
              >
                {category.image_url && (
                  <img
                    src={category.image_url}
                    alt={category.name}
                    loading="lazy"
                    decoding="async"
                    className="absolute inset-0 h-full w-full object-cover transition-transform duration-300 group-hover:scale-105 dark:brightness-85"
                  />
                )}
                <div className="relative bg-gradient-to-t from-[#081511]/95 via-[#081511]/70 to-transparent p-4 pt-12">
                  <h3 className="text-sm font-bold text-[#f4f7f1]">{category.name}</h3>
                  <p className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-[#c6f758]">
                    <span>Shop Now</span>
                    <ArrowRight className="h-3 w-3 transition-transform group-hover:translate-x-0.5" />
                  </p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="kinetix-spotlight-surface overflow-hidden rounded-[2rem] border border-line/80 shadow-xl">
        <div className="grid items-center gap-8 p-6 sm:p-10 lg:grid-cols-[0.88fr_1.12fr] lg:px-14">
          <div className="mx-auto w-full max-w-sm lg:max-w-md">
            <div className="kinetix-spotlight-ring overflow-hidden rounded-[1.5rem] border border-[#c6f758]/20 bg-[#091813]">
              <img
                src={spotlightImage}
                alt="Minimalist white wireless earbuds in charging case on emerald pedestal"
                loading="lazy"
                decoding="async"
                className="aspect-square w-full object-cover"
              />
            </div>
          </div>

          <div className="space-y-5">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#c6f758]">
              New Arrival
            </p>
            <h2 className="text-3xl font-extrabold leading-[1.08] tracking-tight text-[#f5f8f2] sm:text-5xl">
              Small Size.
              <br />
              Big{" "}
              <span className="font-script text-[1.24em] font-bold text-[#c6f758]">
                Performance.
              </span>
            </h2>
            <p className="max-w-md text-sm leading-relaxed text-[#b2c4bb] sm:text-base">
              Discover our latest arrivals crafted for clean silhouettes, daily durability, and
              seamless style.
            </p>
            <div className="pt-1">
              <Link
                to="/products?sort=newest"
                className="inline-flex min-h-11 items-center gap-2.5 rounded-full bg-[#c6f758] px-7 text-xs font-bold uppercase tracking-wider text-[#081511] transition-colors hover:bg-[#d3fb78]"
              >
                <span>Shop Now</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            </div>
          </div>
        </div>
      </section>

      <section className="space-y-5">
        <div className="flex items-center gap-4">
          <h2 className="shrink-0 text-xl font-bold tracking-tight text-ink sm:text-2xl">
            Featured Products
          </h2>
          <span className="hidden h-px flex-1 bg-line sm:block" aria-hidden="true" />
          <Link
            to="/products?sort=featured"
            className="ml-auto inline-flex min-h-9 shrink-0 items-center gap-2 text-xs font-semibold text-ink-muted transition-colors hover:text-ink sm:text-sm"
          >
            <span>Browse Featured</span>
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-accent text-accent-ink">
              <ArrowRight className="h-3.5 w-3.5" />
            </span>
          </Link>
        </div>

        {loading ? (
          <ProductGridSkeleton count={4} />
        ) : data?.featured_products?.length ? (
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {data.featured_products.map((product, index) => (
              <ProductCard key={product.id} product={product} index={index} />
            ))}
          </div>
        ) : (
          <EmptyState
            icon={PackageOpen}
            title="No featured products yet"
            description="Run the catalog seed command to populate sample products."
          />
        )}
      </section>

      {!loading && data?.newest_products?.length > 0 && (
        <section className="space-y-5">
          <div className="flex items-center gap-4">
            <h2 className="shrink-0 text-xl font-bold tracking-tight text-ink sm:text-2xl">
              Fresh Drops
            </h2>
            <span className="hidden h-px flex-1 bg-line sm:block" aria-hidden="true" />
            <Link
              to="/products?sort=newest"
              className="ml-auto inline-flex min-h-9 shrink-0 items-center gap-2 text-xs font-semibold text-ink-muted transition-colors hover:text-ink sm:text-sm"
            >
              <span>See Latest</span>
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-accent text-accent-ink">
                <ArrowRight className="h-3.5 w-3.5" />
              </span>
            </Link>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {data.newest_products.map((product, index) => (
              <ProductCard key={product.id} product={product} index={index} />
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
