import { ImagePlus, Pencil, Plus, Search, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { adminApi } from "../../api/adminApi";
import { Alert } from "../../components/Alert";
import { Badge } from "../../components/Badge";
import { Button } from "../../components/Button";
import { Card } from "../../components/Card";
import { Input } from "../../components/Input";
import { Modal } from "../../components/Modal";
import { Pagination } from "../../components/Pagination";
import { TableSkeleton } from "../../components/Skeleton";
import { useDebounce } from "../../hooks/useDebounce";
import { useToast } from "../../hooks/useToast";
import { formatPrice } from "../../utils/format";

const EMPTY_PRODUCT = {
  name: "",
  slug: "",
  description: "",
  category: "",
  brand: "",
  base_price: "",
  is_active: true,
  is_featured: false,
};

export function AdminProductsPage() {
  const { showToast } = useToast();
  const [products, setProducts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [brands, setBrands] = useState([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const debouncedSearch = useDebounce(search, 300);

  const [productModalOpen, setProductModalOpen] = useState(false);
  const [editingProduct, setEditingProduct] = useState(null);
  const [form, setForm] = useState(EMPTY_PRODUCT);
  const [saving, setSaving] = useState(false);

  const [detailProduct, setDetailProduct] = useState(null);
  const [newVariant, setNewVariant] = useState({
    sku: "",
    color: "",
    size: "",
    price: "",
    stock_qty: 0,
    low_stock_threshold: 5,
  });

  const loadProducts = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await adminApi.listProducts({ q: debouncedSearch.trim(), page });
      setProducts(res.results || []);
      setCount(res.count || 0);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, page]);

  useEffect(() => {
    loadProducts();
  }, [loadProducts]);

  useEffect(() => {
    Promise.all([adminApi.listCategories(), adminApi.listBrands()])
      .then(([catRes, brandRes]) => {
        setCategories(catRes.categories || []);
        setBrands(brandRes.brands || []);
      })
      .catch(() => {});
  }, []);

  const openCreate = () => {
    setEditingProduct(null);
    setForm({ ...EMPTY_PRODUCT, category: categories[0]?.id || "" });
    setProductModalOpen(true);
  };

  const openEdit = (product) => {
    setEditingProduct(product);
    setForm({
      name: product.name,
      slug: product.slug,
      description: product.description || "",
      category: product.category || "",
      brand: product.brand || "",
      base_price: product.base_price,
      is_active: product.is_active,
      is_featured: product.is_featured,
    });
    setProductModalOpen(true);
  };

  const handleSaveProduct = async (event) => {
    event.preventDefault();
    setSaving(true);
    try {
      const payload = { ...form, brand: form.brand || null };
      if (editingProduct) {
        await adminApi.updateProduct(editingProduct.id, payload);
        showToast("Product updated.", "success");
      } else {
        await adminApi.createProduct(payload);
        showToast("Product created.", "success");
      }
      setProductModalOpen(false);
      await loadProducts();
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      setSaving(false);
    }
  };

  const openManageDetail = async (productId) => {
    try {
      const res = await adminApi.getProduct(productId);
      setDetailProduct(res.product);
      setNewVariant({
        sku: "",
        color: "",
        size: "",
        price: res.product.base_price,
        stock_qty: 0,
        low_stock_threshold: 5,
      });
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleAddVariant = async (event) => {
    event.preventDefault();
    if (!detailProduct) return;
    try {
      await adminApi.createVariant(detailProduct.id, newVariant);
      showToast("Variant added.", "success");
      await openManageDetail(detailProduct.id);
      await loadProducts();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleQuickStock = async (variantId, nextStock) => {
    try {
      await adminApi.updateVariant(variantId, { stock_qty: Math.max(0, Number(nextStock)) });
      showToast("Stock updated.", "success");
      await openManageDetail(detailProduct.id);
      await loadProducts();
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  const handleImageUpload = async (event) => {
    const file = event.target.files?.[0];
    if (!file || !detailProduct) return;
    const formData = new FormData();
    formData.append("image", file);
    formData.append("is_primary", String(detailProduct.images.length === 0));
    try {
      await adminApi.uploadProductImage(detailProduct.id, formData);
      showToast("Image uploaded.", "success");
      await openManageDetail(detailProduct.id);
    } catch (err) {
      showToast(err.message, "danger");
    } finally {
      event.target.value = "";
    }
  };

  const handleDeleteImage = async (imageId) => {
    try {
      await adminApi.deleteProductImage(imageId);
      showToast("Image deleted.", "info");
      await openManageDetail(detailProduct.id);
    } catch (err) {
      showToast(err.message, "danger");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-ink">Products</h1>
          <p className="text-sm text-ink-muted">Manage products, variants, stock, and images.</p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          <span>New product</span>
        </Button>
      </div>

      <div className="relative max-w-xs">
        <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-subtle" />
        <input
          type="search"
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(1);
          }}
          placeholder="Search products..."
          aria-label="Search products"
          className="w-full rounded-lg border border-line-strong bg-surface py-2 pl-9 pr-3 text-sm text-ink focus:border-accent"
        />
      </div>

      {error && <Alert variant="danger">{error}</Alert>}

      {loading ? (
        <TableSkeleton rows={6} columns={6} />
      ) : (
        <Card className="overflow-x-auto p-0">
          <table className="w-full min-w-[680px] text-left text-sm">
            <thead className="border-b border-line bg-surface-muted text-xs text-ink-subtle">
              <tr>
                <th className="px-4 py-3 font-medium">Product</th>
                <th className="px-4 py-3 font-medium">Category</th>
                <th className="px-4 py-3 font-medium">Base price</th>
                <th className="px-4 py-3 font-medium">Stock</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {products.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-ink-muted">
                    No products found.
                  </td>
                </tr>
              ) : (
                products.map((product) => (
                  <tr key={product.id}>
                    <td className="px-4 py-3">
                      <p className="font-medium text-ink">{product.name}</p>
                      <p className="font-mono text-xs text-ink-subtle">{product.slug}</p>
                    </td>
                    <td className="px-4 py-3 text-ink-muted">{product.category_name}</td>
                    <td className="px-4 py-3 text-ink">{formatPrice(product.base_price)}</td>
                    <td className="px-4 py-3 text-ink-muted">
                      {product.total_stock} ({product.variant_count} var)
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={product.is_active ? "success" : "danger"}>
                        {product.is_active ? "Active" : "Hidden"}
                      </Badge>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3 text-right">
                      <div className="inline-flex gap-1">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => openManageDetail(product.id)}
                        >
                          Stock & Images
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Edit ${product.name}`}
                          onClick={() => openEdit(product)}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </Card>
      )}
      <Pagination page={page} totalCount={count} pageSize={20} onPageChange={setPage} />

      <Modal
        open={productModalOpen}
        title={editingProduct ? "Edit product" : "New product"}
        onClose={() => setProductModalOpen(false)}
      >
        <form onSubmit={handleSaveProduct} className="space-y-3">
          <Input
            label="Name"
            value={form.name}
            onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
            required
          />
          <Input
            label="Slug"
            value={form.slug}
            onChange={(e) => setForm((p) => ({ ...p, slug: e.target.value }))}
            required
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <div className="space-y-1.5">
              <label
                htmlFor="admin-product-category"
                className="block text-sm font-medium text-ink"
              >
                Category
              </label>
              <select
                id="admin-product-category"
                value={form.category}
                onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}
                required
                className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                <option value="">Select</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="space-y-1.5">
              <label htmlFor="admin-product-brand" className="block text-sm font-medium text-ink">
                Brand
              </label>
              <select
                id="admin-product-brand"
                value={form.brand}
                onChange={(e) => setForm((p) => ({ ...p, brand: e.target.value }))}
                className="w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-ink"
              >
                <option value="">None</option>
                {brands.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.name}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <Input
            label="Base price (INR)"
            type="number"
            step="0.01"
            min="0"
            value={form.base_price}
            onChange={(e) => setForm((p) => ({ ...p, base_price: e.target.value }))}
            required
          />
          <div className="flex gap-4 pt-1 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_active}
                onChange={(e) => setForm((p) => ({ ...p, is_active: e.target.checked }))}
                className="accent-accent"
              />
              <span>Active</span>
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={form.is_featured}
                onChange={(e) => setForm((p) => ({ ...p, is_featured: e.target.checked }))}
                className="accent-accent"
              />
              <span>Featured</span>
            </label>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setProductModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" loading={saving}>
              Save
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(detailProduct)}
        title={detailProduct ? `Manage: ${detailProduct.name}` : ""}
        onClose={() => setDetailProduct(null)}
      >
        {detailProduct && (
          <div className="max-h-[70vh] space-y-5 overflow-y-auto pr-1 text-sm">
            <div className="space-y-2">
              <h3 className="font-semibold text-ink">Variants & stock</h3>
              <div className="space-y-2">
                {detailProduct.variants.map((v) => (
                  <div
                    key={v.id}
                    className="flex items-center justify-between gap-2 rounded-lg border border-line p-2.5"
                  >
                    <div className="min-w-0">
                      <p className="font-mono text-xs font-medium text-ink">{v.sku}</p>
                      <p className="text-xs text-ink-subtle">
                        {[v.color, v.size].filter(Boolean).join(" / ")} - {formatPrice(v.price)}
                      </p>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <input
                        type="number"
                        min="0"
                        defaultValue={v.stock_qty}
                        aria-label={`Stock for ${v.sku}`}
                        onBlur={(e) => {
                          if (Number(e.target.value) !== v.stock_qty) {
                            handleQuickStock(v.id, e.target.value);
                          }
                        }}
                        className="w-16 rounded border border-line-strong bg-surface px-2 py-1 text-xs text-ink"
                      />
                    </div>
                  </div>
                ))}
              </div>

              <form
                onSubmit={handleAddVariant}
                className="grid grid-cols-2 gap-2 rounded-lg bg-surface-muted p-3"
              >
                <Input
                  placeholder="SKU"
                  value={newVariant.sku}
                  onChange={(e) => setNewVariant((p) => ({ ...p, sku: e.target.value }))}
                  required
                />
                <Input
                  placeholder="Price"
                  type="number"
                  step="0.01"
                  value={newVariant.price}
                  onChange={(e) => setNewVariant((p) => ({ ...p, price: e.target.value }))}
                  required
                />
                <Input
                  placeholder="Color"
                  value={newVariant.color}
                  onChange={(e) => setNewVariant((p) => ({ ...p, color: e.target.value }))}
                />
                <Input
                  placeholder="Size"
                  value={newVariant.size}
                  onChange={(e) => setNewVariant((p) => ({ ...p, size: e.target.value }))}
                />
                <Input
                  placeholder="Stock"
                  type="number"
                  min="0"
                  value={newVariant.stock_qty}
                  onChange={(e) => setNewVariant((p) => ({ ...p, stock_qty: e.target.value }))}
                />
                <Button type="submit" size="sm">
                  Add variant
                </Button>
              </form>
            </div>

            <div className="space-y-2 border-t border-line pt-4">
              <div className="flex items-center justify-between">
                <h3 className="font-semibold text-ink">Images</h3>
                <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line-strong px-2.5 py-1 text-xs font-medium text-ink hover:bg-surface-muted">
                  <ImagePlus className="h-3.5 w-3.5" />
                  <span>Upload</span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    onChange={handleImageUpload}
                    className="hidden"
                  />
                </label>
              </div>
              <div className="grid grid-cols-3 gap-2">
                {detailProduct.images.map((img) => (
                  <div
                    key={img.id}
                    className="relative overflow-hidden rounded-lg border border-line"
                  >
                    <img
                      src={img.url}
                      alt={img.alt_text || detailProduct.name}
                      className="h-20 w-full object-cover"
                    />
                    <button
                      type="button"
                      aria-label="Delete image"
                      onClick={() => handleDeleteImage(img.id)}
                      className="absolute right-1 top-1 rounded bg-black/60 p-1 text-white hover:bg-danger cursor-pointer"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
