import { useState } from "react";

import { authApi } from "../../api/authApi";
import { Alert } from "../../components/Alert";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";

export function ChangePasswordCard() {
  const { user } = useAuth();
  const { showToast } = useToast();
  const [form, setForm] = useState({
    current_password: "",
    new_password: "",
    new_password_confirm: "",
  });
  const [errors, setErrors] = useState({});
  const [errorMessage, setErrorMessage] = useState("");
  const [submitting, setSubmitting] = useState(false);

  if (!user?.has_usable_password) {
    return (
      <Card>
        <h2 className="text-lg font-semibold text-ink">Password</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Your account currently signs in with Google. Use the forgot password flow if you would
          like to set a separate password.
        </p>
      </Card>
    );
  }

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
      await authApi.changePassword(form);
      setForm({ current_password: "", new_password: "", new_password_confirm: "" });
      showToast("Password updated. Other sessions have been signed out.", "success");
    } catch (err) {
      setErrorMessage(err.message);
      setErrors(err.fields || {});
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card>
      <div className="mb-4">
        <h2 className="text-lg font-semibold text-ink">Change password</h2>
        <p className="text-sm text-ink-muted">
          Updating your password signs out your other active sessions.
        </p>
      </div>
      {errorMessage && (
        <Alert variant="danger" className="mb-4">
          {errorMessage}
        </Alert>
      )}
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input
          label="Current password"
          name="current_password"
          type="password"
          autoComplete="current-password"
          value={form.current_password}
          onChange={handleChange}
          error={errors.current_password}
          required
        />
        <div className="grid gap-4 sm:grid-cols-2">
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
        </div>
        <Button type="submit" loading={submitting}>
          Update password
        </Button>
      </form>
    </Card>
  );
}
