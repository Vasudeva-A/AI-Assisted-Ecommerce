import { motion } from "framer-motion";
import { ArrowRight, Package } from "lucide-react";
import { Link } from "react-router-dom";

import { formatPrice } from "../../utils/format";
import { Badge } from "../Badge";

export function ProductCard({ product, index = 0 }) {
  const minPrice = Number(product.min_price ?? product.base_price);
  const maxPrice = Number(product.max_price ?? product.base_price);
  const priceLabel =
    maxPrice > minPrice
      ? `${formatPrice(minPrice)} - ${formatPrice(maxPrice)}`
      : formatPrice(minPrice);

  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25, delay: Math.min(index * 0.03, 0.2) }}
    >
      <Link
        to={`/products/${product.slug}`}
        aria-label={`${product.name}, ${priceLabel}`}
        className="group flex h-full flex-col overflow-hidden rounded-2xl border border-line bg-surface transition-all hover:border-accent/55 hover:shadow-lg"
      >
        <div className="relative aspect-[4/5] w-full overflow-hidden bg-surface-muted">
          {product.primary_image_url ? (
            <img
              src={product.primary_image_url}
              alt={product.name}
              loading="lazy"
              decoding="async"
              className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.04] dark:brightness-90"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center text-ink-subtle">
              <Package className="h-8 w-8" />
            </div>
          )}
          <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
            {!product.in_stock && <Badge tone="danger">Out of stock</Badge>}
            {product.in_stock && product.is_featured && (
              <span className="inline-flex items-center rounded-full bg-[#c6f758] px-2.5 py-0.5 text-[11px] font-bold text-[#081511] shadow-xs">
                Featured
              </span>
            )}
          </div>
        </div>

        <div className="flex flex-1 flex-col gap-1.5 p-4">
          <div className="flex items-center justify-between gap-2 text-xs text-ink-subtle">
            <span className="truncate">{product.brand_name || product.category_name}</span>
            {product.active_variant_count > 1 && (
              <span className="shrink-0">{product.active_variant_count} options</span>
            )}
          </div>
          <h3 className="line-clamp-2 text-sm font-semibold text-ink transition-colors group-hover:text-accent">
            {product.name}
          </h3>
          <div className="mt-auto flex items-center justify-between gap-2 pt-2">
            <p className="text-sm font-bold text-ink">{priceLabel}</p>
            <span className="inline-flex h-7 w-7 items-center justify-center rounded-full border border-line text-ink-muted transition-colors group-hover:border-accent group-hover:bg-accent group-hover:text-accent-ink">
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </span>
          </div>
        </div>
      </Link>
    </motion.div>
  );
}
