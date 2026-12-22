import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { authApi } from "../api/authApi";
import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams();
  const token = searchParams.get("token") || "";

  const [form, setForm] = useState({
    new_password: "",
    new_password_confirm: "",
  });
  const [errors, setErrors] = useState({});
  const [errorMessage, setErrorMessage] = useState("");
  const [done, setDone] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((prev) => ({ ...prev, [name]: value }));
    setErrors((prev) => ({ ...prev, [name]: "" }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setErrorMessage("");
    setErrors({});
    try {
      await authApi.resetPassword({ token, ...form });
      setDone(true);
    } catch (err) {
      setErrorMessage(err.message);
      setErrors(err.fields || {});
    } finally {
      setSubmitting(false);
    }
  };

  if (!token) {
    return (
      <Card className="space-y-4">
        <h1 className="text-2xl font-semibold text-ink">Invalid reset link</h1>
        <Alert variant="danger">This reset link is missing a token.</Alert>
        <Link to="/forgot-password" className="text-sm font-medium text-accent hover:underline">
          Request a new reset link
        </Link>
      </Card>
    );
  }

  return (
    <Card className="space-y-5">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Set a new password</h1>
        <p className="text-sm text-ink-muted">Choose a strong password for your account.</p>
      </div>

      {done ? (
        <div className="space-y-4">
          <Alert variant="success">Your password has been updated. Please sign in.</Alert>
          <Link
            to="/login"
            className="inline-flex h-10 w-full items-center justify-center rounded-lg bg-accent px-4 text-sm font-medium text-accent-ink hover:bg-accent-hover"
          >
            Go to sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-4">
          {errorMessage && <Alert variant="danger">{errorMessage}</Alert>}
          <Input
            label="New password"
            name="new_password"
            type="password"
            autoComplete="new-password"
            value={form.new_password}
            onChange={handleChange}
            error={errors.new_password}
            hint="At least 8 characters."
            required
          />
          <Input
            label="Confirm new password"
            name="new_password_confirm"
            type="password"
            autoComplete="new-password"
            value={form.new_password_confirm}
            onChange={handleChange}
            error={errors.new_password_confirm}
            required
          />
          <Button type="submit" className="w-full" loading={submitting}>
            Save new password
          </Button>
        </form>
      )}
    </Card>
  );
}
