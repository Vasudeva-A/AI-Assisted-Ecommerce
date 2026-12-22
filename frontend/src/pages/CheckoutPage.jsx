import { CheckCircle2, MapPin, Tag, Truck } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { accountApi } from "../api/accountApi";
import { ordersApi } from "../api/ordersApi";
import { Alert } from "../components/Alert";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { Spinner } from "../components/Spinner";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";
import { formatPrice } from "../utils/format";

function createIdempotencyKey() {
  if (window.crypto?.randomUUID) {
    return window.crypto.randomUUID();
  }
  return `ord-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export function CheckoutPage() {
  const navigate = useNavigate();
  const { cart, refreshCart } = useCart();
  const { showToast } = useToast();
  const idempotencyKeyRef = useRef(createIdempotencyKey());

  const [addresses, setAddresses] = useState([]);
  const [selectedAddressId, setSelectedAddressId] = useState("");
  const [couponInput, setCouponInput] = useState("");
  const [appliedCoupon, setAppliedCoupon] = useState("");
  const [couponError, setCouponError] = useState("");
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [applyingCoupon, setApplyingCoupon] = useState(false);
  const [placingOrder, setPlacingOrder] = useState(false);
  const [error, setError] = useState("");

  const loadPreview = useCallback(async (code = "") => {
    const data = await ordersApi.previewCheckout(code);
    setPreview(data);
    return data;
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([accountApi.listAddresses(), loadPreview("")])
      .then(([addrRes]) => {
        if (!active) return;
        const list = addrRes.addresses || [];
        setAddresses(list);
        const defaultAddr = list.find((a) => a.is_default) || list[0];
        if (defaultAddr) setSelectedAddressId(defaultAddr.id);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [loadPreview]);

  const handleApplyCoupon = async (event) => {
    event.preventDefault();
    const code = couponInput.trim().toUpperCase();
    if (!code) return;
    setApplyingCoupon(true);
    setCouponError("");
    try {
      await loadPreview(code);
      setAppliedCoupon(code);
      showToast(`Coupon ${code} applied.`, "success");
    } catch (err) {
      setCouponError(err.message);
    } finally {
      setApplyingCoupon(false);
    }
  };

  const handleRemoveCoupon = async () => {
    setCouponInput("");
    setAppliedCoupon("");
    setCouponError("");
    try {
      await loadPreview("");
    } catch (err) {
      setError(err.message);
    }
  };

  const handlePlaceOrder = async () => {
    if (!selectedAddressId) {
      setError("Please select a shipping address.");
      return;
    }
    setPlacingOrder(true);
    setError("");
    try {
      const res = await ordersApi.placeOrder({
        address_id: selectedAddressId,
        coupon_code: appliedCoupon,
        idempotency_key: idempotencyKeyRef.current,
        payment_method: "cod",
      });
      await refreshCart();
      showToast(
        res.duplicate ? "Order already placed." : "Order confirmed with Cash on Delivery.",
        "success"
      );
      navigate(`/account/orders/${res.order.order_number}`, { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setPlacingOrder(false);
    }
  };

  if (loading) {
    return <Spinner label="Preparing checkout..." />;
  }

  if (!preview || cart.items.length === 0) {
    return (
      <Card className="mx-auto max-w-md space-y-4 py-10 text-center">
        <h1 className="text-xl font-semibold text-ink">Nothing to check out</h1>
        <p className="text-sm text-ink-muted">Your cart is currently empty.</p>
        <Link
          to="/products"
          className="inline-flex h-10 items-center justify-center rounded-lg bg-accent px-5 text-sm font-medium text-white hover:bg-accent-hover"
        >
          Browse products
        </Link>
      </Card>
    );
  }

  return (
    <div className="space-y-6">
      <div className="border-b border-line pb-4">
        <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">Checkout</h1>
        <p className="text-sm text-ink-muted">
          All prices and discounts are verified by the server.
        </p>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      <div className="grid gap-6 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <Card className="space-y-4">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <MapPin className="h-4 w-4 text-accent" />
                <h2 className="text-lg font-semibold text-ink">Shipping address</h2>
              </div>
              <Link
                to="/account/addresses"
                className="text-xs font-medium text-accent hover:underline"
              >
                Manage addresses
              </Link>
            </div>

            {addresses.length === 0 ? (
              <Alert variant="warning">
                You have no saved addresses.{" "}
                <Link to="/account/addresses" className="font-medium underline">
                  Add a shipping address
                </Link>{" "}
                before placing an order.
              </Alert>
            ) : (
              <div className="grid gap-3 sm:grid-cols-2">
                {addresses.map((address) => {
                  const active = address.id === selectedAddressId;
                  return (
                    <label
                      key={address.id}
                      className={`flex cursor-pointer flex-col gap-1 rounded-xl border p-4 text-sm transition-colors ${
                        active
                          ? "border-accent bg-accent-soft/50"
                          : "border-line bg-surface hover:border-line-strong"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="flex items-center gap-2 font-semibold text-ink">
                          <input
                            type="radio"
                            name="address"
                            checked={active}
                            onChange={() => setSelectedAddressId(address.id)}
                            className="accent-accent"
                          />
                          {address.label}
                        </span>
                        {address.is_default && <Badge tone="accent">Default</Badge>}
                      </div>
                      <span className="text-ink">{address.recipient_name}</span>
                      <span className="text-ink-muted">{address.line1}</span>
                      <span className="text-ink-muted">
                        {address.city}, {address.state} {address.postal_code}
                      </span>
                      <span className="text-xs text-ink-subtle">{address.phone}</span>
                    </label>
                  );
                })}
              </div>
            )}
          </Card>

          <Card className="space-y-3">
            <div className="flex items-center gap-2">
              <Truck className="h-4 w-4 text-accent" />
              <h2 className="text-lg font-semibold text-ink">Payment method</h2>
            </div>
            <div className="flex items-start gap-3 rounded-xl border border-accent bg-accent-soft/40 p-4">
              <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-accent" />
              <div className="text-sm">
                <p className="font-semibold text-ink">Cash on Delivery (COD)</p>
                <p className="text-ink-muted">
                  Pay when your order arrives. Online payment (Razorpay test mode) arrives in Phase
                  3B.
                </p>
              </div>
            </div>
          </Card>
        </div>

        <aside className="space-y-4">
          <Card className="space-y-4">
            <h2 className="text-lg font-semibold text-ink">Order summary</h2>

            <form onSubmit={handleApplyCoupon} className="space-y-2">
              <div className="flex gap-2">
                <Input
                  placeholder="Coupon code (e.g. WELCOME10)"
                  aria-label="Coupon code"
                  value={couponInput}
                  onChange={(event) => setCouponInput(event.target.value)}
                  disabled={Boolean(appliedCoupon)}
                />
                {appliedCoupon ? (
                  <Button type="button" variant="secondary" onClick={handleRemoveCoupon}>
                    Remove
                  </Button>
                ) : (
                  <Button type="submit" variant="secondary" loading={applyingCoupon}>
                    <Tag className="h-4 w-4" />
                    <span>Apply</span>
                  </Button>
                )}
              </div>
              {couponError && <p className="text-xs text-danger">{couponError}</p>}
              {appliedCoupon && (
                <p className="text-xs text-success">Applied coupon: {appliedCoupon}</p>
              )}
            </form>

            <div className="space-y-2 border-t border-line pt-3 text-sm">
              <div className="flex justify-between text-ink-muted">
                <span>Items ({preview.item_count})</span>
                <span className="text-ink">{formatPrice(preview.subtotal)}</span>
              </div>
              {Number(preview.discount_amount) > 0 && (
                <div className="flex justify-between text-success">
                  <span>Discount ({preview.coupon_code})</span>
                  <span>-{formatPrice(preview.discount_amount)}</span>
                </div>
              )}
              <div className="flex justify-between text-ink-muted">
                <span>Shipping</span>
                <span className="text-ink">
                  {Number(preview.shipping_fee) === 0 ? "Free" : formatPrice(preview.shipping_fee)}
                </span>
              </div>
              <div className="flex justify-between border-t border-line pt-2 text-base font-semibold text-ink">
                <span>Total payable</span>
                <span>{formatPrice(preview.total_amount)}</span>
              </div>
              <p className="text-xs text-ink-subtle">Prices are inclusive of applicable taxes.</p>
            </div>

            <Button
              onClick={handlePlaceOrder}
              loading={placingOrder}
              disabled={!selectedAddressId || addresses.length === 0}
              className="w-full"
              size="lg"
            >
              Place COD order
            </Button>
          </Card>
        </aside>
      </div>
    </div>
  );
}
