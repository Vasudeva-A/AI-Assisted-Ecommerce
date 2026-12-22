import { Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { useToast } from "../../hooks/useToast";

export function AdminCategoriesPage() {
  const { showToast } = useToast();
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [error, setError] = useState("");
  const [catForm, setCatForm] = useState({ name: "", slug: "", parent: "" });
  const [brandForm, setBrandForm] = useState({ name: "", slug: "" });

  const loadAll = useCallback(async () => {
    setError("");
    try {
      const [cRes, bRes] = await Promise.all([adminApi.listCategories(), adminApi.listBrands()]);
      setCategories(cRes.categories || []);
      setBrands(bRes.brands || []);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleAddCategory = async (event) => {
    event.preventDefault();
    try {
      await adminApi.createCategory({ ...catForm, parent: catForm.parent || null });
      setCatForm({ name: "", slug: "", parent: "" });
      showToast("Category created.", "success");
      await loadAll();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleDeleteCategory = async (id) => {
    try {
      await adminApi.deleteCategory(id);
      showToast("Category deleted.", "info");
      await loadAll();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleAddBrand = async (event) => {
    event.preventDefault();
    try {
      await adminApi.createBrand(brandForm);
      setBrandForm({ name: "", slug: "" });
      showToast("Brand created.", "success");
      await loadAll();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleDeleteBrand = async (id) => {
    try {
      await adminApi.deleteBrand(id);
      showToast("Brand deleted.", "info");
      await loadAll();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-ink">Categories & Brands</h1>
        <p className="text-sm text-ink-muted">Organize the storefront taxonomy.</p>
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      <div className="grid gap-6 lg:grid-cols-2">
        <Card className="space-y-4">
          <h2 className="text-base font-semibold text-ink">Categories</h2>
          <form onSubmit={handleAddCategory} className="grid gap-2 sm:grid-cols-3">
            <Input
              placeholder="Name"
              value={catForm.name}
              onChange={(e) => setCatForm((p) => ({ ...p, name: e.target.value }))}
              required
            />
            <Input
              placeholder="slug"
              value={catForm.slug}
              onChange={(e) => setCatForm((p) => ({ ...p, slug: e.target.value }))}
              required
            />
            <Button type="submit" size="md">
              <Plus className="h-4 w-4" />
              <span>Add</span>
            </Button>
          </form>

          <div className="divide-y divide-line text-sm">
            {categories.map((cat) => (
              <div key={cat.id} className="flex items-center justify-between py-2.5">
                <div>
                  <p className="font-medium text-ink">
                    {cat.parent_name ? `${cat.parent_name} / ` : ""}
                    {cat.name}
                  </p>
                  <p className="font-mono text-xs text-ink-subtle">
                    {cat.slug} ({cat.product_count} products)
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={cat.is_active ? "success" : "danger"}>
                    {cat.is_active ? "Active" : "Hidden"}
                  </Badge>
                  <button
                    type="button"
                    aria-label={`Delete ${cat.name}`}
                    onClick={() => handleDeleteCategory(cat.id)}
                    className="rounded p-1.5 text-ink-subtle hover:bg-danger-soft hover:text-danger cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>

        <Card className="space-y-4">
          <h2 className="text-base font-semibold text-ink">Brands</h2>
          <form onSubmit={handleAddBrand} className="grid gap-2 sm:grid-cols-3">
            <Input
              placeholder="Name"
              value={brandForm.name}
              onChange={(e) => setBrandForm((p) => ({ ...p, name: e.target.value }))}
              required
            />
            <Input
              placeholder="slug"
              value={brandForm.slug}
              onChange={(e) => setBrandForm((p) => ({ ...p, slug: e.target.value }))}
              required
            />
            <Button type="submit" size="md">
              <Plus className="h-4 w-4" />
              <span>Add</span>
            </Button>
          </form>

          <div className="divide-y divide-line text-sm">
            {brands.map((brand) => (
              <div key={brand.id} className="flex items-center justify-between py-2.5">
                <div>
                  <p className="font-medium text-ink">{brand.name}</p>
                  <p className="font-mono text-xs text-ink-subtle">
                    {brand.slug} ({brand.product_count} products)
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Badge tone={brand.is_active ? "success" : "danger"}>
                    {brand.is_active ? "Active" : "Hidden"}
                  </Badge>
                  <button
                    type="button"
                    aria-label={`Delete ${brand.name}`}
                    onClick={() => handleDeleteBrand(brand.id)}
                    className="rounded p-1.5 text-ink-subtle hover:bg-danger-soft hover:text-danger cursor-pointer"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}
