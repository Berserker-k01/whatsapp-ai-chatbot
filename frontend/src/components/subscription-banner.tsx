"use client";

import { AlertTriangle, CalendarClock, PauseCircle } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { format } from "@/lib/i18n";
import { useNow } from "@/lib/use-now";

const DAY = 86_400_000;
// Mirrors RENEW_SOON_DAYS on the backend.
const RENEW_SOON_DAYS = 5;

/**
 * On every business page: the assistant is paused (subscription over, or welcome credits used up),
 * or the subscription ends soon. Managers get the way to renew.
 */
export function SubscriptionBanner() {
  const { t, locale } = usePreferences();
  const { business, canManage } = useSession();
  const pathname = usePathname();
  const now = useNow();
  if (!business || !now || pathname === "/billing") return null;

  const ends = business.subscription_ends_at ? new Date(business.subscription_ends_at).getTime() : null;
  const date = (ms: number) => new Intl.DateTimeFormat(locale, { dateStyle: "long" }).format(ms);
  const daysLeft = ends ? Math.max(0, Math.ceil((ends - now) / DAY)) : null;

  let tone: "critical" | "warning";
  let title: string;
  let text: string;
  let action: string;
  if (business.subscription_status === "expired" || (ends !== null && ends <= now)) {
    [tone, title, text, action] = ["critical", t.sub.pausedTitle, format(t.sub.pausedText, { date: ends ? date(ends) : "" }), t.sub.renewNow];
  } else if (business.subscription_status === "none" && business.ai_paused) {
    [tone, title, text, action] = ["critical", t.sub.welcomeOutTitle, t.sub.welcomeOutText, t.sub.seePlans];
  } else if (business.subscription_status === "active" && daysLeft !== null && daysLeft <= RENEW_SOON_DAYS) {
    [tone, title, text, action] = ["warning", format(t.sub.soonTitle, { days: daysLeft }), t.sub.soonText, t.sub.renewNow];
  } else {
    return null;
  }

  const Icon = tone === "critical" ? PauseCircle : CalendarClock;
  const styles = tone === "critical" ? "border-critical/25 bg-critical/5" : "border-amber-200 bg-amber-50 text-amber-950";
  return (
    <section role="status" className={`mx-auto mb-5 flex max-w-7xl flex-wrap items-center gap-4 rounded-2xl border p-4 ${styles}`}>
      <Icon className={`size-6 shrink-0 ${tone === "critical" ? "text-critical" : ""}`} aria-hidden />
      <div className="min-w-60 flex-1">
        <p className="font-semibold">{title}</p>
        <p className="mt-0.5 text-sm opacity-90">{text}</p>
      </div>
      {canManage ? (
        <Link href="/billing" className="inline-flex h-10 items-center rounded-lg bg-brand px-4 text-sm font-medium text-white hover:bg-brand-strong">
          {action}
        </Link>
      ) : (
        <AlertTriangle className="size-4 opacity-60" aria-hidden />
      )}
    </section>
  );
}
