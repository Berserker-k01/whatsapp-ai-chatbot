"use client";

import { CurrencyPicker } from "@/components/currency-picker";
import { LanguageSelect } from "@/components/language-select";
import { PageHeader } from "@/components/page-header";
import { PasswordCard } from "@/components/password-card";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Card } from "@/components/ui";

/** Personal settings for the super admin (business members find these under Settings). */
export default function AccountPage() {
  const { t } = usePreferences();
  const { account } = useSession();
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <PageHeader title={t.biz.myAccount} subtitle={`${account.full_name} · ${account.email} · ${t.roles[account.role]}`} />
      <Card title={t.settings.preferences} description={t.settings.preferencesDesc}>
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <p className="mb-1 text-sm font-medium">{t.common.language}</p>
            <LanguageSelect />
          </div>
          <div>
            <p className="mb-1 text-sm font-medium">{t.common.currency}</p>
            <CurrencyPicker />
          </div>
        </div>
      </Card>
      <PasswordCard />
    </div>
  );
}
