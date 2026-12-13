"use client";

import { AlertTriangle, QrCode, ShieldCheck, Smartphone, Unlink } from "lucide-react";
import { useEffect, useState } from "react";
import { usePreferences } from "@/components/providers";
import { useSession } from "@/components/session";
import { Badge, Button, Check, Notice } from "@/components/ui";
import { api, ApiError, type Business, type QrStatus } from "@/lib/api";
import { format } from "@/lib/i18n";

/** Before linking: the risks, the consent box and the button that shows the first QR code. */
export function QrLinkSetup() {
  const { t } = usePreferences();
  const { refresh } = useSession();
  const [accepted, setAccepted] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const start = async () => {
    setBusy(true);
    setError(null);
    try {
      await api<QrStatus>("/whatsapp/qr/start", { method: "POST", body: JSON.stringify({ accept_risks: true }) });
      await refresh();
    } catch (err) {
      setError(err instanceof ApiError && err.status !== 503 ? err.message : t.wa.qrUnavailable);
    }
    setBusy(false);
  };

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-950">
        <p className="flex items-center gap-2 font-semibold">
          <AlertTriangle className="size-4 shrink-0" aria-hidden />
          {t.wa.qrRisksTitle}
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {t.wa.qrRisks.map((risk) => (
            <li key={risk}>{risk}</li>
          ))}
        </ul>
      </div>
      <Check label={t.wa.qrAccept} checked={accepted} onChange={setAccepted} disabled={busy} />
      <Button variant="secondary" disabled={!accepted || busy} onClick={start}>
        <QrCode className="size-4" aria-hidden />
        {busy ? t.wa.qrStarting : t.wa.qrStart}
      </Button>
      {error && <Notice tone="error">{error}</Notice>}
    </div>
  );
}

/** A number linked (or being linked) by QR code: the code to scan, then the number, its usage and safeguards. */
export function QrLinkPanel({ business }: { business: Business }) {
  const { t, number } = usePreferences();
  const { canManage, refresh } = useSession();
  const [status, setStatus] = useState<QrStatus | null>(null);
  const [failed, setFailed] = useState(false);
  const [busy, setBusy] = useState(false);
  const linked = status?.state === "open";

  // While not linked, poll often: the QR code changes and the scan must be noticed quickly.
  useEffect(() => {
    let alive = true;
    const load = () =>
      api<QrStatus>("/whatsapp/qr")
        .then((s) => {
          if (!alive) return;
          setStatus(s);
          setFailed(false);
        })
        .catch(() => alive && setFailed(true));
    load();
    const timer = window.setInterval(load, linked ? 30000 : 4000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [linked]);

  // Once the phone is linked, the session's business (mode badge, number) is refreshed once.
  useEffect(() => {
    if (linked && business.evo_state !== "open") void refresh();
  }, [linked, business.evo_state, refresh]);

  const unlink = async () => {
    if (!window.confirm(t.wa.qrConfirmDisconnect)) return;
    setBusy(true);
    try {
      await api("/whatsapp/qr/disconnect", { method: "POST" });
      await refresh();
    } catch {
      setFailed(true);
    }
    setBusy(false);
  };

  const phone = status?.number ?? business.evo_number;

  return (
    <div className="space-y-5">
      {failed && <Notice tone="warning">{t.wa.qrUnavailable}</Notice>}

      {linked ? (
        <div className="space-y-5">
          <div className="flex items-start gap-3">
            <span className="grid size-10 shrink-0 place-items-center rounded-full bg-brand-soft text-brand">
              <Smartphone className="size-5" aria-hidden />
            </span>
            <div>
              <p className="font-semibold">{t.wa.qrLinkedTitle}</p>
              <p className="text-sm text-muted">{format(t.wa.qrLinkedDesc, { number: phone ? `+${phone}` : "—" })}</p>
            </div>
          </div>
          {status?.usage && (
            <div className="grid gap-4 sm:grid-cols-2">
              <Usage label={t.wa.qrToday} used={status.usage.sent_24h} limit={status.usage.daily_limit} number={number} />
              <Usage label={t.wa.qrHour} used={status.usage.sent_1h} limit={status.usage.hourly_limit} number={number} />
              {status.usage.warmup && (
                <div className="sm:col-span-2">
                  <Badge tone="neutral">{t.wa.qrWarmup}</Badge>
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-[auto_1fr] md:items-start">
          <div className="grid size-56 place-items-center rounded-lg border border-border bg-white p-2">
            {status?.qr ? (
              // A data: URL sent by the API; next/image adds nothing here.
              // eslint-disable-next-line @next/next/no-img-element
              <img src={status.qr} alt={t.wa.qrScanTitle} className="size-full" />
            ) : (
              <QrCode className="size-10 animate-pulse text-muted" aria-hidden />
            )}
          </div>
          <div className="space-y-3">
            {(status?.state === "logged_out" || business.evo_state === "logged_out") && <Notice tone="warning">{t.wa.qrLoggedOut}</Notice>}
            {status?.state === "close" && <Notice tone="warning">{t.wa.qrClosed}</Notice>}
            <p className="font-semibold">{t.wa.qrScanTitle}</p>
            <ol className="list-decimal space-y-1 pl-5 text-sm">
              {t.wa.qrSteps.map((step) => (
                <li key={step}>{step}</li>
              ))}
            </ol>
            {status?.pairing_code && <p className="text-sm">{format(t.wa.qrPairing, { code: status.pairing_code })}</p>}
            <p className="text-xs text-muted">{t.wa.qrRefreshes}</p>
          </div>
        </div>
      )}

      <div className="rounded-lg border border-border p-4">
        <p className="flex items-center gap-2 text-sm font-semibold">
          <ShieldCheck className="size-4 text-brand" aria-hidden />
          {t.wa.qrGuardsTitle}
        </p>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-muted">
          {t.wa.qrGuards.map((guard) => (
            <li key={guard}>{format(guard, { hours: status?.contact_window_hours ?? 72 })}</li>
          ))}
        </ul>
      </div>

      {canManage && (
        <Button variant="secondary" disabled={busy} onClick={unlink}>
          <Unlink className="size-4" aria-hidden />
          {t.wa.qrDisconnect}
        </Button>
      )}
    </div>
  );
}

function Usage({ label, used, limit, number }: { label: string; used: number; limit: number; number: (n: number) => string }) {
  const share = limit > 0 ? Math.min(1, used / limit) : 0;
  return (
    <div>
      <div className="flex items-baseline justify-between gap-2 text-sm">
        <span className="text-muted">{label}</span>
        <span className="font-medium tabular-nums">
          {number(used)} / {number(limit)}
        </span>
      </div>
      <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-background" role="progressbar" aria-valuenow={used} aria-valuemin={0} aria-valuemax={limit} aria-label={label}>
        <div className={`h-full rounded-full ${share >= 0.9 ? "bg-critical" : "bg-brand"}`} style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  );
}
