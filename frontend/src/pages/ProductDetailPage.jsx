import { motion } from "framer-motion";
import { ArrowLeft, CheckCircle2, Heart, Package, ShoppingBag } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { catalogApi } from "../api/catalogApi";
import { Alert } from "../components/Alert";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Skeleton } from "../components/Skeleton";
import { ProductCard } from "../components/catalog/ProductCard";
import { ProductReviewsSection } from "../features/reviews/ProductReviewsSection";
import { useAuth } from "../hooks/useAuth";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";
import { formatPrice } from "../utils/format";

export function ProductDetailPage() {
  const { slug } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { addItem, wishlistIds, toggleWishlist } = useCart();
  const { showToast } = useToast();
  const [product, setProduct] = useState(null);
  const [related, setRelated] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedVariantId, setSelectedVariantId] = useState(null);
  const [selectedImageIdx, setSelectedImageIdx] = useState(0);
  const [quantity, setQuantity] = useState(1);
  const [adding, setAdding] = useState(false);
  const [togglingWish, setTogglingWish] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    setSelectedImageIdx(0);
    catalogApi
      .getProduct(slug)
      .then((res) => {
        if (!active) return;
        setProduct(res.product);
        setRelated(res.related_products || []);
        const firstInStock = res.product.variants.find((v) => v.in_stock);
        setSelectedVariantId((firstInStock || res.product.variants[0])?.id || null);
      })
      .catch((err) => {
        if (!active) return;
        setProduct(null);
        setError(err.status === 404 ? "This product is unavailable." : err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [slug]);

  const selectedVariant = useMemo(
    () => product?.variants.find((variant) => variant.id === selectedVariantId) || null,
    [product, selectedVariantId]
  );

  const colors = useMemo(
    () => [...new Set((product?.variants || []).map((v) => v.color).filter(Boolean))],
    [product]
  );

  const sizes = useMemo(
    () => [...new Set((product?.variants || []).map((v) => v.size).filter(Boolean))],
    [product]
  );

  const handleSelectColor = (color) => {
    const match =
      product.variants.find((v) => v.color === color && v.size === selectedVariant?.size) ||
      product.variants.find((v) => v.color === color);
    if (match) setSelectedVariantId(match.id);
  };

  const handleSelectSize = (size) => {
    const match =
      product.variants.find((v) => v.size === size && v.color === selectedVariant?.color) ||
      product.variants.find((v) => v.size === size);
    if (match) setSelectedVariantId(match.id);
  };

  const isWishlisted = product ? wishlistIds.has(product.id) : false;

  const handleAddToCart = async () => {
    if (!selectedVariant || !selectedVariant.in_stock) return;
    setAdding(true);
    try {
      await addItem(selectedVariant.id, quantity);
      showToast("Added to cart.", "success");
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setAdding(false);
    }
  };

  const handleToggleWishlist = async () => {
    if (!user) {
      showToast("Please sign in to save items to your wishlist.", "info");
      navigate("/login");
      return;
    }
    setTogglingWish(true);
    try {
      const saved = await toggleWishlist(product.id);
      showToast(saved ? "Saved to wishlist." : "Removed from wishlist.", "info");
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setTogglingWish(false);
    }
  };

  if (loading) {
    return (
      <div className="grid gap-8 lg:grid-cols-2">
        <Skeleton className="aspect-[4/5] w-full rounded-3xl" />
        <div className="space-y-4 py-4">
          <Skeleton className="h-4 w-32" />
          <Skeleton className="h-8 w-3/4" />
          <Skeleton className="h-7 w-40" />
          <Skeleton className="h-24 w-full" />
        </div>
      </div>
    );
  }

  if (error || !product) {
    return (
      <Card className="mx-auto max-w-md space-y-4 py-12 text-center">
        <Alert variant="danger">{error || "Product not found."}</Alert>
        <Link to="/products" className="inline-flex items-center gap-2 text-sm text-accent">
          <ArrowLeft className="h-4 w-4" />
          <span>Back to catalog</span>
        </Link>
      </Card>
    );
  }

  const images = product.images || [];
  const activeImage = images[selectedImageIdx] || null;
  const price = selectedVariant ? Number(selectedVariant.price) : Number(product.base_price);
  const mrp = selectedVariant?.mrp ? Number(selectedVariant.mrp) : null;
  const discountPercent = mrp && mrp > price ? Math.round(((mrp - price) / mrp) * 100) : null;

  return (
    <div className="space-y-12">
      <nav
        aria-label="Breadcrumb"
        className="flex flex-wrap items-center gap-2 text-xs text-ink-subtle"
      >
        <Link to="/products" className="hover:text-ink">
          Catalog
        </Link>
        <span>/</span>
        <Link
          to={`/products?category=${encodeURIComponent(product.category.slug)}`}
          className="hover:text-ink"
        >
          {product.category.name}
        </Link>
        <span>/</span>
        <span className="text-ink">{product.name}</span>
      </nav>

      <motion.div
        initial={{ opacity: 0, y: 10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.25 }}
        className="grid gap-8 lg:grid-cols-2"
      >
        <div className="space-y-3">
          <div className="aspect-[4/5] w-full overflow-hidden rounded-3xl border border-line bg-surface-muted">
            {activeImage ? (
              <img
                src={activeImage.url}
                alt={activeImage.alt_text || product.name}
                decoding="async"
                className="h-full w-full object-cover dark:brightness-90"
              />
            ) : (
              <div className="flex h-full w-full items-center justify-center text-ink-subtle">
                <Package className="h-12 w-12" />
              </div>
            )}
          </div>

          {images.length > 1 && (
            <div className="flex gap-3 overflow-x-auto pb-1">
              {images.map((image, idx) => (
                <button
                  key={image.id}
                  type="button"
                  onClick={() => setSelectedImageIdx(idx)}
                  className={`h-20 w-16 shrink-0 overflow-hidden rounded-xl border transition-colors cursor-pointer ${
                    idx === selectedImageIdx ? "border-accent ring-1 ring-accent" : "border-line"
                  }`}
                >
                  <img
                    src={image.url}
                    alt={image.alt_text || `${product.name} thumbnail ${idx + 1}`}
                    loading="lazy"
                    decoding="async"
                    className="h-full w-full object-cover dark:brightness-90"
                  />
                </button>
              ))}
            </div>
          )}
        </div>

        <div className="space-y-6">
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2 text-xs font-medium uppercase tracking-wider text-ink-subtle">
              {product.brand && <span>{product.brand.name}</span>}
              {product.brand && <span>-</span>}
              <span>{product.category.name}</span>
            </div>
            <h1 className="text-3xl font-semibold tracking-tight text-ink">{product.name}</h1>
            <div className="flex flex-wrap items-baseline gap-3 pt-1">
              <span className="text-2xl font-semibold text-ink">{formatPrice(price)}</span>
              {mrp && mrp > price && (
                <>
                  <span className="text-base text-ink-subtle line-through">{formatPrice(mrp)}</span>
                  <Badge tone="success">{discountPercent}% off</Badge>
                </>
              )}
            </div>
          </div>

          {product.description && (
            <p className="text-sm leading-relaxed text-ink-muted">{product.description}</p>
          )}

          {colors.length > 0 && (
            <div className="space-y-2">
              <span className="text-sm font-medium text-ink">
                Color:{" "}
                <span className="font-normal text-ink-muted">{selectedVariant?.color || ""}</span>
              </span>
              <div className="flex flex-wrap gap-2">
                {colors.map((color) => {
                  const active = selectedVariant?.color === color;
                  return (
                    <button
                      key={color}
                      type="button"
                      aria-pressed={active}
                      onClick={() => handleSelectColor(color)}
                      className={`min-h-10 rounded-lg border px-3.5 py-2 text-sm font-medium transition-colors cursor-pointer ${
                        active
                          ? "border-accent bg-accent-soft text-accent"
                          : "border-line-strong bg-surface text-ink hover:bg-surface-muted"
                      }`}
                    >
                      {color}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {sizes.length > 0 && (
            <div className="space-y-2">
              <span className="text-sm font-medium text-ink">
                Size:{" "}
                <span className="font-normal text-ink-muted">{selectedVariant?.size || ""}</span>
              </span>
              <div className="flex flex-wrap gap-2">
                {sizes.map((size) => {
                  const active = selectedVariant?.size === size;
                  return (
                    <button
                      key={size}
                      type="button"
                      aria-pressed={active}
                      onClick={() => handleSelectSize(size)}
                      className={`min-h-10 rounded-lg border px-3.5 py-2 text-sm font-medium transition-colors cursor-pointer ${
                        active
                          ? "border-accent bg-accent-soft text-accent"
                          : "border-line-strong bg-surface text-ink hover:bg-surface-muted"
                      }`}
                    >
                      {size}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          {selectedVariant && (
            <div className="space-y-3 rounded-2xl border border-line bg-surface p-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <span className="text-ink-muted">
                  SKU: <span className="font-mono text-ink">{selectedVariant.sku}</span>
                </span>
                {selectedVariant.in_stock ? (
                  <span className="inline-flex items-center gap-1.5 font-medium text-success">
                    <CheckCircle2 className="h-4 w-4" />
                    {selectedVariant.is_low_stock
                      ? `Only ${selectedVariant.stock_qty} left`
                      : `In stock (${selectedVariant.stock_qty})`}
                  </span>
                ) : (
                  <Badge tone="danger">Out of stock</Badge>
                )}
              </div>

              <div className="flex flex-col gap-2 sm:flex-row">
                {selectedVariant.in_stock && (
                  <div className="inline-flex h-11 items-center rounded-lg border border-line-strong bg-surface">
                    <button
                      type="button"
                      aria-label="Decrease quantity"
                      onClick={() => setQuantity((q) => Math.max(1, q - 1))}
                      className="inline-flex h-full w-10 items-center justify-center text-base text-ink-muted hover:text-ink cursor-pointer"
                    >
                      -
                    </button>
                    <span className="min-w-8 text-center text-sm font-medium text-ink">
                      {quantity}
                    </span>
                    <button
                      type="button"
                      aria-label="Increase quantity"
                      onClick={() => setQuantity((q) => Math.min(selectedVariant.stock_qty, q + 1))}
                      className="inline-flex h-full w-10 items-center justify-center text-base text-ink-muted hover:text-ink cursor-pointer"
                    >
                      +
                    </button>
                  </div>
                )}

                <Button
                  onClick={handleAddToCart}
                  loading={adding}
                  disabled={!selectedVariant.in_stock}
                  className="flex-1"
                  size="lg"
                >
                  <ShoppingBag className="h-4 w-4" />
                  <span>{selectedVariant.in_stock ? "Add to cart" : "Currently unavailable"}</span>
                </Button>

                <Button
                  variant="secondary"
                  size="lg"
                  loading={togglingWish}
                  onClick={handleToggleWishlist}
                  aria-label={isWishlisted ? "Remove from wishlist" : "Save to wishlist"}
                >
                  <Heart className={`h-4 w-4 ${isWishlisted ? "fill-danger text-danger" : ""}`} />
                </Button>
              </div>
            </div>
          )}
        </div>
      </motion.div>

      {related.length > 0 && (
        <section className="space-y-5 border-t border-line pt-10">
          <h2 className="text-xl font-semibold tracking-tight text-ink">Related products</h2>
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {related.map((item, index) => (
              <ProductCard key={item.id} product={item} index={index} />
            ))}
          </div>
        </section>
      )}

      <ProductReviewsSection slug={product.slug} />
    </div>
  );
}
