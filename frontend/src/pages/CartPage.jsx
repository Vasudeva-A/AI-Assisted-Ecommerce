import { AnimatePresence, motion } from "framer-motion";
import { ArrowRight, Minus, Package, Plus, ShoppingCart, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";

import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { EmptyState } from "../components/EmptyState";
import { Spinner } from "../components/Spinner";
import { useAuth } from "../hooks/useAuth";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";
import { formatPrice } from "../utils/format";

export function CartPage() {
  const { user } = useAuth();
  const { cart, loading, updateItem, removeItem, clearCart } = useCart();
  const { showToast } = useToast();
  const [busyId, setBusyId] = useState(null);
  const [clearing, setClearing] = useState(false);

  const handleUpdateQty = async (itemId, nextQty) => {
    setBusyId(itemId);
    try {
      await updateItem(itemId, nextQty);
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setBusyId(null);
    }
  };

  const handleRemove = async (itemId) => {
    setBusyId(itemId);
    try {
      await removeItem(itemId);
      showToast("Item removed from cart.", "info");
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setBusyId(null);
    }
  };

  const handleClear = async () => {
    setClearing(true);
    try {
      await clearCart();
      showToast("Cart cleared.", "info");
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setClearing(false);
    }
  };

  if (loading) {
    return <Spinner label="Loading cart..." />;
  }

  if (cart.items.length === 0) {
    return (
      <EmptyState
        icon={ShoppingCart}
        title="Your cart is empty"
        description="Browse the catalog to add items to your cart."
        action={
          <Link
            to="/products"
            className="inline-flex h-10 items-center justify-center rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover"
          >
            Browse products
          </Link>
        }
      />
    );
  }

  const subtotal = Number(cart.subtotal);
  const threshold = Number(cart.free_shipping_threshold);
  const remainingForFreeShipping = Math.max(0, threshold - subtotal);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4 border-b border-line pb-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">Your cart</h1>
          <p className="text-sm text-ink-muted">
            {cart.total_quantity} {cart.total_quantity === 1 ? "item" : "items"}
          </p>
        </div>
        <Button variant="ghost" size="sm" loading={clearing} onClick={handleClear}>
          <Trash2 className="h-4 w-4" />
          <span>Clear cart</span>
        </Button>
      </div>

      {cart.has_stock_issues && (
        <Alert variant="warning">
          Some items in your cart have stock or availability issues. Please adjust them before
          checking out.
        </Alert>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_340px]">
        <div className="space-y-4">
          <AnimatePresence initial={false}>
            {cart.items.map((item) => (
              <motion.div
                key={item.id}
                layout
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.18 }}
              >
                <Card className="flex flex-col gap-4 p-4 sm:flex-row sm:items-center">
                  <Link
                    to={`/products/${item.product_slug}`}
                    className="h-24 w-20 shrink-0 overflow-hidden rounded-xl border border-line bg-surface-muted"
                  >
                    {item.image_url ? (
                      <img
                        src={item.image_url}
                        alt={item.product_name}
                        loading="lazy"
                        decoding="async"
                        className="h-full w-full object-cover dark:brightness-90"
                      />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-ink-subtle">
                        <Package className="h-5 w-5" />
                      </div>
                    )}
                  </Link>

                  <div className="min-w-0 flex-1 space-y-1">
                    <Link
                      to={`/products/${item.product_slug}`}
                      className="inline-block py-1 font-semibold text-ink hover:text-accent"
                    >
                      {item.product_name}
                    </Link>
                    <div className="flex flex-wrap gap-x-3 gap-y-0.5 text-xs text-ink-subtle">
                      {item.brand_name && <span>{item.brand_name}</span>}
                      {item.variant_label && <span>{item.variant_label}</span>}
                      <span className="font-mono">{item.sku}</span>
                    </div>
                    <p className="text-sm font-medium text-ink">
                      {formatPrice(item.unit_price)} each
                    </p>
                    {item.stock_issue && <p className="text-xs text-danger">{item.stock_issue}</p>}
                  </div>

                  <div className="flex items-center justify-between gap-4 sm:flex-col sm:items-end">
                    <p className="text-base font-semibold text-ink">
                      {formatPrice(item.line_total)}
                    </p>
                    <div className="flex items-center gap-2">
                      <div className="inline-flex h-9 items-center rounded-lg border border-line-strong bg-surface">
                        <button
                          type="button"
                          aria-label={`Decrease quantity for ${item.product_name}`}
                          disabled={busyId === item.id || item.quantity <= 1}
                          onClick={() => handleUpdateQty(item.id, item.quantity - 1)}
                          className="inline-flex h-9 w-9 items-center justify-center text-ink-muted hover:text-ink disabled:opacity-40 cursor-pointer"
                        >
                          <Minus className="h-3.5 w-3.5" />
                        </button>
                        <span className="min-w-7 text-center text-sm font-medium text-ink">
                          {item.quantity}
                        </span>
                        <button
                          type="button"
                          aria-label={`Increase quantity for ${item.product_name}`}
                          disabled={busyId === item.id || item.quantity >= item.stock_qty}
                          onClick={() => handleUpdateQty(item.id, item.quantity + 1)}
                          className="inline-flex h-9 w-9 items-center justify-center text-ink-muted hover:text-ink disabled:opacity-40 cursor-pointer"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </button>
                      </div>
                      <button
                        type="button"
                        aria-label={`Remove ${item.product_name}`}
                        disabled={busyId === item.id}
                        onClick={() => handleRemove(item.id)}
                        className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-ink-subtle hover:bg-danger-soft hover:text-danger cursor-pointer"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </div>
                  </div>
                </Card>
              </motion.div>
            ))}
          </AnimatePresence>
        </div>

        <aside>
          <Card className="sticky top-24 space-y-4">
            <h2 className="text-lg font-semibold text-ink">Order summary</h2>
            {remainingForFreeShipping > 0 ? (
              <p className="rounded-xl bg-accent-soft px-3 py-2 text-xs text-accent">
                Add {formatPrice(remainingForFreeShipping)} more for free shipping.
              </p>
            ) : (
              <p className="rounded-xl bg-success-soft px-3 py-2 text-xs text-success">
                Your order qualifies for free shipping.
              </p>
            )}

            <div className="space-y-2 border-t border-line pt-3 text-sm">
              <div className="flex justify-between text-ink-muted">
                <span>Subtotal</span>
                <span className="text-ink">{formatPrice(cart.subtotal)}</span>
              </div>
              <div className="flex justify-between text-ink-muted">
                <span>Shipping</span>
                <span className="text-ink">
                  {Number(cart.shipping_fee) === 0 ? "Free" : formatPrice(cart.shipping_fee)}
                </span>
              </div>
              <div className="flex justify-between border-t border-line pt-2 text-base font-semibold text-ink">
                <span>Estimated total</span>
                <span>{formatPrice(cart.estimated_total)}</span>
              </div>
            </div>

            {user ? (
              <Link
                to="/checkout"
                className={`inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink transition-colors hover:bg-accent-hover ${
                  cart.has_stock_issues ? "pointer-events-none opacity-60" : ""
                }`}
              >
                <span>Proceed to checkout</span>
                <ArrowRight className="h-4 w-4" />
              </Link>
            ) : (
              <div className="space-y-2">
                <Link
                  to="/login"
                  state={{ from: { pathname: "/checkout" } }}
                  className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover"
                >
                  <span>Sign in to checkout</span>
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <p className="text-center text-xs text-ink-subtle">
                  Your guest cart will merge automatically when you sign in.
                </p>
              </div>
            )}
          </Card>
        </aside>
      </div>
    </div>
  );
}
