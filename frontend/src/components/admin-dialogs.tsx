"use client";

import { useMemo, useState } from "react";
import { CurrencyPicker } from "@/components/currency-picker";
import { usePreferences } from "@/components/providers";
import { Button, Field, Input, Modal, Notice, Select } from "@/components/ui";
import { api, ApiError, type Business } from "@/lib/api";
import { sortedCountries } from "@/lib/countries";
import { format, LOCALE_LABELS, LOCALES } from "@/lib/i18n";

/** Super admin: create a business together with its owner account. */
export function CreateBusinessDialog({ onClose, onCreated }: { onClose: () => void; onCreated: (b: Business) => void }) {
  const { t, locale, currency: displayCurrency } = usePreferences();
  const countries = useMemo(() => sortedCountries(locale), [locale]);
  const [form, setForm] = useState({ name: "", owner_name: "", owner_email: "", owner_password: "", country: "", language: locale, initial_credits: "100" });
  const [currency, setCurrency] = useState<string>(displayCurrency);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const business = await api<Business>("/admin/businesses", {
        method: "POST",
        body: JSON.stringify({ ...form, country: form.country || null, currency, initial_credits: Number(form.initial_credits) || 0 }),
      });
      onCreated(business);
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t.register.emailTaken : t.register.invalid);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={t.admin.createTitle} onClose={onClose}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <Field label={t.biz.name}>{(id) => <Input id={id} value={form.name} onChange={set("name")} required minLength={2} />}</Field>
        </div>
        <Field label={t.biz.country}>
          {(id) => (
            <Select id={id} value={form.country} onChange={set("country")}>
              <option value="">—</option>
              {countries.map((c) => (
                <option key={c.code} value={c.code}>
                  {c.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t.biz.currency}>{(id) => <CurrencyPicker id={id} value={currency} onChange={setCurrency} />}</Field>
        <Field label={t.biz.language}>
          {(id) => (
            <Select id={id} value={form.language} onChange={set("language")}>
              {LOCALES.map((l) => (
                <option key={l} value={l}>
                  {LOCALE_LABELS[l]}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t.admin.initialCredits}>
          {(id) => <Input id={id} type="number" min={0} value={form.initial_credits} onChange={set("initial_credits")} />}
        </Field>
        <div className="sm:col-span-2">
          <Field label={t.admin.ownerName}>{(id) => <Input id={id} value={form.owner_name} onChange={set("owner_name")} required minLength={2} />}</Field>
        </div>
        <Field label={t.admin.ownerEmail}>
          {(id) => <Input id={id} type="email" value={form.owner_email} onChange={set("owner_email")} required />}
        </Field>
        <Field label={t.admin.ownerPassword} hint={t.register.passwordHint}>
          {(id) => <Input id={id} type="text" value={form.owner_password} onChange={set("owner_password")} required minLength={8} autoComplete="off" />}
        </Field>
        {error && (
          <div className="sm:col-span-2">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
        <div className="flex justify-end gap-2 sm:col-span-2">
          <Button variant="secondary" onClick={onClose}>
            {t.saas.cancel}
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? t.common.loading : t.saas.create}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

/** Super admin: add or remove credits for a business, with a note for the ledger. */
export function CreditsDialog({ business, onClose, onDone }: { business: { id: string; name: string }; onClose: () => void; onDone: (balance: number) => void }) {
  const { t } = usePreferences();
  const [amount, setAmount] = useState("");
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    const value = Number(amount);
    if (!Number.isInteger(value) || value === 0) return setError(t.register.invalid);
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ balance: number }>(`/admin/businesses/${business.id}/credits`, {
        method: "POST",
        body: JSON.stringify({ amount: value, note: note || null }),
      });
      onDone(res.balance);
    } catch (err) {
      setError(err instanceof ApiError && err.message ? err.message : t.common.error);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={`${t.admin.addCredits} · ${business.name}`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t.admin.amount} hint={t.admin.amountHint}>
          {(id) => <Input id={id} type="number" step={1} value={amount} onChange={(e) => setAmount(e.target.value)} required autoFocus />}
        </Field>
        <Field label={t.admin.note}>{(id) => <Input id={id} value={note} onChange={(e) => setNote(e.target.value)} maxLength={255} />}</Field>
        {error && <Notice tone="error">{error}</Notice>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            {t.saas.cancel}
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? t.common.loading : t.common.save}
          </Button>
        </div>
      </form>
    </Modal>
  );
}

export function creditsMessage(t: ReturnType<typeof usePreferences>["t"], balance: number, number: (n: number) => string) {
  return format(t.admin.creditsUpdated, { balance: number(balance) });
}
