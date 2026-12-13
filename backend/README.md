# WhatsApp AI Bot Backend

Production-ready FastAPI backend for an AI-powered WhatsApp chatbot.

**Phase 1:** Core application skeleton.

**Phase 2:** Database layer + conversation memory system.

**Phase 3:** WhatsApp Cloud API integration (webhook, message parsing, sender).

**Phase 4 (current):** AI integration via Google's Gemini API (free tier, no
credit card required). Every incoming WhatsApp message now automatically
gets a reply generated from the stored conversation history and sent back
to the user -- the full loop is closed.

No frontend, no deployment config, and no user-facing authentication system
yet.

---

## Tech Stack

- Python 3.12+, FastAPI, Uvicorn
- SQLAlchemy 2.0 (async) + Alembic
- httpx + tenacity (WhatsApp Cloud API)
- **google-genai** (Gemini API -- Phase 4)

---

## New in Phase 4

```
app/ai/
├── llm_client.py       # Gemini API wrapper (google-genai SDK)
├── orchestrator.py     # Loads history -> generates reply -> saves it
├── constants.py         # Default system prompt
└── exceptions.py        # AIGenerationError
```

**The one necessary change to an existing file:** `app/whatsapp/event_handler.py`
now calls `AIOrchestrator.generate_and_save_reply()` after storing each
incoming message, then sends the result via `WhatsAppSender.send_text()`.
This was the intended plug-in point designed back in Phase 3.

AI failures (bad API key, exhausted free-tier quota, network issues) are
caught and logged -- they never crash webhook processing, and the
incoming message is always saved regardless of whether the AI reply
succeeds.

### Gemini Setup

