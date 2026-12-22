import { Card } from "./Card";

export function EmptyState({ icon: Icon, title, description, action }) {
  return (
    <Card className="flex flex-col items-center justify-center gap-3 py-12 text-center">
      {Icon && (
        <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-surface-muted text-ink-subtle">
          <Icon className="h-5 w-5" />
        </div>
      )}
      <div className="space-y-1">
        <h3 className="text-base font-semibold text-ink">{title}</h3>
        {description && <p className="text-sm text-ink-muted">{description}</p>}
      </div>
      {action}
    </Card>
  );
}
