import { CheckCircle2, Package, ShoppingBag, Tag, XCircle } from "lucide-react";
import { Link } from "react-router-dom";

import { Button } from "../../components/Button";
import { formatPrice } from "../../utils/format";

export function ProductCardList({ products = [], onNavigate }) {
  if (!products.length) return null;
  return (
    <div className="mt-2 space-y-2">
      {products.map((product) => (
        <Link
          key={product.slug}
          to={`/products/${product.slug}`}
          onClick={onNavigate}
          className="flex items-center gap-2.5 rounded-lg border border-line bg-surface p-2 transition-colors hover:border-accent"
        >
          <div className="flex h-12 w-12 shrink-0 items-center justify-center overflow-hidden rounded-md bg-surface-muted">
            {product.image_url ? (
              <img
                src={product.image_url}
                alt={product.name}
                loading="lazy"
                className="h-full w-full object-cover"
              />
            ) : (
              <ShoppingBag className="h-4 w-4 text-ink-subtle" />
            )}
          </div>
          <div className="min-w-0 flex-1">
            <p className="truncate text-xs font-medium text-ink">{product.name}</p>
            <p className="text-xs text-ink-muted">
              {formatPrice(product.min_price)}
              <span className="ml-1.5 text-[11px]">
                {product.in_stock ? "In stock" : "Out of stock"}
              </span>
            </p>
          </div>
        </Link>
      ))}
    </div>
  );
}

export function OrderCardList({ orders = [], onNavigate }) {
  if (!orders.length) return null;
  return (
    <div className="mt-2 space-y-2">
      {orders.map((order) => (
        <Link
          key={order.order_number}
          to={`/orders/${order.order_number}`}
          onClick={onNavigate}
          className="block rounded-lg border border-line bg-surface p-2.5 transition-colors hover:border-accent"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="flex items-center gap-1.5 text-xs font-medium text-ink">
              <Package className="h-3.5 w-3.5 text-accent" />
              {order.order_number}
            </span>
            <span className="rounded-full bg-surface-muted px-2 py-0.5 text-[10px] font-medium capitalize text-ink-muted">
              {order.status}
            </span>
          </div>
          <p className="mt-1 text-xs text-ink-muted">
            {formatPrice(order.total_amount)} · {order.item_count} item
            {order.item_count === 1 ? "" : "s"}
          </p>
        </Link>
      ))}
    </div>
  );
}

export function CouponCardList({ coupons = [] }) {
  if (!coupons.length) return null;
  return (
    <div className="mt-2 space-y-1.5">
      {coupons.map((coupon) => (
        <div
          key={coupon.code}
          className="flex items-center justify-between rounded-lg border border-dashed border-accent/50 bg-accent-soft/40 px-2.5 py-1.5 text-xs"
        >
          <span className="flex items-center gap-1.5 font-semibold text-ink">
            <Tag className="h-3.5 w-3.5 text-accent" />
            {coupon.code}
          </span>
          <span className="text-[11px] text-ink-muted">
            {coupon.discount_type === "percent"
              ? `${coupon.discount_value}% off`
              : `${formatPrice(coupon.discount_value)} off`}
            {" · Min "}
            {formatPrice(coupon.min_order_amount_inr)}
          </span>
        </div>
      ))}
    </div>
  );
}

export function ActionProposalCard({ action, busy, onConfirm, onCancel }) {
  const isPending = action.status === "pending";
  return (
    <div className="mt-2 rounded-lg border border-accent/40 bg-accent-soft/30 p-3 text-xs">
      <p className="font-medium text-ink">Confirmation required</p>
      <p className="mt-1 text-ink-muted">{action.summary}</p>
      {isPending ? (
        <div className="mt-2.5 flex items-center gap-2">
          <Button size="sm" onClick={() => onConfirm(action.id)} disabled={busy}>
            Confirm
          </Button>
          <Button variant="secondary" size="sm" onClick={() => onCancel(action.id)} disabled={busy}>
            Cancel
          </Button>
        </div>
      ) : (
        <p className="mt-2 flex items-center gap-1.5 text-[11px] font-medium capitalize text-ink-muted">
          {action.status === "confirmed" ? (
            <CheckCircle2 className="h-3.5 w-3.5 text-success" />
          ) : (
            <XCircle className="h-3.5 w-3.5 text-danger" />
          )}
          {action.result_summary || action.status}
        </p>
      )}
    </div>
  );
}
