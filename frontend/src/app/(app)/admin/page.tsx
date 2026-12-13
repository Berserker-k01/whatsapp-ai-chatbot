"use client";

import { Bot, Building2, Coins, MessageCircle, MessagesSquare, PauseCircle, Sparkles, UserCog, Users } from "lucide-react";
import { useEffect, useState } from "react";
import { MessagesChart } from "@/components/messages-chart";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { StatTile } from "@/components/stat-tile";
import { Notice } from "@/components/ui";
import { api, type DayCount } from "@/lib/api";

type PlatformOverview = {
  total_businesses: number;
  active_businesses: number;
  suspended_businesses: number;
  new_businesses_7d: number;
  total_accounts: number;
  credits_outstanding: number;
  total_users: number;
  total_conversations: number;
  total_messages: number;
  messages_today: number;
  ai_replies_sent: number;
  messages_timeseries: DayCount[];
};

export default function PlatformOverviewPage() {
  const { t, number } = usePreferences();
  const [data, setData] = useState<PlatformOverview | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<PlatformOverview>("/admin/overview")
      .then(setData)
      .catch(() => setError(true));
  }, []);

  const v = (n: number | undefined) => (n === undefined ? "…" : number(n));

  return (
    <div className="mx-auto max-w-7xl space-y-6">
      <PageHeader title={t.admin.overviewTitle} subtitle={t.admin.overviewSubtitle} />
      {error && <Notice tone="error">{t.common.error}</Notice>}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatTile icon={Building2} label={t.admin.totalBusinesses} value={v(data?.total_businesses)} />
        <StatTile icon={Building2} label={t.admin.activeBusinesses} value={v(data?.active_businesses)} />
        <StatTile icon={PauseCircle} label={t.admin.suspendedBusinesses} value={v(data?.suspended_businesses)} />
        <StatTile icon={Sparkles} label={t.admin.newBusinesses} value={v(data?.new_businesses_7d)} />
        <StatTile icon={UserCog} label={t.admin.accounts} value={v(data?.total_accounts)} />
        <StatTile icon={Coins} label={t.admin.creditsOutstanding} value={v(data?.credits_outstanding)} />
        <StatTile icon={Users} label={t.admin.customers} value={v(data?.total_users)} />
        <StatTile icon={MessagesSquare} label={t.admin.messages} value={v(data?.total_messages)} />
        <StatTile icon={MessageCircle} label={t.admin.messagesToday} value={v(data?.messages_today)} />
        <StatTile icon={Bot} label={t.admin.aiReplies} value={v(data?.ai_replies_sent)} />
      </div>
      {data && <MessagesChart data={data.messages_timeseries} title={t.admin.chartTitle} />}
    </div>
  );
}
