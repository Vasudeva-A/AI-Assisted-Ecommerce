import { Link } from "react-router-dom";

import { Card } from "../components/Card";

export function NotFoundPage() {
  return (
    <Card className="mx-auto max-w-md space-y-4 py-12 text-center">
      <p className="text-sm font-semibold uppercase tracking-widest text-accent">404</p>
      <h1 className="text-2xl font-semibold text-ink">Page not found</h1>
      <p className="text-sm text-ink-muted">
        The page you requested does not exist or may have moved.
      </p>
      <div>
        <Link
          to="/"
          className="inline-flex h-10 items-center justify-center rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover"
        >
          Back to home
        </Link>
      </div>
    </Card>
  );
}