1. Get a free API key (no credit card) at [aistudio.google.com/apikey](https://aistudio.google.com/apikey)
2. Add to `.env`:
   ```
   GEMINI_API_KEY=your-key-here
   GEMINI_MODEL=gemini-2.0-flash
   AI_AUTO_REPLY_ENABLED=True
   ```
3. To pause auto-replies without touching code: set `AI_AUTO_REPLY_ENABLED=False`

---

## Installation

```bash
python3.12 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
alembic upgrade head
```

Fill in `.env`: `DATABASE_URL` (defaults fine for SQLite), `WHATSAPP_*` (see
Phase 3 setup below), and `GEMINI_API_KEY`.

---

## WhatsApp Cloud API Setup (Phase 3)

1. Create a Meta App at [developers.facebook.com](https://developers.facebook.com), add the WhatsApp product.
2. From **WhatsApp > API Setup**: copy **Phone Number ID** and generate an **Access Token**.
3. From **App Settings > Basic**: copy **App Secret**.
4. Fill `.env`: `WHATSAPP_VERIFY_TOKEN` (any string you choose), `WHATSAPP_ACCESS_TOKEN`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_BUSINESS_ACCOUNT_ID`, `WHATSAPP_APP_SECRET`.
5. Run the server, expose it with `ngrok http 8000` for local testing.
6. In Meta's webhook config: Callback URL = `https://<ngrok-url>/webhook`, Verify Token = your `WHATSAPP_VERIFY_TOKEN`, subscribe to `messages`.

**Known limitation (resolved):** Meta's post-2025 App Dashboard UI does not
always automatically link your App to your WhatsApp Business Account (WABA)
for webhook delivery. Configuring the Callback URL and toggling
"Subscribed" in the dashboard is not enough on its own -- the dashboard's
own "Test" button will still succeed (it POSTs directly to your URL), but
real incoming messages silently never arrive, because the WABA was never
actually linked to your App for event delivery.

**Fix:** run `python scripts/subscribe_webhook.py` -- this calls
`POST /{WABA_ID}/subscribed_apps`, which explicitly subscribes your App to
receive webhook events for that WABA. This is safe to re-run any time real
messages stop arriving after previously working.

---

## Running the Server

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs: `http://localhost:8000/docs`
- Webhook: `GET/POST /webhook`
- REST API: `/api/v1/...` (Users, Conversations, Messages)

---

## Phase 5 additions (Admin Dashboard backend support)

New, additive endpoints supporting the separate admin dashboard frontend
(`whatsapp-admin-dashboard/`):

| Method | Path                              | Description                          |
|--------|-----------------------------------|----------------------------------------|
| POST   | `/api/v1/auth/login`              | Admin login (hardcoded credentials, JWT) |
| GET    | `/api/v1/auth/me`                 | Verify current token                  |
| GET    | `/api/v1/users` (updated)         | Paginated user list (was single-lookup only) |
| GET    | `/api/v1/conversations` (updated) | Paginated list across all users, with joined user info |
| GET    | `/api/v1/settings`                | Read dashboard-editable AI settings   |
| PUT    | `/api/v1/settings/{key}`          | Update a setting (takes effect on next reply, no restart) |
| GET    | `/api/v1/analytics/overview`      | Real counts: users, conversations, messages, AI replies |
| GET    | `/api/v1/analytics/messages-timeseries` | Real per-day message counts     |
| GET    | `/api/v1/analytics/most-active-users`   | Real ranking by message count    |

New `.env` variables: `ADMIN_USERNAME`, `ADMIN_PASSWORD`, `JWT_SECRET_KEY`,
`JWT_EXPIRY_MINUTES`. **Change `ADMIN_PASSWORD` and `JWT_SECRET_KEY` from
their defaults before any real use.**

Editable settings (`gemini_model`, `gemini_temperature`, `gemini_max_tokens`,
`ai_max_history_messages`, `ai_auto_reply_enabled`, `system_prompt`) are
stored in a new `app_settings` table and now genuinely control AI behavior
in real time — `AIOrchestrator` reads them on every request, falling back
to `.env` defaults when unset.

## Phase 6: multi-tenant SaaS

Migration `a1c4e2f7b9d0` adds `businesses`, `accounts` and `credit_transactions`, and a
`business_id` on customers, conversations and settings. Existing data moves into a
"Default business" with 1000 credits.

- **Auth**: email + password (scrypt hashes), JWT carrying only the account id. Role, business and
  suspension are re-checked on every request. The hardcoded `ADMIN_USERNAME` login is gone.
- **Super admin**: created at startup from `SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD`
  (falls back to `ADMIN_PASSWORD`). To act inside a business it sends `X-Business-Id`.
- **Every business route is scoped**: a record from another business answers 404. The old routes that had no
  auth (`POST /users`, `GET/DELETE /conversations/{id}`, messages) now require a signed-in account.
- **WhatsApp**: messages are routed by `metadata.phone_number_id`; each business can store its own
  access token (never returned by the API). Duplicate `wamid` deliveries are dropped.
- **Credits**: `CreditService` is the only way the balance changes; consumption is one conditional
  `UPDATE`, so concurrent replies cannot overdraw it.

| Method | Path | Who |
|---|---|---|
| POST | `/api/v1/auth/register` | Public (if `ALLOW_PUBLIC_SIGNUP`) |
| POST | `/api/v1/auth/login`, `/auth/change-password` · GET `/auth/me` | Any account |
| GET/PATCH | `/api/v1/business` | Business members / owner, admin |
| GET/POST/PATCH/DELETE | `/api/v1/team`, `/team/{id}` | Members / owner, admin |
| GET | `/api/v1/credits` | Business members |
| GET | `/api/v1/admin/overview`, `/admin/businesses`, `/admin/businesses/{id}`, `/admin/accounts` | Super admin |
| POST/PATCH | `/api/v1/admin/businesses`, `/admin/businesses/{id}`, `/admin/businesses/{id}/credits`, `/admin/accounts/{id}` | Super admin |

## Phase 7: business modules

Migration `b7d3f1a2c8e4` adds the commerce, marketing and AI tables, plus routing columns on
conversations (`mode`, `assigned_account_id`, `ai_agent_id`, `handoff_reason`, `summary`,
`last_message_at`) and `author_account_id` / `external_id` on messages.

- **Commerce**: amounts are rounded to the currency's minor unit (0 decimals for XOF, JPY…, 3 for KWD…).
  Issuing a sale invoice takes stock out, issuing a purchase bill puts it in and updates the purchase
  price; cancelling reverses it (not allowed while payments exist). Payments move an invoice from
  issued to partial to paid. Only drafts can be edited or deleted.
- **Inbox and handoff**: a conversation is `ai`, `human` or `closed`. The AI hands over when an
  agent's handoff keyword appears (no AI call, no credit) or when it decides to (it ends its reply with
  `[HANDOFF]`, which is stripped). In `human` mode the AI stays silent; a team reply from the inbox takes
  over and assigns the replier. A customer writing to a closed conversation reopens it to the AI.
- **Memory**: the last `MAX_HISTORY` messages go to Gemini verbatim; older ones are folded into a
  rolling summary every 10 messages.
- **Knowledge / RAG**: uploads (PDF, DOCX, XLSX, CSV, TXT, MD, up to `KNOWLEDGE_MAX_UPLOAD_MB`) are split into
  ~1200-character passages and embedded with `GEMINI_EMBEDDING_MODEL` (768 dimensions). The best passages
  (cosine similarity in Python) go into the prompt with the catalog and the customer's unpaid invoices.
- **Campaigns**: a background runner (started in the app lifespan) sends due campaigns with an approved
  template, 1 credit per message (refunded on failure). Delivery and read receipts from the webhook update
  each recipient. A campaign that stops (no credits, template no longer approved) resumes when launched again.

| Method | Path | Notes |
|---|---|---|
| GET | `/api/v1/commerce/summary` | Dashboard sales tiles and 14-day series |
| CRUD | `/api/v1/categories`, `/tax-rates`, `/parties`, `/items` | `POST /items/{id}/adjust-stock` |
| CRUD | `/api/v1/invoices?kind=sale\|purchase` | `POST …/issue`, `…/cancel`, `…/payments`, `…/send-whatsapp` |
| GET/POST/PATCH/DELETE | `/api/v1/users`, `/users/tags`, `POST /users/import` (CSV) | Contacts |
| GET/PATCH | `/api/v1/conversations`, `/conversations/{id}` | Inbox filters `mode`, `assigned`, `search`; routing |
| POST | `/api/v1/conversations/{id}/reply` | Team reply on WhatsApp |
| CRUD | `/api/v1/ai-agents`, `POST /ai-agents/{id}/test` | Test costs a credit |
| GET/POST/DELETE | `/api/v1/knowledge`, `/knowledge/upload`, `/knowledge/text`, `/knowledge/search` | |
| CRUD | `/api/v1/templates`, `POST …/submit`, `POST /templates/sync` | Needs the business's WABA ID and token |
| CRUD | `/api/v1/campaigns`, `/campaigns/audience`, `…/launch`, `…/cancel`, `…/recipients` | |
| GET | `/api/v1/reports/campaigns`, `/reports/sales?from=&to=` | |

New settings: `GEMINI_EMBEDDING_MODEL` (default `gemini-embedding-001`), `KNOWLEDGE_MAX_UPLOAD_MB` (10),
`WHATSAPP_GRAPH_URL` (default `https://graph.facebook.com`; point it at a stand-in server for tests).
New dependencies: `python-multipart`, `pypdf`, `python-docx`, `openpyxl`, `tzdata`.

## Phase 8: shared Wasell number and one-click WhatsApp connection

Migration `c4f8a9e1d2b3` adds `wa_code`, `whatsapp_display_number`, `whatsapp_verified_name` and
`whatsapp_pin` on businesses, and the `shared_number_sessions` table. Existing businesses get a code;
existing customers stay attached to the business they last wrote to.

**Two ways a business is reached on WhatsApp**

| | Shared Wasell number | Its own number |
|---|---|---|
| Setup | None: works at sign-up | Embedded Signup (one click) or manual IDs |
| Customers | Open the business's `wa.me` link / QR code (prefilled `#CODE`) | Write to the number directly |
| Sender name | The platform's | The business's |
| Templates and campaigns | Off unless `SHARED_NUMBER_CAMPAIGNS=True` | On |

**Routing on the shared number** (`app/services/shared_number_service.py`): `#CODE` in the message or a menu
pick selects a business; a lone "changer" / "change" / "cambiar" / "сменить" shows a menu of the businesses
this customer already talked to (never the full list); otherwise the last choice is used. With no choice
yet, a bare code selects its business, a single business on the shared number is selected silently, and
anyone else is asked for a code. The first message after a switch is preceded by "You are talking to the
assistant of *Business*". A business on the shared number that writes first (inbox reply, invoice,
campaign) becomes the customer's current choice, so the answer comes back to it.

