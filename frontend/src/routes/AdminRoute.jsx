import { ShieldAlert } from "lucide-react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { Card } from "../components/Card";
import { Spinner } from "../components/Spinner";
import { useAuth } from "../hooks/useAuth";

export function AdminRoute({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return <Spinner label="Checking permissions..." />;
  }
  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }
  if (user.role !== "admin" && user.role !== "staff") {
    return (
      <div className="flex min-h-[60vh] items-center justify-center p-4">
        <Card className="max-w-md space-y-4 text-center">
          <div className="mx-auto inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-danger-soft text-danger">
            <ShieldAlert className="h-6 w-6" />
          </div>
          <h1 className="text-xl font-semibold text-ink">Access denied</h1>
          <p className="text-sm text-ink-muted">
            Admin or staff permissions are required to view this dashboard.
          </p>
          <Link
            to="/"
            className="inline-flex h-10 items-center justify-center rounded-lg bg-accent px-5 text-sm font-medium text-accent-ink hover:bg-accent-hover"
          >
            Back to storefront
          </Link>
        </Card>
      </div>
    );
  }
  return children;
}
