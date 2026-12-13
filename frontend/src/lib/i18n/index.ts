import en, { type Dictionary } from "./en";
import es from "./es";
import fr from "./fr";
import ru from "./ru";

export const LOCALES = ["en", "fr", "es", "ru"] as const;
export type Locale = (typeof LOCALES)[number];
export const DEFAULT_LOCALE: Locale = "en";

export const LOCALE_LABELS: Record<Locale, string> = {
  en: "English",
  fr: "Français",
  es: "Español",
  ru: "Русский",
};

export const DICTIONARIES: Record<Locale, Dictionary> = { en, fr, es, ru };

export function isLocale(value: string): value is Locale {
  return (LOCALES as readonly string[]).includes(value);
}

/** Replaces {name} placeholders: format("{from} of {total}", { from: 1, total: 9 }). */
export function format(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) => (key in values ? String(values[key]) : match));
}

export type { Dictionary };
