"use client";

import { Eye } from "lucide-react";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { format } from "@/lib/i18n";

/** Shown while a super admin is inside a business, with the way back to the platform. */
export function ViewBanner() {
  const { isSuperAdmin, business, exitBusiness } = useSession();
  const { t } = usePreferences();
  if (!isSuperAdmin || !business) return null;
  return (
    <div className="flex items-center justify-center gap-3 bg-foreground px-4 py-1.5 text-xs text-white">
      <Eye className="size-3.5" aria-hidden />
      <span>{format(t.admin.viewing, { name: business.name })}</span>
      <button type="button" onClick={exitBusiness} className="rounded bg-white/15 px-2 py-0.5 font-medium hover:bg-white/25">
        {t.admin.exitView}
      </button>
    </div>
  );
}
