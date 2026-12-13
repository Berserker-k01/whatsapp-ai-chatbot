"use client";

import { BookOpen, FileSpreadsheet, FileText, NotebookPen, Search, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Card, DialogButtons, EmptyState, Field, Input, Modal, Notice, Table, Textarea, td, type BadgeTone } from "@/components/ui";
import { api, ApiError, upload, type KnowledgeDocument } from "@/lib/api";
import { format } from "@/lib/i18n";

const STATUS_TONE: Record<KnowledgeDocument["status"], BadgeTone> = { processing: "warning", ready: "good", failed: "critical" };
const ACCEPT = ".pdf,.docx,.xlsx,.xlsm,.csv,.txt,.md";

export default function KnowledgePage() {
  const { t, locale, number } = usePreferences();
  const { canManage } = useSession();
  const [docs, setDocs] = useState<KnowledgeDocument[] | null>(null);
  const [uploading, setUploading] = useState(false);
  const [noting, setNoting] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [dragging, setDragging] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    api<KnowledgeDocument[]>("/knowledge")
      .then(setDocs)
      .catch(() => setNotice({ tone: "error", text: t.common.error }));
  }, [t.common.error]);

  useEffect(() => {
    load();
  }, [load]);

  const send = async (files: FileList | File[]) => {
    setUploading(true);
    setNotice(null);
    for (const file of Array.from(files)) {
      try {
        const doc = await upload<KnowledgeDocument>("/knowledge/upload", file);
        if (doc.status === "failed") setNotice({ tone: "error", text: `${file.name}: ${doc.error ?? t.common.error}` });
      } catch (err) {
        const status = err instanceof ApiError ? err.status : 0;
        const text = status === 415 ? t.kb.unsupported : status === 413 ? t.kb.tooLarge : status === 400 ? t.kb.unreadable : t.common.error;
        setNotice({ tone: "error", text: `${file.name}: ${text}` });
      }
      load();
    }
    setUploading(false);
  };

  const remove = async (d: KnowledgeDocument) => {
    if (!window.confirm(format(t.com.confirmDelete, { name: d.filename }))) return;
    await api(`/knowledge/${d.id}`, { method: "DELETE" }).catch(() => setNotice({ tone: "error", text: t.common.error }));
    load();
  };

  const size = (bytes: number) => (bytes < 1024 * 1024 ? `${number(Math.max(1, Math.round(bytes / 1024)))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`);
  const date = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(iso));
  const icon = (name: string) => (/\.(xlsx|xlsm|csv)$/i.test(name) ? FileSpreadsheet : /\.(pdf|docx|txt|md)$/i.test(name) ? FileText : NotebookPen);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <PageHeader title={t.kb.title} subtitle={t.modules.knowledge}>
        {canManage && (
          <div className="flex gap-2">
            <Button variant="secondary" onClick={() => setNoting(true)}>
              <NotebookPen className="size-4" aria-hidden /> {t.kb.addNote}
            </Button>
            <Button onClick={() => fileRef.current?.click()} disabled={uploading}>
              <Upload className="size-4" aria-hidden /> {uploading ? t.kb.uploading : t.kb.upload}
            </Button>
          </div>
        )}
      </PageHeader>
      <input ref={fileRef} type="file" accept={ACCEPT} multiple className="hidden" onChange={(e) => e.target.files && (send(e.target.files), (e.target.value = ""))} />

      {canManage && (
        <div
          onDragOver={(e) => (e.preventDefault(), setDragging(true))}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            if (e.dataTransfer.files.length) send(e.dataTransfer.files);
          }}
          className={`rounded-2xl border-2 border-dashed px-6 py-6 text-center text-sm transition-colors ${dragging ? "border-brand bg-brand-soft" : "border-border bg-surface"}`}
        >
          <Upload className="mx-auto mb-2 size-6 text-muted" aria-hidden />
          <p className="font-medium">{uploading ? t.kb.uploading : t.kb.upload}</p>
          <p className="mt-1 text-muted">{t.kb.uploadHint}</p>
        </div>
      )}
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}

      {docs?.length === 0 ? (
        <EmptyState icon={BookOpen} title={t.kb.empty} text={t.kb.emptyText} />
      ) : (
        <Table head={[t.kb.document, t.com.status, t.kb.size, t.com.date, ...(canManage ? [t.com.actions] : [])]}>
          {docs?.map((d) => {
            const Icon = icon(d.filename);
            return (
              <tr key={d.id}>
                <td className={td}>
                  <p className="flex items-center gap-2 font-medium">
                    <Icon className="size-4 shrink-0 text-muted" aria-hidden /> {d.filename}
                  </p>
                  {d.status === "ready" && <p className="text-xs text-muted">{format(t.kb.passages, { count: number(d.chunk_count) })}</p>}
                  {d.error && <p className="text-xs text-critical">{d.error}</p>}
                </td>
                <td className={td}>
                  <Badge tone={STATUS_TONE[d.status]}>{t.kb.status[d.status]}</Badge>
                </td>
                <td className={`${td} tabular-nums text-muted`}>{size(d.size_bytes)}</td>
                <td className={`${td} whitespace-nowrap text-muted`}>{date(d.created_at)}</td>
                {canManage && (
                  <td className={td}>
                    <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => remove(d)}>
                      <Trash2 className="size-4 text-critical" aria-hidden />
                    </Button>
                  </td>
                )}
              </tr>
            );
          })}
        </Table>
      )}

      {docs && docs.some((d) => d.status === "ready") && <SearchTester />}
      {noting && <NoteDialog onClose={() => setNoting(false)} onSaved={() => (setNoting(false), load())} />}
    </div>
  );
}

