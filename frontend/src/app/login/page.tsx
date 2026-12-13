"use client";

import { ArrowRight, Eye, EyeOff, Loader2, Lock, Mail } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import { AuthShell } from "@/components/auth-shell";
import { usePreferences } from "@/components/providers";
import { api, ApiError, tokenStore } from "@/lib/api";

const fieldClass =
  "h-12 w-full rounded-xl border border-[#e2d9ca] bg-white pl-11 text-[15px] text-foreground shadow-[0_1px_0_rgba(28,27,24,0.04)] outline-none transition placeholder:text-[#a39d92] hover:border-[#cfc4b2] focus:border-brand focus:ring-4 focus:ring-brand/15 aria-invalid:border-critical aria-invalid:ring-critical/10";

export default function LoginPage() {
  const router = useRouter();
  const { t } = usePreferences();
  const emailId = useId();
  const passwordId = useId();
  const errorId = useId();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [visible, setVisible] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const res = await api<{ access_token: string }>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });
      tokenStore.clear();
      tokenStore.set(res.access_token);
      router.replace("/dashboard");
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      setError(status === 0 ? t.login.network : status === 403 ? t.register.suspended : t.login.invalid);
      setBusy(false);
    }
  };

  const onKey = (e: React.KeyboardEvent<HTMLInputElement>) => setCapsLock(e.getModifierState("CapsLock"));

  return (
    <AuthShell>
      <form onSubmit={submit} aria-describedby={error ? errorId : undefined}>
        <h1 className="font-[family-name:var(--font-serif)] text-4xl leading-tight tracking-tight text-[#1c1b18]">{t.auth.welcomeBack}</h1>
        <p className="mt-2 text-[15px] text-muted">{t.login.subtitle}</p>

        <div className="mt-8 space-y-5">
          <div>
            <label htmlFor={emailId} className="mb-1.5 block text-sm font-medium">
              {t.saas.email}
            </label>
            <div className="relative">
              <Mail className="pointer-events-none absolute left-4 top-1/2 size-[18px] -translate-y-1/2 text-[#8a857b]" aria-hidden />
              <input
                id={emailId}
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
                autoFocus
                required
                aria-invalid={error ? true : undefined}
                className={`${fieldClass} pr-4`}
              />
            </div>
          </div>

          <div>
            <label htmlFor={passwordId} className="mb-1.5 block text-sm font-medium">
              {t.login.password}
            </label>
            <div className="relative">
              <Lock className="pointer-events-none absolute left-4 top-1/2 size-[18px] -translate-y-1/2 text-[#8a857b]" aria-hidden />
              <input
                id={passwordId}
                type={visible ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                onKeyDown={onKey}
                onKeyUp={onKey}
                onBlur={() => setCapsLock(false)}
                autoComplete="current-password"
                required
                aria-invalid={error ? true : undefined}
                className={`${fieldClass} pr-12`}
              />
              <button
                type="button"
                onClick={() => setVisible((v) => !v)}
                aria-label={visible ? t.auth.hidePassword : t.auth.showPassword}
                aria-pressed={visible}
                className="absolute right-2 top-1/2 grid size-9 -translate-y-1/2 place-items-center rounded-lg text-[#8a857b] transition hover:bg-[#f3eee6] hover:text-foreground focus-visible:outline-2 focus-visible:outline-brand"
              >
                {visible ? <EyeOff className="size-[18px]" aria-hidden /> : <Eye className="size-[18px]" aria-hidden />}
              </button>
            </div>
            {capsLock && <p className="mt-1.5 text-xs font-medium text-[#9a6a12]">{t.auth.capsLock}</p>}
          </div>

          <div aria-live="polite">
            {error && (
              <p id={errorId} className="rounded-xl border border-critical/20 bg-critical/5 px-4 py-3 text-sm text-critical">
                {error}
              </p>
            )}
          </div>

          <button
            type="submit"
            disabled={busy}
            className="group inline-flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-[#0f4a37] text-[15px] font-semibold text-white shadow-[0_1px_2px_rgba(11,58,43,0.3)] transition hover:bg-[#0b3a2b] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#0f4a37] disabled:opacity-70"
          >
            {busy ? (
              <>
                <Loader2 className="size-4 animate-spin" aria-hidden />
                {t.common.loading}
              </>
            ) : (
              <>
                {t.login.submit}
                <ArrowRight className="size-4 transition group-hover:translate-x-0.5" aria-hidden />
              </>
            )}
          </button>
        </div>

        <div className="mt-8 flex items-center gap-3 text-xs text-muted" aria-hidden>
          <span className="h-px flex-1 bg-[#e2d9ca]" />
          {t.auth.newHere}
          <span className="h-px flex-1 bg-[#e2d9ca]" />
        </div>
        <Link
          href="/register"
          className="mt-4 inline-flex h-12 w-full items-center justify-center rounded-xl border border-[#e2d9ca] bg-white text-[15px] font-medium transition hover:border-[#cfc4b2] hover:bg-[#f7f3ec] focus-visible:outline-2 focus-visible:outline-brand"
        >
          <span className="sr-only">{t.auth.newHere} </span>
          {t.register.createAccount}
        </Link>
      </form>
    </AuthShell>
  );
}
