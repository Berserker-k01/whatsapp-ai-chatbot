/**
 * Tchin's payment sheet (https://tchin.tech/js/tchin-pay.js), loaded on demand.
 * The sheet runs in Tchin's own frame: the customer's number and code never reach Wasell.
 * Its callbacks only update the screen; credits come from the server's check with Tchin.
 */

type SheetResult = { token?: string; status?: string; reason?: "closed" | "success" | "replaced" };

type TchinPayApi = {
  open: (options: {
    token: string;
    onSuccess?: (r: SheetResult) => void;
    onPending?: (r: SheetResult) => void;
    onFailed?: (r: SheetResult) => void;
    onClose?: (r: SheetResult) => void;
  }) => void;
  close: () => void;
};

declare global {
  interface Window {
    TchinPay?: TchinPayApi;
  }
}

const SCRIPT_URL = "https://tchin.tech/js/tchin-pay.js";
let loading: Promise<TchinPayApi> | null = null;

export function loadTchinPay(): Promise<TchinPayApi> {
  if (window.TchinPay) return Promise.resolve(window.TchinPay);
  if (loading) return loading;
  loading = new Promise<TchinPayApi>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = () => (window.TchinPay ? resolve(window.TchinPay) : reject(new Error("TchinPay missing")));
    script.onerror = () => reject(new Error("TchinPay could not be loaded"));
    document.head.appendChild(script);
  }).catch((err) => {
    loading = null;
    throw err;
  });
  return loading;
}

/** Readable names of Tchin's payment methods (codes from doc.tchin.tech/moyens). */
const METHOD_NAMES: Record<string, string> = {
  "t-money-togo": "Yas (Togo)",
  "moov-togo": "Moov (Togo)",
  "mtn-benin": "MTN (Bénin)",
  "moov-benin": "Moov (Bénin)",
  "celtiis-benin": "Celtiis Cash (Bénin)",
  "orange-money-burkina": "Orange Money (Burkina Faso)",
  "moov-burkina": "Moov (Burkina Faso)",
  "orange-money-ci": "Orange Money (Côte d'Ivoire)",
  "mtn-ci": "MTN (Côte d'Ivoire)",
  "moov-ci": "Moov (Côte d'Ivoire)",
  "wave-ci": "Wave (Côte d'Ivoire)",
  "djamo-ci": "Djamo (Côte d'Ivoire)",
  "orange-money-senegal": "Orange Money (Sénégal)",
  "free-money-senegal": "Yas (Sénégal)",
  "expresso-senegal": "Expresso (Sénégal)",
  "wave-senegal": "Wave (Sénégal)",
  "wizall-senegal": "Wizall (Sénégal)",
  "djamo-senegal": "Djamo (Sénégal)",
};

export function methodName(code: string | null): string {
  if (!code) return "—";
  return METHOD_NAMES[code] ?? (code.toLowerCase().includes("crypto") ? "Crypto" : code.replace(/-/g, " "));
}
