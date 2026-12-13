"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useSyncExternalStore } from "react";
import { DEFAULT_CURRENCY, formatMoney, isCurrencyCode, type CurrencyCode } from "@/lib/currency";
import { DEFAULT_LOCALE, DICTIONARIES, isLocale, LOCALES, type Dictionary, type Locale } from "@/lib/i18n";

const LOCALE_KEY = "wasell.locale";
const CURRENCY_KEY = "wasell.currency";

type Preferences = {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  currency: CurrencyCode;
  setCurrency: (currency: CurrencyCode) => void;
  t: Dictionary;
  money: (amount: number) => string;
  number: (value: number) => string;
};

const PreferencesContext = createContext<Preferences | null>(null);

// Preferences live in localStorage (browser only). useSyncExternalStore reads them after hydration
// and re-renders when they change, here or in another tab.
const PREFS_EVENT = "wasell:preferences";

function subscribe(onChange: () => void) {
  window.addEventListener("storage", onChange);
  window.addEventListener(PREFS_EVENT, onChange);
  window.addEventListener("languagechange", onChange);
  return () => {
    window.removeEventListener("storage", onChange);
    window.removeEventListener(PREFS_EVENT, onChange);
    window.removeEventListener("languagechange", onChange);
  };
}

/** A language picked in Wasell wins; otherwise the first of the browser's preferred languages that Wasell speaks. */
function readLocale(): Locale {
  const stored = localStorage.getItem(LOCALE_KEY);
  if (stored && isLocale(stored)) return stored;
  const preferred = navigator.languages?.length ? navigator.languages : [navigator.language];
  for (const tag of preferred) {
    const base = tag.slice(0, 2).toLowerCase();
    const match = LOCALES.find((l) => l === base);
    if (match) return match;
  }
  return DEFAULT_LOCALE;
}

function readCurrency(): CurrencyCode {
  const stored = localStorage.getItem(CURRENCY_KEY);
  return stored && isCurrencyCode(stored) ? stored : DEFAULT_CURRENCY;
}

function writePreference(key: string, value: string) {
  localStorage.setItem(key, value);
  window.dispatchEvent(new Event(PREFS_EVENT));
}

export function Providers({ children }: { children: React.ReactNode }) {
  const locale = useSyncExternalStore(subscribe, readLocale, () => DEFAULT_LOCALE);
  const currency = useSyncExternalStore(subscribe, readCurrency, () => DEFAULT_CURRENCY);

  useEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const setLocale = useCallback((next: Locale) => writePreference(LOCALE_KEY, next), []);
  const setCurrency = useCallback((next: CurrencyCode) => writePreference(CURRENCY_KEY, next), []);

  const value = useMemo<Preferences>(() => {
    const numberFormat = new Intl.NumberFormat(locale);
    return {
      locale,
      setLocale,
      currency,
      setCurrency,
      t: DICTIONARIES[locale],
      money: (amount) => formatMoney(amount, currency, locale),
      number: (n) => numberFormat.format(n),
    };
  }, [locale, currency, setLocale, setCurrency]);

  return <PreferencesContext.Provider value={value}>{children}</PreferencesContext.Provider>;
}

export function usePreferences(): Preferences {
  const ctx = useContext(PreferencesContext);
  if (!ctx) throw new Error("usePreferences must be used inside <Providers>");
  return ctx;
}
