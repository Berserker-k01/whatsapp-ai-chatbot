"use client";

import { Ban, CheckCircle2, FileText, MessageCircle, Pencil, Plus, Printer, Receipt, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { PartyDialog } from "@/components/party-dialog";
import { usePreferences } from "@/components/providers";
import { FxNote } from "@/components/fx-note";
import { useDisplayMoney, useMoney, useSession } from "@/components/session";
import { Badge, Button, EmptyState, Field, Input, Modal, Notice, Pager, Select, Table, Tabs, Textarea, td, type BadgeTone } from "@/components/ui";
import { api, qs, type Invoice, type InvoiceKind, type InvoiceStatus, type InvoiceSummary, type Item, type Paginated, type Party } from "@/lib/api";
import { format } from "@/lib/i18n";

const PAGE = 50;
type Filter = "all" | "draft" | "unpaid" | "paid" | "cancelled";

export const STATUS_TONE: Record<InvoiceStatus, BadgeTone> = { draft: "neutral", issued: "warning", partial: "warning", paid: "good", cancelled: "critical" };

function decimals(currency: string): number {
  try {
    return new Intl.NumberFormat("en", { style: "currency", currency }).resolvedOptions().maximumFractionDigits ?? 2;
  } catch {
    return 2;
  }
}

const roundTo = (value: number, places: number) => Math.round((value + Number.EPSILON) * 10 ** places) / 10 ** places;
const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in the browser's time zone

export function InvoicesView({ kind }: { kind: InvoiceKind }) {
  const { t, locale } = usePreferences();
  const money = useMoney();
  // The list shows totals in the currency picked in the top bar (≈); an invoice itself always shows its own currency.
  const display = useDisplayMoney();
  const shown = (amount: number, currency: string) => (currency === display.source ? display.fmt(amount) : money(amount, currency));
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<InvoiceSummary> | null>(null);
  const [editing, setEditing] = useState<Invoice | "new" | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(() => {
    api<Paginated<InvoiceSummary>>(`/invoices${qs({ kind, status: filter === "all" ? "" : filter, search, limit: PAGE, offset })}`)
      .then((p) => {
        setPage(p);
        setError(false);
      })
      .catch(() => setError(true));
  }, [kind, filter, search, offset]);

  useEffect(() => {
    const id = setTimeout(load, 200);
    return () => clearTimeout(id);
  }, [load]);

  const sale = kind === "sale";
  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`)) : "—");

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={sale ? t.nav.saleInvoices : t.nav.purchaseBills} subtitle={sale ? t.modules.saleInvoices : t.modules.purchaseBills}>
        <Button onClick={() => setEditing("new")}>
          <Plus className="size-4" aria-hidden /> {sale ? t.inv.newSale : t.inv.newPurchase}
        </Button>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-3">
        <Tabs<Filter>
          value={filter}
          onChange={(v) => (setFilter(v), setOffset(0))}
          options={[
            { value: "all", label: t.com.all },
            { value: "draft", label: t.inv.status.draft },
            { value: "unpaid", label: t.inv.unpaid },
            { value: "paid", label: t.inv.status.paid },
            { value: "cancelled", label: t.inv.status.cancelled },
          ]}
        />
        <Input className="max-w-xs" placeholder={t.com.search} value={search} onChange={(e) => (setSearch(e.target.value), setOffset(0))} aria-label={t.com.search} />
      </div>
      {error && <Notice tone="error">{t.common.error}</Notice>}

      {page && page.total === 0 && filter === "all" && !search ? (
        <EmptyState icon={sale ? Receipt : FileText} title={sale ? t.inv.noInvoices : t.inv.noBills} text={sale ? t.inv.saleStockNote : t.inv.purchaseStockNote}>
          <Button onClick={() => setEditing("new")}>
            <Plus className="size-4" aria-hidden /> {sale ? t.inv.newSale : t.inv.newPurchase}
          </Button>
        </EmptyState>
      ) : (
        <Table head={[t.inv.number, sale ? t.inv.customer : t.inv.supplier, t.inv.issueDate, t.inv.dueDate, t.com.total, t.inv.balanceDue, t.com.status]}>
          {page?.items.map((inv) => (
            <tr key={inv.id} className="cursor-pointer hover:bg-background" onClick={() => setOpenId(inv.id)}>
              <td className={td}>
                <button type="button" className="font-medium text-brand-strong hover:underline" onClick={() => setOpenId(inv.id)}>
                  {inv.number}
                </button>
              </td>
              <td className={td}>{inv.party?.name ?? <span className="text-muted">{sale ? t.inv.walkIn : t.inv.noSupplier}</span>}</td>
              <td className={`${td} whitespace-nowrap text-muted`}>{date(inv.issue_date)}</td>
              <td className={`${td} whitespace-nowrap text-muted`}>{date(inv.due_date)}</td>
              <td className={`${td} tabular-nums`}>{shown(inv.total, inv.currency)}</td>
              <td className={`${td} tabular-nums ${inv.balance_due > 0 ? "font-medium" : "text-muted"}`}>{shown(inv.balance_due, inv.currency)}</td>
              <td className={td}>
                <Badge tone={STATUS_TONE[inv.status]}>{t.inv.status[inv.status]}</Badge>
              </td>
            </tr>
          ))}
        </Table>
      )}
      <FxNote money={display} />
      {page && <Pager offset={offset} limit={PAGE} total={page.total} onChange={setOffset} />}

      {editing && (
        <InvoiceEditor
          kind={kind}
          invoice={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(inv) => {
            setEditing(null);
            setOpenId(inv.id);
            load();
          }}
        />
      )}
      {openId && !editing && (
        <InvoiceDetail
          id={openId}
          onClose={() => setOpenId(null)}
          onChanged={load}
          onEdit={(inv) => {
            setOpenId(null);
            setEditing(inv);
          }}
        />
      )}
    </div>
  );
}

// ---------------------------------------------------------------- editor

type LineForm = { key: number; item_id: string; description: string; quantity: string; unit_price: string; tax_rate: string };

function InvoiceEditor({ kind, invoice, onClose, onSaved }: { kind: InvoiceKind; invoice: Invoice | null; onClose: () => void; onSaved: (inv: Invoice) => void }) {
  const { t } = usePreferences();
  const money = useMoney();
  const { business } = useSession();
  const currency = invoice?.currency ?? business?.currency ?? "USD";
  const places = decimals(currency);
  const [parties, setParties] = useState<Party[]>([]);
  const [items, setItems] = useState<Item[]>([]);
  const [taxRates, setTaxRates] = useState<Record<string, number>>({});
  const [partyId, setPartyId] = useState(invoice?.party?.id ?? "");
  const [issueDate, setIssueDate] = useState(invoice?.issue_date ?? today());
  const [dueDate, setDueDate] = useState(invoice?.due_date ?? "");
  const [notes, setNotes] = useState(invoice?.notes ?? "");
  const [lines, setLines] = useState<LineForm[]>(
    invoice?.lines.map((l, i) => ({
      key: i,
      item_id: l.item_id ?? "",
      description: l.description,
      quantity: String(l.quantity),
      unit_price: String(l.unit_price),
      tax_rate: String(l.tax_rate),
    })) ?? [{ key: 0, item_id: "", description: "", quantity: "1", unit_price: "", tax_rate: "0" }],
  );
  const [newParty, setNewParty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    const partyKind = kind === "sale" ? "customer" : "supplier";
    Promise.all([
      api<Paginated<Party>>(`/parties?kind=${partyKind}&limit=200`),
      api<Paginated<Item>>("/items?active_only=true&limit=500"),
      api<{ id: string; rate: number }[]>("/tax-rates"),
    ]).then(([p, it, tx]) => {
      setParties(p.items);
      setItems(it.items);
      setTaxRates(Object.fromEntries(tx.map((x) => [x.id, x.rate])));
    });
  }, [kind]);

  const setLine = (key: number, patch: Partial<LineForm>) => setLines((ls) => ls.map((l) => (l.key === key ? { ...l, ...patch } : l)));

  const pickItem = (key: number, itemId: string) => {
    const item = items.find((i) => i.id === itemId);
    if (!item) return setLine(key, { item_id: "" });
    setLine(key, {
      item_id: item.id,
      description: item.name,
      unit_price: String(kind === "sale" ? item.sale_price : item.purchase_price),
      tax_rate: String(item.tax_rate_id ? (taxRates[item.tax_rate_id] ?? 0) : 0),
    });
  };

  const computed = useMemo(() => {
    const rows = lines.map((l) => {
      const sub = roundTo(Number(l.quantity || 0) * Number(l.unit_price || 0), places);
      const tax = roundTo((sub * Number(l.tax_rate || 0)) / 100, places);
      return { key: l.key, sub, tax, total: sub + tax };
    });
    const subtotal = rows.reduce((a, r) => a + r.sub, 0);
    const tax = rows.reduce((a, r) => a + r.tax, 0);
    return { rows: Object.fromEntries(rows.map((r) => [r.key, r])), subtotal, tax, total: subtotal + tax };
  }, [lines, places]);

  const save = async (issue: boolean) => {
    setBusy(true);
    setError(false);
    const payload = {
      kind,
      party_id: partyId || null,
      issue_date: issueDate || null,
      due_date: dueDate || null,
      notes: notes || null,
      lines: lines
        .filter((l) => l.item_id || l.description.trim())
        .map((l) => ({
          item_id: l.item_id || null,
          description: l.description.trim() || null,
          quantity: Number(l.quantity || 0),
          unit_price: Number(l.unit_price || 0),
          tax_rate: Number(l.tax_rate || 0),
        })),
    };
    try {
      let saved: Invoice;
      if (invoice) {
        saved = await api<Invoice>(`/invoices/${invoice.id}`, { method: "PATCH", body: JSON.stringify(payload) });
        if (issue) saved = await api<Invoice>(`/invoices/${invoice.id}/issue`, { method: "POST" });
      } else {
        saved = await api<Invoice>("/invoices", { method: "POST", body: JSON.stringify({ ...payload, issue }) });
      }
      onSaved(saved);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  const sale = kind === "sale";
  const title = invoice ? `${sale ? t.inv.saleTitle : t.inv.purchaseTitle} ${invoice.number}` : sale ? t.inv.newSale : t.inv.newPurchase;
  return (
    <Modal title={title} onClose={onClose} wide>
      <form onSubmit={(e) => (e.preventDefault(), save(false))} className="space-y-5">
        <div className="grid gap-4 sm:grid-cols-3">
          <Field label={sale ? t.inv.customer : t.inv.supplier}>
            {(id) => (
              <div className="flex gap-2">
                <Select id={id} value={partyId} onChange={(e) => setPartyId(e.target.value)}>
                  <option value="">{sale ? t.inv.walkIn : t.inv.noSupplier}</option>
                  {parties.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
                <Button variant="secondary" aria-label={t.parties.newParty} title={t.parties.newParty} onClick={() => setNewParty(true)}>
                  <Plus className="size-4" aria-hidden />
                </Button>
              </div>
            )}
          </Field>
          <Field label={t.inv.issueDate}>{(id) => <Input id={id} type="date" value={issueDate} onChange={(e) => setIssueDate(e.target.value)} required />}</Field>
          <Field label={`${t.inv.dueDate} (${t.com.optional})`}>{(id) => <Input id={id} type="date" value={dueDate} onChange={(e) => setDueDate(e.target.value)} />}</Field>
        </div>

        <div>
          <p className="mb-2 text-sm font-medium">{t.inv.lines}</p>
          <div className="overflow-x-auto rounded-xl border border-border">
            <table className="w-full min-w-[720px] text-sm">
              <thead className="bg-background text-left text-xs text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">{t.inv.item}</th>
                  <th className="w-20 px-2 py-2 font-medium">{t.com.quantity}</th>
                  <th className="w-32 px-2 py-2 font-medium">{t.com.unitPrice}</th>
                  <th className="w-20 px-2 py-2 font-medium">{t.com.tax} %</th>
                  <th className="w-32 px-2 py-2 text-right font-medium">{t.com.total}</th>
                  <th className="w-10" />
                </tr>
              </thead>
              <tbody>
                {lines.map((l) => (
                  <tr key={l.key} className="border-t border-border align-top">
                    <td className="space-y-1.5 px-3 py-2">
                      <Select value={l.item_id} onChange={(e) => pickItem(l.key, e.target.value)} aria-label={t.inv.item}>
                        <option value="">{t.inv.customLine}</option>
                        {items.map((i) => (
                          <option key={i.id} value={i.id}>
                            {i.name}
                            {i.kind === "product" ? ` (${i.stock_quantity} ${i.unit})` : ""}
                          </option>
                        ))}
                      </Select>
                      <Input value={l.description} onChange={(e) => setLine(l.key, { description: e.target.value })} placeholder={t.com.description} aria-label={t.com.description} maxLength={255} />
                    </td>
                    <td className="px-2 py-2">
                      <Input type="number" min="0" step="any" value={l.quantity} onChange={(e) => setLine(l.key, { quantity: e.target.value })} aria-label={t.com.quantity} required />
                    </td>
                    <td className="px-2 py-2">
                      <Input type="number" min="0" step="any" value={l.unit_price} onChange={(e) => setLine(l.key, { unit_price: e.target.value })} aria-label={t.com.unitPrice} />
                    </td>
                    <td className="px-2 py-2">
                      <Input type="number" min="0" max="100" step="any" value={l.tax_rate} onChange={(e) => setLine(l.key, { tax_rate: e.target.value })} aria-label={`${t.com.tax} %`} />
                    </td>
                    <td className="px-2 py-2 pt-4 text-right tabular-nums">{money(computed.rows[l.key]?.total ?? 0, currency)}</td>
                    <td className="py-2 pr-2 pt-3">
                      <button
                        type="button"
                        aria-label={t.inv.removeLine}
                        disabled={lines.length === 1}
                        onClick={() => setLines((ls) => ls.filter((x) => x.key !== l.key))}
                        className="grid size-7 place-items-center rounded-lg text-muted hover:bg-background disabled:opacity-30"
                      >
                        <X className="size-4" aria-hidden />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Button
            variant="ghost"
            size="sm"
            className="mt-2"
            onClick={() => setLines((ls) => [...ls, { key: Math.max(...ls.map((x) => x.key)) + 1, item_id: "", description: "", quantity: "1", unit_price: "", tax_rate: "0" }])}
          >
            <Plus className="size-4" aria-hidden /> {t.inv.addLine}
          </Button>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t.com.notes}>{(id) => <Textarea id={id} rows={3} value={notes} onChange={(e) => setNotes(e.target.value)} maxLength={2000} />}</Field>
          <dl className="space-y-1.5 self-end rounded-xl bg-background p-4 text-sm">
            <Row label={t.com.subtotal} value={money(computed.subtotal, currency)} />
            <Row label={t.com.tax} value={money(computed.tax, currency)} />
            <Row label={t.com.total} value={money(computed.total, currency)} strong />
          </dl>
        </div>

        <p className="text-xs text-muted">
          {t.inv.draftNote} {sale ? t.inv.saleStockNote : t.inv.purchaseStockNote}
        </p>
        {error && <Notice tone="error">{t.com.error}</Notice>}
        <div className="flex flex-wrap justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            {t.com.cancel}
          </Button>
          <Button type="submit" variant="secondary" disabled={busy}>
            {t.inv.saveDraft}
          </Button>
          <Button disabled={busy} onClick={() => save(true)}>
            <CheckCircle2 className="size-4" aria-hidden /> {t.inv.saveAndIssue}
          </Button>
        </div>
      </form>
      {newParty && (
        <PartyDialog
          value={{ kind: sale ? "customer" : "supplier" }}
          onClose={() => setNewParty(false)}
          onSaved={(p) => {
            setParties((ps) => [...ps, p].sort((a, b) => a.name.localeCompare(b.name)));
            setPartyId(p.id);
            setNewParty(false);
          }}
        />
      )}
    </Modal>
  );
}

function Row({ label, value, strong = false }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 ${strong ? "border-t border-border pt-1.5 text-base font-semibold" : ""}`}>
      <dt className={strong ? "" : "text-muted"}>{label}</dt>
      <dd className="tabular-nums">{value}</dd>
    </div>
  );
}

