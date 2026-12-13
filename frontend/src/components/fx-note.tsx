"use client";

import { usePreferences } from "@/components/providers";
import type { DisplayMoney } from "@/components/session";
import { format } from "@/lib/i18n";

/** "Amounts converted from USD to XOF at the rate of …" under converted figures. */
export function FxNote({ money }: { money: DisplayMoney }) {
  const { t, locale } = usePreferences();
  if (!money.converted || !money.rates) return null;
  const date = money.rates.updated_at ? new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(money.rates.updated_at)) : "—";
  return (
    <p className="text-xs text-muted">
      {format(t.fx.note, { from: money.source, to: money.currency, date })}{" "}
      <a href={money.rates.source_url} target="_blank" rel="noreferrer" className="underline hover:text-foreground">
        {format(t.fx.source, { source: money.rates.source })}
      </a>
    </p>
  );
}
