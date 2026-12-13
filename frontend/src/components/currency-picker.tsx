"use client";

import { Check, ChevronDown, Search } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { usePreferences } from "@/components/providers";
import { CURRENCY_CODES, currencyName, currencySymbol, type CurrencyCode } from "@/lib/currency";
import { useIsClient } from "@/lib/use-is-client";

type Props = {
  compact?: boolean;
  /** Controlled mode (e.g. a business's default currency). Without it, edits the display-currency preference. */
  value?: string;
  onChange?: (code: CurrencyCode) => void;
  disabled?: boolean;
  id?: string;
};

/** Searchable picker over every ISO 4217 currency, names translated into the UI language. */
export function CurrencyPicker({ compact = false, value, onChange, disabled, id }: Props) {
  const prefs = usePreferences();
  const { locale, t } = prefs;
  const currency = value ?? prefs.currency;
  const setCurrency = onChange ?? prefs.setCurrency;
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);
  const isClient = useIsClient();

  const options = useMemo(
    () =>
      CURRENCY_CODES.map((code) => ({
        code,
        name: currencyName(code, locale),
        symbol: currencySymbol(code, locale),
      })),
    [locale],
  );

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return options;
    return options.filter((o) => o.code.toLowerCase().includes(q) || o.name.toLowerCase().includes(q) || o.symbol.toLowerCase() === q);
  }, [options, query]);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  const choose = (code: CurrencyCode) => {
    setCurrency(code);
    setOpen(false);
    setQuery("");
  };

  const current = isClient ? options.find((o) => o.code === currency) : undefined;

  return (
    <div ref={rootRef} className="relative">
      <button
        id={id}
        type="button"
        disabled={disabled}
        onClick={() => setOpen((v) => !v)}
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={t.common.currency}
        className={`flex items-center gap-2 rounded-lg border border-border bg-surface text-sm hover:bg-background disabled:opacity-60 ${
          compact ? "h-9 px-2.5" : "h-10 w-full px-3"
        }`}
      >
        <span className="font-semibold">{currency}</span>
        {!compact && <span className="truncate text-muted">{current?.name}</span>}
        <span className="text-muted">{current?.symbol !== currency ? current?.symbol : ""}</span>
        <ChevronDown className="ml-auto size-4 text-muted" aria-hidden />
      </button>

      {open && (
        <div className="absolute right-0 z-30 mt-1 w-80 rounded-xl border border-border bg-surface p-2 shadow-lg">
          <label className="flex items-center gap-2 rounded-lg border border-border px-2">
            <Search className="size-4 text-muted" aria-hidden />
            <input
              autoFocus
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && filtered[0]) choose(filtered[0].code);
                if (e.key === "Escape") setOpen(false);
              }}
              placeholder={t.settings.searchCurrency}
              className="h-9 w-full bg-transparent text-sm outline-none"
            />
          </label>
          <ul role="listbox" className="mt-2 max-h-72 overflow-y-auto">
            {filtered.map((o) => (
              <li key={o.code}>
                <button
                  type="button"
                  role="option"
                  aria-selected={o.code === currency}
                  onClick={() => choose(o.code)}
                  className="flex w-full items-center gap-3 rounded-lg px-2 py-1.5 text-left text-sm hover:bg-background"
                >
                  <span className="w-10 font-semibold">{o.code}</span>
                  <span className="flex-1 truncate">{o.name}</span>
                  <span className="text-muted">{o.symbol !== o.code ? o.symbol : ""}</span>
                  {o.code === currency && <Check className="size-4 text-brand" aria-hidden />}
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
