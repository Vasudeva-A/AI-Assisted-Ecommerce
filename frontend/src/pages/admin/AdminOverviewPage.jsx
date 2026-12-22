import { AlertTriangle, IndianRupee, Package, RotateCcw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Spinner } from "../../components/Spinner";
import { formatPrice } from "../../utils/format";

function SalesBarChart({ series }) {
  const maxVal = Math.max(1, ...series.map((point) => Number(point.amount)));

  return (
    <div className="space-y-2">
      <div className="flex h-44 items-end gap-1 overflow-x-auto pt-4">
        {series.map((point) => {
          const val = Number(point.amount);
          const heightPct = val > 0 ? Math.max(6, Math.round((val / maxVal) * 100)) : 2;
          return (
            <div
              key={point.date}
              title={`${point.date}: ${formatPrice(val)}`}
              className="group flex h-full min-w-2 flex-1 flex-col items-center justify-end"
            >
              <div
                style={{ height: `${heightPct}%` }}
                className={`w-full rounded-t transition-opacity ${
                  val > 0 ? "bg-accent group-hover:opacity-80" : "bg-surface-muted"
                }`}
              />
            </div>
          );
        })}
      </div>
      <div className="flex justify-between text-xs text-ink-subtle">
        <span>{series[0]?.date}</span>
        <span>{series[series.length - 1]?.date}</span>
      </div>
    </div>
  );
}

export function AdminOverviewPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadOverview = useCallback(async (params = {}) => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.getOverview(params);
      setData(res);
      setDateFrom((prev) => prev || res.date_from);
      setDateTo((prev) => prev || res.date_to);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadOverview();
  }, [loadOverview]);

  const handleApplyRange = (event) => {
    event.preventDefault();
    loadOverview({ date_from: dateFrom, date_to: dateTo });
  };

  if (loading && !data) {
    return <Spinner label="Loading overview..." />;
  }

  const kpis = data?.kpis || {};

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Overview</h1>
          <p className="text-sm text-ink-muted">
            Valid sales exclude cancelled, unpaid pending, and refunded amounts.
          </p>
        </div>

        <form onSubmit={handleApplyRange} className="flex flex-wrap items-end gap-2">
          <Input
            label="From"
            type="date"
            value={dateFrom}
            onChange={(event) => setDateFrom(event.target.value)}
          />
          <Input
            label="To"
            type="date"
            value={dateTo}
            onChange={(event) => setDateTo(event.target.value)}
          />
          <Button type="submit" size="md" loading={loading}>
            Apply
          </Button>
        </form>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <Card className="space-y-1 p-5">
          <div className="flex items-center justify-between text-xs text-ink-subtle">
            <span>Net valid sales</span>
            <IndianRupee className="h-4 w-4 text-accent" />
          </div>
          <p className="text-2xl font-semibold text-ink">{formatPrice(kpis.net_sales || 0)}</p>
          <p className="text-xs text-ink-subtle">
            Gross {formatPrice(kpis.gross_sales || 0)} - Refunds{" "}
            {formatPrice(kpis.refunded_amount || 0)}
          </p>
        </Card>

        <Card className="space-y-1 p-5">
          <div className="flex items-center justify-between text-xs text-ink-subtle">
            <span>Valid orders</span>
            <Package className="h-4 w-4 text-accent" />
          </div>
          <p className="text-2xl font-semibold text-ink">{kpis.valid_order_count ?? 0}</p>
          <p className="text-xs text-ink-subtle">
            Out of {kpis.total_order_count ?? 0} total orders
          </p>
        </Card>

        <Card className="space-y-1 p-5">
          <div className="flex items-center justify-between text-xs text-ink-subtle">
            <span>Low stock SKUs</span>
            <AlertTriangle className="h-4 w-4 text-warning" />
          </div>
          <p className="text-2xl font-semibold text-ink">{kpis.low_stock_count ?? 0}</p>
          <Link to="/admin/products" className="text-xs font-medium text-accent hover:underline">
            Manage inventory
          </Link>
        </Card>

        <Card className="space-y-1 p-5">
          <div className="flex items-center justify-between text-xs text-ink-subtle">
            <span>Pending returns</span>
            <RotateCcw className="h-4 w-4 text-accent" />
          </div>
          <p className="text-2xl font-semibold text-ink">{kpis.pending_returns_count ?? 0}</p>
          <Link to="/admin/returns" className="text-xs font-medium text-accent hover:underline">
            Review requests
          </Link>
        </Card>
      </div>

      <Card className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-semibold text-ink">Daily sales</h2>
          <div className="flex flex-wrap gap-1.5">
            {Object.entries(data?.status_counts || {}).map(([statusKey, count]) => (
              <Badge key={statusKey} tone={statusKey === "cancelled" ? "danger" : "neutral"}>
                {statusKey}: {count}
              </Badge>
            ))}
          </div>
        </div>
        <SalesBarChart series={data?.sales_series || []} />
      </Card>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-3">
          <h2 className="text-base font-semibold text-ink">Top products</h2>
          {(data?.top_products || []).length === 0 ? (
            <p className="text-sm text-ink-muted">No valid sales in this date range.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[360px] text-left text-sm">
                <thead className="border-b border-line text-xs text-ink-subtle">
                  <tr>
                    <th className="py-2 pr-3 font-medium">Product</th>
                    <th className="py-2 pr-3 font-medium">Units</th>
                    <th className="py-2 font-medium text-right">Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.top_products.map((item) => (
                    <tr key={item.sku}>
                      <td className="py-2.5 pr-3">
                        <p className="font-medium text-ink">{item.product_name}</p>
                        <p className="font-mono text-xs text-ink-subtle">{item.sku}</p>
                      </td>
                      <td className="py-2.5 pr-3 text-ink-muted">{item.units_sold}</td>
                      <td className="py-2.5 text-right font-medium text-ink">
                        {formatPrice(item.revenue)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card className="space-y-3">
          <h2 className="text-base font-semibold text-ink">Low stock alerts</h2>
          {(data?.low_stock || []).length === 0 ? (
            <p className="text-sm text-ink-muted">All active variants are above threshold.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[360px] text-left text-sm">
                <thead className="border-b border-line text-xs text-ink-subtle">
                  <tr>
                    <th className="py-2 pr-3 font-medium">Variant</th>
                    <th className="py-2 pr-3 font-medium">Threshold</th>
                    <th className="py-2 font-medium text-right">In stock</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.low_stock.map((v) => (
                    <tr key={v.id}>
                      <td className="py-2.5 pr-3">
                        <p className="font-medium text-ink">{v.product_name}</p>
                        <p className="font-mono text-xs text-ink-subtle">
                          {v.sku} {[v.color, v.size].filter(Boolean).join(" / ")}
                        </p>
                      </td>
                      <td className="py-2.5 pr-3 text-ink-muted">{v.low_stock_threshold}</td>
                      <td className="py-2.5 text-right">
                        <Badge tone={v.stock_qty === 0 ? "danger" : "warning"}>{v.stock_qty}</Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
