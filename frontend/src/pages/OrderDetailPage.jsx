import { ArrowLeft, CheckCircle2, Clock } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { ordersApi } from "../api/ordersApi";
import { Alert } from "../components/Alert";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { Modal } from "../components/Modal";
import { Spinner } from "../components/Spinner";
import { useToast } from "../hooks/useToast";
import { formatPrice } from "../utils/format";

const STATUS_TONES = {
  pending: "warning",
  confirmed: "accent",
  packed: "accent",
  shipped: "accent",
  delivered: "success",
  cancelled: "danger",
};

export function OrderDetailPage() {
  const { orderNumber } = useParams();
  const { showToast } = useToast();
  const [order, setOrder] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [cancelOpen, setCancelOpen] = useState(false);
  const [cancelReason, setCancelReason] = useState("");
  const [cancelling, setCancelling] = useState(false);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    ordersApi
      .getOrder(orderNumber)
      .then((res) => {
        if (active) setOrder(res.order);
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
  }, [orderNumber]);

  const handleCancelOrder = async (event) => {
    event.preventDefault();
    setCancelling(true);
    try {
      const res = await ordersApi.cancelOrder(orderNumber, cancelReason);
      setOrder(res.order);
      setCancelOpen(false);
      setCancelReason("");
      showToast("Order cancelled and stock restored.", "info");
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setCancelling(false);
    }
  };

  if (loading) {
    return <Spinner label="Loading order..." />;
  }

  if (error || !order) {
    return (
      <Card className="space-y-4">
        <Alert variant="danger">{error || "Order not found."}</Alert>
        <Link to="/account/orders" className="inline-flex items-center gap-2 text-sm text-accent">
          <ArrowLeft className="h-4 w-4" />
          <span>Back to orders</span>
        </Link>
      </Card>
    );
  }

  const addr = order.shipping_address_snapshot || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link
            to="/account/orders"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-subtle hover:text-ink"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Back to orders</span>
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="font-mono text-xl font-semibold text-ink">{order.order_number}</h2>
            <Badge tone={STATUS_TONES[order.status] || "neutral"}>{order.status}</Badge>
          </div>
          <p className="text-xs text-ink-subtle">
            Placed on{" "}
            {new Date(order.created_at).toLocaleString("en-IN", {
              dateStyle: "medium",
              timeStyle: "short",
            })}
          </p>
        </div>

        {order.can_cancel && (
          <Button variant="danger" size="sm" onClick={() => setCancelOpen(true)}>
            Cancel order
          </Button>
        )}
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
        <div className="space-y-6">
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-ink">Items</h3>
            <div className="divide-y divide-line">
              {order.items.map((item) => (
                <div key={item.id} className="flex items-center justify-between gap-4 py-3 text-sm">
                  <div className="min-w-0">
                    <p className="font-medium text-ink">{item.product_name_snapshot}</p>
                    <p className="text-xs text-ink-subtle">
                      {item.variant_label_snapshot ? `${item.variant_label_snapshot} - ` : ""}
                      <span className="font-mono">{item.sku_snapshot}</span>
                    </p>
                    <p className="text-xs text-ink-muted">
                      {formatPrice(item.unit_price)} x {item.quantity}
                    </p>
                  </div>
                  <p className="shrink-0 font-semibold text-ink">{formatPrice(item.line_total)}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-ink">Status timeline</h3>
            <ol className="space-y-3">
              {order.status_history.map((entry, idx) => (
                <li key={entry.id} className="flex items-start gap-3 text-sm">
                  {idx === order.status_history.length - 1 ? (
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
                  ) : (
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-ink-subtle" />
                  )}
                  <div>
                    <p className="font-medium capitalize text-ink">{entry.status}</p>
                    {entry.note && <p className="text-xs text-ink-muted">{entry.note}</p>}
                    <p className="text-xs text-ink-subtle">
                      {new Date(entry.created_at).toLocaleString("en-IN", {
                        dateStyle: "medium",
                        timeStyle: "short",
                      })}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </Card>
        </div>

        <div className="space-y-4">
          <Card className="space-y-2 text-sm">
            <h3 className="text-base font-semibold text-ink">Totals</h3>
            <div className="flex justify-between text-ink-muted">
              <span>Subtotal</span>
              <span className="text-ink">{formatPrice(order.subtotal)}</span>
            </div>
            {Number(order.discount_amount) > 0 && (
              <div className="flex justify-between text-success">
                <span>Discount ({order.coupon_code_snapshot})</span>
                <span>-{formatPrice(order.discount_amount)}</span>
              </div>
            )}
            <div className="flex justify-between text-ink-muted">
              <span>Shipping</span>
              <span className="text-ink">
                {Number(order.shipping_fee) === 0 ? "Free" : formatPrice(order.shipping_fee)}
              </span>
            </div>
            <div className="flex justify-between border-t border-line pt-2 font-semibold text-ink">
              <span>Total</span>
              <span>{formatPrice(order.total_amount)}</span>
            </div>
            <p className="pt-1 text-xs text-ink-subtle">
              Payment: Cash on Delivery ({order.payment_status})
            </p>
          </Card>

          <Card className="space-y-1 text-sm">
            <h3 className="mb-2 text-base font-semibold text-ink">Shipping address</h3>
            <p className="font-medium text-ink">{addr.recipient_name}</p>
            <p className="text-ink-muted">{addr.line1}</p>
            {addr.line2 && <p className="text-ink-muted">{addr.line2}</p>}
            <p className="text-ink-muted">
              {addr.city}, {addr.state} {addr.postal_code}
            </p>
            <p className="text-ink-muted">{addr.country}</p>
            <p className="pt-1 text-xs text-ink-subtle">{addr.phone}</p>
          </Card>
        </div>
      </div>

      <Modal open={cancelOpen} title="Cancel order" onClose={() => setCancelOpen(false)}>
        <form onSubmit={handleCancelOrder} className="space-y-4">
          <p className="text-sm text-ink-muted">
            Are you sure you want to cancel order{" "}
            <span className="font-mono font-medium text-ink">{order.order_number}</span>? Stock and
            any applied coupon usage will be restored.
          </p>
          <Input
            label="Reason (optional)"
            value={cancelReason}
            onChange={(event) => setCancelReason(event.target.value)}
            placeholder="e.g. Ordered by mistake"
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setCancelOpen(false)}>
              Keep order
            </Button>
            <Button type="submit" variant="danger" loading={cancelling}>
              Confirm cancellation
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
