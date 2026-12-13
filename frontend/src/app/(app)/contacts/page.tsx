"use client";

import { Contact as ContactIcon, Pencil, Plus, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Check, DialogButtons, EmptyState, Field, Input, Modal, Notice, Pager, Select, Table, Textarea, td } from "@/components/ui";
import { api, ApiError, qs, upload, type Contact, type Paginated } from "@/lib/api";
import { format } from "@/lib/i18n";

const PAGE = 50;

export default function ContactsPage() {
  const { t, locale, number } = usePreferences();
  const { canManage } = useSession();
  const [search, setSearch] = useState("");
  const [tag, setTag] = useState("");
  const [offset, setOffset] = useState(0);
  const [page, setPage] = useState<Paginated<Contact> | null>(null);
  const [tags, setTags] = useState<{ tag: string; count: number }[]>([]);
  const [editing, setEditing] = useState<Partial<Contact> | null>(null);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    api<Paginated<Contact>>(`/users${qs({ search, tag, limit: PAGE, offset })}`)
      .then(setPage)
      .catch(() => setNotice({ tone: "error", text: t.common.error }));
    api<{ tag: string; count: number }[]>("/users/tags").then(setTags);
  }, [search, tag, offset, t.common.error]);

  useEffect(() => {
    const id = setTimeout(load, 200);
    return () => clearTimeout(id);
  }, [load]);

  const importCsv = async (file: File) => {
    setNotice(null);
    try {
      const r = await upload<{ created: number; updated: number; skipped: number; errors: string[] }>("/users/import", file);
      setNotice({ tone: "success", text: format(t.contactsPage.imported, { created: r.created, updated: r.updated, skipped: r.skipped }) + (r.errors.length ? ` ${r.errors.slice(0, 3).join(" · ")}` : "") });
      load();
    } catch {
      setNotice({ tone: "error", text: t.contactsPage.importHint });
    }
  };

  const remove = async (c: Contact) => {
    if (!window.confirm(format(t.com.confirmDelete, { name: c.name ?? `+${c.phone_number}` }))) return;
    await api(`/users/${c.id}`, { method: "DELETE" }).catch(() => setNotice({ tone: "error", text: t.common.error }));
    load();
  };

  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso)) : "—");

  return (
    <div className="mx-auto max-w-7xl space-y-4">
      <PageHeader title={t.contactsPage.title} subtitle={t.modules.contacts}>
        <div className="flex gap-2">
          {canManage && (
            <>
              <input ref={fileRef} type="file" accept=".csv,text/csv" className="hidden" onChange={(e) => e.target.files?.[0] && (importCsv(e.target.files[0]), (e.target.value = ""))} />
              <Button variant="secondary" onClick={() => fileRef.current?.click()} title={t.contactsPage.importHint}>
                <Upload className="size-4" aria-hidden /> {t.contactsPage.import}
              </Button>
            </>
          )}
          <Button onClick={() => setEditing({ marketing_opt_in: true })}>
            <Plus className="size-4" aria-hidden /> {t.contactsPage.newContact}
          </Button>
        </div>
      </PageHeader>

      <div className="flex flex-wrap items-center gap-3">
        <Input className="max-w-xs" placeholder={t.com.search} value={search} onChange={(e) => (setSearch(e.target.value), setOffset(0))} aria-label={t.com.search} />
        <Select className="max-w-52" value={tag} onChange={(e) => (setTag(e.target.value), setOffset(0))} aria-label={t.contactsPage.tags}>
          <option value="">{t.contactsPage.allTags}</option>
          {tags.map((x) => (
            <option key={x.tag} value={x.tag}>
              {x.tag} ({x.count})
            </option>
          ))}
        </Select>
      </div>
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}

      {page && page.total === 0 && !search && !tag ? (
        <EmptyState icon={ContactIcon} title={t.contactsPage.title} text={t.contactsPage.noContacts} />
      ) : (
        <Table head={[t.com.name, t.com.phone, t.contactsPage.tags, t.contactsPage.optInShort, t.contactsPage.conversations, t.contactsPage.lastMessage, t.com.actions]}>
          {page?.items.map((c) => (
            <tr key={c.id}>
              <td className={td}>
                <p className="font-medium">{c.name ?? "—"}</p>
                {c.email && <p className="text-xs text-muted">{c.email}</p>}
              </td>
              <td className={`${td} whitespace-nowrap tabular-nums`}>+{c.phone_number}</td>
              <td className={td}>
                <div className="flex flex-wrap gap-1">
                  {c.tags?.split(",").map((x) => (
                    <Badge key={x} tone="brand">
                      {x}
                    </Badge>
                  ))}
                </div>
              </td>
              <td className={td}>
                <Badge tone={c.marketing_opt_in ? "good" : "neutral"}>{c.marketing_opt_in ? t.contactsPage.optedIn : t.contactsPage.optedOut}</Badge>
              </td>
              <td className={`${td} tabular-nums`}>{number(c.conversation_count)}</td>
              <td className={`${td} whitespace-nowrap text-muted`}>{date(c.last_message_at)}</td>
              <td className={td}>
                <div className="flex gap-1">
                  <Button size="sm" variant="ghost" aria-label={t.com.edit} onClick={() => setEditing(c)}>
                    <Pencil className="size-4" aria-hidden />
                  </Button>
                  {canManage && (
                    <Button size="sm" variant="ghost" aria-label={t.com.delete} onClick={() => remove(c)}>
                      <Trash2 className="size-4 text-critical" aria-hidden />
                    </Button>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </Table>
      )}
      {page && <Pager offset={offset} limit={PAGE} total={page.total} onChange={setOffset} />}

      {editing && <ContactDialog value={editing} onClose={() => setEditing(null)} onSaved={() => (setEditing(null), load())} />}
    </div>
  );
}

function ContactDialog({ value, onClose, onSaved }: { value: Partial<Contact>; onClose: () => void; onSaved: () => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({
    phone_number: value.phone_number ? `+${value.phone_number}` : "",
    name: value.name ?? "",
    email: value.email ?? "",
    tags: value.tags ?? "",
    marketing_opt_in: value.marketing_opt_in ?? true,
    notes: value.notes ?? "",
  });
  const [error, setError] = useState<string | null>(null);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const { phone_number, ...rest } = form;
    try {
      // The number identifies the WhatsApp contact: it is set once, at creation.
      if (value.id) await api(`/users/${value.id}`, { method: "PATCH", body: JSON.stringify(rest) });
      else await api("/users", { method: "POST", body: JSON.stringify({ ...rest, phone_number }) });
      onSaved();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t.contactsPage.exists : err instanceof ApiError && err.status === 422 && !value.id ? t.contactsPage.invalidPhone : t.com.error);
    }
  };

  return (
    <Modal title={value.id ? (value.name ?? `+${value.phone_number}`) : t.contactsPage.newContact} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t.com.phone} hint={value.id ? undefined : t.contactsPage.phoneHint}>
          {(id) => <Input id={id} type="tel" value={form.phone_number} onChange={set("phone_number")} required disabled={!!value.id} autoFocus={!value.id} />}
        </Field>
        <Field label={t.com.name}>{(id) => <Input id={id} value={form.name} onChange={set("name")} maxLength={150} />}</Field>
        <Field label={t.com.email}>{(id) => <Input id={id} type="email" value={form.email} onChange={set("email")} maxLength={255} />}</Field>
        <Field label={t.contactsPage.tags} hint={t.contactsPage.tagsHint}>
          {(id) => <Input id={id} value={form.tags} onChange={set("tags")} maxLength={255} />}
        </Field>
        <Check label={t.contactsPage.optIn} checked={form.marketing_opt_in} onChange={(v) => setForm({ ...form, marketing_opt_in: v })} />
        <Field label={t.com.notes}>{(id) => <Textarea id={id} rows={2} value={form.notes} onChange={set("notes")} maxLength={2000} />}</Field>
        {error && <Notice tone="error">{error}</Notice>}
        <DialogButtons onClose={onClose} />
      </form>
    </Modal>
  );
}
