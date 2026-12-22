import { Search } from "lucide-react";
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

export function AdminReviewsPage() {
  const { showToast } = useToast();
  const [reviews, setReviews] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [hidingReview, setHidingReview] = useState(null);
  const [reason, setReason] = useState("");
  const debouncedSearch = useDebounce(search, 300);

  const loadReviews = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listReviews({ q: debouncedSearch.trim(), page });
      setReviews(res.results || []);
      setCount(res.count || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, page]);

  useEffect(() => {
    loadReviews();
  }, [loadReviews]);

  const handleHideSubmit = async (event) => {
    event.preventDefault();
    if (!hidingReview) return;
    try {
      await adminApi.moderateReview(hidingReview.id, {
        is_approved: false,
        moderation_reason: reason,
      });
      showToast("Review hidden from storefront.", "info");
      setHidingReview(null);
      setReason("");
      await loadReviews();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleRestore = async (reviewId) => {
    try {
      await adminApi.moderateReview(reviewId, { is_approved: true, moderation_reason: "" });
      showToast("Review restored.", "success");
      await loadReviews();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Reviews Moderation</h1>
        <p className="text-sm text-ink-muted">
          Hidden reviews are excluded from public lists and product rating averages.
        </p>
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
          placeholder="Search product or author..."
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
                <th className="px-4 py-3 font-medium">Product</th>
                <th className="px-4 py-3 font-medium">Author</th>
                <th className="px-4 py-3 font-medium">Rating</th>
                <th className="px-4 py-3 font-medium">Comment</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 text-right font-medium">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {reviews.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-ink-muted">
                    No reviews found.
                  </td>
                </tr>
              ) : (
                reviews.map((rev) => (
                  <tr key={rev.id}>
                    <td className="px-4 py-3 font-medium text-ink">{rev.product_name}</td>
                    <td className="px-4 py-3 text-xs text-ink-muted">{rev.author_email}</td>
                    <td className="px-4 py-3 text-ink">{rev.rating} / 5</td>
                    <td className="max-w-xs px-4 py-3 text-xs text-ink-muted">
                      <p className="truncate">{rev.comment}</p>
                      {rev.moderation_reason && (
                        <p className="text-danger">Reason: {rev.moderation_reason}</p>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={rev.is_approved ? "success" : "danger"}>
                        {rev.is_approved ? "Visible" : "Hidden"}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      {rev.is_approved ? (
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => {
                            setHidingReview(rev);
                            setReason("");
                          }}
                        >
                          Hide
                        </Button>
                      ) : (
                        <Button variant="secondary" size="sm" onClick={() => handleRestore(rev.id)}>
                          Restore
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

      <Modal open={Boolean(hidingReview)} title="Hide review" onClose={() => setHidingReview(null)}>
        <form onSubmit={handleHideSubmit} className="space-y-4">
          <Input
            label="Reason for hiding"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g. Spam or off-topic"
            required
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setHidingReview(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger">
              Hide review
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
