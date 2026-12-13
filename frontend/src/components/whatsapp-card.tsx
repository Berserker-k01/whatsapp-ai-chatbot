"use client";

import { Check as CheckIcon, Copy, Download, ExternalLink, Link2, Phone, QrCode, Users } from "lucide-react";
import QRCode from "qrcode";
import { useEffect, useState } from "react";
import { usePreferences } from "@/components/providers";
import { QrNumberAdvice } from "@/components/qr-advice";
import { QrLinkPanel, QrLinkSetup } from "@/components/qr-link";
import { useSession } from "@/components/session";
import { Badge, Button, Card, Check, Field, Input, Meta, Notice } from "@/components/ui";
import { api, API_URL, ApiError, type Business, type WhatsAppConnectConfig } from "@/lib/api";
import { runEmbeddedSignup } from "@/lib/embedded-signup";
import { format } from "@/lib/i18n";

/** wa.me/221…?text=Bonjour Café #CODE, readable; the encoded link is what gets copied and opened. */
export function readableLink(link: string): string {
  try {
    return decodeURIComponent(link);
  } catch {
    return link;
  }
}

type Result = { tone: "success" | "error" | "info" | "warning"; text: string } | null;

/**
 * WhatsApp connection of the business.
 * - Shared: customers reach it through the Wasell number with its code (link + QR code to share).
 * - Dedicated: its own number, connected in one click with Meta's Embedded Signup (or manually).
 * - QR: its own WhatsApp linked by QR code through Evolution API (unofficial, opt-in, with safeguards).
 */
export function WhatsAppCard({ business }: { business: Business }) {
  const { t } = usePreferences();
  const { canManage, refresh } = useSession();
  const [config, setConfig] = useState<WhatsAppConnectConfig | null>(null);
  const [result, setResult] = useState<Result>(null);
  const [busy, setBusy] = useState(false);
  const [coexistence, setCoexistence] = useState(false);
  const shared = business.whatsapp_mode === "shared";
  const qr = business.whatsapp_mode === "qr";

  useEffect(() => {
    api<WhatsAppConnectConfig>("/whatsapp/connect/config")
      .then(setConfig)
      .catch(() => setConfig(null));
  }, []);

  const connect = async () => {
    if (!config) return;
    setResult(null);
    setBusy(true);
    try {
      const signup = await runEmbeddedSignup(config, coexistence);
      if (signup === "cancelled") {
        setResult({ tone: "info", text: t.wa.connectCancelled });
      } else if (!signup.phone_number_id || !signup.waba_id) {
        setResult({ tone: "error", text: t.wa.connectNoNumber });
      } else {
        const res = await api<{ business: Business; warnings: string[] }>("/whatsapp/connect", {
          method: "POST",
          body: JSON.stringify({ ...signup, coexistence }),
        });
        setResult(
          res.warnings.length
            ? { tone: "warning", text: format(t.wa.connectWarning, { warning: res.warnings[0] }) }
            : { tone: "success", text: t.wa.connected },
        );
        await refresh();
      }
    } catch (err) {
      if (err instanceof ApiError) setResult({ tone: "error", text: format(t.wa.connectFailed, { error: err.message }) });
      else setResult({ tone: "error", text: t.wa.sdkFailed });
    }
    setBusy(false);
  };

  const disconnect = async () => {
    if (!window.confirm(t.wa.confirmDisconnect)) return;
    setBusy(true);
    setResult(null);
    try {
      await api("/whatsapp/disconnect", { method: "POST" });
      await refresh();
    } catch {
      setResult({ tone: "error", text: t.common.error });
    }
    setBusy(false);
  };

  return (
    <Card
      title={t.biz.whatsappTitle}
      description={canManage ? t.wa.desc : t.biz.readOnly}
      actions={
        <Badge tone={shared ? "neutral" : "good"}>
          {shared ? <Users className="mr-1 size-3" aria-hidden /> : qr ? <QrCode className="mr-1 size-3" aria-hidden /> : <Phone className="mr-1 size-3" aria-hidden />}
          {shared ? t.wa.modeShared : qr ? t.wa.modeQr : t.wa.modeDedicated}
        </Badge>
      }
    >
      <div className="space-y-5">
        {shared ? (
          <SharedNumber business={business} config={config} />
        ) : qr ? (
          <QrLinkPanel business={business} />
        ) : (
          <div className="space-y-4">
            <dl className="grid gap-4 sm:grid-cols-2">
              <Meta label={t.wa.number}>{business.whatsapp_display_number ?? "—"}</Meta>
              <Meta label={t.wa.verifiedName}>{business.whatsapp_verified_name ?? "—"}</Meta>
              <Meta label={t.biz.phoneNumberId}>
                <span className="font-mono text-xs">{business.whatsapp_phone_number_id}</span>
              </Meta>
              <Meta label={t.biz.wabaId}>
                <span className="font-mono text-xs">{business.whatsapp_business_account_id ?? "—"}</span>
              </Meta>
            </dl>
            {canManage && (
              <Button variant="secondary" disabled={busy} onClick={disconnect}>
                {t.wa.disconnect}
              </Button>
            )}
          </div>
        )}

        {shared && canManage && (
          <div className="rounded-xl border border-border p-4">
            <h3 className="font-semibold">{t.wa.upgradeTitle}</h3>
            <p className="mt-1 text-sm text-muted">{t.wa.upgradeDesc}</p>
            {config?.embedded_signup ? (
              <div className="mt-4 space-y-3">
                <Check label={t.wa.coexistence} hint={t.wa.coexistenceHint} checked={coexistence} onChange={setCoexistence} disabled={busy} />
                <Button disabled={busy} onClick={connect}>
                  <Phone className="size-4" aria-hidden />
                  {busy ? t.wa.connecting : t.wa.connect}
                </Button>
              </div>
            ) : (
              config && (
                <div className="mt-3">
                  <Notice tone="info">{t.wa.notConfigured}</Notice>
                </div>
              )
            )}
          </div>
        )}

        {shared && canManage && config?.qr_enabled && (
          <div className="rounded-xl border border-border p-4">
            <h3 className="font-semibold">{t.wa.qrOptionTitle}</h3>
            <p className="mt-1 mb-4 text-sm text-muted">{t.wa.qrOptionDesc}</p>
            <div className="mb-4">
              <QrNumberAdvice />
            </div>
            <QrLinkSetup />
          </div>
        )}

        {result && <Notice tone={result.tone}>{result.text}</Notice>}

        {canManage && !qr && (
          <details className="rounded-xl border border-border px-4 py-3">
            <summary className="cursor-pointer text-sm font-medium">{t.wa.manual}</summary>
            <ManualConnection key={`${business.whatsapp_phone_number_id}-${business.whatsapp_access_token_set}`} business={business} />
          </details>
        )}
      </div>
    </Card>
  );
}

