"use client";

import { Bitcoin, CalendarClock, Coins, Loader2, MessageCircle, PauseCircle, RefreshCw, Smartphone, Sparkles } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { usePreferences } from "@/components/providers";
import { useDisplayMoney, useSession } from "@/components/session";
import { Badge, Button, Card, Notice, Table, td } from "@/components/ui";
import {
  api,
  ApiError,
  type BillingConfig,
  type CreditPack,
  type CreditPurchase,
  type Plan,
  type PurchaseStarted,
  type PurchaseState,
  type Subscription,
} from "@/lib/api";
import { formatMoney } from "@/lib/currency";
import { format } from "@/lib/i18n";
import { loadTchinPay, methodName } from "@/lib/tchin";

type Message = { tone: "success" | "info" | "warning" | "error"; text: string } | null;
type Item = { kind: "plan"; plan: Plan } | { kind: "pack"; pack: CreditPack };

// After the sheet closes, the server asks Tchin every few seconds until the payment settles.
const POLL_MS = 4000;
const POLL_TRIES = 30;

/**
 * Subscription and credits of the business: its plan and balances, the plans (subscribe, renew,
 * change), extra credit packs for subscribers, and the purchases. Payments go through Tchin's
 * sheet; nothing is granted until the server has the payment confirmed. `onCredited` reloads
 * the page's ledger.
 */
