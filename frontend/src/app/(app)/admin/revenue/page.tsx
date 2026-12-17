"use client";

import { CalendarClock, CircleDollarSign, Download, Gift, PauseCircle, Search, Sparkles, TrendingUp, UserMinus, UserPlus, Users } from "lucide-react";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { BarChart } from "@/components/messages-chart";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { StatTile } from "@/components/stat-tile";
import { Badge, Button, Card, Notice, Pager, Table, Tabs, td } from "@/components/ui";
import { api, type RevenueCustomer, type RevenueSnapshot } from "@/lib/api";
import { downloadCsv } from "@/lib/csv";
import { formatMoney } from "@/lib/currency";
import { format } from "@/lib/i18n";
import { methodName } from "@/lib/tchin";

type Filter = "all" | "paying" | "renew" | "expired" | "never";

const PAGE = 25;

const FILTERS: Record<Filter, (c: RevenueCustomer) => boolean> = {
  all: () => true,
  paying: (c) => c.source === "paying",
  renew: (c) => c.renew_soon,
  expired: (c) => c.subscription_status === "expired",
  never: (c) => c.subscription_status === "none",
};

/** Super admin: money collected, recurring revenue, and what each client pays. */
export default function AdminRevenuePage() {
  const { t, number, locale } = usePreferences();
  const [data, setData] = useState<RevenueSnapshot | null>(null);
  const [error, setError] = useState(false);
  const [by, setBy] = useState<"month" | "year">("month");
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    api<RevenueSnapshot>("/admin/revenue")
      .then(setData)
      .catch(() => setError(true));
  }, []);

  const money = (n: number) => formatMoney(n, data?.currency ?? "XOF", locale);
  const compact = (n: number) => new Intl.NumberFormat(locale, { notation: "compact", maximumFractionDigits: 1 }).format(n);
  const percent = (n: number) => new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 }).format(n / 100);
  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(iso)) : "—");
  const period = (iso: string, options: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat(locale, { ...options, timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`));
  const shortPeriod = (iso: string) => period(iso, by === "month" ? { month: "short" } : { year: "numeric" });
  const fullPeriod = (iso: string) => period(iso, by === "month" ? { month: "long", year: "numeric" } : { year: "numeric" });
  const method = (code: string | null) => (code === "manual" ? t.admin.manualMethod : methodName(code));

  const customers = useMemo(() => {
    const q = search.trim().toLowerCase();
    return (data?.customers ?? []).filter(
      (c) => FILTERS[filter](c) && (!q || [c.business_name, c.owner_name, c.owner_email, c.plan_name].filter(Boolean).join(" ").toLowerCase().includes(q)),
    );
  }, [data, filter, search]);

  const sourceLabel = {
    paying: t.admin.sourcePaying,
    former: t.admin.sourceFormer,
    complimentary: t.admin.sourceComplimentary,
    test: t.admin.sourceTest,
    none: t.sub.statusNone,
  };
  const sourceTone = { paying: "good", former: "critical", complimentary: "neutral", test: "warning", none: "neutral" } as const;
  const statusLabel = { active: t.sub.statusActive, expired: t.sub.statusExpired, none: t.sub.statusNone };

  const exportCsv = () => {
    const day = (iso: string | null) => iso?.slice(0, 10) ?? "";
    const columns: [string, (c: RevenueCustomer) => string | number | null][] = [
      [t.admin.business, (c) => c.business_name],
      [t.admin.owner, (c) => c.owner_name],
      [t.admin.email, (c) => c.owner_email],
      [t.admin.country, (c) => c.country],
      [t.admin.joined, (c) => day(c.joined_at)],
      [t.admin.source, (c) => sourceLabel[c.source]],
      [t.sub.currentPlan, (c) => c.plan_name],
      [t.billing.statusCol, (c) => statusLabel[c.subscription_status]],
      [t.sub.endDate, (c) => day(c.ends_at)],
      [`${t.admin.perMonth} (XOF)`, (c) => c.monthly_equivalent],
      [`${t.admin.paidYear} (XOF)`, (c) => c.paid_year],
      [`${t.admin.paidAll} (XOF)`, (c) => c.paid_all],
      [`${t.admin.netCollected} (XOF)`, (c) => c.net],
      [t.admin.paymentCount, (c) => c.purchase_count],
      [t.admin.lastPayment, (c) => day(c.last_paid_at)],
      [t.billing.methodCol, (c) => (c.last_method ? method(c.last_method) : "")],
      [t.admin.creditsLeft, (c) => c.credits_left],
      [t.admin.aiReplies30d, (c) => c.ai_replies_30d],
    ];
    downloadCsv(`wasell-clients-${data?.month ?? ""}.csv`, [columns.map(([title]) => title), ...customers.map((c) => columns.map(([, value]) => value(c)))]);
  };

  const v = (n: number | undefined) => (n === undefined ? "…" : number(n));
  const m = (n: number | undefined) => (n === undefined ? "…" : money(n));
  const periods = data ? (by === "month" ? data.months : data.years) : [];
  const count = (f: Filter) => data?.customers.filter(FILTERS[f]).length;

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader title={t.admin.revenueTitle} subtitle={t.admin.revenueSubtitle}>
        <Link href="/admin/plans" className="text-sm font-medium text-brand-strong hover:underline">
          {t.sub.adminTitle}
        </Link>
      </PageHeader>
      {error && <Notice tone="error">{t.common.error}</Notice>}
      <Notice tone="info">{t.admin.revenueHint}</Notice>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatTile
          icon={CircleDollarSign}
          label={t.admin.collectedMonth}
          value={m(data?.collected_month)}
          delta={
            data && data.collected_prev_month > 0
              ? { pct: ((data.collected_month - data.collected_prev_month) / data.collected_prev_month) * 100, period: t.admin.vsPrevMonth }
              : undefined
          }
        />
        <StatTile icon={CircleDollarSign} label={t.admin.collectedYear} value={m(data?.collected_year)} />
        <StatTile icon={CircleDollarSign} label={t.admin.collectedAll} value={m(data?.collected_all)} />
        <StatTile icon={CircleDollarSign} label={t.admin.netCollected} value={m(data?.net_all)} />
        <StatTile icon={TrendingUp} label={t.admin.mrr} value={m(data?.mrr)} />
        <StatTile icon={TrendingUp} label={t.admin.arr} value={m(data?.arr)} />
        <StatTile icon={CalendarClock} label={t.admin.due30d} value={m(data?.due_30d)} />
        <StatTile icon={CircleDollarSign} label={t.admin.arpu} value={m(data?.arpu)} />
        <StatTile icon={Users} label={t.admin.payingCustomers} value={v(data?.paying_customers)} />
        <StatTile icon={UserPlus} label={t.admin.newMonth} value={v(data?.new_customers_month)} />
        <StatTile icon={UserMinus} label={t.admin.lostMonth} value={v(data?.lost_customers_month)} />
        <StatTile icon={CalendarClock} label={t.admin.expiringSoon} value={v(data?.expiring_soon)} />
        <StatTile icon={Sparkles} label={t.admin.activeSubs} value={v(data?.active_subscriptions)} />
        <StatTile icon={Gift} label={t.admin.complimentary} value={v(data?.active_complimentary)} />
        <StatTile icon={PauseCircle} label={t.admin.expiredSubs} value={v(data?.expired_subscriptions)} />
        <StatTile icon={Users} label={t.admin.neverSubscribed} value={v(data?.never_subscribed)} />
      </div>

      {data && (
        <div className="space-y-1 text-xs text-muted">
          <p>{t.admin.mrrHint}</p>
          <p>
            {[
              `${t.admin.subscriptionsCollected}: ${money(data.collected_subscriptions)}`,
              `${t.admin.packsCollected}: ${money(data.collected_packs)}`,
              `${t.admin.manualCollected}: ${money(data.collected_manual)}`,
              `${t.admin.fees}: ${money(data.fees_all)}`,
              data.fees_unknown > 0 && `${number(data.fees_unknown)} ${t.admin.feesUnknown}`,
              `${t.admin.averageCollected}: ${money(data.average_collected)}`,
              `${t.admin.conversion}: ${number(data.ever_paid_customers)} / ${number(data.total_customers)} (${percent(data.conversion_pct)})`,
              `${t.admin.churn}: ${percent(data.churn_pct)}`,
              `${t.admin.unfinished}: ${number(data.unfinished_payments_30d)}`,
              data.test_collected > 0 && `${t.admin.testCollected}: ${money(data.test_collected)}`,
            ]
              .filter(Boolean)
              .join(" · ")}
          </p>
        </div>
      )}

      {data && (
        <section className="space-y-3">
          <Tabs
            value={by}
            onChange={setBy}
            options={[
              { value: "month", label: t.admin.byMonth },
              { value: "year", label: t.admin.byYear },
            ]}
          />
          <BarChart
            key={by}
            title={by === "month" ? t.admin.chartTitleMonth : t.admin.chartTitleYear}
            caption={t.admin.chartCaption}
            valueLabel={t.admin.collected}
            data={periods.map((p) => ({ date: p.date, value: p.amount }))}
            formatValue={money}
            formatTick={compact}
            formatDate={shortPeriod}
            formatFullDate={fullPeriod}
          />
          <Table
            head={[
              t.billing.date,
              t.admin.collected,
              t.admin.subscriptionsCollected,
              t.admin.packsCollected,
              t.admin.netShort,
              t.admin.payments,
              t.admin.newSubscribers,
              t.admin.renewals,
            ]}
          >
            {[...periods].reverse().map((p) => (
              <tr key={p.date}>
                <td className={`${td} whitespace-nowrap`}>{fullPeriod(p.date)}</td>
                <td className={`${td} font-medium tabular-nums`}>{money(p.amount)}</td>
                <td className={`${td} tabular-nums`}>{money(p.subscriptions)}</td>
                <td className={`${td} tabular-nums`}>{money(p.packs)}</td>
                <td className={`${td} tabular-nums`}>{money(p.net)}</td>
                <td className={`${td} tabular-nums`}>{number(p.count)}</td>
                <td className={`${td} tabular-nums`}>{number(p.new_customers)}</td>
                <td className={`${td} tabular-nums`}>{number(p.renewals)}</td>
              </tr>
            ))}
          </Table>
        </section>
      )}

      {data && data.by_plan.length > 0 && (
        <Card title={t.admin.byPlan}>
          <Table head={[t.sub.name, t.sub.price, t.admin.activeSubs, t.admin.payingShort, t.admin.perMonth, t.admin.collectedAll]}>
            {data.by_plan.map((p) => (
              <tr key={p.plan_id ?? "deleted"}>
                <td className={`${td} font-medium`}>{p.name}</td>
                <td className={`${td} tabular-nums`}>{p.price > 0 ? money(p.price) : t.sub.notForSale}</td>
                <td className={`${td} tabular-nums`}>{number(p.active)}</td>
                <td className={`${td} tabular-nums`}>{number(p.paying)}</td>
                <td className={`${td} tabular-nums`}>{money(p.mrr)}</td>
                <td className={`${td} tabular-nums`}>{money(p.collected)}</td>
              </tr>
            ))}
          </Table>
        </Card>
      )}

      <Card
        title={t.admin.customersTitle}
        actions={
          <Button size="sm" variant="secondary" onClick={exportCsv} disabled={customers.length === 0}>
            <Download className="size-4" aria-hidden />
            {t.admin.exportCsv}
          </Button>
        }
      >
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <Tabs
            value={filter}
            onChange={(f) => {
              setFilter(f);
              setOffset(0);
            }}
            options={[
              { value: "all", label: t.admin.tabAll, count: count("all") },
              { value: "paying", label: t.admin.tabPaying, count: count("paying") },
              { value: "renew", label: t.admin.tabRenew, count: count("renew") },
              { value: "expired", label: t.admin.tabFormer, count: count("expired") },
              { value: "never", label: t.admin.tabNever, count: count("never") },
            ]}
          />
          <div className="flex min-w-64 flex-1 items-center gap-2 rounded-lg border border-border bg-background px-3">
            <Search className="size-4 text-muted" aria-hidden />
            <input
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setOffset(0);
              }}
              placeholder={t.admin.searchCustomers}
              aria-label={t.admin.searchCustomers}
              className="h-10 w-full bg-transparent text-sm outline-none"
            />
          </div>
        </div>
        {!data ? (
          <p className="text-sm text-muted">{error ? t.common.error : t.common.loading}</p>
        ) : customers.length === 0 ? (
          <p className="text-sm text-muted">{t.admin.customersEmpty}</p>
        ) : (
          <>
            <Table
              head={[
                t.admin.business,
                t.admin.source,
                t.sub.currentPlan,
                t.admin.perMonth,
                t.admin.paidYear,
                t.admin.paidAll,
                t.admin.lastPayment,
                t.admin.creditsLeft,
                t.admin.aiReplies30d,
              ]}
            >
              {customers.slice(offset, offset + PAGE).map((c) => (
                <tr key={c.business_id}>
                  <td className={td}>
                    <Link href={`/admin/businesses/${c.business_id}`} className="font-medium hover:underline">
                      {c.business_name}
                    </Link>
                    {c.business_status !== "active" && (
                      <span className="ml-2">
                        <Badge tone="critical">{t.saas.suspended}</Badge>
                      </span>
                    )}
                    {c.owner_email && <span className="block text-xs text-muted">{c.owner_email}</span>}
                  </td>
                  <td className={`${td} whitespace-nowrap`}>
                    <Badge tone={sourceTone[c.source]}>{sourceLabel[c.source]}</Badge>
                  </td>
                  <td className={`${td} whitespace-nowrap`}>
                    {c.plan_name ?? "—"}
                    {c.ends_at && (
                      <span className={`block text-xs ${c.renew_soon || c.subscription_status === "expired" ? "text-critical" : "text-muted"}`}>
                        {c.subscription_status === "expired"
                          ? format(t.sub.endedOn, { date: date(c.ends_at) })
                          : `${date(c.ends_at)} · ${format(t.sub.daysLeft, { days: c.days_left ?? 0 })}`}
                      </span>
                    )}
                  </td>
                  <td className={`${td} whitespace-nowrap tabular-nums`}>{c.monthly_equivalent > 0 ? money(c.monthly_equivalent) : "—"}</td>
                  <td className={`${td} whitespace-nowrap tabular-nums`}>{c.paid_year > 0 ? money(c.paid_year) : "—"}</td>
                  <td className={`${td} whitespace-nowrap tabular-nums`}>
                    {c.paid_all > 0 ? money(c.paid_all) : "—"}
                    {c.paid_packs > 0 && (
                      <span className="block text-xs text-muted">
                        {t.sub.kindPack}: {money(c.paid_packs)}
                      </span>
                    )}
                    {c.test_paid > 0 && (
                      <span className="block text-xs text-muted">
                        {t.admin.sourceTest}: {money(c.test_paid)}
                      </span>
                    )}
                  </td>
                  <td className={`${td} whitespace-nowrap text-muted`}>
                    {date(c.last_paid_at)}
                    {c.last_method && <span className="block text-xs">{method(c.last_method)}</span>}
                  </td>
                  <td className={`${td} tabular-nums`}>{number(c.credits_left)}</td>
                  <td className={`${td} tabular-nums`}>{number(c.ai_replies_30d)}</td>
                </tr>
              ))}
            </Table>
            <Pager offset={offset} limit={PAGE} total={customers.length} onChange={setOffset} />
          </>
        )}
      </Card>
    </div>
  );
}
