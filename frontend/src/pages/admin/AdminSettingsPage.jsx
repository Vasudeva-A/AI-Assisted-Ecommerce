import { useEffect, useState } from "react";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Spinner } from "../../components/Spinner";
import { useToast } from "../../hooks/useToast";

export function AdminSettingsPage() {
  const { showToast } = useToast();
  const [form, setForm] = useState({
    store_name: "",
    contact_email: "",
    contact_phone: "",
    shipping_fee: "99.00",
    free_shipping_threshold: "1999.00",
    return_window_days: 14,
  });
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    adminApi
      .getSettings()
      .then((res) => setForm(res.settings))
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, []);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setError("");
    try {
      const res = await adminApi.updateSettings({
        store_name: form.store_name,
        contact_email: form.contact_email,
        contact_phone: form.contact_phone,
        shipping_fee: form.shipping_fee,
        free_shipping_threshold: form.free_shipping_threshold,
        return_window_days: Number(form.return_window_days),
      });
      setForm(res.settings);
      showToast("Site settings saved.", "success");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <Spinner label="Loading settings..." />;
  }

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Site Settings</h1>
        <p className="text-sm text-ink-muted">
          Applied immediately across cart, checkout, returns, and invoices. No secrets are stored
          here.
        </p>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      <Card className="max-w-2xl">
        <form onSubmit={handleSubmit} className="space-y-4">
          <Input
            label="Store name"
            value={form.store_name}
            onChange={(e) => setForm((p) => ({ ...p, store_name: e.target.value }))}
            required
          />
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Contact email"
              type="email"
              value={form.contact_email}
              onChange={(e) => setForm((p) => ({ ...p, contact_email: e.target.value }))}
            />
            <Input
              label="Contact phone"
              value={form.contact_phone}
              onChange={(e) => setForm((p) => ({ ...p, contact_phone: e.target.value }))}
            />
          </div>
          <div className="grid gap-4 sm:grid-cols-3">
            <Input
              label="Shipping fee (INR)"
              type="number"
              step="0.01"
              min="0"
              value={form.shipping_fee}
              onChange={(e) => setForm((p) => ({ ...p, shipping_fee: e.target.value }))}
              required
            />
            <Input
              label="Free shipping limit (INR)"
              type="number"
              step="0.01"
              min="0"
              value={form.free_shipping_threshold}
              onChange={(e) => setForm((p) => ({ ...p, free_shipping_threshold: e.target.value }))}
              required
            />
            <Input
              label="Return window (days)"
              type="number"
              min="1"
              max="365"
              value={form.return_window_days}
              onChange={(e) => setForm((p) => ({ ...p, return_window_days: e.target.value }))}
              required
            />
          </div>
          <Button type="submit" loading={saving}>
            Save settings
          </Button>
        </form>
      </Card>
    </div>
  );
}
