"use client";

import { Check } from "lucide-react";
import { useEffect, useState } from "react";
import { BusinessProfileCard } from "@/components/business-settings";
import { CurrencyPicker } from "@/components/currency-picker";
import { LanguageSelect } from "@/components/language-select";
import { PageHeader } from "@/components/page-header";
import { PasswordCard } from "@/components/password-card";
import { usePreferences } from "@/components/providers";
import { WhatsAppCard } from "@/components/whatsapp-card";
import { useSession } from "@/components/session";
import { api } from "@/lib/api";
import { CURRENCY_CODES } from "@/lib/currency";
import { format, type Dictionary } from "@/lib/i18n";

type FieldKey = keyof Dictionary["settings"]["fields"];
const FIELDS: { key: FieldKey; type: "toggle" | "text" | "number" | "textarea"; step?: string }[] = [
  { key: "ai_auto_reply_enabled", type: "toggle" },
  { key: "gemini_model", type: "text" },
  { key: "gemini_temperature", type: "number", step: "0.1" },
  { key: "gemini_max_tokens", type: "number", step: "1" },
  { key: "ai_max_history_messages", type: "number", step: "1" },
  { key: "system_prompt", type: "textarea" },
];

export default function SettingsPage() {
  const { t } = usePreferences();
  const { business, canManage } = useSession();
  const [values, setValues] = useState<Record<string, string> | null>(null);
  const [saved, setSaved] = useState<Record<string, string>>({});
  const [savedKey, setSavedKey] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<{ settings: Record<string, string> }>("/settings")
      .then((res) => {
        setValues(res.settings);
        setSaved(res.settings);
      })
      .catch(() => setError(true));
  }, []);

  const save = async (key: string, value: string) => {
    setError(false);
    try {
      await api(`/settings/${key}`, { method: "PUT", body: JSON.stringify({ value }) });
      setSaved((s) => ({ ...s, [key]: value }));
      setSavedKey(key);
      setTimeout(() => setSavedKey((k) => (k === key ? null : k)), 2000);
    } catch {
      setError(true);
    }
  };

  const input = "w-full rounded-lg border border-border bg-surface px-3 text-sm outline-none focus:border-brand";

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t.settings.title} />

      <section className="rounded-2xl border border-border bg-surface p-5">
        <h2 className="font-semibold">{t.settings.preferences}</h2>
        <p className="mt-1 text-sm text-muted">{t.settings.preferencesDesc}</p>
        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <p className="mb-1 text-sm font-medium">{t.common.language}</p>
            <LanguageSelect />
          </div>
          <div>
            <p className="mb-1 text-sm font-medium">{t.common.currency}</p>
            <CurrencyPicker />
            <p className="mt-1 text-xs text-muted">{format(t.settings.currencyHelp, { count: CURRENCY_CODES.length })}</p>
          </div>
        </div>
      </section>

      {business && <BusinessProfileCard key={`p-${business.id}`} business={business} />}
      {business && <WhatsAppCard key={`w-${business.id}`} business={business} />}

      <section className="rounded-2xl border border-border bg-surface p-5">
        <h2 className="font-semibold">{t.settings.aiTitle}</h2>
        <p className="mt-1 text-sm text-muted">{canManage ? t.settings.aiDesc : t.biz.readOnly}</p>
        {error && <p className="mt-3 rounded-lg bg-critical/10 px-3 py-2 text-sm text-critical">{t.common.error}</p>}
        {!values && !error && <p className="mt-4 text-sm text-muted">{t.common.loading}</p>}

        {values && (
          <fieldset disabled={!canManage} className="mt-4 space-y-5">
            {FIELDS.map(({ key, type, step }) => {
              const value = values[key] ?? "";
              const on = value.toLowerCase() === "true";
              const dirty = value !== saved[key];
              const set = (v: string) => setValues({ ...values, [key]: v });
              return (
                <div key={key}>
                  <div className="mb-1 flex items-center justify-between">
                    <label htmlFor={key} className="text-sm font-medium">
                      {t.settings.fields[key]}
                    </label>
                    {savedKey === key && (
                      <span className="flex items-center gap-1 text-xs text-good">
                        <Check className="size-3" aria-hidden /> {t.common.saved}
                      </span>
                    )}
                  </div>

                  {type === "toggle" ? (
                    <button
                      id={key}
                      type="button"
                      role="switch"
                      aria-checked={on}
                      onClick={() => {
                        const next = on ? "false" : "true";
                        set(next);
                        save(key, next);
                      }}
                      className="flex items-center gap-3 text-sm"
                    >
                      <span className={`relative h-6 w-11 rounded-full transition-colors ${on ? "bg-brand" : "bg-border"}`}>
                        <span className={`absolute top-0.5 size-5 rounded-full bg-white shadow transition-all ${on ? "left-[22px]" : "left-0.5"}`} />
                      </span>
                      {on ? t.settings.enabled : t.settings.disabled}
                    </button>
                  ) : (
                    <div className="flex items-start gap-2">
                      {type === "textarea" ? (
                        <textarea id={key} rows={6} value={value} onChange={(e) => set(e.target.value)} className={`${input} py-2`} />
                      ) : (
                        <input id={key} type={type} step={step} value={value} onChange={(e) => set(e.target.value)} className={`${input} h-10`} />
                      )}
                      <button
                        type="button"
                        disabled={!dirty}
                        onClick={() => save(key, value)}
                        className="h-10 shrink-0 rounded-lg bg-brand px-4 text-sm font-medium text-white disabled:opacity-40"
                      >
                        {t.common.save}
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </fieldset>
        )}
      </section>

      <PasswordCard />
    </div>
  );
}
