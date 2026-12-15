"use client";

import { useCallback, useEffect, useState } from "react";
import { CreditLedger } from "@/components/credit-ledger";
import { CreditShop } from "@/components/credit-shop";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Notice, Pager } from "@/components/ui";
import { api, type CreditTransaction, type Paginated } from "@/lib/api";
import { format } from "@/lib/i18n";

const LIMIT = 20;
// Mirrors AI_REPLY_CREDIT_COST on the backend (shown in the explanation only).
const CREDIT_COST = 1;

export default function BillingPage() {
  const { t } = usePreferences();
  const { refresh } = useSession();
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<(Paginated<CreditTransaction> & { balance: number }) | null>(null);
  const [error, setError] = useState(false);
  // Bumped when a purchase is credited, to reload the balance and the ledger.
  const [version, setVersion] = useState(0);
  const reload = useCallback(() => setVersion((v) => v + 1), []);

  useEffect(() => {
    api<Paginated<CreditTransaction> & { balance: number }>(`/credits?limit=${LIMIT}&offset=${offset}`)
      .then((p) => {
        setPage(p);
        setError(false);
        refresh(); // keep the top bar's balance in step with this page
      })
      .catch(() => setError(true));
  }, [offset, refresh, version]);

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={t.billing.title} subtitle={format(t.billing.subtitle, { cost: CREDIT_COST })} />
      {error && <Notice tone="error">{t.common.error}</Notice>}
      {page && page.balance <= 0 && <Notice tone="error">{t.billing.noCredits}</Notice>}
      {page && page.balance > 0 && page.balance <= 10 && <Notice tone="warning">{format(t.billing.lowCredits, { count: page.balance })}</Notice>}

      <CreditShop onCredited={reload} />

      <div>
        <h2 className="mb-3 font-semibold">{t.billing.history}</h2>
        {page && <CreditLedger items={page.items} />}
        {page && <Pager offset={offset} limit={LIMIT} total={page.total} onChange={setOffset} />}
      </div>
    </div>
  );
}
