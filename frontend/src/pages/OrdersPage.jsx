import { ChevronRight, Package } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { ordersApi } from "../api/ordersApi";
import { Alert } from "../components/Alert";
import { Badge } from "../components/Badge";
import { Card } from "../components/Card";
import { EmptyState } from "../components/EmptyState";
import { Pagination } from "../components/Pagination";
import { Spinner } from "../components/Spinner";
import { formatPrice } from "../utils/format";

const STATUS_TONES = {
  pending: "warning",
  confirmed: "accent",
  packed: "accent",
  shipped: "accent",
  delivered: "success",
  cancelled: "danger",
};

export function OrdersPage() {
  const [orders, setOrders] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    ordersApi
      .listOrders(page)
      .then((res) => {
        if (!active) return;
        setOrders(res.results || []);
        setCount(res.count || 0);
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
  }, [page]);

  if (loading) {
    return <Spinner label="Loading orders..." />;
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold text-ink">Orders</h2>
        <p className="text-sm text-ink-muted">Track and manage your recent orders.</p>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {orders.length === 0 ? (
        <EmptyState
          icon={Package}
          title="No orders yet"
          description="Your completed orders will appear here."
          action={
            <Link
              to="/products"
              className="inline-flex h-10 items-center justify-center rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover"
            >
              Start shopping
            </Link>
          }
        />
      ) : (
        <div className="space-y-3">
          {orders.map((order) => (
            <Link key={order.id} to={`/account/orders/${order.order_number}`} className="block">
              <Card className="flex flex-col gap-3 p-5 transition-colors hover:border-line-strong sm:flex-row sm:items-center sm:justify-between">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-sm font-semibold text-ink">
                      {order.order_number}
                    </span>
                    <Badge tone={STATUS_TONES[order.status] || "neutral"}>{order.status}</Badge>
                  </div>
                  <p className="text-xs text-ink-subtle">
                    {new Date(order.created_at).toLocaleDateString("en-IN", {
                      day: "numeric",
                      month: "short",
                      year: "numeric",
                    })}{" "}
                    - {order.item_count} item{order.item_count === 1 ? "" : "s"} - Cash on Delivery
                  </p>
                </div>

                <div className="flex items-center gap-3">
                  <span className="text-base font-semibold text-ink">
                    {formatPrice(order.total_amount)}
                  </span>
                  <ChevronRight className="h-4 w-4 text-ink-subtle" />
                </div>
              </Card>
            </Link>
          ))}

          <Pagination page={page} totalCount={count} pageSize={10} onPageChange={setPage} />
        </div>
      )}
    </div>
  );
}
