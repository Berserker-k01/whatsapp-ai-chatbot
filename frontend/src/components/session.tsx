"use client";

import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { usePreferences } from "@/components/providers";
import { api, tokenStore, UNAUTHORIZED_EVENT, viewStore, type Account, type Business, type Me } from "@/lib/api";
import { formatMoney, isCurrencyCode } from "@/lib/currency";
import { convertAmount, loadRates, type FxRates } from "@/lib/fx";
import { isLocale } from "@/lib/i18n";

type Session = {
  account: Account;
  /** The business the dashboard acts on: the account's own, or the one a super admin opened. */
  business: Business | null;
  isSuperAdmin: boolean;
  /** Owner/admin of the current business, or a super admin. */
  canManage: boolean;
  /** Re-reads the business (credits balance, profile) after a change. */
  refresh: () => Promise<void>;
  openBusiness: (business: { id: string; name: string }) => void;
  exitBusiness: () => void;
};

const SessionContext = createContext<Session | null>(null);

/** Reads the signed-in account and, when there is one, the business the dashboard acts on. */
async function fetchSession(): Promise<{ me: Me; business: Business | null }> {
  const me = await api<Me>("/auth/me");
  if (me.account.role === "super_admin" && !viewStore.get()) return { me, business: null };
  const business = await api<Business>("/business").catch(() => {
    viewStore.clear(); // the opened business no longer exists
    return null;
  });
  return { me, business };
}

export function SessionProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const { t, setCurrency, setLocale } = usePreferences();
  const [me, setMe] = useState<Me | null>(null);
  const [business, setBusiness] = useState<Business | null>(null);

  const apply = useCallback(
    ({ me: current, business: active }: { me: Me; business: Business | null }) => {
      // First sign-in on this browser: start from the business's language and currency.
      if (active && !localStorage.getItem("wasell.currency") && isCurrencyCode(active.currency)) setCurrency(active.currency);
      if (active && !localStorage.getItem("wasell.locale") && isLocale(active.language)) setLocale(active.language);
      setMe(current);
      setBusiness(active);
    },
    [setCurrency, setLocale],
  );

  useEffect(() => {
    if (!tokenStore.get()) {
      router.replace("/login");
      return;
    }
    fetchSession()
      .then(apply)
      .catch(() => {
        tokenStore.clear();
        router.replace("/login");
      });
    const onUnauthorized = () => router.replace("/login");
    window.addEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
    return () => window.removeEventListener(UNAUTHORIZED_EVENT, onUnauthorized);
  }, [router, apply]);

  // Stable identity, so pages can call refresh() from their own effects without re-running them.
  const hasBusiness = useRef(false);
  useEffect(() => {
    hasBusiness.current = business !== null;
  }, [business]);
  const refresh = useCallback(async () => {
    if (!hasBusiness.current) return;
    setBusiness(await api<Business>("/business"));
  }, []);

  const openBusiness = useCallback(
    (b: { id: string; name: string }) => {
      viewStore.set(b);
      fetchSession().then((s) => {
        apply(s);
        router.push("/dashboard");
      });
    },
    [apply, router],
  );

  const exitBusiness = useCallback(() => {
    viewStore.clear();
    setBusiness(null);
    router.push("/admin");
  }, [router]);

  if (!me) return <div className="grid min-h-screen place-items-center text-sm text-muted">{t.common.loading}</div>;

  const isSuperAdmin = me.account.role === "super_admin";
  return (
    <SessionContext.Provider
      value={{
        account: me.account,
        business,
        isSuperAdmin,
        canManage: isSuperAdmin || me.account.role === "owner" || me.account.role === "admin",
        refresh,
        openBusiness,
        exitBusiness,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSession(): Session {
  const ctx = useContext(SessionContext);
  if (!ctx) throw new Error("useSession must be used inside <SessionProvider>");
  return ctx;
}

/** For pages that only make sense inside a business. */
export function useBusiness(): Business | null {
  return useSession().business;
}

/** Formats an amount in the business currency (or the given one): invoices are always in their own currency. */
export function useMoney(): (amount: number, currency?: string) => string {
  const { locale, currency: display } = usePreferences();
  const business = useSession().business;
  return useCallback(
    (amount: number, currency?: string) => formatMoney(amount, currency ?? business?.currency ?? display, locale),
    [business?.currency, display, locale],
  );
}

export type DisplayMoney = {
  /** Currency the amounts are shown in: the one picked in the top bar when it can be converted to, else the source currency. */
  currency: string;
  /** The source currency (business or report currency). */
  source: string;
  /** True when amounts are converted (shown with "≈"). */
  converted: boolean;
  /** Converts an amount from the source currency. */
  value: (amount: number) => number;
  /** Converts and formats, e.g. "≈ 607 587 F CFA". */
  fmt: (amount: number) => string;
  /** Formats an amount already converted with value(). */
  format: (converted: number) => string;
  /** Short axis label for an amount already converted. */
  compact: (converted: number) => string;
  rates: FxRates | null;
};

/**
 * Money for overview screens (dashboard, reports, lists): converted into the
 * currency picked in the top bar at the day's rate. Invoices and price forms
 * use useMoney() instead, which never converts.
 */
export function useDisplayMoney(sourceCurrency?: string): DisplayMoney {
  const { locale, currency: display } = usePreferences();
  const business = useSession().business;
  const [rates, setRates] = useState<FxRates | null>(null);
  const source = sourceCurrency ?? business?.currency ?? display;

  useEffect(() => {
    if (source === display) return;
    let alive = true;
    loadRates().then((r) => {
      if (alive) setRates(r);
    });
    return () => {
      alive = false;
    };
  }, [source, display]);

  return useMemo(() => {
    const converted = source !== display && convertAmount(1, source, display, rates) !== null;
    const currency = converted ? display : source;
    const value = (amount: number) => (converted ? (convertAmount(amount, source, display, rates) ?? amount) : amount);
    const format = (v: number) => (converted && v !== 0 ? "≈ " : "") + formatMoney(v, currency, locale);
    const compact = (v: number) => new Intl.NumberFormat(locale, { notation: "compact", style: "currency", currency, maximumFractionDigits: 1 }).format(v);
    return { currency, source, converted, value, fmt: (amount: number) => format(value(amount)), format, compact, rates };
  }, [source, display, rates, locale]);
}
