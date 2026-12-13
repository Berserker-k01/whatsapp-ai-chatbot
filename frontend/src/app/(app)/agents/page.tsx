"use client";

import { Bot, FileText, FlaskConical, Pencil, Plus, Trash2, UsersRound } from "lucide-react";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Card, Check, DialogButtons, EmptyState, Field, Input, Modal, Notice, Textarea } from "@/components/ui";
import { api, ApiError, type AIAgent } from "@/lib/api";
import { format } from "@/lib/i18n";

const BLANK: Partial<AIAgent> = { temperature: 0.7, use_knowledge: true, use_catalog: true, is_active: true, is_default: false };

export default function AgentsPage() {
  const { t, number } = usePreferences();
  const { canManage, refresh } = useSession();
  const [agents, setAgents] = useState<AIAgent[] | null>(null);
  const [editing, setEditing] = useState<Partial<AIAgent> | null>(null);
  const [testing, setTesting] = useState<AIAgent | null>(null);
  const [error, setError] = useState(false);

  const load = useCallback(() => {
    api<AIAgent[]>("/ai-agents")
      .then(setAgents)
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const remove = async (a: AIAgent) => {
    if (!window.confirm(format(t.com.confirmDelete, { name: a.name }))) return;
    await api(`/ai-agents/${a.id}`, { method: "DELETE" }).catch(() => setError(true));
    load();
  };

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <PageHeader title={t.agentsPage.title} subtitle={t.modules.agents}>
        {canManage && (
          <Button onClick={() => setEditing(BLANK)}>
            <Plus className="size-4" aria-hidden /> {t.agentsPage.newAgent}
          </Button>
        )}
      </PageHeader>
      {error && <Notice tone="error">{t.common.error}</Notice>}
      {!canManage && <p className="text-sm text-muted">{t.com.readOnly}</p>}

      {agents?.length === 0 ? (
        <EmptyState icon={Bot} title={t.agentsPage.empty} text={t.agentsPage.emptyText}>
          {canManage && (
            <Button onClick={() => setEditing(BLANK)}>
              <Plus className="size-4" aria-hidden /> {t.agentsPage.newAgent}
            </Button>
          )}
        </EmptyState>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {agents?.map((a) => (
            <article key={a.id} className={`rounded-2xl border bg-surface p-5 ${a.is_default ? "border-brand" : "border-border"}`}>
              <div className="flex items-start gap-3">
                <span className="grid size-10 shrink-0 place-items-center rounded-xl bg-brand-soft text-brand">
                  <Bot className="size-5" aria-hidden />
                </span>
                <div className="min-w-0 flex-1">
                  <p className="flex flex-wrap items-center gap-2 font-semibold">
                    {a.name}
                    {a.is_default && <Badge tone="brand">{t.agentsPage.defaultBadge}</Badge>}
                    {!a.is_active && <Badge>{t.agentsPage.inactive}</Badge>}
                  </p>
                  {a.description && <p className="text-sm text-muted">{a.description}</p>}
                </div>
              </div>
              <p className="mt-3 line-clamp-3 whitespace-pre-line text-sm text-muted">{a.system_prompt}</p>
              <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
                {a.use_knowledge && <Badge tone="good">{t.agentsPage.useKnowledge}</Badge>}
                {a.use_catalog && <Badge tone="good">{t.agentsPage.useCatalog}</Badge>}
                {a.handoff_keywords && <Badge tone="warning">{a.handoff_keywords}</Badge>}
                <Badge>{format(t.agentsPage.conversations, { count: number(a.conversation_count) })}</Badge>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" onClick={() => setTesting(a)}>
                  <FlaskConical className="size-4" aria-hidden /> {t.agentsPage.test}
                </Button>
                {canManage && (
                  <>
                    <Button size="sm" variant="secondary" onClick={() => setEditing(a)}>
                      <Pencil className="size-4" aria-hidden /> {t.com.edit}
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => remove(a)}>
                      <Trash2 className="size-4" aria-hidden /> {t.com.delete}
                    </Button>
                  </>
                )}
              </div>
            </article>
          ))}
        </div>
      )}

      <Card title={t.agentsPage.humansTitle}>
        <div className="flex flex-wrap items-center gap-4">
          <span className="grid size-10 place-items-center rounded-xl bg-amber-50 text-amber-800">
            <UsersRound className="size-5" aria-hidden />
          </span>
          <p className="flex-1 text-sm text-muted">{t.agentsPage.humansText}</p>
          <Link href="/team" className="text-sm font-medium text-brand-strong hover:underline">
            {t.agentsPage.manageTeam} →
          </Link>
        </div>
      </Card>

      {editing && <AgentDialog value={editing} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
      {testing && <TestDialog agent={testing} onClose={() => setTesting(null)} onAnswered={refresh} />}
    </div>
  );
}

function AgentDialog({ value, onClose, onSaved }: { value: Partial<AIAgent>; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({
    name: value.name ?? "",
    description: value.description ?? "",
    system_prompt: value.system_prompt ?? "",
    model: value.model ?? "",
    temperature: String(value.temperature ?? 0.7),
    use_knowledge: value.use_knowledge ?? true,
    use_catalog: value.use_catalog ?? true,
    handoff_keywords: value.handoff_keywords ?? "",
    is_default: value.is_default ?? false,
    is_active: value.is_active ?? true,
  });
  const [error, setError] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const body = JSON.stringify({ ...form, temperature: Number(form.temperature) });
      await api(value.id ? `/ai-agents/${value.id}` : "/ai-agents", { method: value.id ? "PUT" : "POST", body });
      onSaved();
    } catch {
      setError(true);
    }
  };

  return (
    <Modal title={value.id ? (value.name ?? "") : t.agentsPage.newAgent} onClose={onClose} wide>
      <form onSubmit={submit} className="grid gap-4 md:grid-cols-2">
        <Field label={t.agentsPage.name}>{(id) => <Input id={id} value={form.name} onChange={set("name")} required maxLength={100} autoFocus placeholder="Aïcha — Sales" />}</Field>
        <Field label={t.agentsPage.description}>{(id) => <Input id={id} value={form.description} onChange={set("description")} maxLength={255} />}</Field>
        <div className="md:col-span-2">
          <Field label={t.agentsPage.prompt} hint={t.agentsPage.promptHint}>
            {(id) => <Textarea id={id} rows={7} value={form.system_prompt} onChange={set("system_prompt")} required maxLength={8000} />}
          </Field>
        </div>
        <Field label={t.agentsPage.keywords} hint={t.agentsPage.keywordsHint}>
          {(id) => <Input id={id} value={form.handoff_keywords} onChange={set("handoff_keywords")} maxLength={255} placeholder="human, agent, manager" />}
        </Field>
        <Field label={t.agentsPage.temperature} hint={t.agentsPage.temperatureHint}>
          {(id) => <Input id={id} type="number" min={0} max={1} step={0.1} value={form.temperature} onChange={set("temperature")} />}
        </Field>
        <Field label={t.agentsPage.model} hint={t.agentsPage.modelHint}>
          {(id) => <Input id={id} value={form.model} onChange={set("model")} maxLength={80} placeholder="gemini-3.1-flash-lite" />}
        </Field>
        <div className="space-y-3 pt-1">
          <Check label={t.agentsPage.useKnowledge} hint={t.agentsPage.useKnowledgeHint} checked={form.use_knowledge} onChange={(v) => setForm({ ...form, use_knowledge: v })} />
          <Check label={t.agentsPage.useCatalog} hint={t.agentsPage.useCatalogHint} checked={form.use_catalog} onChange={(v) => setForm({ ...form, use_catalog: v })} />
          <Check label={t.agentsPage.isDefault} checked={form.is_default} onChange={(v) => setForm({ ...form, is_default: v, is_active: v || form.is_active })} />
          <Check label={t.agentsPage.isActive} checked={form.is_active} disabled={form.is_default} onChange={(v) => setForm({ ...form, is_active: v })} />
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

type TestAnswer = { reply: string; handoff: boolean; sources: { filename: string; score: number; excerpt: string }[] };

function TestDialog({ agent, onClose, onAnswered }: { agent: AIAgent; onClose: () => void; onAnswered: () => void }) {
  const { t } = usePreferences();
  const [message, setMessage] = useState("");
  const [answer, setAnswer] = useState<TestAnswer | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ask = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      setAnswer(await api<TestAnswer>(`/ai-agents/${agent.id}/test`, { method: "POST", body: JSON.stringify({ message }) }));
      onAnswered();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 402 ? t.billing.noCredits : t.dashboard.assistantError);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={format(t.agentsPage.testTitle, { name: agent.name })} onClose={onClose} wide>
      <form onSubmit={ask} className="space-y-3">
        <Textarea rows={3} value={message} onChange={(e) => setMessage(e.target.value)} placeholder={t.agentsPage.testPlaceholder} aria-label={t.agentsPage.testPlaceholder} required maxLength={2000} autoFocus />
        <div className="flex items-center justify-between gap-3">
          <p className="text-xs text-muted">{format(t.agentsPage.testCost, { cost: 1 })}</p>
          <Button type="submit" disabled={busy || !message.trim()}>
            {busy ? t.com.loading : t.common.send}
          </Button>
        </div>
      </form>
      {error && (
        <div className="mt-3">
          <Notice tone="error">{error}</Notice>
        </div>
      )}
      {answer && (
        <div className="mt-4 space-y-3">
          <div className="rounded-2xl bg-brand-soft px-4 py-3 text-sm">
            <p className="mb-1 flex items-center gap-1 text-xs font-medium text-muted">
              <Bot className="size-3" aria-hidden /> {agent.name}
            </p>
            <p className="whitespace-pre-wrap">{answer.reply}</p>
          </div>
          {answer.handoff && <Notice tone="warning">{t.agentsPage.handoffDetected}</Notice>}
          {answer.sources.length > 0 && (
            <div>
              <p className="mb-2 text-sm font-medium">{t.agentsPage.sources}</p>
              <ul className="space-y-2">
                {answer.sources.map((s, i) => (
                  <li key={i} className="rounded-xl border border-border p-3 text-sm">
                    <p className="flex items-center gap-1.5 font-medium">
                      <FileText className="size-4 text-muted" aria-hidden /> {s.filename} <span className="text-xs font-normal text-muted">{Math.round(s.score * 100)}%</span>
                    </p>
                    <p className="mt-1 line-clamp-3 text-muted">{s.excerpt}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </Modal>
  );
}