**Embedded Signup** (`app/services/whatsapp_connect_service.py`): the dashboard opens Meta's popup with
the Facebook JS SDK, then posts the authorization code with the chosen WABA and phone number id. The
backend exchanges the code for a business token, subscribes the app to the WABA (so the single webhook
URL receives its messages), registers the number with a generated PIN (skipped for coexistence with the
WhatsApp Business app), reads the display number and verified name, and moves the business off the
shared number.

| Method | Path | Who |
|---|---|---|
| GET | `/api/v1/whatsapp/connect/config` | Business members |
| POST | `/api/v1/whatsapp/connect` (`code`, `phone_number_id`, `waba_id`, `coexistence`) | Owner, admin |
| POST | `/api/v1/whatsapp/disconnect` | Owner, admin |
| PATCH | `/api/v1/business` with `wa_code` | Owner, admin |

**One-time platform setup with Meta** (needed before businesses can use the button)

1. A Meta app of type Business with the WhatsApp product and Facebook Login for Business. Its App ID goes in
   `META_APP_ID`, its App Secret in `WHATSAPP_APP_SECRET`.
2. Facebook Login for Business > Configurations: create a configuration for WhatsApp Embedded Signup
   (permissions `whatsapp_business_management`, `whatsapp_business_messaging`) and put its ID in `META_ES_CONFIG_ID`.
   Add the dashboard's domain to the app's allowed domains (HTTPS).
