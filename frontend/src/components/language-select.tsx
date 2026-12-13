"use client";

import { Languages } from "lucide-react";
import { usePreferences } from "@/components/providers";
import { isLocale, LOCALE_LABELS, LOCALES } from "@/lib/i18n";

export function LanguageSelect({ compact = false }: { compact?: boolean }) {
  const { locale, setLocale, t } = usePreferences();
  return (
    <label className={`flex items-center gap-1.5 rounded-lg border border-border bg-surface px-2.5 text-sm ${compact ? "h-9" : "h-10"}`}>
      <Languages className="size-4 text-muted" aria-hidden />
      <span className="sr-only">{t.common.language}</span>
      <select
        value={locale}
        onChange={(e) => isLocale(e.target.value) && setLocale(e.target.value)}
        className="bg-transparent outline-none"
      >
        {LOCALES.map((l) => (
          <option key={l} value={l}>
            {compact ? l.toUpperCase() : LOCALE_LABELS[l]}
          </option>
        ))}
      </select>
    </label>
  );
}
