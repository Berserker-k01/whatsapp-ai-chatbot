"use client";

import { Pencil, Plus, Trash2, Users } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { FxNote } from "@/components/fx-note";
import { useDisplayMoney, useSession } from "@/components/session";
import { PartyDialog } from "@/components/party-dialog";
import { Badge, Button, EmptyState, Input, Notice, Pager, Table, Tabs, td } from "@/components/ui";
import { api, ApiError, qs, type Paginated, type Party, type PartyKind } from "@/lib/api";
import { format } from "@/lib/i18n";

const PAGE = 50;
type Filter = "all" | "customer" | "supplier";

export default function PartiesPage() {
  const { t, number } = usePreferences();
  // Prices and balances in the currency picked in the top bar (≈); forms keep the business currency.
  const money = useDisplayMoney();
  const { canManage } = useSession();
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<Party> | null>(null);
  const [editing, setEditing] = useState<Partial<Party> | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Paginated<Party>>(`/parties${qs({ kind: filter === "all" ? "" : filter, search, limit: PAGE, offset })}`)
      .then((p) => {
        setPage(p);
        setError(null);
      })
      .catch(() => setError(t.common.error));
  }, [filter, search, offset, t.common.error]);

  useEffect(() => {
    const id = setTimeout(load, 200);
    return () => clearTimeout(id);
  }, [load]);

  const remove = async (p: Party) => {
    if (!window.confirm(format(t.com.confirmDelete, { name: p.name }))) return;
    try {
      await api(`/parties/${p.id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t.parties.hasInvoices : t.common.error);
    }
  };

  const kindLabel = (k: PartyKind) => ({ customer: t.parties.customer, supplier: t.parties.supplier, both: t.parties.both })[k];

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={t.parties.title} subtitle={t.modules.parties}>
        <Button onClick={() => setEditing({ kind: filter === "supplier" ? "supplier" : "customer" })}>
          <Plus className="size-4" aria-hidden /> {t.parties.newParty}
        </Button>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-3">
        <Tabs<Filter>
          value={filter}
          onChange={(v) => (setFilter(v), setOffset(0))}
          options={[
            { value: "all", label: t.com.all },
            { value: "customer", label: t.parties.customers },
            { value: "supplier", label: t.parties.suppliers },
          ]}
        />
        <Input className="max-w-xs" placeholder={t.com.search} value={search} onChange={(e) => (setSearch(e.target.value), setOffset(0))} aria-label={t.com.search} />
      </div>
      {error && <Notice tone="error">{error}</Notice>}

      {page && page.total === 0 && !search ? (
        <EmptyState icon={Users} title={t.parties.title} text={t.parties.noParties} />
      ) : (
        <Table head={[t.com.name, t.com.type, t.com.phone, t.parties.invoices, t.parties.receivable, t.parties.payable, t.com.actions]}>
          {page?.items.map((p) => (
            <tr key={p.id}>
              <td className={td}>
                <p className="font-medium">{p.name}</p>
                {p.email && <p className="text-xs text-muted">{p.email}</p>}
              </td>
              <td className={td}>
                <Badge tone={p.kind === "supplier" ? "neutral" : "brand"}>{kindLabel(p.kind)}</Badge>
              </td>
              <td className={`${td} tabular-nums text-muted`}>{p.phone ?? "—"}</td>
              <td className={`${td} tabular-nums`}>{number(p.invoice_count)}</td>
              <td className={`${td} tabular-nums ${p.receivable > 0 ? "font-medium" : "text-muted"}`}>{money.fmt(p.receivable)}</td>
              <td className={`${td} tabular-nums ${p.payable > 0 ? "font-medium" : "text-muted"}`}>{money.fmt(p.payable)}</td>
              <td className={td}>
                <div className="flex gap-1">
                  <Button size="sm" variant="ghost" aria-label={t.com.edit} onClick={() => setEditing(p)}>
                    <Pencil className="size-4" aria-hidden />
                  </Button>
                  {canManage && (
                    <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => remove(p)}>
                      <Trash2 className="size-4 text-critical" aria-hidden />
                    </Button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}
      <FxNote money={money} />
      {page && <Pager offset={offset} limit={PAGE} total={page.total} onChange={setOffset} />}

      {editing && <PartyDialog value={editing} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
    </div>
  );
}
