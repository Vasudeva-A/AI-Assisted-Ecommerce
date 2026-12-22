import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { Alert } from "../components/Alert";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Input } from "../components/Input";
import { GoogleButton } from "../features/auth/GoogleButton";
import { useAuth } from "../hooks/useAuth";
import { useToast } from "../hooks/useToast";

export function RegisterPage() {
  const { register } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    password_confirm: "",
  });
  const [errors, setErrors] = useState({});
  const [errorMessage, setErrorMessage] = useState("");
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
      await register(form);
      showToast("Account created. Check the Django console for your verification link.", "success");
      navigate("/account", { replace: true });
    } catch (err) {
      setErrorMessage(err.message);
      setErrors(err.fields || {});
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Create account</h1>
        <p className="text-sm text-ink-muted">Start shopping with Kora Market.</p>
      </div>

      {errorMessage && <Alert variant="danger">{errorMessage}</Alert>}

      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Full name"
          name="full_name"
          type="text"
          autoComplete="name"
          value={form.full_name}
          onChange={handleChange}
          error={errors.full_name}
          required
        />
        <Input
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          value={form.email}
          onChange={handleChange}
          error={errors.email}
          required
        />
        <Input
          label="Password"
          name="password"
          type="password"
          autoComplete="new-password"
          value={form.password}
          onChange={handleChange}
          error={errors.password}
          hint="At least 8 characters."
          required
        />
        <Input
          label="Confirm password"
          name="password_confirm"
          type="password"
          autoComplete="new-password"
          value={form.password_confirm}
          onChange={handleChange}
          error={errors.password_confirm}
          required
        />
        <Button type="submit" className="w-full" loading={submitting}>
          Create account
        </Button>
      </form>

      <GoogleButton label="Sign up with Google" />

      <p className="text-center text-sm text-ink-muted">
        Already have an account?{" "}
        <Link to="/login" className="font-medium text-accent hover:underline">
          Sign in
        </Link>
      </p>
    </Card>
  );
}
