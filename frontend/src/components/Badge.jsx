const TONES = {
  neutral: "border border-line bg-surface-muted text-ink-muted",
  success: "border border-success/25 bg-success-soft text-success",
  warning: "border border-warning/25 bg-warning-soft text-warning",
  danger: "border border-danger/25 bg-danger-soft text-danger",
  accent: "border border-accent/30 bg-accent-soft text-accent",
};

export function Badge({ children, tone = "neutral", className = "" }) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium ${TONES[tone]} ${className}`}
    >
      {children}
    </span>
  );
}
