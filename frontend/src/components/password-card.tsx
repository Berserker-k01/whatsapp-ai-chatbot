"use client";

import { useState } from "react";
import { usePreferences } from "@/components/providers";
import { Button, Card, Field, Input, Notice } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

export function PasswordCard() {
  const { t } = usePreferences();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [result, setResult] = useState<{ tone: "success" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setResult(null);
    try {
      await api("/auth/change-password", { method: "POST", body: JSON.stringify({ current_password: current, new_password: next }) });
      setResult({ tone: "success", text: t.biz.passwordChanged });
      setCurrent("");
      setNext("");
    } catch (err) {
      setResult({ tone: "error", text: err instanceof ApiError && err.status === 400 ? t.biz.wrongPassword : t.register.invalid });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title={t.biz.passwordTitle}>
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        <Field label={t.biz.currentPassword}>
          {(id) => <Input id={id} type="password" value={current} onChange={(e) => setCurrent(e.target.value)} required autoComplete="current-password" />}
        </Field>
        <Field label={t.biz.newPassword} hint={t.register.passwordHint}>
          {(id) => <Input id={id} type="password" value={next} onChange={(e) => setNext(e.target.value)} required minLength={8} autoComplete="new-password" />}
        </Field>
        {result && (
          <div className="sm:col-span-2">
            <Notice tone={result.tone}>{result.text}</Notice>
          </div>
        )}
        <div className="sm:col-span-2">
          <Button type="submit" disabled={busy}>
            {busy ? t.common.loading : t.saas.saveChanges}
          </Button>
        </div>
      </form>
    </Card>
  );
}
