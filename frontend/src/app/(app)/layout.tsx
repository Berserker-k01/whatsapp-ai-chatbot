"use client";

import { RouteGuard } from "@/components/route-guard";
import { SessionProvider } from "@/components/session";
import { Sidebar } from "@/components/sidebar";
import { SubscriptionBanner } from "@/components/subscription-banner";
import { Topbar } from "@/components/topbar";
import { ViewBanner } from "@/components/view-banner";

/** Every signed-in page: session (account + business), sidebar, top bar. */
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <SessionProvider>
      <div className="flex h-screen">
        <Sidebar />
        <div className="flex min-w-0 flex-1 flex-col">
          <ViewBanner />
          <Topbar />
          <main className="flex-1 overflow-y-auto p-4 md:p-6">
            <RouteGuard>
              <SubscriptionBanner />
              {children}
            </RouteGuard>
          </main>
        </div>
      </div>
    </SessionProvider>
  );
}
