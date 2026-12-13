"use client";

import { Plus, Search } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { CreateBusinessDialog, CreditsDialog, creditsMessage } from "@/components/admin-dialogs";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Notice, Pager, Table, td } from "@/components/ui";
import { api, type AdminBusinessRow, type Paginated } from "@/lib/api";
import { countryName } from "@/lib/countries";
import { format } from "@/lib/i18n";

const LIMIT = 20;

export default function AdminBusinessesPage() {
  const { t, number, locale } = usePreferences();
  const { openBusiness } = useSession();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<AdminBusinessRow> | null>(null);
  const [creating, setCreating] = useState(false);
  const [crediting, setCrediting] = useState<AdminBusinessRow | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(
    () =>
      api<Paginated<AdminBusinessRow>>(`/admin/businesses?limit=${LIMIT}&offset=${offset}&search=${encodeURIComponent(query)}`)
        .then((p) => {
          setPage(p);
          setError(false);
        })
        .catch(() => setError(true)),
    [offset, query],
  );

  useEffect(() => {
    load();
  }, [load]);

  const toggleStatus = async (b: AdminBusinessRow) => {
    const next = b.status === "active" ? "suspended" : "active";
    if (next === "suspended" && !window.confirm(format(t.admin.confirmSuspend, { name: b.name }))) return;
    await api(`/admin/businesses/${b.id}`, { method: "PATCH", body: JSON.stringify({ status: next }) });
    load();
  };

  const date = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(iso));

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader title={t.admin.businessesTitle} subtitle={t.admin.businessesSubtitle}>
        <Button onClick={() => setCreating(true)}>
          <Plus className="size-4" aria-hidden /> {t.admin.newBusiness}
        </Button>
      </PageHeader>

      <form
        className="mb-4 flex max-w-md items-center gap-2 rounded-lg border border-border bg-surface px-3"
        onSubmit={(e) => {
          e.preventDefault();
          setOffset(0);
          setQuery(search);
        }}
      >
        <Search className="size-4 text-muted" aria-hidden />
        <input value={search} onChange={(e) => setSearch(e.target.value)} placeholder={t.saas.searchPlaceholder} className="h-10 w-full bg-transparent text-sm outline-none" />
      </form>

      {notice && (
        <div className="mb-4">
          <Notice tone="success">{notice}</Notice>
        </div>
      )}
      {error && <Notice tone="error">{t.common.error}</Notice>}

      {page && page.items.length === 0 ? (
        <p className="rounded-2xl border border-border bg-surface p-6 text-sm text-muted">{t.admin.noBusinesses}</p>
      ) : (
        <Table head={[t.admin.business, t.admin.owner, t.saas.status, t.admin.credits, t.admin.contacts, t.admin.messages, t.admin.teamSize, t.saas.created, t.saas.actions]}>
          {page?.items.map((b) => (
            <tr key={b.id}>
              <td className={td}>
                <Link href={`/admin/businesses/${b.id}`} className="font-medium hover:underline">
                  {b.name}
                </Link>
                <p className="text-xs text-muted">
                  {[b.country && countryName(b.country, locale), b.currency].filter(Boolean).join(" · ")}
                </p>
              </td>
              <td className={`${td} text-muted`}>{b.owner_email ?? "—"}</td>
              <td className={td}>
                <Badge tone={b.status === "active" ? "good" : "critical"}>{b.status === "active" ? t.saas.active : t.saas.suspended}</Badge>
              </td>
              <td className={`${td} tabular-nums`}>{number(b.credits_balance)}</td>
              <td className={`${td} tabular-nums`}>{number(b.contacts)}</td>
              <td className={`${td} tabular-nums`}>{number(b.messages)}</td>
              <td className={`${td} tabular-nums`}>{number(b.team_size)}</td>
              <td className={`${td} whitespace-nowrap text-muted`}>{date(b.created_at)}</td>
              <td className={td}>
                <div className="flex flex-wrap gap-1.5">
                  <Button size="sm" onClick={() => openBusiness({ id: b.id, name: b.name })}>
                    {t.saas.open}
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => setCrediting(b)}>
                    {t.admin.credits}
                  </Button>
                  <Button size="sm" variant={b.status === "active" ? "danger" : "secondary"} onClick={() => toggleStatus(b)}>
                    {b.status === "active" ? t.admin.suspend : t.admin.activate}
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}
      {page && <Pager offset={offset} limit={LIMIT} total={page.total} onChange={setOffset} />}

      {creating && (
        <CreateBusinessDialog
          onClose={() => setCreating(false)}
          onCreated={() => {
            setCreating(false);
            setNotice(t.admin.created);
            load();
          }}
        />
      )}
      {crediting && (
        <CreditsDialog
          business={crediting}
          onClose={() => setCrediting(null)}
          onDone={(balance) => {
            setCrediting(null);
            setNotice(creditsMessage(t, balance, number));
            load();
          }}
        />
      )}
    </div>
  );
}
