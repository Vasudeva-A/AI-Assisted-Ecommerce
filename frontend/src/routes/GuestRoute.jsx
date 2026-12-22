import { Navigate } from "react-router-dom";

import { Spinner } from "../components/Spinner";
import { useAuth } from "../hooks/useAuth";

export function GuestRoute({ children }) {
  const { user, loading } = useAuth();

  if (loading) {
    return <Spinner label="Loading..." />;
  }
  if (user) {
    return <Navigate to="/account" replace />;
  }
  return children;
}
