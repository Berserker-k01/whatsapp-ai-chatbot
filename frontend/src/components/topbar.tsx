"use client";

import { Bell, Coins, LogOut, Search } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { CurrencyPicker } from "@/components/currency-picker";
import { LanguageSelect } from "@/components/language-select";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { tokenStore } from "@/lib/api";

export function Topbar() {
  const { t, number } = usePreferences();
  const { account, business } = useSession();
  const router = useRouter();
  const searchRef = useRef<HTMLInputElement>(null);

  // Ctrl+K / Cmd+K focuses the search box.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const logout = () => {
    tokenStore.clear();
    router.replace("/login");
  };

  const lowCredits = business && (business.ai_paused || business.total_credits <= 10);

  return (
    <header className="flex h-16 shrink-0 items-center gap-3 border-b border-border bg-surface px-4 md:px-6">
      <label className="flex h-9 max-w-sm flex-1 items-center gap-2 rounded-lg border border-border bg-background px-3 text-sm">
        <Search className="size-4 text-muted" aria-hidden />
        <input ref={searchRef} placeholder={t.common.search} className="w-full bg-transparent outline-none" />
        <kbd className="hidden whitespace-nowrap rounded border border-border bg-surface px-1.5 text-[11px] text-muted sm:block">Ctrl K</kbd>
      </label>

      <div className="ml-auto flex items-center gap-2">
        {business && (
          <>
            <Link href="/billing" className="hidden items-center gap-2 rounded-lg border border-border px-3 py-1 hover:bg-background lg:flex">
              <Coins className={`size-4 ${lowCredits ? "text-critical" : "text-brand"}`} aria-hidden />
              <div className="leading-tight">
                <p className="text-[10px] text-muted">{t.common.availableCredits}</p>
                <p className={`text-sm font-semibold tabular-nums ${lowCredits ? "text-critical" : ""}`}>{number(business.total_credits)}</p>
              </div>
            </Link>
            <Link href="/billing" className="hidden h-9 items-center rounded-lg bg-brand px-3 text-sm font-medium text-white hover:bg-brand-strong lg:flex">
              {t.common.addCredits}
            </Link>
          </>
        )}

        <LanguageSelect compact />
        <CurrencyPicker compact />

        <button type="button" aria-label="Notifications" className="grid size-9 place-items-center rounded-lg hover:bg-background">
          <Bell className="size-4" aria-hidden />
        </button>

        <div className="flex items-center gap-2 pl-1">
          <span className="grid size-8 place-items-center rounded-full bg-brand text-sm font-semibold text-white">
            {account.full_name.slice(0, 1).toUpperCase()}
          </span>
          <div className="hidden leading-tight xl:block">
            <p className="max-w-40 truncate text-sm font-medium">{account.full_name}</p>
            <p className="text-xs text-muted">{t.roles[account.role]}</p>
          </div>
          <button type="button" onClick={logout} aria-label={t.common.logout} title={t.common.logout} className="grid size-9 place-items-center rounded-lg hover:bg-background">
            <LogOut className="size-4" aria-hidden />
          </button>
        </div>
      </div>
    </header>
  );
}
