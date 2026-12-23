import { Loader2 } from "lucide-react";

const VARIANT_CLASSES = {
  primary: "bg-accent text-accent-ink hover:bg-accent-hover border-transparent font-semibold",
  secondary: "bg-surface text-ink border border-line-strong hover:bg-surface-muted",
  ghost: "bg-transparent text-ink hover:bg-surface-muted border-transparent",
  danger: "bg-danger text-danger-ink hover:opacity-90 border-transparent font-semibold",
};

const SIZE_CLASSES = {
  sm: "h-9 px-3.5 text-xs",
  md: "h-10 px-5 text-sm",
  lg: "h-11 px-6 text-sm",
};

export function Button({
  children,
  variant = "primary",
  size = "md",
  loading = false,
  disabled = false,
  type = "button",
  className = "",
  ...props
}) {
  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`inline-flex items-center justify-center gap-2 rounded-full font-medium transition-all disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer ${VARIANT_CLASSES[variant]} ${SIZE_CLASSES[size]} ${className}`}
      {...props}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
}
