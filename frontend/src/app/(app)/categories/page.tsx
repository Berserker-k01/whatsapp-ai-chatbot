"use client";

import { FolderTree, Pencil, Percent, Plus, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Card, Check, DialogButtons, Field, Input, Modal, Notice } from "@/components/ui";
import { api, type Category, type TaxRate } from "@/lib/api";
import { format } from "@/lib/i18n";

type Editing = { kind: "category"; value: Partial<Category> } | { kind: "tax"; value: Partial<TaxRate> } | null;

export default function CategoriesPage() {
  const { t, number } = usePreferences();
  const { canManage } = useSession();
  const [categories, setCategories] = useState<Category[] | null>(null);
  const [taxes, setTaxes] = useState<TaxRate[] | null>(null);
  const [editing, setEditing] = useState<Editing>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    Promise.all([api<Category[]>("/categories"), api<TaxRate[]>("/tax-rates")])
      .then(([c, tx]) => {
        setCategories(c);
        setTaxes(tx);
      })
      .catch(() => setError(t.common.error));
  }, [t.common.error]);

  useEffect(() => {
    load();
  }, [load]);

  const remove = async (path: string, name: string) => {
    if (!window.confirm(format(t.com.confirmDelete, { name }))) return;
    try {
      await api(path, { method: "DELETE" });
      load();
    } catch {
      setError(t.common.error);
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <PageHeader title={t.catalog.categoriesTitle} subtitle={t.modules.categories} />
      {error && <Notice tone="error">{error}</Notice>}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card
          title={t.nav.categories}
          actions={
            <Button size="sm" onClick={() => setEditing({ kind: "category", value: {} })}>
              <Plus className="size-4" aria-hidden /> {t.catalog.newCategory}
            </Button>
          }
        >
          {categories?.length === 0 && <p className="text-sm text-muted">{t.catalog.noCategories}</p>}
          <ul className="divide-y divide-border">
            {categories?.map((c) => (
              <li key={c.id} className="flex items-center gap-3 py-2.5">
                <span className="grid size-8 place-items-center rounded-lg bg-brand-soft text-brand">
                  <FolderTree className="size-4" aria-hidden />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="truncate font-medium">{c.name}</p>
                  {c.description && <p className="truncate text-xs text-muted">{c.description}</p>}
                </div>
                <span className="text-xs text-muted">{format(t.catalog.itemCount, { count: number(c.item_count) })}</span>
                <Button size="sm" variant="ghost" aria-label={t.com.edit} onClick={() => setEditing({ kind: "category", value: c })}>
                  <Pencil className="size-4" aria-hidden />
                </Button>
                {canManage && (
                  <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => remove(`/categories/${c.id}`, c.name)}>
                    <Trash2 className="size-4 text-critical" aria-hidden />
                  </Button>
                )}
              </li>
            ))}
          </ul>
        </Card>

        <Card
          title={t.catalog.taxTitle}
          description={t.catalog.taxDesc}
          actions={
            canManage && (
              <Button size="sm" onClick={() => setEditing({ kind: "tax", value: { rate: 0, is_default: false } })}>
                <Plus className="size-4" aria-hidden /> {t.catalog.newTax}
              </Button>
            )
          }
        >
          {taxes?.length === 0 && <p className="text-sm text-muted">{t.catalog.noTaxes}</p>}
          <ul className="divide-y divide-border">
            {taxes?.map((tx) => (
              <li key={tx.id} className="flex items-center gap-3 py-2.5">
                <span className="grid size-8 place-items-center rounded-lg bg-brand-soft text-brand">
                  <Percent className="size-4" aria-hidden />
                </span>
                <p className="flex-1 font-medium">
                  {tx.name} {tx.is_default && <Badge tone="brand">{t.catalog.defaultBadge}</Badge>}
                </p>
                <span className="tabular-nums">{number(tx.rate)} %</span>
                {canManage && (
                  <>
                    <Button size="sm" variant="ghost" aria-label={t.com.edit} onClick={() => setEditing({ kind: "tax", value: tx })}>
                      <Pencil className="size-4" aria-hidden />
                    </Button>
                    <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => remove(`/tax-rates/${tx.id}`, tx.name)}>
                      <Trash2 className="size-4 text-critical" aria-hidden />
                    </Button>
                  </>
                )}
              </li>
            ))}
          </ul>
          {!canManage && <p className="mt-2 text-xs text-muted">{t.com.readOnly}</p>}
        </Card>
      </div>

      {editing?.kind === "category" && (
        <CategoryDialog value={editing.value} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />
      )}
      {editing?.kind === "tax" && <TaxDialog value={editing.value} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
    </div>
  );
}

function CategoryDialog({ value, onClose, onSaved }: { value: Partial<Category>; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [name, setName] = useState(value.name ?? "");
  const [description, setDescription] = useState(value.description ?? "");
  const [error, setError] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const body = JSON.stringify({ name, description: description || null });
      await api(value.id ? `/categories/${value.id}` : "/categories", { method: value.id ? "PUT" : "POST", body });
      onSaved();
    } catch {
      setError(true);
    }
  };

  return (
    <Modal title={value.id ? t.com.edit : t.catalog.newCategory} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t.com.name}>{(id) => <Input id={id} value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} autoFocus />}</Field>
        <Field label={t.com.description}>{(id) => <Input id={id} value={description} onChange={(e) => setDescription(e.target.value)} maxLength={255} />}</Field>
        {error && <Notice tone="error">{t.com.error}</Notice>}
        <DialogButtons onClose={onClose} />
      </form>
    </Modal>
  );
}

function TaxDialog({ value, onClose, onSaved }: { value: Partial<TaxRate>; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({ name: value.name ?? "", rate: String(value.rate ?? 0), is_default: value.is_default ?? false });
  const [error, setError] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const body = JSON.stringify({ ...form, rate: Number(form.rate) });
      await api(value.id ? `/tax-rates/${value.id}` : "/tax-rates", { method: value.id ? "PUT" : "POST", body });
      onSaved();
    } catch {
      setError(true);
    }
  };

  return (
    <Modal title={value.id ? t.com.edit : t.catalog.newTax} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t.com.name}>
          {(id) => <Input id={id} value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required maxLength={80} placeholder="VAT 18%" autoFocus />}
        </Field>
        <Field label={t.catalog.rate}>
          {(id) => <Input id={id} type="number" min={0} max={100} step="0.01" value={form.rate} onChange={(e) => setForm({ ...form, rate: e.target.value })} required />}
        </Field>
        <Check label={t.catalog.isDefault} checked={form.is_default} onChange={(v) => setForm({ ...form, is_default: v })} />
        {error && <Notice tone="error">{t.com.error}</Notice>}
        <DialogButtons onClose={onClose} />
      </form>
    </Modal>
  );
}
