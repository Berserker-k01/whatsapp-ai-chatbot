"use client";

import { useMemo, useState } from "react";
import { CurrencyPicker } from "@/components/currency-picker";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Button, Card, Field, Input, Notice, Select } from "@/components/ui";
import { api, ApiError, type Business } from "@/lib/api";
import { sortedCountries } from "@/lib/countries";
import { LOCALE_LABELS, LOCALES } from "@/lib/i18n";

function timeZones(): string[] {
  try {
    return Intl.supportedValuesOf("timeZone");
  } catch {
    return ["UTC"];
  }
}

type Result = { tone: "success" | "error"; text: string } | null;

async function saveBusiness(body: Record<string, unknown>, t: ReturnType<typeof usePreferences>["t"]): Promise<Result> {
  try {
    await api<Business>("/business", { method: "PATCH", body: JSON.stringify(body) });
    return { tone: "success", text: t.common.saved };
  } catch (err) {
    return { tone: "error", text: err instanceof ApiError && err.status === 409 ? t.biz.numberTaken : t.common.error };
  }
}

export function BusinessProfileCard({ business }: { business: Business }) {
  const { t, locale } = usePreferences();
  const { canManage, refresh } = useSession();
  const countries = useMemo(() => sortedCountries(locale), [locale]);
  const zones = useMemo(() => timeZones(), []);
  const [form, setForm] = useState({
    name: business.name,
    country: business.country ?? "",
    currency: business.currency,
    language: business.language,
    timezone: business.timezone,
  });
  const [result, setResult] = useState<Result>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setResult(await saveBusiness({ ...form, country: form.country || null }, t));
    await refresh();
    setBusy(false);
  };

  return (
    <Card title={t.biz.profileTitle} description={canManage ? t.biz.profileDesc : t.biz.readOnly}>
      <form onSubmit={submit}>
        <fieldset disabled={!canManage} className="grid gap-4 sm:grid-cols-2">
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
          <Field label={t.biz.currency}>
            {(id) => <CurrencyPicker id={id} value={form.currency} onChange={(currency) => setForm({ ...form, currency })} disabled={!canManage} />}
          </Field>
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
          <Field label={t.biz.timezone}>
            {(id) => (
              <Select id={id} value={form.timezone} onChange={set("timezone")}>
                {!zones.includes(form.timezone) && <option value={form.timezone}>{form.timezone}</option>}
                {zones.map((z) => (
                  <option key={z} value={z}>
                    {z}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {result && (
            <div className="sm:col-span-2">
              <Notice tone={result.tone}>{result.text}</Notice>
            </div>
          )}
          {canManage && (
            <div className="sm:col-span-2">
              <Button type="submit" disabled={busy}>
                {busy ? t.common.loading : t.saas.saveChanges}
              </Button>
            </div>
          )}
        </fieldset>
      </form>
    </Card>
  );
}
