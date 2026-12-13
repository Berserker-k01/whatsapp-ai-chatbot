"use client";

import { Bot, Send, Sparkles } from "lucide-react";
import { Fragment, useEffect, useRef, useState } from "react";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { api, ApiError, type ChatTurn } from "@/lib/api";

/** Renders the small subset of markdown Gemini uses: **bold** and "- " / "* " bullet lines. */
function RichText({ text }: { text: string }) {
  const inline = (line: string) =>
    line.split(/(\*\*[^*]+\*\*)/g).map((part, i) =>
      part.startsWith("**") && part.endsWith("**") ? <strong key={i}>{part.slice(2, -2)}</strong> : <Fragment key={i}>{part}</Fragment>,
    );
  return (
    <div className="space-y-1">
      {text.split("\n").map((line, i) => {
        const bullet = line.match(/^\s*[-*]\s+(.*)$/);
        if (bullet) return <p key={i} className="flex gap-1.5"><span aria-hidden>•</span><span>{inline(bullet[1])}</span></p>;
        return line.trim() ? <p key={i}>{inline(line)}</p> : null;
      })}
    </div>
  );
}

export function AssistantPanel() {
  const { t, locale, currency } = usePreferences();
  const { refresh } = useSession();
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [turns, busy]);

  const ask = async (question: string) => {
    const text = question.trim();
    if (!text || busy) return;
    const next: ChatTurn[] = [...turns, { role: "user", content: text }];
    setTurns(next);
    setDraft("");
    setBusy(true);
    setFailed(null);
    try {
      const res = await api<{ reply: string }>("/assistant/chat", {
        method: "POST",
        body: JSON.stringify({ messages: next.slice(-20), language: locale, currency }),
      });
      setTurns([...next, { role: "assistant", content: res.reply }]);
      refresh(); // each answer uses credits
    } catch (err) {
      setFailed(err instanceof ApiError && err.status === 402 ? t.billing.noCredits : t.dashboard.assistantError);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="flex h-[560px] flex-col overflow-hidden rounded-2xl border border-border bg-surface">
      <header className="flex items-center gap-3 border-b border-border px-5 py-3">
        <span className="grid size-9 place-items-center rounded-xl bg-brand text-white">
          <Bot className="size-5" aria-hidden />
        </span>
        <div>
          <h2 className="font-semibold">{t.dashboard.assistantTitle}</h2>
          <p className="text-xs text-muted">{t.dashboard.assistantSubtitle}</p>
        </div>
      </header>

      <div className="flex-1 space-y-3 overflow-y-auto bg-chat-bg/40 px-5 py-4 text-sm" aria-live="polite">
        <div className="max-w-[85%] rounded-2xl rounded-tl-sm border border-border bg-surface px-3.5 py-2.5">
          {t.dashboard.assistantWelcome}
        </div>
        {turns.map((turn, i) =>
          turn.role === "user" ? (
            <div key={i} className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-tr-sm bg-brand px-3.5 py-2.5 text-white">
              {turn.content}
            </div>
          ) : (
            <div key={i} className="max-w-[85%] rounded-2xl rounded-tl-sm border border-border bg-surface px-3.5 py-2.5">
              <RichText text={turn.content} />
            </div>
          ),
        )}
        {busy && (
          <div className="flex w-fit gap-1 rounded-2xl border border-border bg-surface px-3.5 py-3" aria-label={t.common.loading}>
            {[0, 150, 300].map((d) => (
              <span key={d} className="size-1.5 animate-bounce rounded-full bg-muted" style={{ animationDelay: `${d}ms` }} />
            ))}
          </div>
        )}
        {failed && <p className="rounded-lg bg-critical/10 px-3 py-2 text-critical">{failed}</p>}
        <div ref={endRef} />
      </div>

      {turns.length === 0 && (
        <div className="flex flex-wrap gap-2 border-t border-border px-5 pt-3">
          {t.dashboard.suggestions.map((s) => (
            <button key={s} type="button" onClick={() => ask(s)} className="flex items-center gap-1.5 rounded-full border border-border px-3 py-1 text-xs hover:bg-background">
              <Sparkles className="size-3 text-brand" aria-hidden />
              {s}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          ask(draft);
        }}
        className="flex items-center gap-2 px-5 py-3"
      >
        <input
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder={t.dashboard.assistantPlaceholder}
          className="h-10 flex-1 rounded-full border border-border bg-background px-4 text-sm outline-none focus:border-brand"
        />
        <button type="submit" disabled={busy || !draft.trim()} aria-label={t.common.send} className="grid size-10 place-items-center rounded-full bg-brand text-white disabled:opacity-50">
          <Send className="size-4" aria-hidden />
        </button>
      </form>
    </section>
  );
}