export function CreditShop({ onCredited }: { onCredited: () => void }) {
  const { t, locale, number } = usePreferences();
  const { canManage, refresh: refreshSession } = useSession();
  const [config, setConfig] = useState<BillingConfig | null>(null);
  const [purchases, setPurchases] = useState<CreditPurchase[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<Message>(null);
  // Each new check cancels the previous polling loop.
  const run = useRef(0);

  const loadPurchases = useCallback(() => {
    api<CreditPurchase[]>("/billing/purchases")
      .then(setPurchases)
      .catch(() => undefined);
  }, []);

  const loadConfig = useCallback(
    () =>
      api<BillingConfig>("/billing/config")
        .then((c) => {
          setConfig(c);
          return c;
        })
        .catch(() => null),
    [],
  );

  const date = useCallback((iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "long" }).format(new Date(iso)) : ""), [locale]);

  // Asks the server to check the payment with Tchin and reports it; keeps asking while pending.
  const check = useCallback(
    async (purchaseId: string, quietPending = false) => {
      const current = ++run.current;
      for (let tries = 0; tries <= POLL_TRIES; tries++) {
        if (tries > 0) {
          await new Promise((resolve) => window.setTimeout(resolve, POLL_MS));
          if (current !== run.current) return;
        }
        let purchase: CreditPurchase;
        try {
          purchase = (await api<PurchaseState>(`/billing/purchases/${purchaseId}/refresh`, { method: "POST" })).purchase;
        } catch {
          setMessage({ tone: "warning", text: t.billing.unavailable });
          return;
        }
        if (current !== run.current) return;
        loadPurchases();
        if (purchase.status === "completed") {
          const fresh = await loadConfig();
          onCredited();
          void refreshSession();
          const sub = fresh?.subscription;
          setMessage({
            tone: "success",
            text:
              purchase.kind === "subscription" && sub
                ? format(t.sub.subscribed, { plan: sub.plan_name ?? "", date: date(sub.ends_at) })
                : format(t.billing.paid, { credits: number(purchase.credits) }),
          });
          return;
        }
        if (purchase.status === "failed") {
          setMessage({ tone: "error", text: purchase.fail_reason ? format(t.billing.failed, { reason: purchase.fail_reason }) : t.billing.failedNoReason });
          return;
        }
        if (purchase.status === "cancelled") {
          setMessage({ tone: "info", text: t.billing.cancelled });
          return;
        }
        if (tries === 0 && !quietPending) setMessage({ tone: "info", text: t.billing.pending });
      }
    },
    [t, number, date, loadPurchases, loadConfig, onCredited, refreshSession],
  );

  useEffect(() => {
    void loadConfig();
    loadPurchases();
    // Back from Tchin's full payment page (?purchase=…): check that payment once.
    const returned = new URLSearchParams(window.location.search).get("purchase");
    if (returned) {
      window.history.replaceState(null, "", window.location.pathname);
      void Promise.resolve().then(() => check(returned));
    }
    const runs = run;
    return () => {
      runs.current++;
    };
  }, [loadConfig, loadPurchases, check]);

  const pay = async (item: Item) => {
    const key = item.kind === "plan" ? item.plan.id : item.pack.id;
    setBusy(key);
    setMessage(null);
    run.current++;
    let started: PurchaseStarted;
    try {
      started =
        item.kind === "plan"
          ? await api<PurchaseStarted>("/billing/subscriptions", { method: "POST", body: JSON.stringify({ plan_id: item.plan.id }) })
          : await api<PurchaseStarted>("/billing/purchases", { method: "POST", body: JSON.stringify({ pack_id: item.pack.id }) });
    } catch (err) {
      setMessage({ tone: "error", text: err instanceof ApiError && err.status !== 503 ? err.message : t.billing.unavailable });
      setBusy(null);
      return;
    }
    const id = started.purchase.id;
    try {
      const sheet = await loadTchinPay();
      setBusy(null);
      sheet.open({
        token: started.token,
        onSuccess: () => void check(id),
        onPending: () => setMessage({ tone: "info", text: t.billing.pending }),
        onFailed: () => setMessage({ tone: "error", text: t.billing.failedNoReason }),
        onClose: (r) => {
          if (r?.reason === "replaced") return;
          if (r?.reason !== "success") setMessage({ tone: "info", text: t.billing.closed });
          void check(id, true);
        },
      });
    } catch {
      // The sheet could not load (blocked script, network): Tchin's full payment page instead.
      window.location.assign(started.payment_url);
    }
  };

  const choosePlan = (plan: Plan) => {
    const sub = config?.subscription;
    // Changing plan during a period drops the credits left on the current one: ask first.
    if (sub?.status === "active" && sub.plan_id !== plan.id && !window.confirm(format(t.sub.switchConfirm, { plan: plan.name }))) return;
    void pay({ kind: "plan", plan });
  };

  if (!config) return <p className="text-sm text-muted">{t.common.loading}</p>;
  const sub = config.subscription;
  const active = sub.status === "active";

  return (
    <div className="space-y-6">
      <SubscriptionStatus sub={sub} date={date} />

      <div aria-live="polite">{message && <Notice tone={message.tone}>{message.text}</Notice>}</div>

      <Card
        title={t.sub.plansTitle}
        description={t.sub.plansDesc}
        actions={config.enabled && config.env === "test" ? <Badge tone="warning">{t.billing.testMode}</Badge> : undefined}
      >
        {config.plans.length === 0 ? (
          <Notice tone="info">{t.sub.noPlans}</Notice>
        ) : (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {config.plans.map((plan) => {
                const current = sub.plan_id === plan.id && sub.status !== "none";
                const label = current ? t.sub.renew : active ? t.sub.switchPlan : t.sub.subscribe;
                return (
                  <PlanCard key={plan.id} plan={plan} current={current}>
                    {config.enabled && (
                      <Button className="mt-4 w-full" variant={current || !active ? "primary" : "secondary"} disabled={!canManage || busy !== null} onClick={() => choosePlan(plan)}>
                        {busy === plan.id ? <Spinner label={t.billing.opening} /> : label}
                      </Button>
                    )}
                  </PlanCard>
                );
              })}
            </div>
            {!config.enabled && <Notice tone="info">{t.sub.onlineOff}</Notice>}
            {config.enabled && <PaymentMethods />}
            {config.enabled && !canManage && <Notice tone="info">{t.billing.onlyManagers}</Notice>}
          </div>
        )}
      </Card>

      {config.enabled && config.packs.length > 0 && (
        <Card title={t.sub.packsTitle} description={active ? t.billing.shopDesc : undefined}>
          {active ? (
            <Packs packs={config.packs} busy={busy} disabled={!canManage || busy !== null} onBuy={(pack) => void pay({ kind: "pack", pack })} />
          ) : (
            <p className="flex gap-2 text-sm text-muted">
              <MessageCircle className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
              {t.sub.packsLocked}
            </p>
          )}
        </Card>
      )}

      {purchases.length > 0 && <Purchases items={purchases} plans={config.plans} onCheck={(id) => void check(id)} />}
    </div>
  );
}

function Spinner({ label }: { label: string }) {
  return (
    <>
      <Loader2 className="size-4 animate-spin" aria-hidden />
      {label}
    </>
  );
}

function PaymentMethods() {
  const { t } = usePreferences();
  return (
    <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted">
      <Smartphone className="size-3.5" aria-hidden />
      <Bitcoin className="size-3.5" aria-hidden />
      {t.billing.methods}
    </p>
  );
}

