"use client";

import { LayoutTemplate, Pencil, Plus, RefreshCw, Send, Trash2 } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { CampaignsLocked } from "@/components/campaigns-locked";
import { useSession } from "@/components/session";
import { TEMPLATE_TONE, TemplatePreview } from "@/components/template-preview";
import { Badge, Button, DialogButtons, EmptyState, Field, Input, Modal, Notice, Select, Textarea } from "@/components/ui";
import { api, ApiError, type MessageTemplate } from "@/lib/api";
import { format } from "@/lib/i18n";

export default function TemplatesPage() {
  const { t } = usePreferences();
  const { canManage, business } = useSession();
  const [templates, setTemplates] = useState<MessageTemplate[] | null>(null);
  const [editing, setEditing] = useState<Partial<MessageTemplate> | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error" | "info"; text: string } | null>(null);
  const [syncing, setSyncing] = useState(false);

  const load = useCallback(() => {
    api<MessageTemplate[]>("/templates")
      .then(setTemplates)
      .catch(() => setNotice({ tone: "error", text: t.common.error }));
  }, [t.common.error]);

  useEffect(() => {
    load();
  }, [load]);

  const allowed = Boolean(business?.campaigns_enabled);
  // On the shared number (when allowed by the platform) templates use the platform's WhatsApp Business Account.
  const connected = allowed && (business?.whatsapp_mode === "shared" || Boolean(business?.whatsapp_business_account_id));
  const metaError = (err: unknown) => setNotice({ tone: "error", text: err instanceof ApiError && err.message ? err.message : t.common.error });

  const sync = async () => {
    setSyncing(true);
    setNotice(null);
    try {
      const r = await api<{ created: number; updated: number }>("/templates/sync", { method: "POST" });
      setNotice({ tone: "success", text: format(t.tpl.synced, r) });
      load();
    } catch (err) {
      metaError(err);
    } finally {
      setSyncing(false);
    }
  };

  const submit = async (tpl: MessageTemplate) => {
    setNotice(null);
    try {
      await api(`/templates/${tpl.id}/submit`, { method: "POST" });
      setNotice({ tone: "success", text: t.tpl.submitted });
      load();
    } catch (err) {
      metaError(err);
    }
  };

  const remove = async (tpl: MessageTemplate) => {
    if (!window.confirm(format(t.com.confirmDelete, { name: tpl.name }))) return;
    await api(`/templates/${tpl.id}`, { method: "DELETE" }).catch(() => setNotice({ tone: "error", text: t.common.error }));
    load();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <PageHeader title={t.tpl.title} subtitle={t.modules.templates}>
        {canManage && (
          <div className="flex gap-2">
            <Button variant="secondary" onClick={sync} disabled={!connected || syncing}>
              <RefreshCw className={`size-4 ${syncing ? "animate-spin" : ""}`} aria-hidden /> {t.tpl.sync}
            </Button>
            <Button onClick={() => setEditing({ language: "en", category: "MARKETING" })}>
              <Plus className="size-4" aria-hidden /> {t.tpl.newTemplate}
            </Button>
          </div>
        )}
      </PageHeader>
      {!allowed ? <CampaignsLocked /> : !connected && <Notice tone="info">{t.tpl.needsWaba}</Notice>}
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}

      {templates?.length === 0 ? (
        <EmptyState icon={LayoutTemplate} title={t.tpl.empty} text={t.tpl.emptyText} />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {templates?.map((tpl) => {
            const editable = tpl.status === "draft" || tpl.status === "rejected";
            return (
              <article key={tpl.id} className="rounded-2xl border border-border bg-surface p-5">
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <p className="flex-1 font-mono text-sm font-semibold">{tpl.name}</p>
                  <Badge>{tpl.language}</Badge>
                  <Badge>{t.tpl.categories[tpl.category]}</Badge>
                  <Badge tone={TEMPLATE_TONE[tpl.status]}>{t.tpl.status[tpl.status]}</Badge>
                </div>
                <TemplatePreview header={tpl.header} body={tpl.body} footer={tpl.footer} />
                {tpl.rejection_reason && <p className="mt-2 text-xs text-critical">{format(t.tpl.rejectedReason, { reason: tpl.rejection_reason })}</p>}
                {canManage && (
                  <div className="mt-4 flex flex-wrap gap-2">
                    {editable && (
                      <>
                        <Button size="sm" onClick={() => submit(tpl)} disabled={!connected}>
                          <Send className="size-4" aria-hidden /> {t.tpl.submit}
                        </Button>
                        <Button size="sm" variant="secondary" onClick={() => setEditing(tpl)}>
                          <Pencil className="size-4" aria-hidden /> {t.com.edit}
                        </Button>
                      </>
                    )}
                    <Button size="sm" variant="danger" onClick={() => remove(tpl)}>
                      <Trash2 className="size-4" aria-hidden /> {t.com.delete}
                    </Button>
                  </div>
                )}
                {canManage && !editable && <p className="mt-2 text-xs text-muted">{t.tpl.locked}</p>}
              </article>
            );
          })}
        </div>
      )}

      {editing && <TemplateDialog value={editing} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
    </div>
  );
}

function TemplateDialog({ value, onClose, onSaved }: { value: Partial<MessageTemplate>; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({
    name: value.name ?? "",
    language: value.language ?? "en",
    category: value.category ?? "MARKETING",
    header: value.header ?? "",
    body: value.body ?? "",
    footer: value.footer ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const body = JSON.stringify({ ...form, header: form.header || null, footer: form.footer || null });
      await api(value.id ? `/templates/${value.id}` : "/templates", { method: value.id ? "PUT" : "POST", body });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? err.message : t.com.error);
    }
  };

  return (
    <Modal title={value.id ? (value.name ?? "") : t.tpl.newTemplate} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
        <div className="space-y-4">
          <Field label={t.tpl.name} hint={t.tpl.nameHint}>
            {(id) => <Input id={id} value={form.name} onChange={set("name")} required maxLength={120} pattern="[A-Za-z0-9_ \-]+" autoFocus placeholder="new_arrivals" />}
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label={t.tpl.language} hint={t.tpl.languageHint}>
              {(id) => <Input id={id} value={form.language} onChange={set("language")} required maxLength={10} />}
            </Field>
            <Field label={t.tpl.category}>
              {(id) => (
                <Select id={id} value={form.category} onChange={set("category")}>
                  {(["MARKETING", "UTILITY", "AUTHENTICATION"] as const).map((c) => (
                    <option key={c} value={c}>
                      {t.tpl.categories[c]}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <Field label={`${t.tpl.header} (${t.com.optional})`}>{(id) => <Input id={id} value={form.header} onChange={set("header")} maxLength={60} />}</Field>
          <Field label={t.tpl.body} hint={t.tpl.bodyHint}>
            {(id) => <Textarea id={id} rows={6} value={form.body} onChange={set("body")} required maxLength={1024} placeholder={"Hello {{1}}, new arrivals are in: {{2}}"} />}
          </Field>
          <Field label={`${t.tpl.footer} (${t.com.optional})`}>{(id) => <Input id={id} value={form.footer} onChange={set("footer")} maxLength={60} />}</Field>
        </div>
        <div>
          <p className="mb-1 text-sm font-medium">{t.tpl.preview}</p>
          <TemplatePreview header={form.header} body={form.body || "…"} footer={form.footer} />
        </div>
        {error && (
          <div className="md:col-span-2">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
        <div className="md:col-span-2">
          <DialogButtons onClose={onClose} />
        </div>
      </form>
    </Modal>
  );
}
