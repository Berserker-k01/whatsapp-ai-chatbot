"use client";

import { CalendarPlus, Sparkles, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { usePreferences } from "@/components/providers";
import { Badge, Button, Card, DialogButtons, Field, Input, Meta, Modal, Notice, Select } from "@/components/ui";
import { api, ApiError, type AdminSubscription, type Plan } from "@/lib/api";
import { formatMoney } from "@/lib/currency";
import { format } from "@/lib/i18n";

/**
 * Super admin, on a business page: its subscription, and the actions without online payment
 * (assign a plan, extend the period, end it). `onChanged` reloads the rest of the page.
 */
export function AdminSubscriptionCard({ businessId, businessName, onChanged }: { businessId: string; businessName: string; onChanged: () => void }) {
  const { t, number, locale } = usePreferences();
  const [data, setData] = useState<AdminSubscription | null>(null);
  const [dialog, setDialog] = useState<"assign" | "extend" | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const load = useCallback(() => {
    api<AdminSubscription>(`/admin/businesses/${businessId}/subscription`)
      .then(setData)
      .catch(() => setNotice({ tone: "error", text: t.common.error }));
  }, [businessId, t]);

  useEffect(() => {
    load();
  }, [load]);

  const done = (fresh: AdminSubscription) => {
    setData(fresh);
    setDialog(null);
    setNotice({ tone: "success", text: t.sub.done });
    onChanged();
  };

  const cancel = async () => {
    if (!window.confirm(format(t.sub.confirmCancel, { name: businessName }))) return;
    try {
      done(await api<AdminSubscription>(`/admin/businesses/${businessId}/subscription/cancel`, { method: "POST" }));
    } catch (err) {
      setNotice({ tone: "error", text: err instanceof ApiError ? err.message : t.common.error });
    }
  };

  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "long" }).format(new Date(iso)) : "—");
  const sub = data?.subscription;
  const badge = !sub ? null : sub.status === "active" ? (
    <Badge tone="good">{t.sub.statusActive}</Badge>
  ) : sub.status === "expired" ? (
    <Badge tone="critical">{t.sub.statusExpired}</Badge>
  ) : (
    <Badge tone="neutral">{t.sub.statusNone}</Badge>
  );

  return (
    <Card
      title={t.sub.title}
      actions={
        <div className="flex flex-wrap gap-2">
          <Button size="sm" onClick={() => setDialog("assign")}>
            <Sparkles className="size-4" aria-hidden />
            {t.sub.assign}
          </Button>
          {sub && sub.status !== "none" && (
            <Button size="sm" variant="secondary" onClick={() => setDialog("extend")}>
              <CalendarPlus className="size-4" aria-hidden />
              {t.sub.extend}
            </Button>
          )}
          {sub?.status === "active" && (
            <Button size="sm" variant="danger" onClick={() => void cancel()}>
              <XCircle className="size-4" aria-hidden />
              {t.sub.cancel}
            </Button>
          )}
        </div>
      }
    >
      <div className="space-y-4">
        {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}
        {!sub ? (
          <p className="text-sm text-muted">{t.common.loading}</p>
        ) : (
          <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
            <Meta label={t.sub.currentPlan}>
              <span className="inline-flex flex-wrap items-center gap-2 font-medium">
                {sub.plan_name ?? "—"} {badge}
              </span>
            </Meta>
            <Meta label={t.sub.endDate}>
              {date(sub.ends_at)}
              {sub.status === "active" && sub.days_left !== null && <span className="block text-xs text-muted">{format(t.sub.daysLeft, { days: sub.days_left })}</span>}
            </Meta>
            <Meta label={t.sub.planCredits}>
              <span className="tabular-nums">
                {number(sub.plan_credits)}
                {sub.plan_quota ? <span className="text-muted"> / {number(sub.plan_quota)}</span> : null}
              </span>
            </Meta>
            <Meta label={t.sub.extraCredits}>
              <span className="tabular-nums">{number(sub.extra_credits)}</span>
            </Meta>
            <Meta label={t.billing.balance}>
              <span className="font-semibold tabular-nums">{number(sub.total_credits)}</span>
            </Meta>
            <Meta label={t.billing.purchasesTitle}>
              {data.purchases.filter((p) => p.status === "completed").length > 0
                ? data.purchases
                    .filter((p) => p.status === "completed")
                    .slice(0, 3)
                    .map((p) => (
                      <span key={p.id} className="block text-xs">
                        {formatMoney(p.amount, p.currency, locale)} · {p.kind === "subscription" ? t.sub.kindSubscription : t.sub.kindPack}
                      </span>
                    ))
                : "—"}
            </Meta>
          </dl>
        )}
        {sub?.ai_paused && <Notice tone="error">{t.sub.pausedTitle}</Notice>}
      </div>

      {dialog === "assign" && <AssignDialog businessId={businessId} currentPlan={sub?.plan_id ?? null} onClose={() => setDialog(null)} onDone={done} />}
      {dialog === "extend" && <ExtendDialog businessId={businessId} onClose={() => setDialog(null)} onDone={done} />}
    </Card>
  );
}

