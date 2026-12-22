import { ArrowLeft, CheckCircle2, Clock, Download, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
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
import { loadRazorpayScript } from "../utils/razorpay";

const STATUS_TONES = {
  pending: "warning",
  confirmed: "accent",
  packed: "accent",
  shipped: "accent",
  delivered: "success",
  cancelled: "danger",
};

const RETURN_TONES = {
  requested: "warning",
  approved: "accent",
  rejected: "danger",
  refunded: "success",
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
  const [retrying, setRetrying] = useState(false);

  const [returnItem, setReturnItem] = useState(null);
  const [returnQty, setReturnQty] = useState(1);
  const [returnReason, setReturnReason] = useState("");
  const [requestingReturn, setRequestingReturn] = useState(false);

  const loadOrder = useCallback(async () => {
    setError("");
    try {
      const res = await ordersApi.getOrder(orderNumber);
      setOrder(res.order);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [orderNumber]);

  useEffect(() => {
    setLoading(true);
    loadOrder();
  }, [loadOrder]);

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

  const handleRetryPayment = async () => {
    setRetrying(true);
    try {
      const res = await ordersApi.retryPayment(orderNumber);
      const loaded = await loadRazorpayScript();
      if (!loaded || !window.Razorpay) {
        showToast("Could not load Razorpay checkout script.", "danger");
        return;
      }
      const rzp = new window.Razorpay({
        ...res.razorpay,
        handler: async (paymentResp) => {
          try {
            const verifyRes = await ordersApi.verifyRazorpayPayment({
              razorpay_order_id: paymentResp.razorpay_order_id,
              razorpay_payment_id: paymentResp.razorpay_payment_id,
              razorpay_signature: paymentResp.razorpay_signature,
            });
            setOrder(verifyRes.order);
            showToast("Payment verified and order confirmed.", "success");
          } catch (err) {
            showToast(err.message, "danger");
          }
        },
      });
      rzp.open();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setRetrying(false);
    }
  };

  const handleSubmitReturn = async (event) => {
    event.preventDefault();
    if (!returnItem) return;
    setRequestingReturn(true);
    try {
      await ordersApi.requestReturn(orderNumber, {
        order_item_id: returnItem.id,
        quantity: Number(returnQty),
        reason: returnReason,
      });
      setReturnItem(null);
      setReturnQty(1);
      setReturnReason("");
      showToast("Return request submitted.", "success");
      await loadOrder();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setRequestingReturn(false);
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
  const returnsList = order.return_requests || [];

  const getReturnableQty = (item) => {
    const claimed = returnsList
      .filter((ret) => ret.order_item_id === item.id && ret.status !== "rejected")
      .reduce((sum, ret) => sum + ret.quantity, 0);
    return Math.max(0, item.quantity - claimed);
  };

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
            {order.payment_status === "refunded" && <Badge tone="success">Refunded</Badge>}
          </div>
          <p className="text-xs text-ink-subtle">
            Placed on{" "}
            {new Date(order.created_at).toLocaleString("en-IN", {
              dateStyle: "medium",
              timeStyle: "short",
            })}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <a
            href={ordersApi.getInvoiceUrl(order.order_number)}
            className="inline-flex h-8 items-center justify-center gap-1.5 rounded-lg border border-line-strong bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-surface-muted"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Invoice PDF</span>
          </a>
          {order.can_retry_payment && (
            <Button size="sm" loading={retrying} onClick={handleRetryPayment}>
              Retry payment
            </Button>
          )}
          {order.can_cancel && (
            <Button variant="danger" size="sm" onClick={() => setCancelOpen(true)}>
              Cancel order
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
        <div className="space-y-6">
          <Card className="space-y-4">
            <h3 className="text-base font-semibold text-ink">Items</h3>
            <div className="divide-y divide-line">
              {order.items.map((item) => {
                const returnable = getReturnableQty(item);
                return (
                  <div
                    key={item.id}
                    className="flex flex-wrap items-center justify-between gap-4 py-3 text-sm"
                  >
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
                    <div className="flex items-center gap-3">
                      <p className="shrink-0 font-semibold text-ink">
                        {formatPrice(item.line_total)}
                      </p>
                      {order.status === "delivered" && returnable > 0 && (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => {
                            setReturnItem({ ...item, maxReturnable: returnable });
                            setReturnQty(1);
                          }}
                        >
                          <RotateCcw className="h-3.5 w-3.5" />
                          <span>Return</span>
                        </Button>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </Card>

          {returnsList.length > 0 && (
            <Card className="space-y-3">
              <h3 className="text-base font-semibold text-ink">Return requests</h3>
              <div className="space-y-3">
                {returnsList.map((ret) => (
                  <div key={ret.id} className="rounded-xl border border-line p-3 text-sm">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-medium text-ink">Quantity: {ret.quantity}</span>
                      <Badge tone={RETURN_TONES[ret.status] || "neutral"}>{ret.status}</Badge>
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">Reason: {ret.reason}</p>
                    {ret.admin_note && (
                      <p className="mt-1 text-xs text-ink-subtle">Note: {ret.admin_note}</p>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          )}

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
              Payment:{" "}
              {order.payment_method === "razorpay" ? "Razorpay (Test Mode)" : "Cash on Delivery"} (
              {order.payment_status})
            </p>
            {order.refund_id && (
              <p className="font-mono text-xs text-success">Refund ID: {order.refund_id}</p>
            )}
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

      <Modal open={Boolean(returnItem)} title="Request return" onClose={() => setReturnItem(null)}>
        <form onSubmit={handleSubmitReturn} className="space-y-4">
          <p className="text-sm text-ink-muted">
            Item: <span className="font-medium text-ink">{returnItem?.product_name_snapshot}</span>
          </p>
          <Input
            label={`Quantity (max ${returnItem?.maxReturnable || 1})`}
            type="number"
            min="1"
            max={returnItem?.maxReturnable || 1}
            value={returnQty}
            onChange={(event) => setReturnQty(event.target.value)}
            required
          />
          <Input
            label="Reason for return"
            value={returnReason}
            onChange={(event) => setReturnReason(event.target.value)}
            placeholder="e.g. Size did not fit"
            required
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setReturnItem(null)}>
              Cancel
            </Button>
            <Button type="submit" loading={requestingReturn}>
              Submit request
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
