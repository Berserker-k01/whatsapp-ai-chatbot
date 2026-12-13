"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { useSession } from "@/components/session";

const PLATFORM_ONLY = ["/admin", "/account"];

/**
 * Business pages need a business: a super admin who hasn't opened one is sent to the platform.
 * Platform pages are super admin only: business accounts are sent to their dashboard.
 */
export function RouteGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { business, isSuperAdmin } = useSession();
  const onPlatformPage = PLATFORM_ONLY.some((p) => pathname === p || pathname.startsWith(`${p}/`));
  const needsBusiness = !onPlatformPage && !business;
  const forbidden = pathname.startsWith("/admin") && !isSuperAdmin;

  useEffect(() => {
    if (needsBusiness && isSuperAdmin) router.replace("/admin");
    else if (forbidden) router.replace("/dashboard");
  }, [needsBusiness, forbidden, isSuperAdmin, router]);

  if ((needsBusiness && isSuperAdmin) || forbidden) return null;
  return <>{children}</>;
}
