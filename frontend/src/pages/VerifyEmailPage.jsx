import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { authApi } from "../api/authApi";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { Spinner } from "../components/Spinner";
import { useAuth } from "../hooks/useAuth";

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token");
  const { user, refreshProfile } = useAuth();
  const attemptedTokenRef = useRef(null);

  const [status, setStatus] = useState(token ? "verifying" : "idle");
  const [message, setMessage] = useState("");
  const [email, setEmail] = useState(user?.email || "");
  const [resendState, setResendState] = useState({ loading: false, message: "", error: "" });

  useEffect(() => {
    if (!token || attemptedTokenRef.current === token) return;
    attemptedTokenRef.current = token;
    authApi
      .verifyEmail(token)
      .then((res) => {
        setStatus("success");
        setMessage(res.message);
        refreshProfile().catch(() => {});
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err.message);
      });
  }, [token, refreshProfile]);

  const handleResend = async (event) => {
    event.preventDefault();
    setResendState({ loading: true, message: "", error: "" });
    try {
      const res = await authApi.resendVerification(email);
      setResendState({ loading: false, message: res.message, error: "" });
    } catch (err) {
      setResendState({ loading: false, message: "", error: err.message });
    }
  };

  return (
    <Card className="space-y-5">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Verify email</h1>
        <p className="text-sm text-ink-muted">
          Confirm your email address using the link printed in the development server console.
        </p>
      </div>

      {status === "verifying" && <Spinner label="Verifying your email..." />}
      {status === "success" && <Alert variant="success">{message}</Alert>}
      {status === "error" && <Alert variant="danger">{message}</Alert>}

      {status !== "success" && (
        <form onSubmit={handleResend} className="space-y-3 border-t border-line pt-4">
          <h2 className="text-sm font-semibold text-ink">Need a new link?</h2>
          {resendState.message && <Alert variant="success">{resendState.message}</Alert>}
          {resendState.error && <Alert variant="danger">{resendState.error}</Alert>}
          <Input
            label="Email address"
            type="email"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            required
          />
          <Button
            type="submit"
            variant="secondary"
            className="w-full"
            loading={resendState.loading}
          >
            Resend verification link
          </Button>
        </form>
      )}

      <div className="text-center text-sm">
        <Link to={user ? "/account" : "/login"} className="font-medium text-accent hover:underline">
          {user ? "Back to account" : "Go to sign in"}
        </Link>
      </div>
    </Card>
  );
}
