// Thin client for the Wasell FastAPI backend (/api/v1). Every response is wrapped as { success, message, data }.

export const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
const TOKEN_KEY = "wasell.token";
export const UNAUTHORIZED_EVENT = "wasell:unauthorized";

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message);
  }
}

const VIEW_KEY = "wasell.viewBusiness";

export const tokenStore = {
  get: () => (typeof window === "undefined" ? null : localStorage.getItem(TOKEN_KEY)),
  set: (token: string) => localStorage.setItem(TOKEN_KEY, token),
  clear: () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(VIEW_KEY);
  },
};

/** Business a super admin has "opened". Sent as X-Business-Id; ignored by the API for other roles. */
export const viewStore = {
  get: (): { id: string; name: string } | null => {
    if (typeof window === "undefined") return null;
    try {
      return JSON.parse(localStorage.getItem(VIEW_KEY) ?? "null");
    } catch {
      return null;
    }
  },
  set: (business: { id: string; name: string }) => localStorage.setItem(VIEW_KEY, JSON.stringify(business)),
  clear: () => localStorage.removeItem(VIEW_KEY),
};

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = tokenStore.get();
  const view = viewStore.get();
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/v1${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(view ? { "X-Business-Id": view.id } : {}),
        ...init.headers,
      },
    });
  } catch {
    throw new ApiError(0, "network");
  }

  const body = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && path !== "/auth/login") {
      // The (app) layout listens for this and sends the user back to /login.
      tokenStore.clear();
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    throw new ApiError(res.status, body?.message ?? body?.detail ?? res.statusText);
  }
  // /auth/* routes return the payload directly; the others wrap it in { data }.
  return (body && typeof body === "object" && "data" in body ? body.data : body) as T;
}

// ---- Response shapes ----

export type Overview = {
  total_users: number;
  total_conversations: number;
  total_messages: number;
  messages_today: number;
  ai_replies_sent: number;
};

export type DayCount = { date: string; count: number };

export type ActiveUser = { phone_number: string; name: string | null; message_count: number };

export type ConversationMode = "ai" | "human" | "closed";

export type ConversationRow = {
  id: string;
  user_id: string;
  title: string | null;
  mode: ConversationMode;
  assigned_account_id: string | null;
  assigned_name: string | null;
  ai_agent_id: string | null;
  handoff_reason: string | null;
  summary: string | null;
  last_message_at: string | null;
  last_message: string | null;
  last_message_role: "user" | "assistant" | "system" | null;
  created_at: string;
  updated_at: string;
  user_phone_number: string | null;
  user_name: string | null;
};

export type InboxCounts = { all: number; ai: number; human: number; closed: number; mine: number; unassigned_human: number };

export type ChatMessage = {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  created_at: string;
  author_account_id: string | null;
  external_id: string | null;
};

export type ConversationDetail = ConversationRow & { messages: ChatMessage[] };

export type Paginated<T> = { items: T[]; total: number; limit: number; offset: number };

/** multipart/form-data upload (the browser sets the boundary, so no JSON Content-Type). */
export async function upload<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  const token = tokenStore.get();
  const view = viewStore.get();
  let res: Response;
  try {
    res = await fetch(`${API_URL}/api/v1${path}`, {
      method: "POST",
      body: form,
      headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}), ...(view ? { "X-Business-Id": view.id } : {}) },
    });
  } catch {
    throw new ApiError(0, "network");
  }
  const body = await res.json().catch(() => null);
  if (!res.ok) throw new ApiError(res.status, body?.message ?? body?.detail ?? res.statusText);
  return body.data as T;
}

/** Builds a query string, skipping empty values. */
export function qs(params: Record<string, string | number | boolean | null | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  const s = search.toString();
  return s ? `?${s}` : "";
}

// ---- Contacts ----

export type Contact = {
  id: string;
  phone_number: string;
  name: string | null;
  email: string | null;
  tags: string | null;
  marketing_opt_in: boolean;
  notes: string | null;
  created_at: string;
  conversation_count: number;
  last_message_at: string | null;
};

// ---- Commerce ----

export type Category = { id: string; name: string; description: string | null; item_count: number };
export type TaxRate = { id: string; name: string; rate: number; is_default: boolean };

export type PartyKind = "customer" | "supplier" | "both";
export type Party = {
  id: string;
  kind: PartyKind;
  name: string;
  phone: string | null;
  email: string | null;
  address: string | null;
  tax_id: string | null;
  notes: string | null;
  opening_balance: number;
  receivable: number;
  payable: number;
  invoice_count: number;
  created_at: string;
};

export type Item = {
  id: string;
  kind: "product" | "service";
  name: string;
  sku: string | null;
  unit: string;
  description: string | null;
  category_id: string | null;
  tax_rate_id: string | null;
  sale_price: number;
  purchase_price: number;
  stock_quantity: number;
  low_stock_threshold: number;
  is_active: boolean;
  low_stock: boolean;
  created_at: string;
};

