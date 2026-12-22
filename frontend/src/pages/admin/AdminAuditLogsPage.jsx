import { Download, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Card } from "../../components/Card";
import { Pagination } from "../../components/Pagination";
import { TableSkeleton } from "../../components/Skeleton";
import { useDebounce } from "../../hooks/useDebounce";

export function AdminAuditLogsPage() {
  const [logs, setLogs] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [targetType, setTargetType] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const debouncedSearch = useDebounce(search, 300);

  const loadLogs = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listAuditLogs({
        q: debouncedSearch.trim(),
        target_type: targetType,
        page,
      });
      setLogs(res.results || []);
      setCount(res.count || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, targetType, page]);

  useEffect(() => {
    loadLogs();
  }, [loadLogs]);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Audit Logs</h1>
          <p className="text-sm text-ink-muted">Every admin change is recorded automatically.</p>
        </div>
        <a
          href={adminApi.getAuditLogsCsvUrl({ q: debouncedSearch.trim(), target_type: targetType })}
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
            placeholder="Search actor, action, or ID..."
            className="w-full rounded-lg border border-line-strong bg-surface py-2 pl-9 pr-3 text-sm text-ink focus:border-accent"
          />
        </div>
        <select
          aria-label="Filter by target type"
          value={targetType}
          onChange={(event) => {
            setTargetType(event.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
        >
          <option value="">All targets</option>
          <option value="product">Product</option>
          <option value="product_variant">Variant</option>
          <option value="category">Category</option>
          <option value="brand">Brand</option>
          <option value="order">Order</option>
          <option value="return_request">Return</option>
        </select>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <TableSkeleton rows={6} columns={5} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead className="border-b border-line bg-surface-muted text-xs text-ink-subtle">
              <tr>
                <th className="px-4 py-3 font-medium">Time</th>
                <th className="px-4 py-3 font-medium">Actor</th>
                <th className="px-4 py-3 font-medium">Action</th>
                <th className="px-4 py-3 font-medium">Target</th>
                <th className="px-4 py-3 font-medium">Changes</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {logs.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-8 text-center text-ink-muted">
                    No audit entries found.
                  </td>
                </tr>
              ) : (
                logs.map((log) => (
                  <tr key={log.id}>
                    <td className="whitespace-nowrap px-4 py-3 text-xs text-ink-subtle">
                      {new Date(log.created_at).toLocaleString("en-IN", {
                        dateStyle: "short",
                        timeStyle: "short",
                      })}
                    </td>
                    <td className="px-4 py-3 text-ink">{log.actor_email}</td>
                    <td className="px-4 py-3">
                      <Badge tone="accent">{log.action}</Badge>
                    </td>
                    <td className="px-4 py-3 font-mono text-xs text-ink-muted">
                      {log.target_type}:{log.target_id.slice(0, 14)}
                    </td>
                    <td className="max-w-xs truncate px-4 py-3 font-mono text-xs text-ink-subtle">
                      {JSON.stringify(log.changes)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </Card>
      )}
      <Pagination page={page} totalCount={count} pageSize={20} onPageChange={setPage} />
    </div>
  );
}
