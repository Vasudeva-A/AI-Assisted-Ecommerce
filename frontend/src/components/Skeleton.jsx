export function Skeleton({ className = "" }) {
  return (
    <div aria-hidden="true" className={`animate-pulse rounded-xl bg-surface-muted ${className}`} />
  );
}

export function ProductGridSkeleton({ count = 8, columns = 4 }) {
  const gridCols =
    columns === 3
      ? "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3"
      : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-4";
  return (
    <div className={`grid gap-5 ${gridCols}`} aria-busy="true" aria-label="Loading products">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="space-y-3 rounded-2xl border border-line bg-surface p-3">
          <Skeleton className="aspect-[4/5] w-full rounded-xl" />
          <Skeleton className="h-3 w-20" />
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-24" />
        </div>
      ))}
    </div>
  );
}

export function TableSkeleton({ rows = 5, columns = 5 }) {
  return (
    <div
      className="overflow-hidden rounded-2xl border border-line bg-surface"
      aria-busy="true"
      aria-label="Loading table"
    >
      <div className="h-10 border-b border-line bg-surface-muted" />
      <div className="divide-y divide-line p-4">
        {Array.from({ length: rows }).map((_, rowIdx) => (
          <div key={rowIdx} className="flex items-center gap-4 py-3">
            {Array.from({ length: columns }).map((__, colIdx) => (
              <Skeleton key={colIdx} className={`h-4 ${colIdx === 0 ? "w-1/3" : "flex-1"}`} />
            ))}
          </div>
        ))}
      </div>
    </div>
  );
}
