import { Pencil, Star, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { reviewsApi } from "../../api/reviewsApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Pagination } from "../../components/Pagination";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";

function StarRow({ value, size = "sm" }) {
  const cls = size === "sm" ? "h-4 w-4" : "h-5 w-5";
  return (
    <div className="inline-flex items-center gap-0.5" aria-label={`${value} out of 5 stars`}>
      {[1, 2, 3, 4, 5].map((star) => (
        <Star
          key={star}
          className={`${cls} ${
            star <= Math.round(value) ? "fill-warning text-warning" : "text-line-strong"
          }`}
        />
      ))}
    </div>
  );
}

export function ProductReviewsSection({ slug }) {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [data, setData] = useState(null);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [editingReview, setEditingReview] = useState(null);
  const [formOpen, setFormOpen] = useState(false);
  const [form, setForm] = useState({ rating: 5, title: "", comment: "" });
  const [submitting, setSubmitting] = useState(false);

  const loadReviews = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await reviewsApi.listForProduct(slug, page);
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [slug, page]);

  useEffect(() => {
    loadReviews();
  }, [loadReviews]);

  const openCreate = () => {
    setEditingReview(null);
    setForm({ rating: 5, title: "", comment: "" });
    setFormOpen(true);
  };

  const openEdit = (review) => {
    setEditingReview(review);
    setForm({ rating: review.rating, title: review.title || "", comment: review.comment });
    setFormOpen(true);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    try {
      if (editingReview) {
        await reviewsApi.update(editingReview.id, form);
        showToast("Review updated.", "success");
      } else {
        await reviewsApi.create(slug, form);
        showToast("Review submitted.", "success");
      }
      setFormOpen(false);
      await loadReviews();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (reviewId) => {
    try {
      await reviewsApi.remove(reviewId);
      showToast("Review deleted.", "info");
      setFormOpen(false);
      await loadReviews();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const reviews = data?.results || [];
  const avg = data?.average_rating || 0;
  const total = data?.review_count || 0;
  const breakdown = data?.rating_breakdown || {};

  return (
    <section className="space-y-6 border-t border-line pt-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-xl font-semibold tracking-tight text-ink">Customer reviews</h2>
          <p className="text-sm text-ink-muted">
            Reviews can only be submitted by verified buyers after delivery.
          </p>
        </div>

        {data?.can_review && !formOpen && (
          <Button size="sm" onClick={openCreate}>
            Write a review
          </Button>
        )}
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
        <Card className="h-fit space-y-4 p-5">
          <div className="space-y-1">
            {total > 0 ? (
              <p className="text-3xl font-semibold text-ink">{avg.toFixed(1)}</p>
            ) : (
              <p className="text-lg font-semibold text-ink">No ratings yet</p>
            )}
            <StarRow value={avg} size="md" />
            <p className="text-xs text-ink-subtle">
              Based on {total} review{total === 1 ? "" : "s"}
            </p>
          </div>

          <div className="space-y-1.5 text-xs text-ink-muted">
            {[5, 4, 3, 2, 1].map((star) => {
              const count = breakdown[star] || 0;
              const pct = total > 0 ? Math.round((count / total) * 100) : 0;
              return (
                <div key={star} className="flex items-center gap-2">
                  <span className="w-6">{star}★</span>
                  <div className="h-2 flex-1 overflow-hidden rounded-full bg-surface-muted">
                    <div className="h-full rounded-full bg-warning" style={{ width: `${pct}%` }} />
                  </div>
                  <span className="w-6 text-right">{count}</span>
                </div>
              );
            })}
          </div>
        </Card>

        <div className="space-y-4">
          {formOpen && (
            <Card className="space-y-4 p-5">
              <h3 className="text-base font-semibold text-ink">
                {editingReview ? "Edit your review" : "Write a verified review"}
              </h3>
              <form onSubmit={handleSubmit} className="space-y-3">
                <div className="space-y-1">
                  <span className="block text-sm font-medium text-ink">Rating</span>
                  <div className="flex gap-1">
                    {[1, 2, 3, 4, 5].map((star) => (
                      <button
                        key={star}
                        type="button"
                        aria-label={`Rate ${star} stars`}
                        onClick={() => setForm((prev) => ({ ...prev, rating: star }))}
                        className="rounded p-1 hover:bg-surface-muted cursor-pointer"
                      >
                        <Star
                          className={`h-5 w-5 ${
                            star <= form.rating ? "fill-warning text-warning" : "text-line-strong"
                          }`}
                        />
                      </button>
                    ))}
                  </div>
                </div>
                <Input
                  label="Title (optional)"
                  value={form.title}
                  onChange={(event) => setForm((prev) => ({ ...prev, title: event.target.value }))}
                />
                <div className="space-y-1.5">
                  <label htmlFor="review-comment" className="block text-sm font-medium text-ink">
                    Comment
                  </label>
                  <textarea
                    id="review-comment"
                    rows={3}
                    required
                    value={form.comment}
                    onChange={(event) =>
                      setForm((prev) => ({ ...prev, comment: event.target.value }))
                    }
                    className="w-full rounded-lg border border-line-strong bg-surface px-3.5 py-2.5 text-sm text-ink focus:border-accent"
                  />
                </div>
                <div className="flex justify-end gap-2">
                  <Button variant="secondary" onClick={() => setFormOpen(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" loading={submitting}>
                    {editingReview ? "Update review" : "Submit review"}
                  </Button>
                </div>
              </form>
            </Card>
          )}

          {data?.user_review && !formOpen && (
            <Card className="border-accent/30 p-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge tone="accent">Your review</Badge>
                  <StarRow value={data.user_review.rating} />
                </div>
                <div className="flex gap-1">
                  <Button variant="ghost" size="sm" onClick={() => openEdit(data.user_review)}>
                    <Pencil className="h-3.5 w-3.5" />
                    <span>Edit</span>
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => handleDelete(data.user_review.id)}
                  >
                    <Trash2 className="h-3.5 w-3.5 text-danger" />
                    <span className="text-danger">Delete</span>
                  </Button>
                </div>
              </div>
              {data.user_review.title && (
                <p className="mt-2 text-sm font-semibold text-ink">{data.user_review.title}</p>
              )}
              <p className="mt-1 text-sm text-ink-muted">{data.user_review.comment}</p>
            </Card>
          )}

          {loading ? (
            <Card className="p-6 text-sm text-ink-muted">Loading reviews...</Card>
          ) : reviews.length === 0 ? (
            <Card className="p-6 text-sm text-ink-muted">
              No reviews yet.
              {!user ? " Sign in after a delivered order to write the first one." : ""}
            </Card>
          ) : (
            <div className="space-y-3">
              {reviews.map((review) => (
                <Card key={review.id} className="space-y-2 p-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <StarRow value={review.rating} />
                      <span className="text-sm font-semibold text-ink">{review.author_name}</span>
                      {review.is_verified_purchase && <Badge tone="success">Verified buyer</Badge>}
                    </div>
                    <span className="text-xs text-ink-subtle">
                      {new Date(review.created_at).toLocaleDateString("en-IN", {
                        day: "numeric",
                        month: "short",
                        year: "numeric",
                      })}
                    </span>
                  </div>
                  {review.title && <p className="text-sm font-semibold text-ink">{review.title}</p>}
                  <p className="text-sm text-ink-muted">{review.comment}</p>
                </Card>
              ))}
              <Pagination page={page} totalCount={total} pageSize={5} onPageChange={setPage} />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