3. Business verification of your company, then app review / advanced access for the two permissions,
   and Tech Provider onboarding. Until then only your own test accounts can connect.
4. One webhook for the whole platform: `https://<api-domain>/webhook`, verify token `WHATSAPP_VERIFY_TOKEN`,
   subscribed to the `messages` field.
5. The shared number: add it to the platform's own WABA, put its Phone Number ID in
   `WHATSAPP_PHONE_NUMBER_ID`, a permanent system-user token in `WHATSAPP_ACCESS_TOKEN`, and its digits in
   `WHATSAPP_SHARED_NUMBER`.

Meta's Embedded Signup details (event names, coexistence options) change over time: check them against
Meta's current documentation when going live.

## Phase 9: WhatsApp linked by QR code (Evolution API, unofficial)

A third way for a business to answer on its own number, without Meta: it scans a QR code with
WhatsApp (Linked devices), like WhatsApp Web. Wasell talks to the phone through
[Evolution API](https://doc.evolution-api.com) (Baileys).

**This is not approved by Meta.** WhatsApp can ban a number it thinks is automated, and nothing can
get it back. The option is opt-in: a manager must tick that they accept the risks, and the dashboard
recommends a second number.

Setup:

1. `cd infra/evolution`, copy `.env.example` to `.env` with a long random `AUTHENTICATION_API_KEY`,
   then `docker compose up -d` (Evolution API + Postgres + Redis, on port 8080).
2. In `backend/.env`: `EVOLUTION_API_URL=http://localhost:8080`, `EVOLUTION_API_KEY=` the same key, and
   `EVOLUTION_WEBHOOK_BASE_URL` = how the container reaches this backend (`http://host.docker.internal:8000`
   locally; your public API URL in production).
3. Settings → WhatsApp → "Use my own WhatsApp with a QR code": accept, scan, done.

Each linked number gets one Evolution instance (`businesses.evo_instance`) whose webhook URL carries a
per-business secret token (`POST /webhook/evolution/{instance}?token=…`; Evolution cannot sign requests).

Safeguards (all in `app/whatsapp/qr_sender.py` and `app/services/qr_connection_service.py`, limits in settings):

- only people who wrote to the business in the last `QR_CONTACT_WINDOW_HOURS` can be messaged: no cold outreach,
  so inbox replies and invoice sends to anyone else are refused (429);
- campaigns and templates are always off on a QR-linked number;
- daily cap (lower for the first `QR_WARMUP_DAYS` after linking), hourly, per-minute and per-customer caps;
  when one is reached the AI does not answer, no credit is spent, and the conversation goes to the team;
- a pause of `QR_MIN_GAP_SECONDS` + random jitter between two messages of the same number;
- the customer's message is marked read after 1–3 s, then "typing…" shows for a time that grows with the
  length of the answer (1.5–9 s);
- several messages in a row are merged: only the last one is answered, 4 s after it arrived;
- groups, broadcasts, status, reactions and the business's own messages are ignored; history pushed when
  the phone links (older than `QR_MAX_MESSAGE_AGE_SECONDS`) is stored but never answered;
- the instance never appears "always online" and never syncs the full history.

Per-minute pacing is kept in memory: run a single API process, or move it to Redis before scaling out.
Disconnecting (Settings or `POST /api/v1/whatsapp/qr/disconnect`) logs the phone out, deletes the
instance and puts the business back on the shared Wasell number.

## Display currency (exchange rates)

Amounts are stored and invoiced in the business currency. The currency picked in the dashboard's top bar
converts what overview screens show (dashboard, sales reports, item/party/invoice lists), marked "≈", with
a note giving the rate date and source. Invoices and price forms never convert.
`GET /api/v1/fx/rates` serves rates from `FX_RATES_URL` (default ExchangeRate-API's free endpoint, ~160
currencies, no key), cached `FX_CACHE_HOURS`; if the provider is down the last rates are kept, and with none
the dashboard shows the business currency.

## Roadmap

- ~~Phase 1: Backend foundation~~
- ~~Phase 2: Database + conversation memory system~~
- ~~Phase 3: WhatsApp Cloud API integration~~
- ~~Phase 4: AI model integration (Gemini)~~
- ~~Phase 5: Admin dashboard (backend additions + separate frontend project)~~
- ~~Phase 6: Multi-tenant SaaS (businesses, accounts, super admin, credits)~~
- ~~Phase 7: Business modules (commerce, marketing, AI agents + RAG, human handoff)~~
- ~~Phase 8: Shared Wasell number + Embedded Signup~~
- Next: online credit payment, automated tests, deployment


