"use client";

import { Pencil, Plus, Sparkles } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { Badge, Button, Card, Check, DialogButtons, EmptyState, Field, Input, Modal, Notice, Table, Textarea, td } from "@/components/ui";
import { api, ApiError, type AdminPayment, type Plan } from "@/lib/api";
import { formatMoney } from "@/lib/currency";
import { format } from "@/lib/i18n";
import { methodName } from "@/lib/tchin";

type Draft = { name: string; description: string; price: string; credits: string; period_days: string; sort_order: string; is_active: boolean };

const EMPTY: Draft = { name: "", description: "", price: "", credits: "", period_days: "30", sort_order: "0", is_active: true };

/** Super admin: the plans offered to businesses, and the Tchin payments received. */
export default function AdminPlansPage() {
  const { t, number, locale } = usePreferences();
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [payments, setPayments] = useState<AdminPayment[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<Plan | "new" | null>(null);

  const load = useCallback(() => {
    api<Plan[]>("/admin/plans")
      .then(setPlans)
      .catch(() => setError(t.common.error));
    api<AdminPayment[]>("/admin/payments?limit=50")
      .then(setPayments)
      .catch(() => undefined);
  }, [t]);

  useEffect(() => {
    load();
  }, [load]);

  const xof = (amount: number) => formatMoney(amount, "XOF", locale);
  const date = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));

  const toggle = async (plan: Plan) => {
    setError(null);
    try {
      await api(`/admin/plans/${plan.id}`, { method: "PATCH", body: JSON.stringify({ is_active: !plan.is_active }) });
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
    }
  };

  const remove = async (plan: Plan) => {
    if (!window.confirm(format(t.sub.confirmDelete, { name: plan.name }))) return;
    setError(null);
    try {
      await api(`/admin/plans/${plan.id}`, { method: "DELETE" });
      load();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t.sub.usedPlan : t.common.error);
    }
  };

  const voidPayment = async (p: AdminPayment) => {
    if (!window.confirm(format(t.admin.confirmVoid, { amount: formatMoney(p.amount, p.currency, locale), name: p.business_name }))) return;
    setError(null);
    try {
      await api(`/admin/payments/${p.id}/void`, { method: "POST" });
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
    }
  };

  const tone = { completed: "good", pending: "warning", failed: "critical", cancelled: "neutral" } as const;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader title={t.sub.adminTitle} subtitle={t.sub.adminDesc}>
        <div className="flex flex-wrap items-center gap-3">
          <Link href="/admin/revenue" className="text-sm font-medium text-brand-strong hover:underline">
            {t.admin.revenueTitle}
          </Link>
          <Button onClick={() => setEditing("new")}>
            <Plus className="size-4" aria-hidden />
            {t.sub.newPlan}
          </Button>
        </div>
      </PageHeader>

      {error && <Notice tone="error">{error}</Notice>}

      {plans === null ? (
        <p className="text-sm text-muted">{t.common.loading}</p>
      ) : plans.length === 0 ? (
        <EmptyState icon={Sparkles} title={t.sub.noPlansAdmin}>
          <Button onClick={() => setEditing("new")}>{t.sub.newPlan}</Button>
        </EmptyState>
      ) : (
        <Table head={[t.sub.name, t.sub.price, t.sub.credits, t.sub.periodDays, t.billing.statusCol, ""]}>
          {plans.map((p) => (
            <tr key={p.id}>
              <td className={td}>
                <span className="font-medium">{p.name}</span>
                {p.description && <span className="block max-w-xs truncate text-xs text-muted">{p.description}</span>}
              </td>
              <td className={`${td} tabular-nums`}>{p.price > 0 ? xof(p.price) : <Badge tone="neutral">{t.sub.notForSale}</Badge>}</td>
              <td className={`${td} tabular-nums`}>{number(p.credits)}</td>
              <td className={`${td} tabular-nums`}>{p.period_days}</td>
              <td className={td}>
                <Badge tone={p.is_active ? "good" : "neutral"}>{p.is_active ? t.sub.onSale : t.sub.hidden}</Badge>
              </td>
              <td className={`${td} whitespace-nowrap text-right`}>
                <div className="inline-flex gap-1">
                  <Button size="sm" variant="ghost" onClick={() => setEditing(p)} aria-label={t.sub.editPlan}>
                    <Pencil className="size-4" aria-hidden />
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => void toggle(p)}>
                    {p.is_active ? t.sub.hide : t.sub.show}
                  </Button>
                  <Button size="sm" variant="danger" onClick={() => void remove(p)}>
                    {t.sub.deletePlan}
                  </Button>
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}

      <Card title={t.sub.paymentsTitle}>
        {payments.length === 0 ? (
          <p className="text-sm text-muted">{t.sub.paymentsEmpty}</p>
        ) : (
          <Table head={[t.billing.date, t.sub.business, t.billing.purchaseCol, t.billing.priceCol, t.billing.methodCol, t.billing.statusCol]}>
            {payments.map((p) => (
              <tr key={p.id}>
                <td className={`${td} whitespace-nowrap text-muted`}>{date(p.created_at)}</td>
                <td className={td}>
                  <Link href={`/admin/businesses/${p.business_id}`} className="font-medium hover:underline">
                    {p.business_name}
                  </Link>
                </td>
                <td className={td}>
                  {p.kind === "subscription" ? [t.sub.kindSubscription, plans?.find((x) => x.id === p.plan_id)?.name].filter(Boolean).join(" · ") : t.sub.kindPack}
                  <span className="block text-xs text-muted">{format(t.billing.credits, { count: number(p.credits) })}</span>
                </td>
                <td className={`${td} tabular-nums`}>
                  {formatMoney(p.amount, p.currency, locale)}
                  {p.env === "test" && (
                    <span className="ml-2" title={t.billing.testMode}>
                      <Badge tone="warning">test</Badge>
                    </span>
                  )}
                </td>
                <td className={`${td} text-muted`}>{p.provider === "manual" ? t.admin.manualMethod : methodName(p.method)}</td>
                <td className={td}>
                  <Badge tone={tone[p.status]}>{t.billing.statuses[p.status]}</Badge>
                  {p.provider === "manual" && p.status === "completed" && (
                    <Button size="sm" variant="ghost" className="ml-2" onClick={() => void voidPayment(p)}>
                      {t.admin.voidPayment}
                    </Button>
                  )}
                </td>
              </tr>
            ))}
          </Table>
        )}
      </Card>

      {editing && (
        <PlanDialog
          plan={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={() => {
            setEditing(null);
            load();
          }}
        />
      )}
    </div>
  );
}

function PlanDialog({ plan, onClose, onSaved }: { plan: Plan | null; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [draft, setDraft] = useState<Draft>(
    plan
      ? {
          name: plan.name,
          description: plan.description ?? "",
          price: String(plan.price),
          credits: String(plan.credits),
          period_days: String(plan.period_days),
          sort_order: String(plan.sort_order),
          is_active: plan.is_active,
        }
      : EMPTY,
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const set = (key: keyof Draft) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setDraft((d) => ({ ...d, [key]: e.target.value }));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const body = {
      name: draft.name.trim(),
      description: draft.description.trim() || null,
      price: Number(draft.price || 0),
      credits: Number(draft.credits),
      period_days: Number(draft.period_days),
      sort_order: Number(draft.sort_order || 0),
      is_active: draft.is_active,
    };
    try {
      await api(plan ? `/admin/plans/${plan.id}` : "/admin/plans", { method: plan ? "PATCH" : "POST", body: JSON.stringify(body) });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
      setBusy(false);
    }
  };

  return (
    <Modal title={plan ? t.sub.editPlan : t.sub.newPlan} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        {error && <Notice tone="error">{error}</Notice>}
        <Field label={t.sub.name}>{(id) => <Input id={id} required maxLength={60} value={draft.name} onChange={set("name")} />}</Field>
        <Field label={t.sub.description}>{(id) => <Textarea id={id} rows={2} maxLength={255} value={draft.description} onChange={set("description")} />}</Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label={t.sub.price} hint={t.sub.priceHint}>
            {(id) => <Input id={id} type="number" required min={0} max={500000} step={1} value={draft.price} onChange={set("price")} />}
          </Field>
          <Field label={t.sub.credits}>{(id) => <Input id={id} type="number" required min={1} step={1} value={draft.credits} onChange={set("credits")} />}</Field>
          <Field label={t.sub.periodDays}>
            {(id) => <Input id={id} type="number" required min={1} max={366} step={1} value={draft.period_days} onChange={set("period_days")} />}
          </Field>
          <Field label={t.sub.sortOrder}>{(id) => <Input id={id} type="number" min={0} max={1000} step={1} value={draft.sort_order} onChange={set("sort_order")} />}</Field>
        </div>
        <Check label={t.sub.onSale} checked={draft.is_active} onChange={(v) => setDraft((d) => ({ ...d, is_active: v }))} />
        <DialogButtons onClose={onClose} busy={busy} />
      </form>
    </Modal>
  );
}
