"use client";

import { Search } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Notice, Pager, Table, td } from "@/components/ui";
import { api, type AdminAccountRow, type Paginated } from "@/lib/api";

const LIMIT = 20;

export default function AdminAccountsPage() {
  const { t, locale } = usePreferences();
  const { account: me } = useSession();
  const [search, setSearch] = useState("");
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<AdminAccountRow> | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(
    () =>
      api<Paginated<AdminAccountRow>>(`/admin/accounts?limit=${LIMIT}&offset=${offset}&search=${encodeURIComponent(query)}`)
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

  const toggle = async (a: AdminAccountRow) => {
    await api(`/admin/accounts/${a.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !a.is_active }) });
    load();
  };

  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso)) : t.saas.never);

  return (
    <div className="mx-auto max-w-7xl">
      <PageHeader title={t.admin.accountsTitle} subtitle={t.admin.accountsSubtitle} />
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
      {error && <Notice tone="error">{t.common.error}</Notice>}
      <Table head={[t.saas.name, t.saas.email, t.admin.business, t.saas.role, t.saas.status, t.admin.lastLogin, t.saas.actions]}>
        {page?.items.map((a) => (
          <tr key={a.id}>
            <td className={`${td} font-medium`}>{a.full_name}</td>
            <td className={`${td} text-muted`}>{a.email}</td>
            <td className={td}>
              {a.business_id ? (
                <Link href={`/admin/businesses/${a.business_id}`} className="hover:underline">
                  {a.business_name}
                </Link>
              ) : (
                "—"
              )}
            </td>
            <td className={td}>
              <Badge tone={a.role === "super_admin" ? "brand" : "neutral"}>{t.roles[a.role]}</Badge>
            </td>
            <td className={td}>
              <Badge tone={a.is_active ? "good" : "neutral"}>{a.is_active ? t.saas.active : t.saas.disabled}</Badge>
            </td>
            <td className={`${td} whitespace-nowrap text-muted`}>{date(a.last_login_at)}</td>
            <td className={td}>
              {a.id !== me.id && (
                <Button size="sm" variant={a.is_active ? "danger" : "secondary"} onClick={() => toggle(a)}>
                  {a.is_active ? t.admin.disable : t.admin.enable}
                </Button>
              )}
            </td>
          </tr>
        ))}
      </Table>
      {page && <Pager offset={offset} limit={LIMIT} total={page.total} onChange={setOffset} />}
    </div>
  );
}
