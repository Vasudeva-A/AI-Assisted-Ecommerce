export function Card({ children, className = "" }) {
  return (
    <div className={`rounded-2xl border border-line bg-surface p-6 shadow-xs ${className}`}>
      {children}
    </div>
  );
}
