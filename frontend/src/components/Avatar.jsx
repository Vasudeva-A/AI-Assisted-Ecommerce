export function Avatar({ src, name = "", size = "md", className = "" }) {
  const sizeClass =
    size === "lg" ? "h-16 w-16 text-lg" : size === "sm" ? "h-8 w-8 text-xs" : "h-10 w-10 text-sm";

  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() || "")
    .join("");

  if (src) {
    return (
      <img
        src={src}
        alt={name || "User avatar"}
        className={`rounded-full border border-line object-cover ${sizeClass} ${className}`}
      />
    );
  }

  return (
    <div
      aria-label={name || "User avatar"}
      className={`inline-flex items-center justify-center rounded-full bg-accent-soft font-semibold text-accent ${sizeClass} ${className}`}
    >
      {initials || "U"}
    </div>
  );
}
