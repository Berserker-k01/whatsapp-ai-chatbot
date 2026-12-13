"use client";

import { CheckCheck, Eye, Megaphone, Send, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { StatTile } from "@/components/stat-tile";
import { Badge, EmptyState, Notice, Table, td } from "@/components/ui";
import { api, type Campaign } from "@/lib/api";

type Report = {
  totals: { total: number; sent_total: number; delivered_total: number; read: number; failed: number; pending: number; delivery_rate: number; read_rate: number; campaigns: number };
  campaigns: Campaign[];
};

/** A thin horizontal meter for a 0–1 rate, with the value printed beside it. */
function Rate({ value }: { value: number }) {
  return (
    <span className="flex items-center gap-2">
      <span className="h-1.5 w-20 overflow-hidden rounded-full bg-background">
        <span className="block h-full rounded-full bg-series-1" style={{ width: `${Math.round(value * 100)}%` }} />
      </span>
      <span className="tabular-nums">{Math.round(value * 100)}%</span>
    </span>
  );
}

export default function CampaignReportsPage() {
  const { t, number, locale } = usePreferences();
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<Report>("/reports/campaigns")
      .then(setReport)
      .catch(() => setError(true));
  }, []);

  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(iso)) : "—");
  const pct = (v: number) => `${Math.round(v * 100)}%`;
  const totals = report?.totals;

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={t.rep.campaignsTitle} subtitle={t.modules.campaignReports} />
      {error && <Notice tone="error">{t.common.error}</Notice>}
      {totals && (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
          <StatTile icon={Megaphone} label={t.rep.campaignsCount} value={number(totals.campaigns)} />
          <StatTile icon={Send} label={t.rep.messagesSent} value={number(totals.sent_total)} />
          <StatTile icon={CheckCheck} label={t.rep.deliveryRate} value={totals.sent_total ? pct(totals.delivery_rate) : "—"} />
          <StatTile icon={Eye} label={t.rep.readRate} value={totals.sent_total ? pct(totals.read_rate) : "—"} />
          <StatTile icon={XCircle} label={t.rep.failed} value={number(totals.failed)} />
        </div>
      )}
      {report && report.campaigns.length === 0 ? (
        <EmptyState icon={Megaphone} title={t.rep.campaignsTitle} text={t.rep.noCampaigns} />
      ) : (
        <>
          <Table head={[t.camp.name, t.com.date, t.com.status, t.rep.messagesSent, t.rep.deliveryRate, t.rep.readRate, t.rep.failed]}>
            {report?.campaigns.map((c) => (
              <tr key={c.id}>
                <td className={td}>
                  <p className="font-medium">{c.name}</p>
                  <p className="font-mono text-xs text-muted">{c.template_name ?? "—"}</p>
                </td>
                <td className={`${td} whitespace-nowrap text-muted`}>{date(c.started_at ?? c.scheduled_at)}</td>
                <td className={td}>
                  <Badge>{t.camp.status[c.status]}</Badge>
                </td>
                <td className={`${td} tabular-nums`}>
                  {number(c.stats.sent_total)} / {number(c.stats.total)}
                </td>
                <td className={td}>{c.stats.sent_total ? <Rate value={c.stats.delivery_rate} /> : "—"}</td>
                <td className={td}>{c.stats.sent_total ? <Rate value={c.stats.read_rate} /> : "—"}</td>
                <td className={`${td} tabular-nums ${c.stats.failed ? "text-critical" : "text-muted"}`}>{number(c.stats.failed)}</td>
              </tr>
            ))}
          </Table>
          <p className="text-xs text-muted">{t.rep.rateHelp}</p>
        </>
      )}
    </div>
  );
}