export type InvoiceKind = "sale" | "purchase";
export type InvoiceStatus = "draft" | "issued" | "partial" | "paid" | "cancelled";

export type InvoiceSummary = {
  id: string;
  kind: InvoiceKind;
  number: string;
  status: InvoiceStatus;
  issue_date: string;
  due_date: string | null;
  currency: string;
  subtotal: number;
  tax_total: number;
  total: number;
  amount_paid: number;
  balance_due: number;
  party: { id: string; name: string; phone: string | null; email: string | null; address: string | null; tax_id: string | null } | null;
  created_at: string;
};

export type InvoiceLine = {
  id: string;
  item_id: string | null;
  position: number;
  description: string;
  quantity: number;
  unit_price: number;
  tax_rate: number;
  line_subtotal: number;
  line_tax: number;
  line_total: number;
};

export type Payment = { id: string; amount: number; paid_on: string; method: string; note: string | null };

export type Invoice = InvoiceSummary & { notes: string | null; issued_at: string | null; lines: InvoiceLine[]; payments: Payment[] };

export type CommerceSummary = {
  currency: string;
  today: string;
  sales_today: number;
  sales_yesterday: number;
  sales_month: number;
  receivable: number;
  payable: number;
  low_stock_items: number;
  item_count: number;
  daily_sales: { date: string; total: number }[];
};

export type SalesReport = {
  from: string;
  to: string;
  currency: string;
  invoice_count: number;
  subtotal: number;
  tax: number;
  total: number;
  paid: number;
  outstanding: number;
  cost: number;
  gross_profit: number;
  purchases: number;
  average_invoice: number;
  daily: { date: string; total: number }[];
  top_items: { name: string; quantity: number; revenue: number; profit: number }[];
  top_customers: { name: string; invoices: number; total: number; outstanding: number }[];
};

// ---- AI ----

export type AIAgent = {
  id: string;
  name: string;
  description: string | null;
  system_prompt: string;
  model: string | null;
  temperature: number;
  use_knowledge: boolean;
  use_catalog: boolean;
  handoff_keywords: string | null;
  is_default: boolean;
  is_active: boolean;
  conversation_count: number;
  created_at: string;
};

export type KnowledgeDocument = {
  id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  status: "processing" | "ready" | "failed";
  error: string | null;
  chunk_count: number;
  char_count: number;
  created_at: string;
};

// ---- Marketing ----

export type TemplateStatus = "draft" | "pending" | "approved" | "rejected";
export type MessageTemplate = {
  id: string;
  name: string;
  language: string;
  category: "MARKETING" | "UTILITY" | "AUTHENTICATION";
  body: string;
  header: string | null;
  footer: string | null;
  status: TemplateStatus;
  meta_template_id: string | null;
  rejection_reason: string | null;
  variable_count: number;
  created_at: string;
  updated_at: string;
};

export type CampaignStats = {
  pending: number;
  sent: number;
  delivered: number;
  read: number;
  failed: number;
  total: number;
  sent_total: number;
  delivered_total: number;
  delivery_rate: number;
  read_rate: number;
  failure_rate: number;
};

export type CampaignStatus = "draft" | "scheduled" | "sending" | "completed" | "cancelled" | "failed";
export type Campaign = {
  id: string;
  name: string;
  template_id: string | null;
  template_name: string | null;
  audience_tag: string | null;
  variables: string[];
  status: CampaignStatus;
  scheduled_at: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  stats: CampaignStats;
};

export type Recipient = { id: string; phone_number: string; name: string | null; status: "pending" | "sent" | "delivered" | "read" | "failed"; error: string | null; sent_at: string | null };

export type ChatTurn = { role: "user" | "assistant"; content: string };

export type Role = "super_admin" | "owner" | "admin" | "agent";

export type Account = {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  business_id: string | null;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
};

export type Business = {
  id: string;
  name: string;
  country: string | null;
  currency: string;
  language: string;
  timezone: string;
  status: "active" | "suspended";
  plan: string;
  /** Extra credits (never expire). Usable now: total_credits (plan credits of the period + extra). */
  credits_balance: number;
  plan_id: string | null;
  plan_credits: number;
  total_credits: number;
  subscription_status: "none" | "active" | "expired";
  subscription_started_at: string | null;
  subscription_ends_at: string | null;
  ai_paused: boolean;
  whatsapp_phone_number_id: string | null;
  whatsapp_business_account_id: string | null;
  whatsapp_access_token_set?: boolean;
  whatsapp_display_number: string | null;
  whatsapp_verified_name: string | null;
  /** shared: reached through the Wasell number with wa_code. dedicated: its own number. */
  whatsapp_mode: "shared" | "dedicated" | "qr";
  evo_state: string | null;
  evo_number: string | null;
  wa_code: string | null;
  shared_link: string | null;
  campaigns_enabled: boolean;
  created_at: string;
};

