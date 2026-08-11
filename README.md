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

## Roadmap

- ~~Phase 1: Backend foundation~~
- ~~Phase 2: Database + conversation memory system~~
- ~~Phase 3: WhatsApp Cloud API integration~~
- ~~Phase 4: AI model integration (Gemini)~~
- ~~Phase 5: Admin dashboard (backend additions + separate frontend project)~~
- Phase 6: Testing, security hardening, performance optimization, deployment


