import { useEffect, useState } from "react";

import { Alert } from "../../components/Alert";
import { Button } from "../../components/Button";
import { Input } from "../../components/Input";
import { Modal } from "../../components/Modal";

const EMPTY_FORM = {
  label: "Home",
  recipient_name: "",
  phone: "",
  line1: "",
  line2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "India",
  is_default: false,
};

export function AddressFormModal({ open, initialAddress, onClose, onSave }) {
  const [form, setForm] = useState(EMPTY_FORM);
  const [errors, setErrors] = useState({});
  const [errorMessage, setErrorMessage] = useState("");
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (open) {
      setForm(
        initialAddress
          ? {
              label: initialAddress.label,
              recipient_name: initialAddress.recipient_name,
              phone: initialAddress.phone,
              line1: initialAddress.line1,
              line2: initialAddress.line2 || "",
              city: initialAddress.city,
              state: initialAddress.state,
              postal_code: initialAddress.postal_code,
              country: initialAddress.country,
              is_default: initialAddress.is_default,
            }
          : EMPTY_FORM
      );
      setErrors({});
      setErrorMessage("");
    }
  }, [open, initialAddress]);

  const handleChange = (event) => {
    const { name, type, value, checked } = event.target;
    setForm((prev) => ({ ...prev, [name]: type === "checkbox" ? checked : value }));
    setErrors((prev) => ({ ...prev, [name]: "" }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setErrorMessage("");
    setErrors({});
    try {
      await onSave(form);
      onClose();
    } catch (err) {
      setErrorMessage(err.message);
      setErrors(err.fields || {});
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal open={open} title={initialAddress ? "Edit address" : "Add address"} onClose={onClose}>
      <form onSubmit={handleSubmit} className="space-y-3">
        {errorMessage && <Alert variant="danger">{errorMessage}</Alert>}
        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="Label"
            name="label"
            value={form.label}
            onChange={handleChange}
            error={errors.label}
            required
          />
          <Input
            label="Phone"
            name="phone"
            value={form.phone}
            onChange={handleChange}
            error={errors.phone}
            required
          />
        </div>
        <Input
          label="Recipient name"
          name="recipient_name"
          value={form.recipient_name}
          onChange={handleChange}
          error={errors.recipient_name}
          required
        />
        <Input
          label="Address line 1"
          name="line1"
          value={form.line1}
          onChange={handleChange}
          error={errors.line1}
          required
        />
        <Input
          label="Address line 2 (optional)"
          name="line2"
          value={form.line2}
          onChange={handleChange}
          error={errors.line2}
        />
        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="City"
            name="city"
            value={form.city}
            onChange={handleChange}
            error={errors.city}
            required
          />
          <Input
            label="State"
            name="state"
            value={form.state}
            onChange={handleChange}
            error={errors.state}
            required
          />
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Input
            label="Postal code"
            name="postal_code"
            value={form.postal_code}
            onChange={handleChange}
            error={errors.postal_code}
            required
          />
          <Input
            label="Country"
            name="country"
            value={form.country}
            onChange={handleChange}
            error={errors.country}
            required
          />
        </div>
        <label className="flex items-center gap-2 pt-1 text-sm text-ink">
          <input
            type="checkbox"
            name="is_default"
            checked={form.is_default}
            onChange={handleChange}
            className="h-4 w-4 rounded border-line-strong accent-accent"
          />
          <span>Set as default shipping address</span>
        </label>
        <div className="flex justify-end gap-2 pt-3">
          <Button variant="secondary" onClick={onClose}>
            Cancel
          </Button>
          <Button type="submit" loading={saving}>
            Save address
          </Button>
        </div>
      </form>
    </Modal>
  );
}
