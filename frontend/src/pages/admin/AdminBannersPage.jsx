import { Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Modal } from "../../components/Modal";
import { Spinner } from "../../components/Spinner";
import { useToast } from "../../hooks/useToast";

export function AdminBannersPage() {
  const { showToast } = useToast();
  const [banners, setBanners] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({
    title: "",
    subtitle: "",
    link_url: "/products",
    sort_order: 0,
    starts_at: "",
    expires_at: "",
    is_active: true,
  });
  const [imageFile, setImageFile] = useState(null);
  const [saving, setSaving] = useState(false);

  const loadBanners = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listBanners();
      setBanners(res.banners || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadBanners();
  }, [loadBanners]);

  const handleCreate = async (event) => {
    event.preventDefault();
    if (!imageFile) {
      showToast("Please select a banner image.", "danger");
      return;
    }
    setSaving(true);
    try {
      const fd = new FormData();
      fd.append("title", form.title);
      fd.append("subtitle", form.subtitle);
      fd.append("link_url", form.link_url);
      fd.append("sort_order", String(form.sort_order));
      fd.append("is_active", String(form.is_active));
      fd.append("image", imageFile);
      if (form.starts_at) fd.append("starts_at", `${form.starts_at}T00:00:00Z`);
      if (form.expires_at) fd.append("expires_at", `${form.expires_at}T23:59:59Z`);
      await adminApi.createBanner(fd);
      showToast("Banner created.", "success");
      setModalOpen(false);
      setImageFile(null);
      setForm({
        title: "",
        subtitle: "",
        link_url: "/products",
        sort_order: 0,
        starts_at: "",
        expires_at: "",
        is_active: true,
      });
      await loadBanners();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async (banner) => {
    try {
      await adminApi.updateBanner(banner.id, { is_active: !banner.is_active });
      showToast("Banner updated.", "success");
      await loadBanners();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleDelete = async (id) => {
    try {
      await adminApi.deleteBanner(id);
      showToast("Banner deleted.", "info");
      await loadBanners();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Banners</h1>
          <p className="text-sm text-ink-muted">
            Schedule storefront promotional banners shown on the home page.
          </p>
        </div>
        <Button onClick={() => setModalOpen(true)}>
          <Plus className="h-4 w-4" />
          <span>New banner</span>
        </Button>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <Spinner label="Loading banners..." />
      ) : banners.length === 0 ? (
        <Card className="py-10 text-center text-sm text-ink-muted">No banners uploaded yet.</Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {banners.map((banner) => (
            <Card key={banner.id} className="overflow-hidden p-0">
              <img
                src={banner.image_url}
                alt={banner.title}
                className="h-40 w-full bg-surface-muted object-cover"
              />
              <div className="space-y-2 p-4">
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-semibold text-ink">{banner.title}</h2>
                  <Badge tone={banner.is_active ? "success" : "danger"}>
                    {banner.is_active ? "Active" : "Hidden"}
                  </Badge>
                </div>
                {banner.subtitle && <p className="text-xs text-ink-muted">{banner.subtitle}</p>}
                <p className="font-mono text-xs text-ink-subtle">
                  Order {banner.sort_order} · Link: {banner.link_url || "none"}
                </p>
                <div className="flex gap-2 pt-2">
                  <Button variant="secondary" size="sm" onClick={() => handleToggle(banner)}>
                    {banner.is_active ? "Hide" : "Show"}
                  </Button>
                  <Button variant="ghost" size="sm" onClick={() => handleDelete(banner.id)}>
                    <Trash2 className="h-3.5 w-3.5 text-danger" />
                    <span className="text-danger">Delete</span>
                  </Button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Modal open={modalOpen} title="New banner" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-3">
          <Input
            label="Title"
            value={form.title}
            onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
            required
          />
          <Input
            label="Subtitle (optional)"
            value={form.subtitle}
            onChange={(e) => setForm((p) => ({ ...p, subtitle: e.target.value }))}
          />
          <Input
            label="Link URL (/path or https://...)"
            value={form.link_url}
            onChange={(e) => setForm((p) => ({ ...p, link_url: e.target.value }))}
          />
          <div className="grid gap-3 sm:grid-cols-3">
            <Input
              label="Sort order"
              type="number"
              min="0"
              value={form.sort_order}
              onChange={(e) => setForm((p) => ({ ...p, sort_order: Number(e.target.value) }))}
            />
            <Input
              label="Start date"
              type="date"
              value={form.starts_at}
              onChange={(e) => setForm((p) => ({ ...p, starts_at: e.target.value }))}
            />
            <Input
              label="End date"
              type="date"
              value={form.expires_at}
              onChange={(e) => setForm((p) => ({ ...p, expires_at: e.target.value }))}
            />
          </div>
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-ink">Image (JPG, PNG, WebP)</label>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(e) => setImageFile(e.target.files?.[0] || null)}
              required
              className="block w-full text-sm text-ink-muted"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Save banner
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
