"use client";

import { Boxes, PackagePlus, Pencil, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { FxNote } from "@/components/fx-note";
import { useDisplayMoney, useSession } from "@/components/session";
import { Badge, Button, Check, DialogButtons, EmptyState, Field, Input, Modal, Notice, Pager, Select, Table, Textarea, td } from "@/components/ui";
import { api, qs, type Category, type Item, type Paginated, type TaxRate } from "@/lib/api";
import { format } from "@/lib/i18n";

const PAGE = 50;

export default function ItemsPage() {
  const { t, number } = usePreferences();
  // Prices and balances in the currency picked in the top bar (≈); forms keep the business currency.
  const money = useDisplayMoney();
  const { canManage } = useSession();
  const [search, setSearch] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [lowOnly, setLowOnly] = useState(false);
  const [archived, setArchived] = useState(false);
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<Item> | null>(null);
  const [categories, setCategories] = useState<Category[]>([]);
  const [taxes, setTaxes] = useState<TaxRate[]>([]);
  const [editing, setEditing] = useState<Partial<Item> | null>(null);
  const [adjusting, setAdjusting] = useState<Item | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(() => {
    api<Paginated<Item>>(`/items${qs({ search, category_id: categoryId, low_stock: lowOnly || undefined, active_only: !archived || undefined, limit: PAGE, offset })}`)
      .then((p) => {
        setPage(p);
        setError(false);
      })
      .catch(() => setError(true));
  }, [search, categoryId, lowOnly, archived, offset]);

  useEffect(() => {
    const id = setTimeout(load, 200);
    return () => clearTimeout(id);
  }, [load]);

  useEffect(() => {
    Promise.all([api<Category[]>("/categories"), api<TaxRate[]>("/tax-rates")]).then(([c, tx]) => {
      setCategories(c);
      setTaxes(tx);
    });
  }, []);

  const remove = async (item: Item) => {
    if (!window.confirm(format(t.com.confirmDelete, { name: item.name }))) return;
    await api(`/items/${item.id}`, { method: "DELETE" }).catch(() => setError(true));
    load();
  };

  const catName = (id: string | null) => categories.find((c) => c.id === id)?.name;
  const filtersOn = search || categoryId || lowOnly;

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={t.catalog.itemsTitle} subtitle={t.modules.items}>
        <Button onClick={() => setEditing({ kind: "product", unit: "pcs", is_active: true, tax_rate_id: taxes.find((x) => x.is_default)?.id ?? null })}>
          <Plus className="size-4" aria-hidden /> {t.catalog.newItem}
        </Button>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-3">
        <Input className="max-w-xs" placeholder={t.com.search} value={search} onChange={(e) => (setSearch(e.target.value), setOffset(0))} aria-label={t.com.search} />
        <Select className="max-w-52" value={categoryId} onChange={(e) => (setCategoryId(e.target.value), setOffset(0))} aria-label={t.catalog.category}>
          <option value="">{`${t.catalog.category}: ${t.com.all}`}</option>
          {categories.map((c) => (
            <option key={c.id} value={c.id}>
              {c.name}
            </option>
          ))}
        </Select>
        <Check label={t.catalog.lowStockOnly} checked={lowOnly} onChange={(v) => (setLowOnly(v), setOffset(0))} />
        <Check label={t.catalog.showArchived} checked={archived} onChange={(v) => (setArchived(v), setOffset(0))} />
      </div>
      {error && <Notice tone="error">{t.common.error}</Notice>}

      {page && page.total === 0 && !filtersOn ? (
        <EmptyState icon={Boxes} title={t.catalog.itemsTitle} text={t.catalog.noItems} />
      ) : (
        <Table head={[t.com.name, t.catalog.category, t.catalog.salePrice, t.catalog.purchasePrice, t.catalog.stock, t.com.actions]}>
          {page?.items.map((item) => (
            <tr key={item.id} className={item.is_active ? "" : "opacity-60"}>
              <td className={td}>
                <p className="font-medium">
                  {item.name} {!item.is_active && <Badge>{t.catalog.archived}</Badge>}
                </p>
                <p className="text-xs text-muted">
                  {item.kind === "service" ? t.catalog.service : t.catalog.product}
                  {item.sku && ` · ${item.sku}`}
                </p>
              </td>
              <td className={`${td} text-muted`}>{catName(item.category_id) ?? "—"}</td>
              <td className={`${td} tabular-nums`}>{money.fmt(item.sale_price)}</td>
              <td className={`${td} tabular-nums text-muted`}>{money.fmt(item.purchase_price)}</td>
              <td className={`${td} whitespace-nowrap tabular-nums`}>
                {item.kind === "service" ? (
                  "—"
                ) : (
                  <span className="inline-flex items-center gap-1.5">
                    {number(item.stock_quantity)} {item.unit}
                    {item.low_stock && <Badge tone="warning">{t.catalog.lowStock}</Badge>}
                  </span>
                )}
              </td>
              <td className={td}>
                <div className="flex gap-1">
                  <Button size="sm" variant="ghost" aria-label={t.com.edit} onClick={() => setEditing(item)}>
                    <Pencil className="size-4" aria-hidden />
                  </Button>
                  {item.kind === "product" && (
                    <Button size="sm" variant="ghost" aria-label={t.catalog.adjustStock} title={t.catalog.adjustStock} onClick={() => setAdjusting(item)}>
                      <PackagePlus className="size-4" aria-hidden />
                    </Button>
                  )}
                  {canManage && item.is_active && (
                    <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => remove(item)}>
                      <Trash2 className="size-4 text-critical" aria-hidden />
                    </Button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}
      <FxNote money={money} />
      {page && <Pager offset={offset} limit={PAGE} total={page.total} onChange={setOffset} />}
      {canManage && <p className="text-xs text-muted">{t.catalog.archivedNote}</p>}

      {editing && <ItemDialog value={editing} categories={categories} taxes={taxes} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
      {adjusting && <AdjustDialog item={adjusting} onClose={() => setAdjusting(null)} onSaved={() => (setAdjusting(null), load())} />}
    </div>
  );
}

function ItemDialog({ value, categories, taxes, onClose, onSaved }: { value: Partial<Item>; categories: Category[]; taxes: TaxRate[]; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const { business } = useSession();
  const [form, setForm] = useState({
    kind: value.kind ?? "product",
    name: value.name ?? "",
    sku: value.sku ?? "",
    unit: value.unit ?? "pcs",
    description: value.description ?? "",
    category_id: value.category_id ?? "",
    tax_rate_id: value.tax_rate_id ?? "",
    sale_price: String(value.sale_price ?? ""),
    purchase_price: String(value.purchase_price ?? ""),
    stock_quantity: String(value.stock_quantity ?? 0),
    low_stock_threshold: String(value.low_stock_threshold ?? 0),
    is_active: value.is_active ?? true,
  });
  const [error, setError] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const body: Record<string, unknown> = {
      ...form,
      category_id: form.category_id || null,
      tax_rate_id: form.tax_rate_id || null,
      sale_price: Number(form.sale_price || 0),
      purchase_price: Number(form.purchase_price || 0),
      low_stock_threshold: Number(form.low_stock_threshold || 0),
      stock_quantity: Number(form.stock_quantity || 0),
    };
    if (value.id) delete body.stock_quantity; // stock changes go through adjustments and invoices
    try {
      await api(value.id ? `/items/${value.id}` : "/items", { method: value.id ? "PATCH" : "POST", body: JSON.stringify(body) });
      onSaved();
    } catch {
      setError(true);
    }
  };

  const priceHint = format(t.catalog.priceHint, { currency: business?.currency ?? "" });
  return (
    <Modal title={value.id ? value.name ?? t.com.edit : t.catalog.newItem} onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <Field label={t.com.name}>{(id) => <Input id={id} value={form.name} onChange={set("name")} required maxLength={150} autoFocus />}</Field>
        </div>
        <Field label={t.com.type}>
          {(id) => (
            <Select id={id} value={form.kind} onChange={set("kind")}>
              <option value="product">{t.catalog.product}</option>
              <option value="service">{t.catalog.service}</option>
            </Select>
          )}
        </Field>
        <Field label={t.catalog.sku}>{(id) => <Input id={id} value={form.sku} onChange={set("sku")} maxLength={60} />}</Field>
        <Field label={t.catalog.salePrice} hint={priceHint}>
          {(id) => <Input id={id} type="number" min={0} step="any" value={form.sale_price} onChange={set("sale_price")} required />}
        </Field>
        <Field label={t.catalog.purchasePrice} hint={priceHint}>
          {(id) => <Input id={id} type="number" min={0} step="any" value={form.purchase_price} onChange={set("purchase_price")} />}
        </Field>
        <Field label={t.catalog.category}>
          {(id) => (
            <Select id={id} value={form.category_id} onChange={set("category_id")}>
              <option value="">{t.com.none}</option>
              {categories.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t.catalog.taxRate}>
          {(id) => (
            <Select id={id} value={form.tax_rate_id} onChange={set("tax_rate_id")}>
              <option value="">{t.com.none}</option>
              {taxes.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name} ({x.rate} %)
                </option>
              ))}
            </Select>
          )}
        </Field>
        {form.kind === "product" && (
          <>
            {!value.id && (
              <Field label={t.catalog.openingStock}>{(id) => <Input id={id} type="number" step="any" value={form.stock_quantity} onChange={set("stock_quantity")} />}</Field>
            )}
            <Field label={t.catalog.unit}>{(id) => <Input id={id} value={form.unit} onChange={set("unit")} required maxLength={20} />}</Field>
            <Field label={t.catalog.lowStockThreshold}>
              {(id) => <Input id={id} type="number" min={0} step="any" value={form.low_stock_threshold} onChange={set("low_stock_threshold")} />}
            </Field>
          </>
        )}
        <div className="sm:col-span-2">
          <Field label={t.com.description}>{(id) => <Textarea id={id} rows={2} value={form.description} onChange={set("description")} maxLength={2000} />}</Field>
        </div>
        {value.id && (
          <div className="sm:col-span-2">
            <Check label={t.catalog.active} checked={form.is_active} onChange={(v) => setForm({ ...form, is_active: v })} />
          </div>
        )}
        {error && (
          <div className="sm:col-span-2">
            <Notice tone="error">{t.com.error}</Notice>
          </div>
        )}
        <div className="sm:col-span-2">
          <DialogButtons onClose={onClose} />
        </div>
      </form>
    </Modal>
  );
}

function AdjustDialog({ item, onClose, onSaved }: { item: Item; onClose: () => void; onSaved: () => void }) {
  const { t, number } = usePreferences();
  const [delta, setDelta] = useState("");
  const [error, setError] = useState(false);
  const next = item.stock_quantity + Number(delta || 0);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api(`/items/${item.id}/adjust-stock`, { method: "POST", body: JSON.stringify({ delta: Number(delta) }) });
      onSaved();
    } catch {
      setError(true);
    }
  };

  return (
    <Modal title={`${t.catalog.adjustStock} — ${item.name}`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={`${t.catalog.stock}: ${number(item.stock_quantity)} ${item.unit}`} hint={t.catalog.adjustHint}>
          {(id) => <Input id={id} type="number" step="any" value={delta} onChange={(e) => setDelta(e.target.value)} required autoFocus placeholder="+10 / -2" />}
        </Field>
        <p className="text-sm text-muted">{format(t.catalog.newStock, { qty: `${number(next)} ${item.unit}` })}</p>
        {error && <Notice tone="error">{t.com.error}</Notice>}
        <DialogButtons onClose={onClose} />
      </form>
    </Modal>
  );
}