// ---------------------------------------------------------------- detail

function InvoiceDetail({ id, onClose, onChanged, onEdit }: { id: string; onClose: () => void; onChanged: () => void; onEdit: (inv: Invoice) => void }) {
  const { t, locale, number } = usePreferences();
  const money = useMoney();
  const { business, canManage } = useSession();
  const [invoice, setInvoice] = useState<Invoice | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [paying, setPaying] = useState(false);

  useEffect(() => {
    api<Invoice>(`/invoices/${id}`).then(setInvoice);
  }, [id]);

  const act = async (path: string, init: RequestInit = { method: "POST" }, done?: string) => {
    setNotice(null);
    try {
      const updated = await api<Invoice | null>(path, init);
      if (updated && typeof updated === "object" && "lines" in updated) setInvoice(updated);
      if (done) setNotice({ tone: "success", text: done });
      onChanged();
      return true;
    } catch {
      setNotice({ tone: "error", text: t.com.error });
      return false;
    }
  };

  if (!invoice) {
    return (
      <Modal title="…" onClose={onClose} wide>
        <p className="text-sm text-muted">{t.com.loading}</p>
      </Modal>
    );
  }

  const sale = invoice.kind === "sale";
  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "long", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`)) : "—");
  const m = (v: number) => money(v, invoice.currency);
  const open = invoice.status === "issued" || invoice.status === "partial";

  const sendWhatsapp = async () => {
    setNotice(null);
    try {
      await api(`/invoices/${invoice.id}/send-whatsapp`, { method: "POST" });
      setNotice({ tone: "success", text: t.inv.sent });
    } catch {
      setNotice({ tone: "error", text: t.inv.sendFailed });
    }
  };

  return (
    <Modal title={`${sale ? t.inv.saleTitle : t.inv.purchaseTitle} ${invoice.number}`} onClose={onClose} wide>
      <div className="mb-4 flex flex-wrap gap-2 print:hidden">
        {invoice.status === "draft" && (
          <>
            <Button size="sm" onClick={() => act(`/invoices/${invoice.id}/issue`)}>
              <CheckCircle2 className="size-4" aria-hidden /> {t.inv.issue}
            </Button>
            <Button size="sm" variant="secondary" onClick={() => onEdit(invoice)}>
              <Pencil className="size-4" aria-hidden /> {t.com.edit}
            </Button>
            <Button
              size="sm"
              variant="danger"
              onClick={async () => {
                if (window.confirm(format(t.com.confirmDelete, { name: invoice.number })) && (await act(`/invoices/${invoice.id}`, { method: "DELETE" }))) onClose();
              }}
            >
              <Trash2 className="size-4" aria-hidden /> {t.inv.deleteDraft}
            </Button>
          </>
        )}
        {open && (
          <Button size="sm" onClick={() => setPaying(true)}>
            <Plus className="size-4" aria-hidden /> {t.inv.addPayment}
          </Button>
        )}
        <Button size="sm" variant="secondary" onClick={() => window.print()}>
          <Printer className="size-4" aria-hidden /> {t.inv.print}
        </Button>
        {sale && invoice.status !== "draft" && invoice.status !== "cancelled" && (
          <Button size="sm" variant="secondary" disabled={!invoice.party?.phone} title={invoice.party?.phone ? undefined : t.inv.noPhone} onClick={sendWhatsapp}>
            <MessageCircle className="size-4" aria-hidden /> {t.inv.sendWhatsapp}
          </Button>
        )}
        {canManage && invoice.status !== "draft" && invoice.status !== "cancelled" && invoice.payments.length === 0 && (
          <Button
            size="sm"
            variant="danger"
            onClick={() => window.confirm(format(t.inv.confirmCancel, { number: invoice.number })) && act(`/invoices/${invoice.id}/cancel`)}
          >
            <Ban className="size-4" aria-hidden /> {t.inv.cancelInvoice}
          </Button>
        )}
      </div>
      {notice && (
        <div className="mb-4 print:hidden">
          <Notice tone={notice.tone}>{notice.text}</Notice>
        </div>
      )}
      {paying && (
        <PaymentForm
          invoice={invoice}
          onCancel={() => setPaying(false)}
          onSubmit={async (body) => {
            if (await act(`/invoices/${invoice.id}/payments`, { method: "POST", body: JSON.stringify(body) })) setPaying(false);
          }}
        />
      )}

      {/* Printable document */}
      <article className="print-area space-y-6 rounded-xl border border-border p-6 text-sm">
        <header className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-lg font-semibold">{business?.name}</p>
            <p className="text-muted">{sale ? t.inv.saleTitle : t.inv.purchaseTitle}</p>
          </div>
          <div className="text-right">
            <p className="text-lg font-semibold">{invoice.number}</p>
            <Badge tone={STATUS_TONE[invoice.status]}>{t.inv.status[invoice.status]}</Badge>
            <p className="mt-1 text-muted">
              {t.inv.issueDate}: {date(invoice.issue_date)}
            </p>
            {invoice.due_date && (
              <p className="text-muted">
                {t.inv.dueDate}: {date(invoice.due_date)}
              </p>
            )}
          </div>
        </header>

        <div>
          <p className="text-xs uppercase tracking-wide text-muted">{sale ? t.inv.billedTo : t.inv.from}</p>
          {invoice.party ? (
            <div className="mt-1">
              <p className="font-medium">{invoice.party.name}</p>
              {invoice.party.address && <p className="whitespace-pre-line text-muted">{invoice.party.address}</p>}
              {invoice.party.phone && <p className="text-muted">{invoice.party.phone}</p>}
              {invoice.party.tax_id && (
                <p className="text-muted">
                  {t.com.taxId}: {invoice.party.tax_id}
                </p>
              )}
            </div>
          ) : (
            <p className="mt-1 text-muted">{sale ? t.inv.walkIn : t.inv.noSupplier}</p>
          )}
        </div>

        <table className="w-full">
          <thead className="border-b border-border text-left text-xs text-muted">
            <tr>
              <th className="py-2 font-medium">{t.com.description}</th>
              <th className="py-2 text-right font-medium">{t.com.quantity}</th>
              <th className="py-2 text-right font-medium">{t.com.unitPrice}</th>
              <th className="py-2 text-right font-medium">{t.com.tax}</th>
              <th className="py-2 text-right font-medium">{t.com.total}</th>
            </tr>
          </thead>
          <tbody>
            {invoice.lines.map((l) => (
              <tr key={l.id} className="border-b border-border">
                <td className="py-2">{l.description}</td>
                <td className="py-2 text-right tabular-nums">{number(l.quantity)}</td>
                <td className="py-2 text-right tabular-nums">{m(l.unit_price)}</td>
                <td className="py-2 text-right tabular-nums text-muted">{number(l.tax_rate)} %</td>
                <td className="py-2 text-right tabular-nums">{m(l.line_total)}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <dl className="ml-auto max-w-xs space-y-1.5">
          <Row label={t.com.subtotal} value={m(invoice.subtotal)} />
          <Row label={t.com.tax} value={m(invoice.tax_total)} />
          <Row label={t.com.total} value={m(invoice.total)} strong />
          {invoice.amount_paid > 0 && <Row label={t.inv.paid} value={m(invoice.amount_paid)} />}
          {invoice.balance_due > 0 && <Row label={t.inv.balanceDue} value={m(invoice.balance_due)} strong />}
        </dl>

        {invoice.notes && <p className="whitespace-pre-line text-muted">{invoice.notes}</p>}

        <section className="print:hidden">
          <h3 className="mb-2 font-medium">{t.inv.payments}</h3>
          {invoice.payments.length === 0 ? (
            <p className="text-muted">{t.inv.noPayments}</p>
          ) : (
            <ul className="divide-y divide-border">
              {invoice.payments.map((p) => (
                <li key={p.id} className="flex items-center gap-3 py-2">
                  <span className="flex-1">
                    {date(p.paid_on)} · {t.inv.methods[p.method as keyof typeof t.inv.methods] ?? p.method}
                    {p.note && <span className="text-muted"> · {p.note}</span>}
                  </span>
                  <span className="tabular-nums font-medium">{m(p.amount)}</span>
                  {canManage && (
                    <button
                      type="button"
                      aria-label={t.inv.removePayment}
                      onClick={() => act(`/invoices/${invoice.id}/payments/${p.id}`, { method: "DELETE" })}
                      className="grid size-7 place-items-center rounded-lg text-muted hover:bg-background"
                    >
                      <X className="size-4" aria-hidden />
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </section>
      </article>
    </Modal>
  );
}

function PaymentForm({ invoice, onCancel, onSubmit }: { invoice: Invoice; onCancel: () => void; onSubmit: (body: object) => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({ amount: String(invoice.balance_due), paid_on: today(), method: "cash", note: "" });
  const tooMuch = Number(form.amount) > invoice.balance_due + 1e-9;
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit({ ...form, amount: Number(form.amount), note: form.note || null });
      }}
      className="mb-4 grid gap-3 rounded-xl border border-border bg-background p-4 sm:grid-cols-4 print:hidden"
    >
      <Field label={t.com.amount}>
        {(id) => <Input id={id} type="number" min="0" step="any" value={form.amount} onChange={(e) => setForm({ ...form, amount: e.target.value })} required autoFocus />}
      </Field>
      <Field label={t.inv.paidOn}>{(id) => <Input id={id} type="date" value={form.paid_on} onChange={(e) => setForm({ ...form, paid_on: e.target.value })} required />}</Field>
      <Field label={t.inv.method}>
        {(id) => (
          <Select id={id} value={form.method} onChange={(e) => setForm({ ...form, method: e.target.value })}>
            {Object.entries(t.inv.methods).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field label={t.com.notes}>{(id) => <Input id={id} value={form.note} onChange={(e) => setForm({ ...form, note: e.target.value })} maxLength={255} />}</Field>
      {tooMuch && (
        <div className="sm:col-span-4">
          <Notice tone="error">{t.inv.tooMuch}</Notice>
        </div>
      )}
      <div className="flex justify-end gap-2 sm:col-span-4">
        <Button variant="secondary" size="sm" onClick={onCancel}>
          {t.com.cancel}
        </Button>
        <Button type="submit" size="sm" disabled={tooMuch}>
          {t.inv.addPayment}
        </Button>
      </div>
    </form>
  );
}
