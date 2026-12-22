import { Plus, Search } from "lucide-react";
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

function todayInput(offsetDays = 0) {
  const dt = new Date(Date.now() + offsetDays * 86400000);
  return dt.toISOString().slice(0, 10);
}

export function AdminCouponsPage() {
  const { showToast } = useToast();
  const [coupons, setCoupons] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    code: "",
    discount_type: "percent",
    discount_value: "10",
    min_order_amount: "0",
    max_discount_amount: "",
    usage_limit: "",
    starts_at: todayInput(0),
    expires_at: todayInput(30),
    is_active: true,
  });
  const debouncedSearch = useDebounce(search, 300);

  const loadCoupons = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listCoupons({ q: debouncedSearch.trim(), page });
      setCoupons(res.results || []);
      setCount(res.count || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, page]);

  useEffect(() => {
    loadCoupons();
  }, [loadCoupons]);

  const handleCreate = async (event) => {
    event.preventDefault();
    try {
      await adminApi.createCoupon({
        code: form.code,
        discount_type: form.discount_type,
        discount_value: form.discount_value,
        min_order_amount: form.min_order_amount || "0",
        max_discount_amount: form.max_discount_amount || null,
        usage_limit: form.usage_limit ? Number(form.usage_limit) : null,
        starts_at: `${form.starts_at}T00:00:00Z`,
        expires_at: `${form.expires_at}T23:59:59Z`,
        is_active: form.is_active,
      });
      showToast("Coupon created.", "success");
      setModalOpen(false);
      await loadCoupons();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleToggleActive = async (coupon) => {
    try {
      await adminApi.updateCoupon(coupon.id, { is_active: !coupon.is_active });
      showToast(`Coupon ${coupon.code} updated.`, "success");
      await loadCoupons();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Coupons</h1>
          <p className="text-sm text-ink-muted">
            Editing or disabling coupons never changes past order snapshots.
          </p>
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          <span>New coupon</span>
        </Button>
      </div>

      <div className="relative max-w-xs">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle" />
        <input
          type="search"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Search code..."
          className="w-full rounded-lg border border-line-strong bg-surface py-2 pl-9 pr-3 text-sm text-ink focus:border-accent"
        />
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <TableSkeleton rows={5} columns={5} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead className="border-b border-line bg-surface-muted text-xs text-ink-subtle">
              <tr>
                <th className="px-4 py-3 font-medium">Code</th>
                <th className="px-4 py-3 font-medium">Discount</th>
                <th className="px-4 py-3 font-medium">Min order</th>
                <th className="px-4 py-3 font-medium">Usage</th>
                <th className="px-4 py-3 font-medium">Expires</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 text-right font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {coupons.map((c) => (
                <tr key={c.id}>
                  <td className="px-4 py-3 font-mono font-semibold text-ink">{c.code}</td>
                  <td className="px-4 py-3 text-ink-muted">
                    {c.discount_type === "percent"
                      ? `${c.discount_value}%`
                      : formatPrice(c.discount_value)}
                  </td>
                  <td className="px-4 py-3 text-ink-muted">{formatPrice(c.min_order_amount)}</td>
                  <td className="px-4 py-3 text-ink-muted">
                    {c.used_count} / {c.usage_limit ?? "∞"}
                  </td>
                  <td className="px-4 py-3 text-xs text-ink-subtle">
                    {new Date(c.expires_at).toLocaleDateString("en-IN")}
                  </td>
                  <td className="px-4 py-3">
                    <Badge tone={c.is_active ? "success" : "danger"}>
                      {c.is_active ? "Active" : "Disabled"}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Button variant="secondary" size="sm" onClick={() => handleToggleActive(c)}>
                      {c.is_active ? "Disable" : "Enable"}
                    </Button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
      <Pagination page={page} totalCount={count} pageSize={20} onPageChange={setPage} />

      <Modal open={modalOpen} title="New coupon" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <Input
            label="Code"
            value={form.code}
            onChange={(e) => setForm((p) => ({ ...p, code: e.target.value.toUpperCase() }))}
            required
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label className="block text-sm font-medium text-ink">Type</label>
              <select
                value={form.discount_type}
                onChange={(e) => setForm((p) => ({ ...p, discount_type: e.target.value }))}
                className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                <option value="percent">Percent</option>
                <option value="fixed">Fixed (INR)</option>
              </select>
            </div>
            <Input
              label="Value"
              type="number"
              step="0.01"
              min="0.01"
              value={form.discount_value}
              onChange={(e) => setForm((p) => ({ ...p, discount_value: e.target.value }))}
              required
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Input
              label="Min order (INR)"
              type="number"
              min="0"
              value={form.min_order_amount}
              onChange={(e) => setForm((p) => ({ ...p, min_order_amount: e.target.value }))}
            />
            <Input
              label="Usage limit (optional)"
              type="number"
              min="1"
              value={form.usage_limit}
              onChange={(e) => setForm((p) => ({ ...p, usage_limit: e.target.value }))}
            />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <Input
              label="Starts"
              type="date"
              value={form.starts_at}
              onChange={(e) => setForm((p) => ({ ...p, starts_at: e.target.value }))}
              required
            />
            <Input
              label="Expires"
              type="date"
              value={form.expires_at}
              onChange={(e) => setForm((p) => ({ ...p, expires_at: e.target.value }))}
              required
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit">Create coupon</Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