/** Plan, end date and the two balances: the period's credits (expire) and the extra ones (never expire). */
function SubscriptionStatus({ sub, date }: { sub: Subscription; date: (iso: string | null) => string }) {
  const { t, number } = usePreferences();
  const badge =
    sub.status === "active" ? (
      <Badge tone="good">{t.sub.statusActive}</Badge>
    ) : sub.status === "expired" ? (
      <Badge tone="critical">{t.sub.statusExpired}</Badge>
    ) : (
      <Badge tone="neutral">{t.sub.statusNone}</Badge>
    );
  const quota = sub.plan_quota && sub.plan_quota > 0 ? sub.plan_quota : null;
  const share = quota ? Math.min(1, sub.plan_credits / quota) : 0;
  return (
    <section className="rounded-2xl border border-border bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-sm text-muted">{t.sub.currentPlan}</p>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-2xl font-semibold">
            {sub.plan_name ?? t.sub.statusNone}
            {sub.plan_name && badge}
          </p>
          {sub.status === "active" && sub.ends_at && (
            <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
              <CalendarClock className="size-4" aria-hidden />
              {format(t.sub.endsOn, { date: date(sub.ends_at) })}
              {sub.days_left !== null && <> · {format(t.sub.daysLeft, { days: sub.days_left })}</>}
            </p>
          )}
          {sub.status === "expired" && (
            <p className="mt-1 flex items-center gap-1.5 text-sm font-medium text-critical">
              <PauseCircle className="size-4" aria-hidden />
              {t.sub.pausedTitle} · {format(t.sub.endedOn, { date: date(sub.ends_at) })}
            </p>
          )}
          {sub.status === "none" && <p className="mt-1 max-w-xl text-sm text-muted">{sub.ai_paused ? t.sub.welcomeOutText : t.sub.noPlanText}</p>}
        </div>
        <div className="sm:text-right">
          <p className="text-sm text-muted">{t.billing.balance}</p>
          <p className="text-3xl font-semibold tabular-nums">{number(sub.total_credits)}</p>
        </div>
      </div>

      <div className="mt-5 grid gap-4 sm:grid-cols-2">
        <div className="rounded-xl bg-background p-4">
          <div className="flex items-baseline justify-between gap-2 text-sm">
            <span className="flex items-center gap-1.5 font-medium">
              <Sparkles className="size-4 text-brand" aria-hidden />
              {t.sub.planCredits}
            </span>
            <span className="font-semibold tabular-nums">
              {number(sub.plan_credits)}
              {quota && <span className="font-normal text-muted"> / {number(quota)}</span>}
            </span>
          </div>
          {quota && (
            <div
              className="mt-2 h-2 overflow-hidden rounded-full bg-border"
              role="progressbar"
              aria-valuenow={sub.plan_credits}
              aria-valuemin={0}
              aria-valuemax={quota}
              aria-label={t.sub.planCredits}
            >
              <div className={`h-full rounded-full ${share <= 0.1 ? "bg-critical" : "bg-brand"}`} style={{ width: `${share * 100}%` }} />
            </div>
          )}
          <p className="mt-2 text-xs text-muted">{t.sub.planHint}</p>
        </div>
        <div className="rounded-xl bg-background p-4">
          <div className="flex items-baseline justify-between gap-2 text-sm">
            <span className="flex items-center gap-1.5 font-medium">
              <Coins className="size-4 text-brand" aria-hidden />
              {t.sub.extraCredits}
            </span>
            <span className="font-semibold tabular-nums">{number(sub.extra_credits)}</span>
          </div>
          <p className="mt-2 text-xs text-muted">{t.sub.extraHint}</p>
        </div>
      </div>
    </section>
  );
}

function useXof() {
  const { locale } = usePreferences();
  return (amount: number, digits = 0) => new Intl.NumberFormat(locale, { style: "currency", currency: "XOF", maximumFractionDigits: digits }).format(amount);
}

