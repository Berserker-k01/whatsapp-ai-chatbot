"use client";

import { ArrowLeft, Bot, Coins, MessagesSquare, Users } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { CreditsDialog, creditsMessage } from "@/components/admin-dialogs";
import { AdminSubscriptionCard } from "@/components/admin-subscription";
import { CreditLedger } from "@/components/credit-ledger";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { StatTile } from "@/components/stat-tile";
import { Badge, Button, Card, Notice, Table, td } from "@/components/ui";
import { api, type Account, type Business, type CreditTransaction, type Overview } from "@/lib/api";
import { countryName } from "@/lib/countries";
import { format, LOCALE_LABELS, isLocale } from "@/lib/i18n";

type Detail = { business: Business; team: Account[]; overview: Overview; transactions: CreditTransaction[] };

export default function AdminBusinessDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { t, number, locale } = usePreferences();
  const { openBusiness } = useSession();
  const [data, setData] = useState<Detail | null>(null);
  const [error, setError] = useState(false);
  const [crediting, setCrediting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const load = useCallback(
    () =>
      api<Detail>(`/admin/businesses/${id}`)
        .then((d) => {
          setData(d);
          setError(false);
        })
        .catch(() => setError(true)),
    [id],
  );

  useEffect(() => {
    load();
  }, [load]);

  if (error) return <Notice tone="error">{t.common.error}</Notice>;
  if (!data) return <p className="text-sm text-muted">{t.common.loading}</p>;
  const b = data.business;
  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso)) : t.saas.never);

  const toggleStatus = async () => {
    const next = b.status === "active" ? "suspended" : "active";
    if (next === "suspended" && !window.confirm(format(t.admin.confirmSuspend, { name: b.name }))) return;
    await api(`/admin/businesses/${b.id}`, { method: "PATCH", body: JSON.stringify({ status: next }) });
    load();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <Link href="/admin/businesses" className="inline-flex items-center gap-1 text-sm text-muted hover:text-foreground">
        <ArrowLeft className="size-4" aria-hidden /> {t.saas.businesses}
      </Link>
      <PageHeader
        title={b.name}
        subtitle={[b.country && countryName(b.country, locale), b.currency, isLocale(b.language) ? LOCALE_LABELS[b.language] : b.language, `${t.admin.plan}: ${b.plan}`]
          .filter(Boolean)
          .join(" · ")}
      >
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone={b.status === "active" ? "good" : "critical"}>{b.status === "active" ? t.saas.active : t.saas.suspended}</Badge>
          <Button onClick={() => openBusiness({ id: b.id, name: b.name })}>{t.saas.open}</Button>
          <Button variant="secondary" onClick={() => setCrediting(true)}>
            {t.admin.addCredits}
          </Button>
          <Button variant={b.status === "active" ? "danger" : "secondary"} onClick={toggleStatus}>
            {b.status === "active" ? t.admin.suspend : t.admin.activate}
          </Button>
        </div>
      </PageHeader>

      {notice && <Notice tone="success">{notice}</Notice>}

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile icon={Coins} label={t.admin.credits} value={number(b.total_credits)} />
        <StatTile icon={Users} label={t.admin.contacts} value={number(data.overview.total_users)} />
        <StatTile icon={MessagesSquare} label={t.admin.messages} value={number(data.overview.total_messages)} />
        <StatTile icon={Bot} label={t.admin.aiReplies} value={number(data.overview.ai_replies_sent)} />
      </div>

      <AdminSubscriptionCard businessId={b.id} businessName={b.name} onChanged={load} />

      <Card title={t.saas.team}>
        <Table head={[t.saas.name, t.saas.email, t.saas.role, t.saas.status, t.admin.lastLogin]}>
          {data.team.map((a) => (
            <tr key={a.id}>
              <td className={`${td} font-medium`}>{a.full_name}</td>
              <td className={`${td} text-muted`}>{a.email}</td>
              <td className={td}>{t.roles[a.role]}</td>
              <td className={td}>
                <Badge tone={a.is_active ? "good" : "neutral"}>{a.is_active ? t.saas.active : t.saas.disabled}</Badge>
              </td>
              <td className={`${td} text-muted`}>{date(a.last_login_at)}</td>
            </tr>
          ))}
        </Table>
      </Card>

      <Card title={t.admin.recentTransactions}>
        <CreditLedger items={data.transactions} />
      </Card>

      {crediting && (
        <CreditsDialog
          business={b}
          onClose={() => setCrediting(false)}
          onDone={(balance) => {
            setCrediting(false);
            setNotice(creditsMessage(t, balance, number));
            load();
          }}
        />
      )}
    </div>
  );
}
