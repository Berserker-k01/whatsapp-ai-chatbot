"use client";

import { Ban, Megaphone, Pencil, Plus, Rocket, Trash2, Users } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { CampaignsLocked } from "@/components/campaigns-locked";
import { useSession } from "@/components/session";
import { TemplatePreview } from "@/components/template-preview";
import { Badge, Button, DialogButtons, EmptyState, Field, Input, Modal, Notice, Pager, Select, Table, Tabs, td, type BadgeTone } from "@/components/ui";
import { api, ApiError, qs, type Campaign, type CampaignStatus, type MessageTemplate, type Paginated, type Recipient } from "@/lib/api";
import { format } from "@/lib/i18n";

const STATUS_TONE: Record<CampaignStatus, BadgeTone> = { draft: "neutral", scheduled: "brand", sending: "warning", completed: "good", cancelled: "neutral", failed: "critical" };
const RECIPIENT_TONE: Record<Recipient["status"], BadgeTone> = { pending: "neutral", sent: "brand", delivered: "brand", read: "good", failed: "critical" };

export default function CampaignsPage() {
  const { t, locale, number } = usePreferences();
  const { canManage: isManager, refresh, business } = useSession();
  const allowed = Boolean(business?.campaigns_enabled);
  // Campaigns go out only from the business's own number (see CampaignsLocked).
  const canManage = isManager && allowed;
  const [campaigns, setCampaigns] = useState<Campaign[] | null>(null);
  const [templates, setTemplates] = useState<MessageTemplate[]>([]);
  const [editing, setEditing] = useState<Partial<Campaign> | null>(null);
  const [launching, setLaunching] = useState<Campaign | null>(null);
  const [viewing, setViewing] = useState<Campaign | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api<Campaign[]>("/campaigns")
      .then(setCampaigns)
      .catch(() => setError(t.common.error));
  }, [t.common.error]);

  useEffect(() => {
    load();
    api<MessageTemplate[]>("/templates").then(setTemplates);
  }, [load]);

  // Live progress while something is being sent.
  const active = campaigns?.some((c) => c.status === "sending" || c.status === "scheduled");
  useEffect(() => {
    if (!active) return;
    const timer = setInterval(() => {
      load();
      refresh();
    }, 5000);
    return () => clearInterval(timer);
  }, [active, load, refresh]);

  const act = async (path: string, method = "POST") => {
    setError(null);
    try {
      await api(path, { method });
      load();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
    }
  };

  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso)) : "—");
  const pct = (v: number) => `${Math.round(v * 100)}%`;

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={t.camp.title} subtitle={t.modules.campaigns}>
        {canManage && (
          <Button onClick={() => setEditing({ variables: [] })}>
            <Plus className="size-4" aria-hidden /> {t.camp.newCampaign}
          </Button>
        )}
      </PageHeader>
      {isManager && !allowed && <CampaignsLocked />}
      {error && <Notice tone="error">{error}</Notice>}

      {campaigns?.length === 0 ? (
        <EmptyState icon={Megaphone} title={t.camp.empty} text={t.camp.emptyText}>
          {canManage && (
            <Button onClick={() => setEditing({ variables: [] })}>
              <Plus className="size-4" aria-hidden /> {t.camp.newCampaign}
            </Button>
          )}
        </EmptyState>
      ) : (
        <Table head={[t.camp.name, t.camp.audience, t.com.status, t.camp.recipients, t.rep.deliveryRate, t.rep.readRate, t.com.actions]}>
          {campaigns?.map((c) => {
            const done = c.stats.sent_total + c.stats.failed;
            return (
              <tr key={c.id}>
                <td className={td}>
                  <p className="font-medium">{c.name}</p>
                  <p className="font-mono text-xs text-muted">{c.template_name ?? "—"}</p>
                </td>
                <td className={`${td} text-muted`}>{c.audience_tag ? format(t.camp.tagged, { tag: c.audience_tag }) : t.camp.allContacts}</td>
                <td className={td}>
                  <Badge tone={STATUS_TONE[c.status]}>{t.camp.status[c.status]}</Badge>
                  {c.status === "scheduled" && <p className="mt-1 text-xs text-muted">{format(t.camp.scheduledAt, { date: date(c.scheduled_at) })}</p>}
                  {c.status === "failed" && <p className="mt-1 max-w-56 text-xs text-critical">{t.camp.failedHint}</p>}
                </td>
                <td className={td}>
                  {c.stats.total > 0 ? (
                    <div className="w-32">
                      <p className="text-xs tabular-nums text-muted">{format(t.camp.progress, { done: number(done), total: number(c.stats.total) })}</p>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-background">
                        <div className="h-full rounded-full bg-series-1" style={{ width: `${(done / c.stats.total) * 100}%` }} />
                      </div>
                    </div>
                  ) : (
                    "—"
                  )}
                </td>
                <td className={`${td} tabular-nums`}>{c.stats.sent_total ? pct(c.stats.delivery_rate) : "—"}</td>
                <td className={`${td} tabular-nums`}>{c.stats.sent_total ? pct(c.stats.read_rate) : "—"}</td>
                <td className={td}>
                  <div className="flex flex-wrap gap-1">
                    {canManage && (c.status === "draft" || c.status === "failed") && (
                      <Button size="sm" onClick={() => setLaunching(c)}>
                        <Rocket className="size-4" aria-hidden /> {t.camp.launch}
                      </Button>
                    )}
                    {c.stats.total > 0 && (
                      <Button size="sm" variant="ghost" aria-label={t.camp.recipients} title={t.camp.recipients} onClick={() => setViewing(c)}>
                        <Users className="size-4" aria-hidden />
                      </Button>
                    )}
                    {canManage && c.status === "draft" && (
                      <Button size="sm" variant="ghost" aria-label={t.com.edit} onClick={() => setEditing(c)}>
                        <Pencil className="size-4" aria-hidden />
                      </Button>
                    )}
                    {canManage && (c.status === "scheduled" || c.status === "sending") && (
                      <Button size="sm" variant="danger" onClick={() => act(`/campaigns/${c.id}/cancel`)}>
                        <Ban className="size-4" aria-hidden /> {t.camp.cancelCampaign}
                      </Button>
                    )}
                    {canManage && c.status !== "scheduled" && c.status !== "sending" && (
                      <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => window.confirm(format(t.com.confirmDelete, { name: c.name })) && act(`/campaigns/${c.id}`, "DELETE")}>
                        <Trash2 className="size-4 text-critical" aria-hidden />
                      </Button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </Table>
      )}

      {editing && <CampaignDialog value={editing} templates={templates} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
      {launching && (
        <LaunchDialog
          campaign={launching}
          onClose={() => setLaunching(null)}
          onLaunched={() => {
            setLaunching(null);
            load();
          }}
        />
      )}
      {viewing && <RecipientsDialog campaign={viewing} onClose={() => setViewing(null)} />}
    </div>
  );
}

function useAudience(tag: string) {
  const [count, setCount] = useState<number | null>(null);
  useEffect(() => {
    api<{ count: number }>(`/campaigns/audience${qs({ tag })}`)
      .then((r) => setCount(r.count))
      .catch(() => setCount(null));
  }, [tag]);
  return count;
}

function CampaignDialog({ value, templates, onClose, onSaved }: { value: Partial<Campaign>; templates: MessageTemplate[]; onClose: () => void; onSaved: () => void }) {
  const { t, number } = usePreferences();
  const [name, setName] = useState(value.name ?? "");
  const [templateId, setTemplateId] = useState(value.template_id ?? "");
  const [tag, setTag] = useState(value.audience_tag ?? "");
  const [variables, setVariables] = useState<string[]>(value.variables ?? []);
  const [tags, setTags] = useState<{ tag: string; count: number }[]>([]);
  const [error, setError] = useState(false);
  const audience = useAudience(tag);

  useEffect(() => {
    api<{ tag: string; count: number }[]>("/users/tags").then(setTags);
  }, []);

  const approved = templates.filter((x) => x.status === "approved");
  const template = templates.find((x) => x.id === templateId);
  const needed = template?.variable_count ?? 0;
  const values = Array.from({ length: needed }, (_, i) => variables[i] ?? "");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const body = JSON.stringify({ name, template_id: templateId, audience_tag: tag || null, variables: values });
      await api(value.id ? `/campaigns/${value.id}` : "/campaigns", { method: value.id ? "PUT" : "POST", body });
      onSaved();
    } catch {
      setError(true);
    }
  };

  const previewBody = template ? template.body.replace(/\{\{\s*(\d+)\s*\}\}/g, (m, n) => values[Number(n) - 1]?.replace("{{name}}", "Awa") || m) : "";

  return (
    <Modal title={value.id ? (value.name ?? "") : t.camp.newCampaign} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
        <div className="space-y-4">
          <Field label={t.camp.name}>{(id) => <Input id={id} value={name} onChange={(e) => setName(e.target.value)} required maxLength={150} autoFocus />}</Field>
          <Field label={t.camp.template} hint={t.camp.approvedOnly}>
            {(id) => (
              <Select id={id} value={templateId} onChange={(e) => setTemplateId(e.target.value)} required>
                <option value="">{t.camp.chooseTemplate}</option>
                {approved.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name} ({x.language})
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {approved.length === 0 && (
            <Notice tone="info">
              {t.camp.noApproved}{" "}
              <Link href="/templates" className="underline">
                {t.nav.templates}
              </Link>
            </Notice>
          )}
          <Field label={t.camp.audience} hint={audience === null ? undefined : format(t.camp.audienceCount, { count: number(audience) })}>
            {(id) => (
              <Select id={id} value={tag} onChange={(e) => setTag(e.target.value)}>
                <option value="">{t.camp.allContacts}</option>
                {tags.map((x) => (
                  <option key={x.tag} value={x.tag}>
                    {format(t.camp.tagged, { tag: x.tag })}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {needed > 0 && (
            <fieldset className="space-y-3">
              <legend className="text-sm font-medium">{t.camp.variables}</legend>
              {values.map((v, i) => (
                <Field key={i} label={format(t.camp.variableLabel, { var: `{{${i + 1}}}` })}>
                  {(id) => (
                    <Input
                      id={id}
                      value={v}
                      required
                      maxLength={200}
                      placeholder={i === 0 ? "{{name}}" : ""}
                      onChange={(e) => setVariables(values.map((x, j) => (j === i ? e.target.value : x)))}
                    />
                  )}
                </Field>
              ))}
              <p className="text-xs text-muted">{t.camp.variableHint}</p>
            </fieldset>
          )}
        </div>
        <div>
          {template && (
            <>
              <p className="mb-1 text-sm font-medium">{t.tpl.preview}</p>
              <TemplatePreview header={template.header} body={previewBody} footer={template.footer} />
            </>
          )}
        </div>
        {error && (
          <div className="md:col-span-2">
            <Notice tone="error">{t.com.error}</Notice>
          </div>
        )}
        <div className="md:col-span-2">
          <DialogButtons onClose={onClose} />
        </div>
      </form>
    </Modal>
  );
}

function LaunchDialog({ campaign, onClose, onLaunched }: { campaign: Campaign; onClose: () => void; onLaunched: () => void }) {
  const { t, number } = usePreferences();
  const { business } = useSession();
  const audience = useAudience(campaign.audience_tag ?? "");
  const [when, setWhen] = useState<"now" | "later">("now");
  const [at, setAt] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  // A relaunch resumes the remaining recipients; a first launch sends to the current audience.
  const count = campaign.stats.total > 0 ? campaign.stats.pending : (audience ?? 0);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const scheduled_at = when === "later" && at ? new Date(at).toISOString() : null;
      await api(`/campaigns/${campaign.id}/launch`, { method: "POST", body: JSON.stringify({ scheduled_at }) });
      onLaunched();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : t.common.error);
      setBusy(false);
    }
  };

  return (
    <Modal title={`${t.camp.launch} — ${campaign.name}`} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Tabs<"now" | "later">
          value={when}
          onChange={setWhen}
          options={[
            { value: "now", label: t.camp.sendNow },
            { value: "later", label: t.camp.scheduleFor },
          ]}
        />
        {when === "later" && (
          <Field label={t.camp.scheduleFor}>{(id) => <Input id={id} type="datetime-local" value={at} onChange={(e) => setAt(e.target.value)} required />}</Field>
        )}
        <Notice tone="info">{format(t.camp.confirmLaunch, { count: number(count) })}</Notice>
        {business && business.credits_balance < count && <Notice tone="warning">{format(t.billing.lowCredits, { count: number(business.credits_balance) })}</Notice>}
        {error && <Notice tone="error">{error}</Notice>}
        <DialogButtons onClose={onClose} busy={busy} label={t.camp.launch} />
      </form>
    </Modal>
  );
}

function RecipientsDialog({ campaign, onClose }: { campaign: Campaign; onClose: () => void }) {
  const { t, locale } = usePreferences();
  const [state, setState] = useState<"" | Recipient["status"]>("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<Recipient> | null>(null);

  useEffect(() => {
    api<Paginated<Recipient>>(`/campaigns/${campaign.id}/recipients${qs({ status: state, limit: 50, offset })}`).then(setPage);
  }, [campaign.id, state, offset]);

  const s = campaign.stats;
  return (
    <Modal title={`${t.camp.recipients} — ${campaign.name}`} onClose={onClose} wide>
      <Tabs<"" | Recipient["status"]>
        value={state}
        onChange={(v) => (setState(v), setOffset(0))}
        options={[
          { value: "", label: t.com.all, count: s.total },
          { value: "pending", label: t.camp.rstatus.pending, count: s.pending },
          { value: "sent", label: t.camp.rstatus.sent, count: s.sent },
          { value: "delivered", label: t.camp.rstatus.delivered, count: s.delivered },
          { value: "read", label: t.camp.rstatus.read, count: s.read },
          { value: "failed", label: t.camp.rstatus.failed, count: s.failed },
        ]}
      />
      <div className="mt-4">
        <Table head={[t.com.name, t.com.phone, t.com.status, t.com.date]}>
          {page?.items.map((r) => (
            <tr key={r.id}>
              <td className={td}>{r.name ?? "—"}</td>
              <td className={`${td} tabular-nums`}>+{r.phone_number}</td>
              <td className={td}>
                <Badge tone={RECIPIENT_TONE[r.status]}>{t.camp.rstatus[r.status]}</Badge>
                {r.error && <p className="mt-1 text-xs text-critical">{r.error}</p>}
              </td>
              <td className={`${td} whitespace-nowrap text-muted`}>{r.sent_at ? new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "short" }).format(new Date(r.sent_at)) : "—"}</td>
            </tr>
          ))}
        </Table>
        {page && <Pager offset={offset} limit={50} total={page.total} onChange={setOffset} />}
      </div>
    </Modal>
  );
}
