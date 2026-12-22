import { Download, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { TableSkeleton } from "../../components/Skeleton";
import { useDebounce } from "../../hooks/useDebounce";
import { useToast } from "../../hooks/useToast";
import { formatPrice } from "../../utils/format";

const STATUS_TONES = {
  pending: "warning",
  confirmed: "accent",
  packed: "accent",
  shipped: "accent",
  delivered: "success",
  cancelled: "danger",
};

export function AdminOrdersPage() {
  const { showToast } = useToast();
  const [orders, setOrders] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const debouncedSearch = useDebounce(search, 300);

  const [selectedOrder, setSelectedOrder] = useState(null);
  const [nextStatus, setNextStatus] = useState("");
  const [trackingNumber, setTrackingNumber] = useState("");
  const [note, setNote] = useState("");
  const [updating, setUpdating] = useState(false);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listOrders({
        q: debouncedSearch.trim(),
        status: statusFilter,
        page,
      });
      setOrders(res.results || []);
      setCount(res.count || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, statusFilter, page]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const openOrder = async (orderNumber) => {
    try {
      const res = await adminApi.getOrder(orderNumber);
      setSelectedOrder(res.order);
      setNextStatus(res.order.allowed_next_statuses?.[0] || "");
      setTrackingNumber(res.order.tracking_number || "");
      setNote("");
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleUpdateOrder = async (event) => {
    event.preventDefault();
    if (!selectedOrder) return;
    setUpdating(true);
    try {
      const payload = { tracking_number: trackingNumber, note };
      if (nextStatus) payload.status = nextStatus;
      await adminApi.updateOrder(selectedOrder.order_number, payload);
      showToast("Order updated.", "success");
      setSelectedOrder(null);
      await loadOrders();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setUpdating(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Orders</h1>
          <p className="text-sm text-ink-muted">
            Enforced status transitions. COD orders are marked paid on delivery.
          </p>
        </div>
        <a
          href={adminApi.getOrdersCsvUrl({ q: debouncedSearch.trim(), status: statusFilter })}
          className="inline-flex h-9 items-center gap-1.5 rounded-lg border border-line-strong bg-surface px-3 text-xs font-medium text-ink hover:bg-surface-muted"
        >
          <Download className="h-3.5 w-3.5" />
          <span>Export CSV</span>
        </a>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1 sm:max-w-xs">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle" />
          <input
            type="search"
            value={search}
            onChange={(event) => {
              setSearch(event.target.value);
              setPage(1);
            }}
            placeholder="Search order # or email..."
            aria-label="Search orders"
            className="w-full rounded-lg border border-line-strong bg-surface py-2 pl-9 pr-3 text-sm text-ink focus:border-accent"
          />
        </div>
        <select
          aria-label="Filter by order status"
          value={statusFilter}
          onChange={(event) => {
            setStatusFilter(event.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
        >
          <option value="">All statuses</option>
          {["pending", "confirmed", "packed", "shipped", "delivered", "cancelled"].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <TableSkeleton rows={6} columns={6} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead className="border-b border-line bg-surface-muted text-xs text-ink-subtle">
              <tr>
                <th className="px-4 py-3 font-medium">Order</th>
                <th className="px-4 py-3 font-medium">Customer</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Payment</th>
                <th className="px-4 py-3 font-medium text-right">Total</th>
                <th className="px-4 py-3 font-medium text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {orders.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-ink-muted">
                    No orders found.
                  </td>
                </tr>
              ) : (
                orders.map((order) => (
                  <tr key={order.id}>
                    <td className="px-4 py-3 font-mono text-xs font-medium text-ink">
                      {order.order_number}
                    </td>
                    <td className="px-4 py-3">
                      <p className="font-medium text-ink">{order.customer_name}</p>
                      <p className="text-xs text-ink-subtle">{order.customer_email}</p>
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={STATUS_TONES[order.status] || "neutral"}>{order.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-muted">
                      {order.payment_method} / {order.payment_status}
                    </td>
                    <td className="px-4 py-3 text-right font-medium text-ink">
                      {formatPrice(order.total_amount)}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => openOrder(order.order_number)}
                      >
                        Manage
                      </Button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </Card>
      )}
      <Pagination page={page} totalCount={count} pageSize={20} onPageChange={setPage} />

      <Modal
        open={Boolean(selectedOrder)}
        title={selectedOrder ? `Order ${selectedOrder.order_number}` : ""}
        onClose={() => setSelectedOrder(null)}
      >
        {selectedOrder && (
          <form onSubmit={handleUpdateOrder} className="space-y-4 text-sm">
            <div className="flex items-center justify-between">
              <span className="text-ink-muted">Current status</span>
              <Badge tone={STATUS_TONES[selectedOrder.status] || "neutral"}>
                {selectedOrder.status}
              </Badge>
            </div>

            {selectedOrder.allowed_next_statuses.length > 0 && (
              <div className="space-y-1.5">
                <label htmlFor="admin-order-next-status" className="block font-medium text-ink">
                  Transition to
                </label>
                <select
                  id="admin-order-next-status"
                  value={nextStatus}
                  onChange={(e) => setNextStatus(e.target.value)}
                  className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="">Keep current ({selectedOrder.status})</option>
                  {selectedOrder.allowed_next_statuses.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <Input
              label="Tracking number"
              value={trackingNumber}
              onChange={(e) => setTrackingNumber(e.target.value)}
            />
            <Input
              label="History note (optional)"
              value={note}
              onChange={(e) => setNote(e.target.value)}
            />

            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setSelectedOrder(null)}>
                Close
              </Button>
              <Button type="submit" loading={updating}>
                Save changes
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