export type WhatsAppConnectConfig = {
  embedded_signup: boolean;
  app_id: string | null;
  config_id: string | null;
  graph_version: string;
  shared_number: string | null;
  shared_campaigns: boolean;
  qr_enabled: boolean;
};

/** A business's own WhatsApp linked by QR code (Evolution API). qr is a PNG data URL while not linked. */
export type QrStatus = {
  state: "connecting" | "open" | "close" | "logged_out" | null;
  number: string | null;
  qr: string | null;
  pairing_code: string | null;
  usage: { sent_24h: number; daily_limit: number; sent_1h: number; hourly_limit: number; warmup: boolean } | null;
  contact_window_hours: number;
};

export type Me = { account: Account; business: Business | null };

export type CreditTransaction = {
  id: string;
  amount: number;
  balance_after: number;
  reason: "signup_bonus" | "top_up" | "adjustment" | "ai_reply" | "assistant_query" | "campaign_message" | "purchase" | "subscription" | "plan_expired";
  note: string | null;
  created_at: string;
};

export type CreditPack = { id: string; credits: number; amount: number; currency: "XOF" };
export type Plan = {
  id: string;
  name: string;
  description: string | null;
  price: number;
  credits: number;
  period_days: number;
  is_active: boolean;
  sort_order: number;
};
export type Subscription = {
  status: "none" | "active" | "expired";
  plan_id: string | null;
  plan_name: string | null;
  plan_credits: number;
  plan_quota: number | null;
  extra_credits: number;
  total_credits: number;
  started_at: string | null;
  ends_at: string | null;
  days_left: number | null;
  renew_soon: boolean;
  ai_paused: boolean;
};
export type BillingConfig = { enabled: boolean; env: "test" | "live"; plans: Plan[]; packs: CreditPack[]; subscription: Subscription };
export type PurchaseStatus = "pending" | "completed" | "failed" | "cancelled";
export type CreditPurchase = {
  id: string;
  token: string | null;
  kind: "pack" | "subscription";
  /** "manual": recorded by the admin (cash, transfer). */
  provider: string;
  plan_id: string | null;
  credits: number;
  amount: number;
  currency: string;
  env: string;
  status: PurchaseStatus;
  method: string | null;
  paid_amount: number | null;
  fail_reason: string | null;
  created_at: string;
  completed_at: string | null;
};
export type PurchaseStarted = { purchase: CreditPurchase; token: string; payment_url: string };
export type PurchaseState = { purchase: CreditPurchase; balance: number };
export type AdminSubscription = { subscription: Subscription; business: Business; purchases: CreditPurchase[] };
export type AdminPayment = CreditPurchase & { business_id: string; business_name: string };
export type RevenueCustomer = {
  business_id: string;
  business_name: string;
  owner_name: string | null;
  owner_email: string | null;
  country: string | null;
  business_status: string;
  joined_at: string | null;
  subscription_status: "none" | "active" | "expired";
  plan_id: string | null;
  plan_name: string | null;
  started_at: string | null;
  ends_at: string | null;
  days_left: number | null;
  renew_soon: boolean;
  monthly_equivalent: number;
  source: "paying" | "former" | "complimentary" | "test" | "none";
  paid_all: number;
  paid_year: number;
  paid_month: number;
  paid_subscriptions: number;
  paid_packs: number;
  net: number;
  purchase_count: number;
  test_paid: number;
  last_paid_at: string | null;
  last_method: string | null;
  credits_left: number;
  ai_replies_30d: number;
};
/** Money collected in one month or one year; `date` is its first day. */
export type RevenuePeriod = {
  date: string;
  amount: number;
  subscriptions: number;
  packs: number;
  net: number;
  count: number;
  new_customers: number;
  renewals: number;
};
export type RevenueSnapshot = {
  currency: string;
  month: string;
  year: number;
  collected_month: number;
  collected_prev_month: number;
  collected_year: number;
  collected_all: number;
  collected_subscriptions: number;
  collected_packs: number;
  collected_manual: number;
  fees_all: number;
  fees_unknown: number;
  net_all: number;
  test_collected: number;
  mrr: number;
  arr: number;
  arpu: number;
  average_collected: number;
  total_customers: number;
  ever_paid_customers: number;
  paying_customers: number;
  conversion_pct: number;
  new_customers_month: number;
  lost_customers_month: number;
  churn_pct: number;
  active_subscriptions: number;
  active_complimentary: number;
  expired_subscriptions: number;
  never_subscribed: number;
  expiring_soon: number;
  due_30d: number;
  unfinished_payments_30d: number;
  months: RevenuePeriod[];
  years: RevenuePeriod[];
  by_plan: { plan_id: string | null; name: string; price: number; period_days: number; active: number; paying: number; mrr: number; collected: number }[];
  customers: RevenueCustomer[];
};

export type AdminBusinessRow = Business & {
  contacts: number;
  conversations: number;
  messages: number;
  team_size: number;
  owner_email: string | null;
};

export type AdminAccountRow = Account & { business_name: string | null };
