"use client";

import { AlertTriangle, Bot, CalendarDays, HandCoins, MessageCircle, MessagesSquare, Plus, User, Users, Wallet, Zap } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { AssistantPanel } from "@/components/assistant-panel";
import { BarChart, MessagesChart } from "@/components/messages-chart";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { FxNote } from "@/components/fx-note";
import { useDisplayMoney } from "@/components/session";
import { QrStatusBanner, ShareLinkBanner } from "@/components/share-link-banner";
import { StatTile } from "@/components/stat-tile";
import { api, type ActiveUser, type CommerceSummary, type DayCount, type Overview } from "@/lib/api";
import { format } from "@/lib/i18n";

type Data = { overview: Overview; series: DayCount[]; top: ActiveUser[]; sales: CommerceSummary };

export default function DashboardPage() {
  const { t, number, locale } = usePreferences();
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState(false);

  const load = () =>
    Promise.all([
      api<Overview>("/analytics/overview"),
      api<DayCount[]>("/analytics/messages-timeseries?days=7"),
      api<ActiveUser[]>("/analytics/most-active-users?limit=5"),
      api<CommerceSummary>("/commerce/summary"),
    ])
      .then(([overview, series, top, sales]) => {
        setData({ overview, series, top, sales });
        setError(false);
      })
      .catch(() => setError(true));

  useEffect(() => {
    load();
  }, []);

  const now = new Intl.DateTimeFormat(locale, { hour: "2-digit", minute: "2-digit" }).format(new Date());

  // Today vs yesterday, only when yesterday had messages to compare against.
  const [yesterday, today] = data ? data.series.slice(-2).map((d) => d.count) : [0, 0];
  const messagesDelta = yesterday > 0 ? { pct: ((today - yesterday) / yesterday) * 100, period: t.common.vsYesterday } : undefined;
  const sales = data?.sales;
  const salesDelta = sales && sales.sales_yesterday > 0 ? { pct: ((sales.sales_today - sales.sales_yesterday) / sales.sales_yesterday) * 100, period: t.common.vsYesterday } : undefined;
  // Converted into the currency picked in the top bar (≈); stored amounts stay in the business currency.
  const money = useDisplayMoney(sales?.currency);
  const hasSales = sales ? sales.daily_sales.some((d) => d.total > 0) || sales.receivable > 0 : false;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader title={t.dashboard.title}>
        <div className="flex flex-wrap gap-2">
          <Badge icon={Zap} title={t.dashboard.instantAnswers} desc={t.dashboard.instantAnswersDesc} />
          <Badge icon={MessageCircle} title={t.dashboard.worksOnWhatsapp} desc={t.dashboard.worksOnWhatsappDesc} />
        </div>
      </PageHeader>

      <ShareLinkBanner />
      <QrStatusBanner />

      {/* Sales, in the business currency, from issued invoices. */}
      <section className="rounded-2xl border border-border bg-surface p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">{t.dashboard.salesTitle}</h2>
          <span className="rounded-full bg-brand-soft px-2.5 py-0.5 text-xs text-brand-strong">{format(t.dashboard.asOf, { time: now })}</span>
        </div>
        <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatTile icon={Wallet} label={t.dash.salesToday} value={sales ? money.fmt(sales.sales_today) : "…"} delta={salesDelta} />
          <StatTile icon={CalendarDays} label={t.dash.salesMonth} value={sales ? money.fmt(sales.sales_month) : "…"} />
          <StatTile icon={HandCoins} label={t.dash.receivable} value={sales ? money.fmt(sales.receivable) : "…"} />
          <Link href="/items" className="rounded-xl focus-visible:outline-2 focus-visible:outline-brand">
            <StatTile icon={AlertTriangle} label={t.dash.lowStock} value={sales ? number(sales.low_stock_items) : "…"} />
          </Link>
        </div>
        <div className="mt-3">
          <FxNote money={money} />
        </div>
        {sales && !hasSales && (
          <p className="mt-3 flex flex-wrap items-center gap-2 text-xs text-muted">
            {t.dash.noSalesYet}
            <Link href="/sale-invoices" className="inline-flex items-center gap-1 font-medium text-brand-strong hover:underline">
              <Plus className="size-3" aria-hidden /> {t.dash.firstInvoice}
            </Link>
          </p>
        )}
      </section>

      <div className="grid gap-6 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <AssistantPanel />
        </div>

        <div className="space-y-6 lg:col-span-2">
          <section>
            <h2 className="mb-3 font-semibold">{t.dashboard.activityTitle}</h2>
            {error ? (
              <p className="rounded-xl bg-critical/10 p-4 text-sm text-critical">
                {t.common.error}{" "}
                <button type="button" onClick={load} className="underline">
                  {t.common.retry}
                </button>
              </p>
            ) : (
              <div className="grid grid-cols-2 gap-3">
                <StatTile icon={Users} label={t.dashboard.totalCustomers} value={data ? number(data.overview.total_users) : "…"} />
                <StatTile icon={MessagesSquare} label={t.dashboard.totalConversations} value={data ? number(data.overview.total_conversations) : "…"} />
                <StatTile icon={MessageCircle} label={t.dashboard.messagesToday} value={data ? number(data.overview.messages_today) : "…"} delta={messagesDelta} />
                <StatTile icon={Bot} label={t.dashboard.aiReplies} value={data ? number(data.overview.ai_replies_sent) : "…"} />
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-border bg-surface p-5">
            <h2 className="font-semibold">{t.dashboard.topCustomers}</h2>
            {data && data.top.length === 0 && <p className="mt-3 text-sm text-muted">{t.common.noData}</p>}
            <ul className="mt-3 space-y-2">
              {data?.top.map((u) => (
                <li key={u.phone_number} className="flex items-center gap-3 text-sm">
                  <span className="grid size-8 place-items-center rounded-full bg-brand-soft text-xs font-semibold text-brand-strong">
                    {u.name ? u.name.slice(0, 2).toUpperCase() : <User className="size-4" aria-hidden />}
                  </span>
                  <span className="flex-1 truncate">{u.name ?? `+${u.phone_number}`}</span>
                  <span className="tabular-nums text-muted">
                    {number(u.message_count)} {t.dashboard.messages}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>

      {sales && hasSales && (
        <BarChart
          title={t.dash.salesChartTitle}
          caption={format(t.dash.salesChartCaption, { currency: money.currency })}
          valueLabel={t.dash.salesToday}
          data={sales.daily_sales.map((d) => ({ date: d.date, value: money.value(d.total) }))}
          formatValue={money.format}
          formatTick={money.compact}
        />
      )}
      {data && <MessagesChart data={data.series} />}
    </div>
  );
}

function Badge({ icon: Icon, title, desc }: { icon: typeof Zap; title: string; desc: string }) {
  return (
    <div className="flex items-center gap-2.5 rounded-xl border border-border bg-surface px-3 py-2">
      <span className="grid size-8 place-items-center rounded-lg bg-brand-soft text-brand">
        <Icon className="size-4" aria-hidden />
      </span>
      <div className="leading-tight">
        <p className="text-sm font-medium">{title}</p>
        <p className="text-xs text-muted">{desc}</p>
      </div>
    </div>
  );
}