function AssignDialog({ businessId, currentPlan, onClose, onDone }: { businessId: string; currentPlan: string | null; onClose: () => void; onDone: (d: AdminSubscription) => void }) {
  const { t, number, locale } = usePreferences();
  const [plans, setPlans] = useState<Plan[] | null>(null);
  const [planId, setPlanId] = useState(currentPlan ?? "");
  const [periods, setPeriods] = useState("1");
  const [note, setNote] = useState("");
  const [amount, setAmount] = useState("0");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<Plan[]>("/admin/plans")
      .then((list) => {
        setPlans(list);
        setPlanId((current) => current || list[0]?.id || "");
      })
      .catch(() => setError(t.common.error));
  }, [t]);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!planId) return;
    setBusy(true);
    setError(null);
    try {
      onDone(
        await api<AdminSubscription>(`/admin/businesses/${businessId}/subscription`, {
          method: "POST",
          body: JSON.stringify({ plan_id: planId, periods: Number(periods), note: note.trim() || null, amount_received: Number(amount || 0) }),
        }),
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
      setBusy(false);
    }
  };

  return (
    <Modal title={t.sub.assignTitle} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <p className="text-sm text-muted">{t.sub.assignHint}</p>
        {error && <Notice tone="error">{error}</Notice>}
        {plans && plans.length === 0 && <Notice tone="info">{t.sub.noPlansAdmin}</Notice>}
        <Field label={t.sub.currentPlan}>
          {(id) => (
            <Select id={id} required value={planId} onChange={(e) => setPlanId(e.target.value)} disabled={!plans?.length}>
              {plans?.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} · {format(t.sub.creditsPerPeriod, { credits: number(p.credits) })} {format(t.sub.perPeriod, { days: p.period_days })} · {p.price > 0 ? formatMoney(p.price, "XOF", locale) : t.sub.notForSale}
                  {p.is_active ? "" : ` (${t.sub.hidden})`}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field label={t.sub.periods}>{(id) => <Input id={id} type="number" required min={1} max={24} step={1} value={periods} onChange={(e) => setPeriods(e.target.value)} />}</Field>
        <Field label={t.admin.amountReceived} hint={t.admin.amountReceivedHint}>
          {(id) => <Input id={id} type="number" min={0} max={100000000} step={1} value={amount} onChange={(e) => setAmount(e.target.value)} />}
        </Field>
        <Field label={t.sub.note}>{(id) => <Input id={id} maxLength={200} placeholder={t.sub.notePlaceholder} value={note} onChange={(e) => setNote(e.target.value)} />}</Field>
        <DialogButtons onClose={onClose} busy={busy || !planId} label={t.sub.assign} />
      </form>
    </Modal>
  );
}

function ExtendDialog({ businessId, onClose, onDone }: { businessId: string; onClose: () => void; onDone: (d: AdminSubscription) => void }) {
  const { t } = usePreferences();
  const [days, setDays] = useState("7");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      onDone(await api<AdminSubscription>(`/admin/businesses/${businessId}/subscription/extend`, { method: "POST", body: JSON.stringify({ days: Number(days) }) }));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
      setBusy(false);
    }
  };

  return (
    <Modal title={t.sub.extendTitle} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        {error && <Notice tone="error">{error}</Notice>}
        <Field label={t.sub.days}>{(id) => <Input id={id} type="number" required min={1} max={366} step={1} value={days} onChange={(e) => setDays(e.target.value)} />}</Field>
        <DialogButtons onClose={onClose} busy={busy} label={t.sub.extend} />
      </form>
    </Modal>
  );
}
