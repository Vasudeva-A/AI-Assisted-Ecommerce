import { motion } from "framer-motion";
import { ArrowRight, PackageOpen } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { catalogApi } from "../api/catalogApi";
import { Alert } from "../components/Alert";
import { EmptyState } from "../components/EmptyState";
import { ProductGridSkeleton, Skeleton } from "../components/Skeleton";
import { ProductCard } from "../components/catalog/ProductCard";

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

  return (
    <div className="space-y-12">
      <motion.section
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="rounded-3xl border border-line bg-surface p-8 sm:p-12"
      >
        <div className="max-w-2xl space-y-5">
          <p className="text-xs font-semibold uppercase tracking-widest text-accent">
            Seasonal Edit
          </p>
          <h1 className="text-3xl font-semibold tracking-tight text-ink sm:text-5xl">
            Thoughtful staples for daily wear and calm spaces.
          </h1>
          <p className="text-base leading-relaxed text-ink-muted">
            Explore natural-fiber apparel, durable carry goods, and studio ceramics with live stock
            visibility and transparent pricing.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <Link
              to="/products"
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-accent px-5 py-2.5 text-sm font-medium text-accent-ink transition-colors hover:bg-accent-hover"
            >
              <span>Shop catalog</span>
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to="/products?sort=featured"
              className="inline-flex items-center gap-2 rounded-lg border border-line-strong bg-surface px-5 py-2.5 text-sm font-medium text-ink transition-colors hover:bg-surface-muted"
            >
              Featured picks
            </Link>
          </div>
        </div>
      </motion.section>

      {error && <Alert variant="danger">{error}</Alert>}

      {!loading && data?.banners?.length > 0 && (
        <section className="grid gap-4 md:grid-cols-2">
          {data.banners.map((banner) => {
            const isExternal = /^https?:\/\//i.test(banner.link_url || "");
            const cardBody = (
              <div className="group relative overflow-hidden rounded-2xl border border-line bg-surface">
                <img
                  src={banner.image_url}
                  alt={banner.title}
                  loading="lazy"
                  className="h-52 w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                />
                <div className="absolute inset-0 flex flex-col justify-end bg-gradient-to-t from-black/70 via-black/20 to-transparent p-5 text-white">
                  <h2 className="text-lg font-semibold">{banner.title}</h2>
                  {banner.subtitle && <p className="text-sm text-white/85">{banner.subtitle}</p>}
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
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold tracking-tight text-ink">Shop by category</h2>
            <p className="text-sm text-ink-muted">Curated departments across the store.</p>
          </div>
          <Link
            to="/products"
            className="inline-flex min-h-9 items-center text-sm font-medium text-accent hover:underline"
          >
            View all
          </Link>
        </div>

        {loading ? (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, index) => (
              <Skeleton key={index} className="aspect-[4/3] w-full rounded-2xl" />
            ))}
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {(data?.categories || []).map((category) => (
              <Link
                key={category.id}
                to={`/products?category=${encodeURIComponent(category.slug)}`}
                className="group overflow-hidden rounded-2xl border border-line bg-surface transition-all hover:border-line-strong hover:shadow-sm"
              >
                <div className="aspect-[4/3] w-full overflow-hidden bg-surface-muted">
                  {category.image_url && (
                    <img
                      src={category.image_url}
                      alt={category.name}
                      loading="lazy"
                      decoding="async"
                      className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03] dark:brightness-90"
                    />
                  )}
                </div>
                <div className="p-3.5">
                  <h3 className="text-sm font-semibold text-ink group-hover:text-accent">
                    {category.name}
                  </h3>
                  <p className="text-xs text-ink-subtle">{category.product_count} products</p>
                </div>
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-5">
        <div className="flex items-end justify-between gap-4">
          <div>
            <h2 className="text-xl font-semibold tracking-tight text-ink">Featured products</h2>
            <p className="text-sm text-ink-muted">Standout pieces selected from the collection.</p>
          </div>
          <Link
            to="/products?sort=featured"
            className="inline-flex min-h-9 items-center text-sm font-medium text-accent hover:underline"
          >
            Browse featured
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
          <div className="flex items-end justify-between gap-4">
            <div>
              <h2 className="text-xl font-semibold tracking-tight text-ink">New arrivals</h2>
              <p className="text-sm text-ink-muted">Fresh additions across every category.</p>
            </div>
            <Link
              to="/products?sort=newest"
              className="inline-flex min-h-9 items-center text-sm font-medium text-accent hover:underline"
            >
              See latest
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
