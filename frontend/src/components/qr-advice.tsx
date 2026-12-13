"use client";

import { Headset, Lightbulb, ShieldCheck, SmartphoneNfc } from "lucide-react";
import { usePreferences } from "@/components/providers";

/** Why the assistant should run on a new (or expendable) number rather than the owner's personal one. */
export function QrNumberAdvice() {
  const { t } = usePreferences();
  return (
    <section className="rounded-2xl border border-amber-200 bg-amber-50 p-5 text-amber-950">
      <h2 className="flex items-center gap-2 font-semibold">
        <SmartphoneNfc className="size-5 shrink-0" aria-hidden />
        {t.welcome.numberTitle}
      </h2>
      <p className="mt-2 text-sm font-medium">{t.welcome.numberLead}</p>
      <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm">
        {t.welcome.numberReasons.map((reason) => (
          <li key={reason}>{reason}</li>
        ))}
      </ul>
      <p className="mt-3 flex items-start gap-2 text-sm">
        <Lightbulb className="mt-0.5 size-4 shrink-0" aria-hidden />
        {t.welcome.numberTip}
      </p>
    </section>
  );
}

/** What the Wasell team runs for the customer, and the honest limit of it. */
export function QrTeamCare() {
  const { t } = usePreferences();
  return (
    <section className="rounded-2xl border border-border bg-surface p-5">
      <h2 className="flex items-center gap-2 font-semibold">
        <Headset className="size-5 shrink-0 text-brand" aria-hidden />
        {t.welcome.teamTitle}
      </h2>
      <p className="mt-2 text-sm text-muted">{t.welcome.teamLead}</p>
      <ul className="mt-3 space-y-1.5 text-sm">
        {t.welcome.teamPoints.map((point) => (
          <li key={point} className="flex items-start gap-2">
            <ShieldCheck className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
            {point}
          </li>
        ))}
      </ul>
      <p className="mt-3 text-xs text-muted">{t.welcome.teamNote}</p>
    </section>
  );
}
