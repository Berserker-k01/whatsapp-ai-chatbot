"use client";

import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Logo } from "@/components/logo";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { BUSINESS_NAV, PLATFORM_NAV } from "@/lib/nav";

export function Sidebar() {
  const pathname = usePathname();
  const { t } = usePreferences();
  const { business, isSuperAdmin, exitBusiness } = useSession();
  const nav = business ? BUSINESS_NAV : PLATFORM_NAV;
  // Longest matching href wins, so /admin/businesses doesn't also light up /admin.
  const activeHref = nav
    .flatMap((s) => s.items.map((i) => i.href))
    .filter((href) => pathname === href || pathname.startsWith(`${href}/`))
    .sort((a, b) => b.length - a.length)[0];

  return (
    <aside className="hidden w-60 shrink-0 flex-col border-r border-border bg-surface md:flex">
      <div className="flex h-16 items-center px-5">
        <Link href={business ? "/dashboard" : "/admin"}>
          <Logo />
        </Link>
      </div>
      {business && (
        <div className="mx-3 mb-1 truncate rounded-lg bg-background px-3 py-2 text-sm font-medium" title={business.name}>
          {business.name}
        </div>
      )}
      <nav className="flex-1 overflow-y-auto px-3 pb-6">
        {nav.map((section, i) => (
          <div key={i} className="mt-4 first:mt-1">
            {section.title && (
              <p className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted">{section.title(t)}</p>
            )}
            <ul className="space-y-0.5">
              {section.items.map(({ href, label, icon: Icon }) => {
                const active = href === activeHref;
                return (
                  <li key={href}>
                    <Link
                      href={href}
                      aria-current={active ? "page" : undefined}
                      className={`flex items-center gap-2.5 rounded-lg px-2 py-1.5 text-sm transition-colors ${
                        active ? "bg-brand-soft font-medium text-brand-strong" : "text-foreground/80 hover:bg-background"
                      }`}
                    >
                      <Icon className="size-4 shrink-0" aria-hidden />
                      {label(t)}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
        {isSuperAdmin && business && (
          <div className="mt-4">
            <p className="px-2 pb-1 text-[11px] font-semibold uppercase tracking-wider text-muted">{t.saas.platform}</p>
            <button type="button" onClick={exitBusiness} className="flex w-full items-center gap-2.5 rounded-lg px-2 py-1.5 text-left text-sm text-foreground/80 hover:bg-background">
              <ArrowLeft className="size-4 shrink-0" aria-hidden />
              {t.admin.exitView}
            </button>
          </div>
        )}
      </nav>
    </aside>
  );
}
