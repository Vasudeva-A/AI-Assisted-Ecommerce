import { X } from "lucide-react";
import { useId } from "react";

import { Button } from "../../components/Button";
import { Input } from "../../components/Input";

export function ProductFilters({
  categories,
  brands,
  filters,
  onChange,
  onClear,
  hasActiveFilters,
  onCloseMobile,
}) {
  const categorySelectId = useId();
  const brandSelectId = useId();

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold uppercase tracking-wider text-ink-subtle">Filters</h2>
        <div className="flex items-center gap-2">
          {hasActiveFilters && (
            <button
              type="button"
              onClick={onClear}
              className="text-xs font-medium text-accent hover:underline cursor-pointer"
            >
              Clear all
            </button>
          )}
          {onCloseMobile && (
            <button
              type="button"
              onClick={onCloseMobile}
              aria-label="Close filters"
              className="rounded-lg p-1 text-ink-muted hover:bg-surface-muted lg:hidden cursor-pointer"
            >
              <X className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      <div className="space-y-1.5">
        <label htmlFor={categorySelectId} className="block text-sm font-medium text-ink">
          Category
        </label>
        <select
          id={categorySelectId}
          value={filters.category}
          onChange={(event) => onChange({ category: event.target.value })}
          className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink focus:border-accent"
        >
          <option value="">All categories</option>
          {categories.map((cat) => (
            <option key={cat.id} value={cat.slug}>
              {cat.parent_slug ? `— ${cat.name}` : cat.name} ({cat.product_count})
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-1.5">
        <label htmlFor={brandSelectId} className="block text-sm font-medium text-ink">
          Brand
        </label>
        <select
          id={brandSelectId}
          value={filters.brand}
          onChange={(event) => onChange({ brand: event.target.value })}
          className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink focus:border-accent"
        >
          <option value="">All brands</option>
          {brands.map((brand) => (
            <option key={brand.id} value={brand.slug}>
              {brand.name} ({brand.product_count})
            </option>
          ))}
        </select>
      </div>

      <div className="space-y-2">
        <span className="block text-sm font-medium text-ink">Price range</span>
        <div className="grid grid-cols-2 gap-2">
          <Input
            type="number"
            min="0"
            placeholder="Min"
            aria-label="Minimum price"
            value={filters.min_price}
            onChange={(event) => onChange({ min_price: event.target.value })}
          />
          <Input
            type="number"
            min="0"
            placeholder="Max"
            aria-label="Maximum price"
            value={filters.max_price}
            onChange={(event) => onChange({ max_price: event.target.value })}
          />
        </div>
      </div>

      <label className="flex items-center gap-2 text-sm text-ink cursor-pointer">
        <input
          type="checkbox"
          checked={filters.in_stock === "true"}
          onChange={(event) => onChange({ in_stock: event.target.checked ? "true" : "" })}
          className="h-4 w-4 rounded border-line-strong accent-accent"
        />
        <span>In stock only</span>
      </label>

      {onCloseMobile && (
        <Button className="w-full lg:hidden" onClick={onCloseMobile}>
          Show results
        </Button>
      )}
    </div>
  );
}
