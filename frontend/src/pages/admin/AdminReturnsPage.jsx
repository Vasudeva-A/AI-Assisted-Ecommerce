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
import { useToast } from "../../hooks/useToast";
import { formatPrice } from "../../utils/format";

const RETURN_TONES = {
  requested: "warning",
  approved: "accent",
  received: "accent",
  rejected: "danger",
  refunded: "success",
};

export function AdminReturnsPage() {
  const { showToast } = useToast();
  const [returnsList, setReturnsList] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [selected, setSelected] = useState(null);
  const [nextStatus, setNextStatus] = useState("");
  const [condition, setCondition] = useState("good");
  const [refundAmount, setRefundAmount] = useState("");
  const [adminNote, setAdminNote] = useState("");
  const [saving, setSaving] = useState(false);

  const loadReturns = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listReturns({ status: statusFilter, page });
      setReturnsList(res.results || []);
      setCount(res.count || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, page]);

  useEffect(() => {
    loadReturns();
  }, [loadReturns]);

  const openModal = (ret) => {
    setSelected(ret);
    setNextStatus(ret.allowed_next_statuses?.[0] || "");
    setCondition("good");
    setRefundAmount("");
    setAdminNote(ret.admin_note || "");
  };

  const handleUpdate = async (event) => {
    event.preventDefault();
    if (!selected || !nextStatus) return;
    setSaving(true);
    try {
      const payload = { status: nextStatus, admin_note: adminNote };
      if (nextStatus === "received") payload.condition = condition;
      if (nextStatus === "refunded" && refundAmount) payload.refund_amount = refundAmount;
      await adminApi.updateReturn(selected.id, payload);
      showToast("Return request updated.", "success");
      setSelected(null);
      await loadReturns();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Returns</h1>
          <p className="text-sm text-ink-muted">
            Items restock once only when received in good condition. Refunds never exceed paid
            amounts.
          </p>
        </div>
        <select
          aria-label="Filter returns by status"
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
        >
          <option value="">All statuses</option>
          {["requested", "approved", "received", "rejected", "refunded"].map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <TableSkeleton rows={5} columns={5} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead className="border-b border-line bg-surface-muted text-xs text-ink-subtle">
              <tr>
                <th className="px-4 py-3 font-medium">Order / Item</th>
                <th className="px-4 py-3 font-medium">Customer</th>
                <th className="px-4 py-3 font-medium">Qty</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Restock / Refund</th>
                <th className="px-4 py-3 text-right font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {returnsList.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-ink-muted">
                    No return requests found.
                  </td>
                </tr>
              ) : (
                returnsList.map((ret) => (
                  <tr key={ret.id}>
                    <td className="px-4 py-3">
                      <p className="font-mono text-xs text-ink">{ret.order_number}</p>
                      <p className="font-medium text-ink">{ret.product_name}</p>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-muted">{ret.customer_email}</td>
                    <td className="px-4 py-3 text-ink">{ret.quantity}</td>
                    <td className="px-4 py-3">
                      <Badge tone={RETURN_TONES[ret.status] || "neutral"}>{ret.status}</Badge>
                    </td>
                    <td className="px-4 py-3 text-xs text-ink-muted">
                      {ret.restocked ? "Restocked" : ret.condition ? ret.condition : "—"}
                      {Number(ret.refund_amount) > 0 ? ` / ${formatPrice(ret.refund_amount)}` : ""}
                    </td>
                    <td className="px-4 py-3 text-right">
                      {ret.allowed_next_statuses.length > 0 && (
                        <Button variant="secondary" size="sm" onClick={() => openModal(ret)}>
                          Update
                        </Button>
                      )}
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
        open={Boolean(selected)}
        title={selected ? `Return for ${selected.order_number}` : ""}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <form onSubmit={handleUpdate} className="space-y-4 text-sm">
            <p className="text-ink-muted">
              Reason: <span className="text-ink">{selected.reason}</span>
            </p>
            <div className="space-y-1.5">
              <label className="block font-medium text-ink">Next status</label>
              <select
                value={nextStatus}
                onChange={(e) => setNextStatus(e.target.value)}
                required
                className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                {selected.allowed_next_statuses.map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
            {nextStatus === "received" && (
              <div className="space-y-1.5">
                <label className="block font-medium text-ink">Item condition</label>
                <select
                  value={condition}
                  onChange={(e) => setCondition(e.target.value)}
                  className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
                >
                  <option value="good">Good (restock automatically)</option>
                  <option value="damaged">Damaged (do not restock)</option>
                </select>
              </div>
            )}
            {nextStatus === "refunded" && (
              <Input
                label={`Refund amount (order paid ${formatPrice(selected.order_total)})`}
                type="number"
                step="0.01"
                min="0.01"
                placeholder="Leave blank for item total (capped)"
                value={refundAmount}
                onChange={(e) => setRefundAmount(e.target.value)}
              />
            )}
            <Input
              label="Admin note (optional)"
              value={adminNote}
              onChange={(e) => setAdminNote(e.target.value)}
            />
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setSelected(null)}>
                Cancel
              </Button>
              <Button type="submit" loading={saving}>
                Save
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}
