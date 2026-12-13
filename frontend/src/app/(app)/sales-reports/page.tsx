"use client";

import { Coins, FileText, HandCoins, Percent, ShoppingCart, TrendingUp, Truck, Wallet } from "lucide-react";
import { useEffect, useState } from "react";
import { FxNote } from "@/components/fx-note";
import { BarChart } from "@/components/messages-chart";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useDisplayMoney, useSession } from "@/components/session";
import { StatTile } from "@/components/stat-tile";
import { Card, Input, Notice, Table, Tabs, td } from "@/components/ui";
import { api, qs, type SalesReport } from "@/lib/api";

type Preset = "7" | "30" | "90" | "month" | "custom";

const iso = (d: Date) => d.toLocaleDateString("en-CA");
function range(preset: Preset): { from: string; to: string } {
  const end = new Date();
  const start = new Date();
  if (preset === "month") start.setDate(1);
  else start.setDate(end.getDate() - (Number(preset) - 1));
  return { from: iso(start), to: iso(end) };
}

export default function SalesReportsPage() {
  const { t, number, locale } = usePreferences();
  const { business } = useSession();
  const [preset, setPreset] = useState<Preset>("30");
  const [custom, setCustom] = useState(range("30"));
  const [report, setReport] = useState<SalesReport | null>(null);
  const [error, setError] = useState(false);

  const { from, to } = preset === "custom" ? custom : range(preset);
  useEffect(() => {
    api<SalesReport>(`/reports/sales${qs({ from, to })}`)
      .then((r) => {
        setReport(r);
        setError(false);
      })
      .catch(() => setError(true));
  }, [from, to]);

  const currency = report?.currency ?? business?.currency ?? "USD";
  const money = useDisplayMoney(currency);
  const margin = report && report.subtotal > 0 ? report.gross_profit / report.subtotal : 0;

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={t.rep.salesTitle} subtitle={t.modules.salesReports} />
      <div className="flex flex-wrap items-center gap-3">
        <Tabs<Preset>
          value={preset}
          onChange={setPreset}
          options={[
            { value: "7", label: t.rep.last7 },
            { value: "30", label: t.rep.last30 },
            { value: "90", label: t.rep.last90 },
            { value: "month", label: t.rep.thisMonth },
            { value: "custom", label: "…" },
          ]}
        />
        {preset === "custom" && (
          <div className="flex items-center gap-2 text-sm">
            <label className="text-muted" htmlFor="rep-from">
              {t.rep.from}
            </label>
            <Input id="rep-from" type="date" className="w-40" value={custom.from} max={custom.to} onChange={(e) => setCustom({ ...custom, from: e.target.value })} />
            <label className="text-muted" htmlFor="rep-to">
              {t.rep.to}
            </label>
            <Input id="rep-to" type="date" className="w-40" value={custom.to} min={custom.from} onChange={(e) => setCustom({ ...custom, to: e.target.value })} />
          </div>
        )}
      </div>
      {error && <Notice tone="error">{t.common.error}</Notice>}

      {report && (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <StatTile icon={Wallet} label={t.rep.sales} value={money.fmt(report.total)} />
            <StatTile icon={FileText} label={t.rep.invoices} value={number(report.invoice_count)} />
            <StatTile icon={TrendingUp} label={t.rep.grossProfit} value={money.fmt(report.gross_profit)} />
            <StatTile icon={Percent} label={t.rep.tax} value={money.fmt(report.tax)} />
            <StatTile icon={HandCoins} label={t.rep.outstanding} value={money.fmt(report.outstanding)} />
            <StatTile icon={ShoppingCart} label={t.rep.avgInvoice} value={money.fmt(report.average_invoice)} />
            <StatTile icon={Truck} label={t.rep.purchases} value={money.fmt(report.purchases)} />
            <StatTile icon={Coins} label={t.rep.margin} value={new Intl.NumberFormat(locale, { style: "percent", maximumFractionDigits: 1 }).format(margin)} />
          </div>
          <FxNote money={money} />

          {report.invoice_count === 0 ? (
            <Notice tone="info">{t.rep.noSales}</Notice>
          ) : (
            <>
              <BarChart
                title={t.rep.dailySales}
                caption={t.rep.dailyCaption}
                valueLabel={t.rep.sales}
                data={report.daily.map((d) => ({ date: d.date, value: money.value(d.total) }))}
                formatValue={money.format}
                formatTick={money.compact}
              />
              <div className="grid gap-4 lg:grid-cols-2">
                <Card title={t.rep.topItems}>
                  <Table head={[t.inv.item, t.com.quantity, t.rep.revenue, t.rep.profit]}>
                    {report.top_items.map((i) => (
                      <tr key={i.name}>
                        <td className={td}>{i.name}</td>
                        <td className={`${td} tabular-nums`}>{number(i.quantity)}</td>
                        <td className={`${td} tabular-nums`}>{money.fmt(i.revenue)}</td>
                        <td className={`${td} tabular-nums ${i.profit < 0 ? "text-critical" : ""}`}>{money.fmt(i.profit)}</td>
                      </tr>
                    ))}
                  </Table>
                </Card>
                <Card title={t.rep.topCustomers}>
                  <Table head={[t.inv.customer, t.rep.invoices, t.com.total, t.rep.outstanding]}>
                    {report.top_customers.map((c) => (
                      <tr key={c.name}>
                        <td className={td}>{c.name}</td>
                        <td className={`${td} tabular-nums`}>{number(c.invoices)}</td>
                        <td className={`${td} tabular-nums`}>{money.fmt(c.total)}</td>
                        <td className={`${td} tabular-nums`}>{money.fmt(c.outstanding)}</td>
                      </tr>
                    ))}
                  </Table>
                </Card>
              </div>
              <p className="text-xs text-muted">{t.rep.profitNote}</p>
            </>
          )}
        </>
      )}
    </div>
  );
}
