import { MapPin, Pencil, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { accountApi } from "../api/accountApi";
import { Alert } from "../components/Alert";
import { Badge } from "../components/Badge";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Spinner } from "../components/Spinner";
import { AddressFormModal } from "../features/account/AddressFormModal";
import { useToast } from "../hooks/useToast";

export function AddressesPage() {
  const { showToast } = useToast();
  const [addresses, setAddresses] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);

  const loadAddresses = useCallback(async () => {
    setError("");
    try {
      const res = await accountApi.listAddresses();
      setAddresses(res.addresses);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAddresses();
  }, [loadAddresses]);

  const handleOpenCreate = () => {
    setEditing(null);
    setModalOpen(true);
  };

  const handleOpenEdit = (address) => {
    setEditing(address);
    setModalOpen(true);
  };

  const handleSave = async (data) => {
    if (editing) {
      await accountApi.updateAddress(editing.id, data);
      showToast("Address updated.", "success");
    } else {
      await accountApi.createAddress(data);
      showToast("Address added.", "success");
    }
    await loadAddresses();
  };

  const handleDelete = async (id) => {
    try {
      await accountApi.deleteAddress(id);
      showToast("Address removed.", "info");
      await loadAddresses();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleSetDefault = async (id) => {
    try {
      await accountApi.setDefaultAddress(id);
      showToast("Default address updated.", "success");
      await loadAddresses();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  if (loading) {
    return <Spinner label="Loading addresses..." />;
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-xl font-semibold text-ink">Saved addresses</h2>
          <p className="text-sm text-ink-muted">Manage shipping addresses for checkout.</p>
        </div>
        <Button onClick={handleOpenCreate}>
          <Plus className="h-4 w-4" />
          <span>Add address</span>
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {addresses.length === 0 ? (
        <Card className="flex flex-col items-center justify-center gap-3 py-12 text-center">
          <div className="inline-flex h-12 w-12 items-center justify-center rounded-2xl bg-surface-muted text-ink-subtle">
            <MapPin className="h-5 w-5" />
          </div>
          <div className="space-y-1">
            <h3 className="text-base font-semibold text-ink">No addresses saved</h3>
            <p className="text-sm text-ink-muted">Add a shipping address to speed up checkout.</p>
          </div>
          <Button variant="secondary" onClick={handleOpenCreate}>
            Add your first address
          </Button>
        </Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {addresses.map((address) => (
            <Card key={address.id} className="flex flex-col justify-between gap-4">
              <div className="space-y-1.5 text-sm">
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-ink">{address.label}</span>
                  {address.is_default && <Badge tone="accent">Default</Badge>}
                </div>
                <p className="font-medium text-ink">{address.recipient_name}</p>
                <p className="text-ink-muted">{address.line1}</p>
                {address.line2 && <p className="text-ink-muted">{address.line2}</p>}
                <p className="text-ink-muted">
                  {address.city}, {address.state} {address.postal_code}
                </p>
                <p className="text-ink-muted">{address.country}</p>
                <p className="pt-1 text-xs text-ink-subtle">{address.phone}</p>
              </div>

              <div className="flex flex-wrap items-center gap-2 border-t border-line pt-3">
                {!address.is_default && (
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => handleSetDefault(address.id)}
                  >
                    Set default
                  </Button>
                )}
                <Button variant="ghost" size="sm" onClick={() => handleOpenEdit(address)}>
                  <Pencil className="h-3.5 w-3.5" />
                  <span>Edit</span>
                </Button>
                <Button variant="ghost" size="sm" onClick={() => handleDelete(address.id)}>
                  <Trash2 className="h-3.5 w-3.5 text-danger" />
                  <span className="text-danger">Delete</span>
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <AddressFormModal
        open={modalOpen}
        initialAddress={editing}
        onClose={() => setModalOpen(false)}
        onSave={handleSave}
      />
    </div>
  );
}
