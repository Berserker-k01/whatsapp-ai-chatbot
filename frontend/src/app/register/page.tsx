"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMemo, useState } from "react";
import { AuthShell } from "@/components/auth-shell";
import { CurrencyPicker } from "@/components/currency-picker";
import { usePreferences } from "@/components/providers";
import { Button, Field, Input, Notice, Select } from "@/components/ui";
import { api, ApiError, tokenStore } from "@/lib/api";
import { sortedCountries } from "@/lib/countries";
import { isCurrencyCode } from "@/lib/currency";
import { useIsClient } from "@/lib/use-is-client";
import { format } from "@/lib/i18n";

// Mirrors SIGNUP_FREE_CREDITS on the backend (shown in the subtitle only).
const FREE_CREDITS = 100;

export default function RegisterPage() {
  const router = useRouter();
  const { t, locale, currency: displayCurrency, setCurrency } = usePreferences();
  const isClient = useIsClient();
  const countries = useMemo(() => (isClient ? sortedCountries(locale) : []), [locale, isClient]);
  const [form, setForm] = useState({ business_name: "", full_name: "", email: "", password: "", country: "" });
  const [currency, setBusinessCurrency] = useState<string>(displayCurrency);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ access_token: string }>("/auth/register", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          country: form.country || null,
          currency,
          language: locale,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        }),
      });
      tokenStore.clear();
      tokenStore.set(res.access_token);
      if (isCurrencyCode(currency)) setCurrency(currency);
      // New accounts go straight to linking their WhatsApp number (they can skip it).
      router.replace("/welcome");
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      setError(
        status === 0 ? t.login.network : status === 409 ? t.register.emailTaken : status === 403 ? t.register.closed : t.register.invalid,
      );
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthShell wide>
      <form onSubmit={submit}>
        <h1 className="font-[family-name:var(--font-serif)] text-3xl leading-tight tracking-tight text-[#1c1b18] sm:text-4xl">{t.register.title}</h1>
        <p className="mt-2 text-[15px] text-muted">{format(t.register.subtitle, { credits: FREE_CREDITS })}</p>
        <div className="mt-6 grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field label={t.register.businessName}>
              {(id) => <Input id={id} value={form.business_name} onChange={set("business_name")} required minLength={2} maxLength={150} autoComplete="organization" />}
            </Field>
          </div>
          <Field label={t.register.country}>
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
          <Field label={t.biz.currency}>{(id) => <CurrencyPicker id={id} value={currency} onChange={setBusinessCurrency} />}</Field>
          <div className="sm:col-span-2">
            <Field label={t.register.fullName}>
              {(id) => <Input id={id} value={form.full_name} onChange={set("full_name")} required minLength={2} autoComplete="name" />}
            </Field>
          </div>
          <Field label={t.saas.email}>
            {(id) => <Input id={id} type="email" value={form.email} onChange={set("email")} required autoComplete="email" />}
          </Field>
          <Field label={t.saas.password} hint={t.register.passwordHint}>
            {(id) => <Input id={id} type="password" value={form.password} onChange={set("password")} required minLength={8} autoComplete="new-password" />}
          </Field>
        </div>
        {error && (
          <div className="mt-4">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
        <Button type="submit" disabled={busy} className="mt-6 w-full">
          {busy ? t.common.loading : t.register.submit}
        </Button>
        <p className="mt-6 text-center text-sm text-muted">
          {t.register.haveAccount}{" "}
          <Link href="/login" className="font-medium text-brand-strong hover:underline">
            {t.register.signIn}
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
