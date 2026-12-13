"use client";

import { usePreferences } from "@/components/providers";
import { Table, td } from "@/components/ui";
import type { CreditTransaction } from "@/lib/api";

export function CreditLedger({ items }: { items: CreditTransaction[] }) {
  const { t, number, locale } = usePreferences();
  if (items.length === 0) return <p className="rounded-2xl border border-border bg-surface p-6 text-sm text-muted">{t.billing.empty}</p>;
  const date = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso));
  return (
    <Table head={[t.billing.date, t.billing.reason, t.billing.note, t.billing.amount, t.billing.balanceAfter]}>
      {items.map((tx) => (
        <tr key={tx.id}>
          <td className={`${td} whitespace-nowrap text-muted`}>{date(tx.created_at)}</td>
          <td className={td}>{t.billing.reasons[tx.reason] ?? tx.reason}</td>
          <td className={`${td} text-muted`}>{tx.note ?? "—"}</td>
          <td className={`${td} tabular-nums font-medium ${tx.amount > 0 ? "text-good" : "text-critical"}`}>
            {tx.amount > 0 ? "+" : "−"}
            {number(Math.abs(tx.amount))}
          </td>
          <td className={`${td} tabular-nums`}>{number(tx.balance_after)}</td>
        </tr>
      ))}
    </Table>
  );
}