function PlanCard({ plan, current, children }: { plan: Plan; current: boolean; children?: React.ReactNode }) {
  const { t, locale, number } = usePreferences();
  const money = useDisplayMoney("XOF");
  const xof = useXof();
  return (
    <div className={`relative flex flex-col rounded-2xl border p-5 ${current ? "border-brand bg-brand-soft/40" : "border-border"}`}>
      {current && (
        <span className="absolute -top-2.5 right-4">
          <Badge tone="brand">{t.sub.currentBadge}</Badge>
        </span>
      )}
      <p className="font-semibold">{plan.name}</p>
      {plan.description && <p className="mt-1 text-sm text-muted">{plan.description}</p>}
      <p className="mt-3 text-2xl font-semibold tabular-nums">
        {xof(plan.price)} <span className="text-sm font-normal text-muted">{format(t.sub.perPeriod, { days: plan.period_days })}</span>
      </p>
      {money.converted && <p className="text-xs text-muted">{format(t.billing.approx, { amount: formatMoney(money.value(plan.price), money.currency, locale) })}</p>}
      <p className="mt-2 flex items-center gap-1.5 text-sm">
        <Sparkles className="size-4 text-brand" aria-hidden />
        {format(t.sub.creditsPerPeriod, { credits: number(plan.credits) })}
      </p>
      <div className="mt-auto">{children}</div>
    </div>
  );
}

function Packs({ packs, busy, disabled, onBuy }: { packs: CreditPack[]; busy: string | null; disabled: boolean; onBuy: (pack: CreditPack) => void }) {
  const { t, locale, number } = usePreferences();
  const money = useDisplayMoney("XOF");
  const xof = useXof();
  const unit = (p: CreditPack) => p.amount / p.credits;
  const cheapest = packs.length > 1 ? Math.min(...packs.map(unit)) : null;
  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {packs.map((pack) => {
          const best = cheapest !== null && unit(pack) === cheapest;
          return (
            <div key={pack.id} className={`relative flex flex-col rounded-2xl border p-5 ${best ? "border-brand bg-brand-soft/40" : "border-border"}`}>
              {best && (
                <span className="absolute -top-2.5 right-4">
                  <Badge tone="brand">{t.billing.bestValue}</Badge>
                </span>
              )}
              <p className="flex items-center gap-2 text-sm text-muted">
                <Coins className="size-4 text-brand" aria-hidden />
                {format(t.billing.credits, { count: number(pack.credits) })}
              </p>
              <p className="mt-2 text-2xl font-semibold tabular-nums">{xof(pack.amount)}</p>
              {money.converted && <p className="text-xs text-muted">{format(t.billing.approx, { amount: formatMoney(money.value(pack.amount), money.currency, locale) })}</p>}
              <p className="mt-1 text-xs text-muted">{format(t.billing.perCredit, { price: xof(unit(pack), 2) })}</p>
              <Button className="mt-4 w-full" variant="secondary" disabled={disabled} onClick={() => onBuy(pack)}>
                {busy === pack.id ? <Spinner label={t.billing.opening} /> : t.billing.buy}
              </Button>
            </div>
          );
        })}
      </div>
      <PaymentMethods />
    </div>
  );
}

function Purchases({ items, plans, onCheck }: { items: CreditPurchase[]; plans: Plan[]; onCheck: (id: string) => void }) {
  const { t, number, locale } = usePreferences();
  const date = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
  const tone = { completed: "good", pending: "warning", failed: "critical", cancelled: "neutral" } as const;
  const planName = (id: string | null) => plans.find((p) => p.id === id)?.name;
  return (
    <div>
      <h2 className="mb-3 font-semibold">{t.billing.purchasesTitle}</h2>
      <Table head={[t.billing.date, t.billing.purchaseCol, t.billing.priceCol, t.billing.methodCol, t.billing.statusCol]}>
        {items.map((p) => (
          <tr key={p.id}>
            <td className={`${td} whitespace-nowrap text-muted`}>{date(p.created_at)}</td>
            <td className={td}>
              <span className="font-medium">{p.kind === "subscription" ? [t.sub.kindSubscription, planName(p.plan_id)].filter(Boolean).join(" · ") : t.sub.kindPack}</span>
              <span className="block text-xs text-muted">{format(t.billing.credits, { count: number(p.credits) })}</span>
            </td>
            <td className={`${td} tabular-nums`}>{formatMoney(p.amount, p.currency, locale)}</td>
            <td className={`${td} text-muted`}>{p.provider === "manual" ? t.admin.manualMethod : methodName(p.method)}</td>
            <td className={td}>
              <span className="inline-flex items-center gap-2">
                <Badge tone={tone[p.status]}>{t.billing.statuses[p.status]}</Badge>
                {p.status === "pending" && (
                  <button type="button" onClick={() => onCheck(p.id)} className="inline-flex items-center gap-1 text-xs font-medium text-brand-strong hover:underline">
                    <RefreshCw className="size-3" aria-hidden />
                    {t.billing.check}
                  </button>
                )}
              </span>
            </td>
          </tr>
        ))}
      </Table>
    </div>
  );
}
