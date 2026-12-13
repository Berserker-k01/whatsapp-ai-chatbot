"use client";

import { AlertTriangle, Check, Copy, QrCode, Smartphone } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Button } from "@/components/ui";
import { readableLink } from "@/components/whatsapp-card";

/** Dashboard banner for a business on the shared number: its wa.me link, ready to share. */
export function ShareLinkBanner() {
  const { t } = usePreferences();
  const { business, canManage } = useSession();
  const [copied, setCopied] = useState(false);
  const link = business?.whatsapp_mode === "shared" ? business.shared_link : null;
  if (!link) return null;

  const copy = () =>
    navigator.clipboard.writeText(link).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });

  return (
    <section className="flex flex-wrap items-center gap-4 rounded-2xl border border-brand/30 bg-brand-soft p-5">
      <div className="min-w-64 flex-1">
        <h2 className="font-semibold">{t.wa.bannerTitle}</h2>
        <p className="mt-1 text-sm text-muted">{t.wa.bannerText}</p>
        <code className="mt-2 block break-all text-xs">{readableLink(link)}</code>
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onClick={copy}>
          {copied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
          {copied ? t.wa.copied : t.wa.copy}
        </Button>
        <Link href="/settings" className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-border bg-surface px-4 text-sm font-medium hover:bg-background">
          <QrCode className="size-4" aria-hidden />
          {t.wa.bannerSettings}
        </Link>
        {canManage && (
          <Link href="/welcome" className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-border bg-surface px-4 text-sm font-medium hover:bg-background">
            <Smartphone className="size-4" aria-hidden />
            {t.welcome.bannerConnect}
          </Link>
        )}
      </div>
    </section>
  );
}

/** Dashboard warning for a number linked by QR code that is not (or no longer) connected. */
export function QrStatusBanner() {
  const { t } = usePreferences();
  const { business, canManage } = useSession();
  if (business?.whatsapp_mode !== "qr" || business.evo_state === "open") return null;

  return (
    <section role="status" className="flex flex-wrap items-center gap-4 rounded-2xl border border-amber-200 bg-amber-50 p-5 text-amber-950">
      <AlertTriangle className="size-6 shrink-0" aria-hidden />
      <div className="min-w-64 flex-1">
        <h2 className="font-semibold">{t.welcome.bannerQrTitle}</h2>
        <p className="mt-1 text-sm">{t.welcome.bannerQrText}</p>
      </div>
      {canManage && (
        <Link href="/welcome" className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-brand px-4 text-sm font-medium text-white hover:bg-brand-strong">
          <QrCode className="size-4" aria-hidden />
          {t.welcome.bannerQrAction}
        </Link>
      )}
    </section>
  );
}
