"use client";

import { Plus } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { PageHeader } from "@/components/page-header";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Field, Input, Modal, Notice, Select, Table, td } from "@/components/ui";
import { api, ApiError, type Account } from "@/lib/api";
import { format } from "@/lib/i18n";

export default function TeamPage() {
  const { t, locale } = usePreferences();
  const { account: me, canManage } = useSession();
  const [members, setMembers] = useState<Account[] | null>(null);
  const [adding, setAdding] = useState(false);
  const [notice, setNotice] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const load = useCallback(
    () =>
      api<Account[]>("/team")
        .then(setMembers)
        .catch(() => setNotice({ tone: "error", text: t.common.error })),
    [t.common.error],
  );

  useEffect(() => {
    load();
  }, [load]);

  const update = async (m: Account, body: Partial<Pick<Account, "role" | "is_active">>) => {
    try {
      await api(`/team/${m.id}`, { method: "PATCH", body: JSON.stringify(body) });
      load();
    } catch {
      setNotice({ tone: "error", text: t.common.error });
    }
  };

  const remove = async (m: Account) => {
    if (!window.confirm(format(t.team.confirmRemove, { name: m.full_name }))) return;
    try {
      await api(`/team/${m.id}`, { method: "DELETE" });
      load();
    } catch {
      setNotice({ tone: "error", text: t.common.error });
    }
  };

  const date = (iso: string | null) => (iso ? new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso)) : t.saas.never);

  return (
    <div className="mx-auto max-w-6xl space-y-4">
      <PageHeader title={t.team.title} subtitle={t.team.subtitle}>
        {canManage && (
          <Button onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden /> {t.team.add}
          </Button>
        )}
      </PageHeader>
      <p className="text-sm text-muted">{canManage ? t.team.roleHelp : t.team.readOnly}</p>
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}

      <Table head={[t.team.member, t.saas.role, t.saas.status, t.team.lastLogin, ...(canManage ? [t.saas.actions] : [])]}>
        {members?.map((m) => {
          const editable = canManage && m.role !== "owner" && m.id !== me.id;
          return (
            <tr key={m.id}>
              <td className={td}>
                <p className="font-medium">
                  {m.full_name} {m.id === me.id && <span className="text-xs font-normal text-muted">({t.team.you})</span>}
                </p>
                <p className="text-xs text-muted">{m.email}</p>
              </td>
              <td className={td}>
                <Badge tone={m.role === "owner" ? "brand" : "neutral"}>{t.roles[m.role]}</Badge>
              </td>
              <td className={td}>
                <Badge tone={m.is_active ? "good" : "neutral"}>{m.is_active ? t.saas.active : t.saas.disabled}</Badge>
              </td>
              <td className={`${td} whitespace-nowrap text-muted`}>{date(m.last_login_at)}</td>
              {canManage && (
                <td className={td}>
                  {editable && (
                    <div className="flex flex-wrap gap-1.5">
                      <Button size="sm" variant="secondary" onClick={() => update(m, { role: m.role === "admin" ? "agent" : "admin" })}>
                        {m.role === "admin" ? t.team.makeAgent : t.team.makeAdmin}
                      </Button>
                      <Button size="sm" variant="secondary" onClick={() => update(m, { is_active: !m.is_active })}>
                        {m.is_active ? t.team.deactivate : t.team.activate}
                      </Button>
                      <Button size="sm" variant="danger" onClick={() => remove(m)}>
                        {t.team.remove}
                      </Button>
                    </div>
                  )}
                </td>
              )}
            </tr>
          );
        })}
      </Table>

      {adding && (
        <AddMemberDialog
          onClose={() => setAdding(false)}
          onAdded={() => {
            setAdding(false);
            setNotice({ tone: "success", text: t.team.added });
            load();
          }}
        />
      )}
    </div>
  );
}

function AddMemberDialog({ onClose, onAdded }: { onClose: () => void; onAdded: () => void }) {
  const { t } = usePreferences();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "agent" });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [key]: e.target.value });

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await api("/team", { method: "POST", body: JSON.stringify(form) });
      onAdded();
    } catch (err) {
      setError(err instanceof ApiError && err.status === 409 ? t.register.emailTaken : t.register.invalid);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Modal title={t.team.add} onClose={onClose}>
      <form onSubmit={submit} className="space-y-4">
        <Field label={t.saas.name}>{(id) => <Input id={id} value={form.full_name} onChange={set("full_name")} required minLength={2} />}</Field>
        <Field label={t.saas.email}>{(id) => <Input id={id} type="email" value={form.email} onChange={set("email")} required />}</Field>
        <Field label={t.saas.password} hint={t.register.passwordHint}>
          {(id) => <Input id={id} type="text" value={form.password} onChange={set("password")} required minLength={8} autoComplete="off" />}
        </Field>
        <Field label={t.saas.role} hint={t.team.roleHelp}>
          {(id) => (
            <Select id={id} value={form.role} onChange={set("role")}>
              <option value="agent">{t.roles.agent}</option>
              <option value="admin">{t.roles.admin}</option>
            </Select>
          )}
        </Field>
        {error && <Notice tone="error">{error}</Notice>}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>
            {t.saas.cancel}
          </Button>
          <Button type="submit" disabled={busy}>
            {busy ? t.common.loading : t.saas.create}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
