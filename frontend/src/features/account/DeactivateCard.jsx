import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { accountApi } from "../../api/accountApi";
import { Alert } from "../../components/Alert";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Modal } from "../../components/Modal";
import { useAuth } from "../../hooks/useAuth";
import { useToast } from "../../hooks/useToast";

export function DeactivateCard() {
  const { user, setUser } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState("");
  const [confirmText, setConfirmText] = useState("");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleDeactivate = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    try {
      await accountApi.deactivateAccount(
        user?.has_usable_password ? { password } : { confirm_text: confirmText }
      );
      setUser(null);
      setOpen(false);
      showToast("Your account has been deactivated.", "info");
      navigate("/");
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Card className="border-danger/30">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-lg font-semibold text-ink">Deactivate account</h2>
          <p className="text-sm text-ink-muted">
            Deactivating disables sign-in and revokes all active sessions immediately.
          </p>
        </div>
        <Button variant="danger" onClick={() => setOpen(true)}>
          Deactivate
        </Button>
      </div>

      <Modal open={open} title="Deactivate account" onClose={() => setOpen(false)}>
        <form onSubmit={handleDeactivate} className="space-y-4">
          <p className="text-sm text-ink-muted">
            This will sign you out everywhere and block future logins until support reactivates your
            account.
          </p>
          {error && <Alert variant="danger">{error}</Alert>}
          {user?.has_usable_password ? (
            <Input
              label="Current password"
              type="password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              autoComplete="current-password"
              required
            />
          ) : (
            <Input
              label='Type "DEACTIVATE" to confirm'
              type="text"
              value={confirmText}
              onChange={(event) => setConfirmText(event.target.value)}
              required
            />
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="danger" loading={submitting}>
              Confirm deactivation
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  );
}
