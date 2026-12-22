import { AnimatePresence, motion } from "framer-motion";
import { PackageSearch, Search, SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";

import { catalogApi } from "../api/catalogApi";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { EmptyState } from "../components/EmptyState";
import { Pagination } from "../components/Pagination";
import { ProductGridSkeleton } from "../components/Skeleton";
import { ProductCard } from "../components/catalog/ProductCard";
import { ProductFilters } from "../features/catalog/ProductFilters";
import { useDebounce } from "../hooks/useDebounce";

const SORT_OPTIONS = [
  { value: "newest", label: "Newest" },
  { value: "featured", label: "Featured" },
  { value: "price_asc", label: "Price: Low to High" },
  { value: "price_desc", label: "Price: High to Low" },
  { value: "name_asc", label: "Name: A to Z" },
];

export function ProductsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [products, setProducts] = useState([]);
  const [totalCount, setTotalCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);

  const urlQuery = searchParams.get("q") || "";
  const [searchText, setSearchText] = useState(urlQuery);
  const debouncedSearch = useDebounce(searchText, 300);

  const filters = useMemo(
    () => ({
      q: urlQuery,
      category: searchParams.get("category") || "",
      brand: searchParams.get("brand") || "",
      min_price: searchParams.get("min_price") || "",
      max_price: searchParams.get("max_price") || "",
      in_stock: searchParams.get("in_stock") || "",
      sort: searchParams.get("sort") || "newest",
      page: Math.max(1, Number(searchParams.get("page")) || 1),
    }),
    [searchParams, urlQuery]
  );

  const updateParams = useCallback(
    (patch, resetPage = true) => {
      const next = new URLSearchParams(searchParams);
      Object.entries(patch).forEach(([key, value]) => {
        if (value === undefined || value === null || value === "") {
          next.delete(key);
        } else {
          next.set(key, String(value));
        }
      });
      if (resetPage) {
        next.delete("page");
      }
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams]
  );

  // Sync URL search query back into the input on browser back/forward navigation.
  useEffect(() => {
    setSearchText(urlQuery);
  }, [urlQuery]);

  useEffect(() => {
    if (debouncedSearch !== urlQuery) {
      updateParams({ q: debouncedSearch.trim() });
    }
  }, [debouncedSearch, urlQuery, updateParams]);

  useEffect(() => {
    let active = true;
    Promise.all([catalogApi.getCategories(), catalogApi.getBrands()])
      .then(([catRes, brandRes]) => {
        if (!active) return;
        setCategories(catRes.categories);
        setBrands(brandRes.brands);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    catalogApi
      .listProducts({
        q: filters.q,
        category: filters.category,
        brand: filters.brand,
        min_price: filters.min_price,
        max_price: filters.max_price,
        in_stock: filters.in_stock,
        sort: filters.sort,
        page: filters.page,
        page_size: 12,
      })
      .then((res) => {
        if (!active) return;
        setProducts(res.results);
        setTotalCount(res.count);
      })
      .catch((err) => {
        if (!active) return;
        setError(err.message);
        setProducts([]);
        setTotalCount(0);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [filters]);

  // Close mobile filters drawer with Escape.
  useEffect(() => {
    if (!mobileFiltersOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === "Escape") setMobileFiltersOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [mobileFiltersOpen]);

  const hasActiveFilters = Boolean(
    filters.q ||
    filters.category ||
    filters.brand ||
    filters.min_price ||
    filters.max_price ||
    filters.in_stock
  );

  const handleClearFilters = () => {
    setSearchText("");
    setSearchParams({}, { replace: true });
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 border-b border-line pb-5 md:flex-row md:items-end md:justify-between">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink sm:text-3xl">Catalog</h1>
          <p className="text-sm text-ink-muted">
            {loading ? "Loading products..." : `${totalCount} products found`}
          </p>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="relative flex-1 sm:w-64">
            <Search
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle"
              aria-hidden="true"
            />
            <input
              type="search"
              value={searchText}
              onChange={(event) => setSearchText(event.target.value)}
              placeholder="Search products or SKU..."
              aria-label="Search products"
              className="w-full rounded-lg border border-line-strong bg-surface py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-subtle focus:border-accent"
            />
          </div>

          <div className="flex items-center gap-2">
            <select
              aria-label="Sort products"
              value={filters.sort}
              onChange={(event) => updateParams({ sort: event.target.value })}
              className="flex-1 rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink focus:border-accent sm:flex-none"
            >
              {SORT_OPTIONS.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label}
                </option>
              ))}
            </select>

            <Button
              variant="secondary"
              size="md"
              className="lg:hidden"
              onClick={() => setMobileFiltersOpen(true)}
            >
              <SlidersHorizontal className="h-4 w-4" />
              <span>Filters</span>
            </Button>
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[240px_1fr]">
        <aside className="hidden lg:block">
          <Card className="sticky top-24 p-5">
            <ProductFilters
              categories={categories}
              brands={brands}
              filters={filters}
              onChange={(patch) => updateParams(patch)}
              onClear={handleClearFilters}
              hasActiveFilters={hasActiveFilters}
            />
          </Card>
        </aside>

        <AnimatePresence>
          {mobileFiltersOpen && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.16 }}
              onClick={(event) => {
                if (event.target === event.currentTarget) setMobileFiltersOpen(false);
              }}
              className="fixed inset-0 z-50 flex bg-black/50 lg:hidden"
              role="dialog"
              aria-modal="true"
              aria-label="Filter products"
            >
              <motion.div
                initial={{ x: "100%" }}
                animate={{ x: 0 }}
                exit={{ x: "100%" }}
                transition={{ duration: 0.2 }}
                className="ml-auto h-full w-full max-w-xs overflow-y-auto bg-surface p-5 shadow-xl"
              >
                <ProductFilters
                  categories={categories}
                  brands={brands}
                  filters={filters}
                  onChange={(patch) => updateParams(patch)}
                  onClear={handleClearFilters}
                  hasActiveFilters={hasActiveFilters}
                  onCloseMobile={() => setMobileFiltersOpen(false)}
                />
              </motion.div>
            </motion.div>
          )}
        </AnimatePresence>

        <div className="min-w-0 space-y-6">
          {error && <Alert variant="danger">{error}</Alert>}

          {loading ? (
            <ProductGridSkeleton count={6} columns={3} />
          ) : products.length === 0 ? (
            <EmptyState
              icon={PackageSearch}
              title="No matching products"
              description="Try adjusting your search query or clearing your active filters."
              action={
                hasActiveFilters && (
                  <Button variant="secondary" onClick={handleClearFilters}>
                    Clear filters
                  </Button>
                )
              }
            />
          ) : (
            <>
              <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {products.map((product, index) => (
                  <ProductCard key={product.id} product={product} index={index} />
                ))}
              </div>
              <Pagination
                page={filters.page}
                totalCount={totalCount}
                pageSize={12}
                onPageChange={(nextPage) => {
                  updateParams({ page: nextPage === 1 ? "" : nextPage }, false);
                  window.scrollTo({ top: 0, behavior: "smooth" });
                }}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