function SharedNumber({ business, config }: { business: Business; config: WhatsAppConnectConfig | null }) {
  const { t } = usePreferences();
  const { canManage, refresh } = useSession();
  const [code, setCode] = useState(business.wa_code ?? "");
  const [codeResult, setCodeResult] = useState<Result>(null);
  const [qr, setQr] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const link = business.shared_link;

  useEffect(() => {
    if (!link) return;
    QRCode.toDataURL(link, { width: 480, margin: 1, color: { dark: "#0b1f17", light: "#ffffff" } })
      .then(setQr)
      .catch(() => setQr(null));
  }, [link]);

  const saveCode = async (e: React.FormEvent) => {
    e.preventDefault();
    setCodeResult(null);
    try {
      await api<Business>("/business", { method: "PATCH", body: JSON.stringify({ wa_code: code }) });
      setCodeResult({ tone: "success", text: t.common.saved });
      await refresh();
    } catch (err) {
      setCodeResult({ tone: "error", text: err instanceof ApiError && err.status === 409 ? t.wa.codeTaken : t.wa.codeInvalid });
    }
  };

  const copy = () => {
    if (!link) return;
    navigator.clipboard.writeText(link).then(() => {
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    });
  };

  const number = config?.shared_number ? `+${config.shared_number}` : "";

  return (
    <div className="space-y-4">
      <p className="text-sm text-muted">{number ? format(t.wa.sharedDesc, { number }) : t.wa.sharedDescNoNumber}</p>
      <div className="grid gap-5 md:grid-cols-[1fr_auto]">
        <div className="space-y-4">
          <form onSubmit={saveCode} className="flex flex-wrap items-end gap-2">
            <div className="min-w-48 flex-1">
              <Field label={t.wa.code}>
                {(id) => (
                  <Input
                    id={id}
                    value={code}
                    onChange={(e) => setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
                    maxLength={20}
                    minLength={3}
                    required
                    disabled={!canManage}
                    className="font-mono uppercase"
                  />
                )}
              </Field>
            </div>
            {canManage && (
              <Button type="submit" variant="secondary" disabled={code === business.wa_code}>
                {t.common.save}
              </Button>
            )}
          </form>
          <p className="-mt-2 text-xs text-muted">{format(t.wa.codeHint, { code: `#${business.wa_code ?? ""}` })}</p>
          {codeResult && <Notice tone={codeResult.tone}>{codeResult.text}</Notice>}

          {link ? (
            <div>
              <p className="mb-1 flex items-center gap-1.5 text-sm font-medium">
                <Link2 className="size-4 text-muted" aria-hidden />
                {t.wa.link}
              </p>
              <code className="block break-all rounded-lg bg-background px-3 py-2 text-xs">{readableLink(link)}</code>
              <div className="mt-2 flex flex-wrap gap-2">
                <Button size="sm" variant="secondary" onClick={copy}>
                  {copied ? <CheckIcon className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
                  {copied ? t.wa.copied : t.wa.copy}
                </Button>
                <a
                  href={link}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border px-3 text-sm font-medium hover:bg-background"
                >
                  <ExternalLink className="size-4" aria-hidden />
                  {t.wa.open}
                </a>
              </div>
            </div>
          ) : (
            config && <Notice tone="warning">{t.wa.sharedNotConfigured}</Notice>
          )}
        </div>

        {link && qr && (
          <div className="flex flex-col items-center gap-2">
            {/* A data: URL generated in the browser; next/image adds nothing here. */}
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={qr} alt={format(t.wa.qrAlt, { name: business.name })} className="size-44 rounded-lg border border-border bg-white p-2" />
            <a href={qr} download={`wasell-${business.wa_code ?? "qr"}.png`} className="inline-flex items-center gap-1.5 text-sm font-medium text-brand hover:underline">
              <Download className="size-4" aria-hidden />
              {t.wa.downloadQr}
            </a>
          </div>
        )}
      </div>
      <Notice tone="info">{t.wa.sharedLimits}</Notice>
    </div>
  );
}

/** Phone Number ID, WABA ID and token typed in by hand, for numbers connected outside Embedded Signup. */
function ManualConnection({ business }: { business: Business }) {
  const { t } = usePreferences();
  const { refresh } = useSession();
  const [phoneId, setPhoneId] = useState(business.whatsapp_phone_number_id ?? "");
  const [wabaId, setWabaId] = useState(business.whatsapp_business_account_id ?? "");
  const [token, setToken] = useState("");
  const [result, setResult] = useState<Result>(null);
  const [busy, setBusy] = useState(false);

  const save = async (body: Record<string, unknown>) => {
    setBusy(true);
    setResult(null);
    try {
      await api<Business>("/business", { method: "PATCH", body: JSON.stringify(body) });
      setResult({ tone: "success", text: t.common.saved });
      await refresh();
    } catch (err) {
      setResult({ tone: "error", text: err instanceof ApiError && err.status === 409 ? t.biz.numberTaken : t.common.error });
    }
    setToken("");
    setBusy(false);
  };

  return (
    <form
      className="mt-4 grid gap-4 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        // Only send the token when a new one was typed, so the stored one is kept otherwise.
        save({ whatsapp_phone_number_id: phoneId, whatsapp_business_account_id: wabaId, ...(token ? { whatsapp_access_token: token } : {}) });
      }}
    >
      <p className="text-sm text-muted sm:col-span-2">{t.wa.manualDesc}</p>
      <Field label={t.biz.phoneNumberId}>{(id) => <Input id={id} value={phoneId} onChange={(e) => setPhoneId(e.target.value)} inputMode="numeric" />}</Field>
      <Field label={t.biz.wabaId}>{(id) => <Input id={id} value={wabaId} onChange={(e) => setWabaId(e.target.value)} inputMode="numeric" />}</Field>
      <div className="sm:col-span-2">
        <Field label={t.biz.accessToken} hint={business.whatsapp_access_token_set ? t.biz.tokenSet : undefined}>
          {(id) => (
            <Input
              id={id}
              type="password"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              placeholder={business.whatsapp_access_token_set ? "••••••••••••" : t.biz.tokenPlaceholder}
              autoComplete="off"
            />
          )}
        </Field>
      </div>
      <div className="sm:col-span-2">
        <p className="mb-1 text-sm font-medium">{t.biz.webhookUrl}</p>
        <code className="block break-all rounded-lg bg-background px-3 py-2 text-xs">{`${API_URL}/webhook`}</code>
      </div>
      {result && (
        <div className="sm:col-span-2">
          <Notice tone={result.tone}>{result.text}</Notice>
        </div>
      )}
      <div className="flex flex-wrap gap-2 sm:col-span-2">
        <Button type="submit" disabled={busy}>
          {busy ? t.common.loading : t.saas.saveChanges}
        </Button>
        {business.whatsapp_access_token_set && (
          <Button variant="danger" disabled={busy} onClick={() => save({ whatsapp_access_token: "" })}>
            {t.biz.removeToken}
          </Button>
        )}
      </div>
    </form>
  );
}
