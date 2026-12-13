/**
 * Meta Embedded Signup: opens Facebook's "Connect WhatsApp" popup and returns
 * what the backend needs to finish the connection.
 *
 * Two things come back from Meta, in either order:
 * - the FB.login callback, with an authorization code (exchanged server-side for a token);
 * - a postMessage from facebook.com ("WA_EMBEDDED_SIGNUP"), with the WABA and phone number the customer picked.
 */
import type { WhatsAppConnectConfig } from "@/lib/api";

type LoginResponse = { authResponse?: { code?: string } | null };
type FacebookSdk = {
  init: (options: Record<string, unknown>) => void;
  login: (callback: (response: LoginResponse) => void, options: Record<string, unknown>) => void;
};

declare global {
  interface Window {
    FB?: FacebookSdk;
    fbAsyncInit?: () => void;
  }
}

export type SignupResult = { code: string; phone_number_id: string | null; waba_id: string | null } | "cancelled";

let sdk: Promise<FacebookSdk> | null = null;

function loadSdk(appId: string, version: string): Promise<FacebookSdk> {
  if (sdk) return sdk;
  sdk = new Promise<FacebookSdk>((resolve, reject) => {
    const init = (FB: FacebookSdk) => {
      FB.init({ appId, autoLogAppEvents: true, xfbml: false, version });
      resolve(FB);
    };
    if (window.FB) return init(window.FB);
    window.fbAsyncInit = () => (window.FB ? init(window.FB) : reject(new Error("sdk")));
    const script = document.createElement("script");
    script.src = "https://connect.facebook.net/en_US/sdk.js";
    script.async = true;
    script.defer = true;
    script.crossOrigin = "anonymous";
    script.onerror = () => {
      sdk = null;
      reject(new Error("sdk"));
    };
    document.body.appendChild(script);
  });
  return sdk;
}

function fromFacebook(origin: string): boolean {
  try {
    const host = new URL(origin).hostname;
    return host === "facebook.com" || host.endsWith(".facebook.com");
  } catch {
    return false;
  }
}

/** Opens the popup. Rejects with Error("sdk") when Facebook's script cannot load (ad blocker, offline). */
export async function runEmbeddedSignup(config: WhatsAppConnectConfig, coexistence: boolean): Promise<SignupResult> {
  const FB = await loadSdk(config.app_id ?? "", config.graph_version);
  return new Promise<SignupResult>((resolve) => {
    let code: string | null = null;
    let info: { phone_number_id?: string; waba_id?: string } | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;

    const done = (result: SignupResult) => {
      window.removeEventListener("message", onMessage);
      clearTimeout(timer);
      resolve(result);
    };
    const maybeDone = () => {
      if (code && info) done({ code, phone_number_id: info.phone_number_id ?? null, waba_id: info.waba_id ?? null });
    };
    function onMessage(event: MessageEvent) {
      if (!fromFacebook(event.origin)) return;
      let data: { type?: string; event?: string; data?: { phone_number_id?: string; waba_id?: string } };
      try {
        data = typeof event.data === "string" ? JSON.parse(event.data) : event.data;
      } catch {
        return;
      }
      if (data?.type !== "WA_EMBEDDED_SIGNUP") return;
      // FINISH, FINISH_ONLY_WABA, FINISH_WHATSAPP_BUSINESS_APP_ONBOARDING (coexistence)…
      if (String(data.event).startsWith("FINISH")) {
        info = data.data ?? {};
        maybeDone();
      }
    }
    window.addEventListener("message", onMessage);

    // The SDK requires a plain (non-async) callback.
    FB.login(
      (response) => {
        const value = response.authResponse?.code;
        if (!value) return done("cancelled");
        code = value;
        maybeDone();
        // The session info message normally arrives first; give it a moment otherwise.
        if (!info) timer = setTimeout(() => done({ code: value, phone_number_id: null, waba_id: null }), 4000);
      },
      {
        config_id: config.config_id,
        response_type: "code",
        override_default_response_type: true,
        extras: { setup: {}, featureType: coexistence ? "whatsapp_business_app_onboarding" : "", sessionInfoVersion: "3" },
      },
    );
  });
}