function SearchTester() {
  const { t } = usePreferences();
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<{ filename: string; score: number; content: string }[] | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      setResults(await api(`/knowledge/search`, { method: "POST", body: JSON.stringify({ query }) }));
    } catch {
      setResults([]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title={t.kb.testTitle} description={t.kb.testHint}>
      <form onSubmit={run} className="flex gap-2">
        <Input value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t.kb.testPlaceholder} aria-label={t.kb.testTitle} required maxLength={2000} />
        <Button type="submit" disabled={busy}>
          <Search className="size-4" aria-hidden /> {busy ? t.com.loading : t.common.search.replace("…", "")}
        </Button>
      </form>
      {results && results.length === 0 && <p className="mt-3 text-sm text-muted">{t.kb.noResults}</p>}
      <ul className="mt-3 space-y-2">
        {results?.map((r, i) => (
          <li key={i} className="rounded-xl border border-border p-3 text-sm">
            <div className="flex items-center justify-between gap-3">
              <p className="font-medium">{r.filename}</p>
              <span className="flex items-center gap-2 text-xs text-muted">
                {t.kb.relevance}
                <span className="h-1.5 w-20 overflow-hidden rounded-full bg-background">
                  <span className="block h-full rounded-full bg-series-1" style={{ width: `${Math.round(r.score * 100)}%` }} />
                </span>
                <span className="tabular-nums">{Math.round(r.score * 100)}%</span>
              </span>
            </div>
            <p className="mt-1.5 line-clamp-4 whitespace-pre-line text-muted">{r.content}</p>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function NoteDialog({ onClose, onSaved }: { onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await api("/knowledge/text", { method: "POST", body: JSON.stringify({ title, content }) });
      onSaved();
    } catch {
      setError(true);
      setBusy(false);
    }
  };

  return (
    <Modal title={t.kb.addNote} onClose={onClose} wide>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t.kb.noteTitle}>{(id) => <Input id={id} value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} autoFocus />}</Field>
        <Field label={t.kb.noteContent}>{(id) => <Textarea id={id} rows={10} value={content} onChange={(e) => setContent(e.target.value)} required maxLength={200000} />}</Field>
        {error && <Notice tone="error">{t.common.error}</Notice>}
        <DialogButtons onClose={onClose} busy={busy} />
      </form>
    </Modal>
  );
}
