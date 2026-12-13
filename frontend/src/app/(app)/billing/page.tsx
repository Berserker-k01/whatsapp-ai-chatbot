"use client";

import { Coins, MessageCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { CreditLedger } from "@/components/credit-ledger";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Card, Notice, Pager } from "@/components/ui";
import { api, type CreditTransaction, type Paginated } from "@/lib/api";
import { format } from "@/lib/i18n";

const LIMIT = 20;
// Mirrors AI_REPLY_CREDIT_COST on the backend (shown in the explanation only).
const CREDIT_COST = 1;

export default function BillingPage() {
  const { t, number } = usePreferences();
  const { refresh } = useSession();
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<(Paginated<CreditTransaction> & { balance: number }) | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<Paginated<CreditTransaction> & { balance: number }>(`/credits?limit=${LIMIT}&offset=${offset}`)
      .then((p) => {
        setPage(p);
        setError(false);
        refresh(); // keep the top bar's balance in step with this page
      })
      .catch(() => setError(true));
  }, [offset, refresh]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={t.billing.title} subtitle={format(t.billing.subtitle, { cost: CREDIT_COST })} />
      {error && <Notice tone="error">{t.common.error}</Notice>}
      {page && page.balance <= 0 && <Notice tone="error">{t.billing.noCredits}</Notice>}
      {page && page.balance > 0 && page.balance <= 10 && <Notice tone="warning">{format(t.billing.lowCredits, { count: page.balance })}</Notice>}

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <div className="flex items-center gap-3">
            <span className="grid size-12 place-items-center rounded-xl bg-brand-soft text-brand">
              <Coins className="size-6" aria-hidden />
            </span>
            <div>
              <p className="text-sm text-muted">{t.billing.balance}</p>
              <p className="text-3xl font-semibold tabular-nums">{page ? number(page.balance) : "…"}</p>
            </div>
          </div>
        </Card>
        <Card title={t.billing.buyTitle}>
          <p className="flex gap-2 text-sm text-muted">
            <MessageCircle className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
            {t.billing.buyText}
          </p>
        </Card>
      </div>

      <div>
        <h2 className="mb-3 font-semibold">{t.billing.history}</h2>
        {page && <CreditLedger items={page.items} />}
        {page && <Pager offset={offset} limit={LIMIT} total={page.total} onChange={setOffset} />}
      </div>
    </div>
  );
}
