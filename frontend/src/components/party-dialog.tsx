"use client";

import { useState } from "react";
import { usePreferences } from "@/components/providers";
import { DialogButtons, Field, Input, Modal, Notice, Select, Textarea } from "@/components/ui";
import { api, type Party } from "@/lib/api";

/** Create or edit a customer/supplier. Also used from the invoice editor. */
export function PartyDialog({ value, onClose, onSaved }: { value: Partial<Party>; onClose: () => void; onSaved: (p: Party) => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({
    kind: value.kind ?? "customer",
    name: value.name ?? "",
    phone: value.phone ?? "",
    email: value.email ?? "",
    address: value.address ?? "",
    tax_id: value.tax_id ?? "",
    notes: value.notes ?? "",
    opening_balance: String(value.opening_balance ?? 0),
  });
  const [error, setError] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const body = JSON.stringify({ ...form, opening_balance: Number(form.opening_balance || 0) });
      const saved = await api<Party>(value.id ? `/parties/${value.id}` : "/parties", { method: value.id ? "PATCH" : "POST", body });
      onSaved(saved);
    } catch {
      setError(true);
    }
  };

  return (
    <Modal title={value.id ? (value.name ?? t.com.edit) : t.parties.newParty} onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <Field label={t.com.name}>{(id) => <Input id={id} value={form.name} onChange={set("name")} required maxLength={150} autoFocus />}</Field>
        </div>
        <Field label={t.com.type}>
          {(id) => (
            <Select id={id} value={form.kind} onChange={set("kind")}>
              <option value="customer">{t.parties.customer}</option>
              <option value="supplier">{t.parties.supplier}</option>
              <option value="both">{t.parties.both}</option>
            </Select>
          )}
        </Field>
        <Field label={t.com.phone}>{(id) => <Input id={id} type="tel" value={form.phone} onChange={set("phone")} maxLength={30} placeholder="+234…" />}</Field>
        <Field label={t.com.email}>{(id) => <Input id={id} type="email" value={form.email} onChange={set("email")} maxLength={255} />}</Field>
        <Field label={t.com.taxId}>{(id) => <Input id={id} value={form.tax_id} onChange={set("tax_id")} maxLength={60} />}</Field>
        <div className="sm:col-span-2">
          <Field label={t.com.address}>{(id) => <Textarea id={id} rows={2} value={form.address} onChange={set("address")} maxLength={1000} />}</Field>
        </div>
        <div className="sm:col-span-2">
          <Field label={t.parties.openingBalance} hint={t.parties.openingHint}>
            {(id) => <Input id={id} type="number" step="any" value={form.opening_balance} onChange={set("opening_balance")} />}
          </Field>
        </div>
        <div className="sm:col-span-2">
          <Field label={t.com.notes}>{(id) => <Textarea id={id} rows={2} value={form.notes} onChange={set("notes")} maxLength={2000} />}</Field>
        </div>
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
