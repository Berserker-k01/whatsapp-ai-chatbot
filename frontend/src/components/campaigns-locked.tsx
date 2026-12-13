"use client";

import { Lock } from "lucide-react";
import Link from "next/link";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";

/** Shown on templates and campaigns while the business answers on the shared Wasell number or a QR-linked one. */
export function CampaignsLocked() {
  const { t } = usePreferences();
  const { business } = useSession();
  return (
    <div className="flex flex-wrap items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <Lock className="size-4 shrink-0" aria-hidden />
      <p className="min-w-60 flex-1">{business?.whatsapp_mode === "qr" ? t.wa.campaignsOffQr : t.wa.campaignsOff}</p>
      <Link href="/settings" className="font-medium text-brand hover:underline">
        {t.wa.campaignsOffAction} →
      </Link>
    </div>
  );
}
