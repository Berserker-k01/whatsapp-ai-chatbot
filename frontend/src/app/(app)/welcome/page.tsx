"use client";

import { ArrowRight, CheckCircle2 } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { QrNumberAdvice, QrTeamCare } from "@/components/qr-advice";
import { QrLinkPanel, QrLinkSetup } from "@/components/qr-link";
import { useSession } from "@/components/session";
import { Card, Notice } from "@/components/ui";
import { api, type WhatsAppConnectConfig } from "@/lib/api";

const linkClass = "inline-flex h-10 items-center gap-1.5 rounded-lg px-4 text-sm font-medium";

/**
 * Shown right after sign-up (and from the dashboard banner): how linking works, which number to use,
 * what the Wasell team handles, then the QR code itself. "Later" keeps the shared Wasell number.
 */
export default function WelcomePage() {
  const { t } = usePreferences();
  const { business, canManage } = useSession();
  const [config, setConfig] = useState<WhatsAppConnectConfig | null>(null);
  const [configFailed, setConfigFailed] = useState(false);

  useEffect(() => {
    api<WhatsAppConnectConfig>("/whatsapp/connect/config")
      .then(setConfig)
      .catch(() => setConfigFailed(true));
  }, []);

  if (!business) return null;
  const mode = business.whatsapp_mode;
  const linked = mode === "qr" && business.evo_state === "open";

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <PageHeader title={t.welcome.title} subtitle={t.welcome.subtitle}>
        {!linked && (
          <Link href="/dashboard" className={`${linkClass} border border-border bg-surface hover:bg-background`}>
            {t.welcome.later}
          </Link>
        )}
      </PageHeader>

      <section aria-labelledby="welcome-steps">
        <h2 id="welcome-steps" className="sr-only">
          {t.welcome.stepsTitle}
        </h2>
        <ol className="grid gap-3 md:grid-cols-3">
          {t.welcome.steps.map(([title, text], i) => (
            <li key={title} className="rounded-2xl border border-border bg-surface p-5">
              <span className="grid size-8 place-items-center rounded-full bg-brand-soft text-sm font-semibold text-brand-strong">{i + 1}</span>
              <p className="mt-3 font-semibold">{title}</p>
              <p className="mt-1 text-sm text-muted">{text}</p>
            </li>
          ))}
        </ol>
      </section>

      <div className="grid gap-4 md:grid-cols-2">
        <QrNumberAdvice />
        <QrTeamCare />
      </div>

      <Card title={linked ? t.welcome.linkedTitle : t.welcome.linkTitle}>
        <div className="space-y-5">
          {linked && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-brand-soft p-4">
              <p className="flex items-start gap-2 text-sm">
                <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
                {t.welcome.linkedText}
              </p>
              <Link href="/dashboard" className={`${linkClass} bg-brand text-white hover:bg-brand-strong`}>
                {t.welcome.goDashboard}
                <ArrowRight className="size-4" aria-hidden />
              </Link>
            </div>
          )}

          {!canManage ? (
            <Notice tone="info">{t.welcome.noRights}</Notice>
          ) : mode === "dedicated" ? (
            <Notice tone="success">{t.welcome.dedicated}</Notice>
          ) : mode === "qr" ? (
            <QrLinkPanel business={business} />
          ) : config?.qr_enabled ? (
            <QrLinkSetup />
          ) : config || configFailed ? (
            <Notice tone="info">{t.welcome.qrOff}</Notice>
          ) : (
            <p className="text-sm text-muted">{t.common.loading}</p>
          )}
        </div>
      </Card>

      {!linked && (
        <div className="flex flex-wrap items-center justify-between gap-3 text-sm text-muted">
          <p>
            {mode === "shared" && <>{t.welcome.laterHint} </>}
            <Link href="/settings" className="font-medium text-brand-strong hover:underline">
              {t.welcome.otherOptions}
            </Link>
          </p>
          <Link href="/dashboard" className="inline-flex items-center gap-1 font-medium text-brand-strong hover:underline">
            {t.welcome.later}
            <ArrowRight className="size-4" aria-hidden />
          </Link>
        </div>
      )}
    </div>
  );
}
