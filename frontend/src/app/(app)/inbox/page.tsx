"use client";

import { ArrowLeft, Bot, Brain, Hand, Inbox as InboxIcon, Lock, RotateCcw, Send, User } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Input, Notice, Select, Tabs, Textarea, type BadgeTone } from "@/components/ui";
import { api, qs, type Account, type AIAgent, type ConversationDetail, type ConversationMode, type ConversationRow, type InboxCounts, type Paginated } from "@/lib/api";
import { format } from "@/lib/i18n";

type Filter = "all" | "mine" | "waiting" | "ai" | "human" | "closed";
const MODE_TONE: Record<ConversationMode, BadgeTone> = { ai: "brand", human: "warning", closed: "neutral" };
const LIST_POLL_MS = 10_000;
const THREAD_POLL_MS = 5_000;

const filterQuery = (f: Filter) =>
  ({ all: {}, mine: { assigned: "me" }, waiting: { mode: "human", assigned: "unassigned" }, ai: { mode: "ai" }, human: { mode: "human" }, closed: { mode: "closed" } })[f];

export default function InboxPage() {
  const { t, locale } = usePreferences();
  const [filter, setFilter] = useState<Filter>("all");
  const [search, setSearch] = useState("");
  const [list, setList] = useState<(Paginated<ConversationRow> & { counts: InboxCounts }) | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [team, setTeam] = useState<Account[]>([]);
  const [agents, setAgents] = useState<AIAgent[]>([]);
  const [error, setError] = useState(false);

  const loadList = useCallback(() => {
    api<Paginated<ConversationRow> & { counts: InboxCounts }>(`/conversations${qs({ ...filterQuery(filter), search, limit: 100 })}`)
      .then((l) => {
        setList(l);
        setError(false);
      })
      .catch(() => setError(true));
  }, [filter, search]);

  useEffect(() => {
    const first = setTimeout(loadList, 200);
    const timer = setInterval(loadList, LIST_POLL_MS);
    return () => {
      clearTimeout(first);
      clearInterval(timer);
    };
  }, [loadList]);

  useEffect(() => {
    api<Account[]>("/team").then(setTeam).catch(() => undefined);
    api<AIAgent[]>("/ai-agents").then(setAgents).catch(() => undefined);
  }, []);

  const time = (iso: string | null) => {
    if (!iso) return "";
    const d = new Date(iso);
    const sameDay = d.toDateString() === new Date().toDateString();
    return new Intl.DateTimeFormat(locale, sameDay ? { hour: "2-digit", minute: "2-digit" } : { day: "numeric", month: "short" }).format(d);
  };

  const counts = list?.counts;
  return (
    <div className="mx-auto flex h-[calc(100vh-7rem)] max-w-7xl overflow-hidden rounded-2xl border border-border bg-surface">
      {/* Conversation list */}
      <aside className={`flex w-full flex-col border-r border-border lg:w-96 ${selected ? "hidden lg:flex" : "flex"}`}>
        <div className="space-y-3 border-b border-border p-3">
          <h1 className="text-lg font-semibold">{t.inbox.title}</h1>
          <Tabs<Filter>
            value={filter}
            onChange={setFilter}
            options={[
              { value: "all", label: t.inboxPage.all, count: counts?.all },
              { value: "mine", label: t.inboxPage.mine, count: counts?.mine },
              { value: "waiting", label: t.inboxPage.waiting, count: counts?.unassigned_human },
              { value: "ai", label: t.inboxPage.ai, count: counts?.ai },
              { value: "human", label: t.inboxPage.human, count: counts?.human },
              { value: "closed", label: t.inboxPage.closed, count: counts?.closed },
            ]}
          />
          <Input placeholder={t.inboxPage.searchPlaceholder} value={search} onChange={(e) => setSearch(e.target.value)} aria-label={t.inboxPage.searchPlaceholder} />
        </div>
        <ul className="flex-1 overflow-y-auto">
          {error && <li className="p-4 text-sm text-critical">{t.common.error}</li>}
          {list && list.items.length === 0 && <li className="p-6 text-sm text-muted">{t.inbox.empty}</li>}
          {list?.items.map((c) => (
            <li key={c.id}>
              <button
                type="button"
                onClick={() => setSelected(c.id)}
                className={`flex w-full gap-3 border-b border-border px-3 py-3 text-left hover:bg-background ${selected === c.id ? "bg-brand-soft/60" : ""}`}
              >
                <Avatar name={c.user_name} />
                <span className="min-w-0 flex-1">
                  <span className="flex items-center justify-between gap-2">
                    <span className="truncate font-medium">{c.user_name ?? `+${c.user_phone_number}`}</span>
                    <span className="shrink-0 text-xs text-muted">{time(c.last_message_at ?? c.updated_at)}</span>
                  </span>
                  <span className="mt-0.5 block truncate text-sm text-muted">
                    {c.last_message_role === "assistant" && "↪ "}
                    {c.last_message ?? "—"}
                  </span>
                  <span className="mt-1 flex items-center gap-1.5">
                    <Badge tone={MODE_TONE[c.mode]}>{t.inboxPage[c.mode]}</Badge>
                    {c.assigned_name && <span className="truncate text-xs text-muted">{c.assigned_name}</span>}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </aside>

      {/* Thread */}
      <section className={`min-w-0 flex-1 flex-col ${selected ? "flex" : "hidden lg:flex"}`}>
        {selected ? (
          <Thread key={selected} id={selected} team={team} agents={agents} onBack={() => setSelected(null)} onChanged={loadList} />
        ) : (
          <div className="grid flex-1 place-items-center p-6 text-center text-sm text-muted">
            <div>
              <InboxIcon className="mx-auto mb-2 size-8" aria-hidden />
              {t.inboxPage.select}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

function Avatar({ name }: { name: string | null }) {
  return (
    <span className="grid size-10 shrink-0 place-items-center rounded-full bg-brand-soft text-sm font-semibold text-brand-strong">
      {name ? name.slice(0, 2).toUpperCase() : <User className="size-4" aria-hidden />}
    </span>
  );
}

function Thread({ id, team, agents, onBack, onChanged }: { id: string; team: Account[]; agents: AIAgent[]; onBack: () => void; onChanged: () => void }) {
  const { t, locale } = usePreferences();
  const { account } = useSession();
  const [conv, setConv] = useState<ConversationDetail | null>(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showSummary, setShowSummary] = useState(false);
  const bottom = useRef<HTMLDivElement>(null);

  const load = useCallback(() => api<ConversationDetail>(`/conversations/${id}`).then(setConv), [id]);

  useEffect(() => {
    load().catch(() => setError(t.common.error));
    const timer = setInterval(() => load().catch(() => undefined), THREAD_POLL_MS);
    return () => clearInterval(timer);
  }, [load, t.common.error]);

  const count = conv?.messages.length ?? 0;
  useEffect(() => {
    bottom.current?.scrollIntoView({ block: "end" });
  }, [count]);

  const patch = async (body: Partial<Pick<ConversationDetail, "mode" | "assigned_account_id" | "ai_agent_id">>) => {
    setError(null);
    try {
      await api(`/conversations/${id}`, { method: "PATCH", body: JSON.stringify(body) });
      await load();
      onChanged();
    } catch {
      setError(t.common.error);
    }
  };

  const send = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!text.trim()) return;
    setSending(true);
    setError(null);
    try {
      await api(`/conversations/${id}/reply`, { method: "POST", body: JSON.stringify({ text }) });
      setText("");
      await load();
      onChanged();
    } catch {
      setError(t.inboxPage.sendFailed);
    } finally {
      setSending(false);
    }
  };

  if (!conv) return <p className="p-6 text-sm text-muted">{error ?? t.common.loading}</p>;

  const names = Object.fromEntries(team.map((m) => [m.id, m.full_name]));
  const time = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "short" }).format(new Date(iso));
  const modeLabel = { ai: t.inboxPage.modeAi, human: t.inboxPage.modeHuman, closed: t.inboxPage.modeClosed }[conv.mode];

  return (
    <>
      <header className="flex flex-wrap items-center gap-3 border-b border-border p-3">
        <button type="button" onClick={onBack} aria-label={t.inboxPage.back} className="grid size-8 place-items-center rounded-lg hover:bg-background lg:hidden">
          <ArrowLeft className="size-4" aria-hidden />
        </button>
        <Avatar name={conv.user_name} />
        <div className="min-w-0 flex-1">
          <p className="truncate font-semibold">{conv.user_name ?? `+${conv.user_phone_number}`}</p>
          <p className="flex items-center gap-2 text-xs text-muted">
            <span className="tabular-nums">+{conv.user_phone_number}</span>
            <Badge tone={MODE_TONE[conv.mode]}>{modeLabel}</Badge>
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {conv.mode === "ai" && (
            <Button size="sm" variant="secondary" onClick={() => patch({ mode: "human", assigned_account_id: account.role === "super_admin" ? undefined : account.id })}>
              <Hand className="size-4" aria-hidden /> {t.inboxPage.takeOver}
            </Button>
          )}
          {conv.mode === "human" && (
            <Button size="sm" variant="secondary" onClick={() => patch({ mode: "ai" })}>
              <Bot className="size-4" aria-hidden /> {t.inboxPage.giveBack}
            </Button>
          )}
          {conv.mode !== "closed" ? (
            <Button size="sm" variant="ghost" onClick={() => patch({ mode: "closed" })}>
              <Lock className="size-4" aria-hidden /> {t.inboxPage.closeConv}
            </Button>
          ) : (
            <Button size="sm" variant="secondary" onClick={() => patch({ mode: "ai" })}>
              <RotateCcw className="size-4" aria-hidden /> {t.inboxPage.reopen}
            </Button>
          )}
        </div>
      </header>

      <div className="flex flex-wrap gap-3 border-b border-border bg-background/60 px-3 py-2 text-sm">
        <label className="flex items-center gap-2">
          <span className="text-muted">{t.inboxPage.assignTo}</span>
          <Select className="h-8 w-44" value={conv.assigned_account_id ?? ""} onChange={(e) => patch({ assigned_account_id: e.target.value || null })}>
            <option value="">{t.inboxPage.unassigned}</option>
            {team
              .filter((m) => m.is_active)
              .map((m) => (
                <option key={m.id} value={m.id}>
                  {m.full_name}
                </option>
              ))}
          </Select>
        </label>
        {agents.length > 0 && (
          <label className="flex items-center gap-2">
            <span className="text-muted">{t.inboxPage.aiAgent}</span>
            <Select className="h-8 w-44" value={conv.ai_agent_id ?? ""} onChange={(e) => patch({ ai_agent_id: e.target.value || null })}>
              <option value="">{t.inboxPage.defaultAgent}</option>
              {agents
                .filter((a) => a.is_active)
                .map((a) => (
                  <option key={a.id} value={a.id}>
                    {a.name}
                  </option>
                ))}
            </Select>
          </label>
        )}
        {conv.summary && (
          <button type="button" onClick={() => setShowSummary((v) => !v)} className="ml-auto flex items-center gap-1.5 text-brand-strong hover:underline">
            <Brain className="size-4" aria-hidden /> {t.inboxPage.summary}
          </button>
        )}
      </div>
      {showSummary && conv.summary && <p className="whitespace-pre-line border-b border-border bg-brand-soft/40 px-4 py-3 text-sm">{conv.summary}</p>}
      {conv.mode === "human" && conv.handoff_reason && (
        <div className="px-3 pt-3">
          <Notice tone="warning">{format(t.inboxPage.handoff, { reason: conv.handoff_reason })}</Notice>
        </div>
      )}

      <div className="flex-1 space-y-2 overflow-y-auto bg-background/40 p-4">
        {conv.messages.length === 0 && <p className="text-center text-sm text-muted">{t.inboxPage.noMessages}</p>}
        {conv.messages.map((m) => {
          const mine = m.role !== "user";
          const author = m.author_account_id ? (m.author_account_id === account.id ? t.inboxPage.you : (names[m.author_account_id] ?? t.inboxPage.teamMember)) : t.inboxPage.aiLabel;
          return (
            <div key={m.id} className={`flex ${mine ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[78%] rounded-2xl px-3.5 py-2 text-sm shadow-sm ${mine ? (m.author_account_id ? "bg-amber-50" : "bg-brand-soft") : "bg-surface"}`}>
                {mine && (
                  <p className="mb-0.5 flex items-center gap-1 text-[11px] font-medium text-muted">
                    {m.author_account_id ? <User className="size-3" aria-hidden /> : <Bot className="size-3" aria-hidden />} {author}
                  </p>
                )}
                <p className="whitespace-pre-wrap break-words">{m.content}</p>
                <p className="mt-1 text-right text-[11px] text-muted">{time(m.created_at)}</p>
              </div>
            </div>
          );
        })}
        <div ref={bottom} />
      </div>

      <form onSubmit={send} className="border-t border-border p-3">
        {error && (
          <div className="mb-2">
            <Notice tone="error">{error}</Notice>
          </div>
        )}
        <div className="flex items-end gap-2">
          <Textarea
            rows={2}
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                e.currentTarget.form?.requestSubmit();
              }
            }}
            placeholder={t.inboxPage.replyPlaceholder}
            aria-label={t.inboxPage.replyPlaceholder}
            maxLength={4096}
          />
          <Button type="submit" disabled={sending || !text.trim()} aria-label={t.common.send}>
            <Send className="size-4" aria-hidden />
          </Button>
        </div>
        <p className="mt-1.5 text-xs text-muted">
          {conv.mode === "ai" ? t.inboxPage.replyHint : ""} {t.inboxPage.window24}
        </p>
      </form>
    </>
  );
}
