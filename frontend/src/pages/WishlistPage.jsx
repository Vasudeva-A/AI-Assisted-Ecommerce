import { Heart, Package, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { cartApi } from "../api/cartApi";
import { Alert } from "../components/Alert";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { EmptyState } from "../components/EmptyState";
import { Spinner } from "../components/Spinner";
import { useCart } from "../hooks/useCart";
import { useToast } from "../hooks/useToast";
import { formatPrice } from "../utils/format";

export function WishlistPage() {
  const { refreshWishlistIds } = useCart();
  const { showToast } = useToast();
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadWishlist = useCallback(async () => {
    setError("");
    try {
      const res = await cartApi.listWishlist();
      setItems(res.items || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWishlist();
  }, [loadWishlist]);

  const handleRemove = async (productId) => {
    try {
      await cartApi.removeWishlist(productId);
      setItems((prev) => prev.filter((item) => item.product_id !== productId));
      refreshWishlistIds();
      showToast("Removed from wishlist.", "info");
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  if (loading) {
    return <Spinner label="Loading wishlist..." />;
  }

  return (
    <div className="space-y-4">
      <div>
        <h2 className="text-xl font-semibold text-ink">Wishlist</h2>
        <p className="text-sm text-ink-muted">Saved items you want to revisit later.</p>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {items.length === 0 ? (
        <EmptyState
          icon={Heart}
          title="Your wishlist is empty"
          description="Tap the heart icon on any product to save it here."
          action={
            <Link
              to="/products"
              className="inline-flex h-10 items-center justify-center rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover"
            >
              Explore catalog
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((item) => (
            <Card key={item.id} className="flex flex-col gap-3 p-4">
              <Link
                to={`/products/${item.product_slug}`}
                className="aspect-[4/3] overflow-hidden rounded-xl bg-surface-muted"
              >
                {item.image_url ? (
                  <img
                    src={item.image_url}
                    alt={item.product_name}
                    className="h-full w-full object-cover"
                  />
                ) : (
                  <div className="flex h-full w-full items-center justify-center text-ink-subtle">
                    <Package className="h-6 w-6" />
                  </div>
                )}
              </Link>
              <div className="space-y-1">
                <p className="text-xs text-ink-subtle">{item.brand_name || item.category_name}</p>
                <Link
                  to={`/products/${item.product_slug}`}
                  className="font-semibold text-ink hover:text-accent"
                >
                  {item.product_name}
                </Link>
                <div className="flex items-center justify-between pt-1">
                  <span className="text-sm font-semibold text-ink">{formatPrice(item.price)}</span>
                  <Badge tone={item.in_stock ? "success" : "danger"}>
                    {item.in_stock ? "In stock" : "Out of stock"}
                  </Badge>
                </div>
              </div>
              <Button
                variant="ghost"
                size="sm"
                className="mt-auto"
                onClick={() => handleRemove(item.product_id)}
              >
                <Trash2 className="h-3.5 w-3.5 text-danger" />
                <span className="text-danger">Remove</span>
              </Button>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
