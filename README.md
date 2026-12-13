# Wasell

Billing, inventory and an AI assistant for businesses, on WhatsApp.

| Folder | What it is |
|---|---|
| [backend/](backend/) | FastAPI API: WhatsApp Cloud API webhook, Gemini AI, PostgreSQL/SQLite, admin auth. See [backend/README.md](backend/README.md). |
| [frontend/](frontend/) | Next.js admin dashboard. UI in English, French, Spanish and Russian; amounts in any of the 162 ISO 4217 currencies. |
| [deploy/](deploy/) | Production on a VPS with Docker: one install script, HTTPS, PostgreSQL, QR gateway, backups. See [deploy/README.md](deploy/README.md). |

## Run locally

```bash
# 1. Backend (http://localhost:8000, API docs at /docs)
cd backend
python -m venv venv
venv\Scripts\activate            # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # then fill in GEMINI_API_KEY and the WHATSAPP_* values
alembic upgrade head
uvicorn app.main:app --reload --port 8000

# 2. Dashboard (http://localhost:3000)
cd frontend
npm install
cp .env.example .env.local        # NEXT_PUBLIC_API_URL, defaults to http://localhost:8000
npm run dev
```

At first start the backend creates the platform **super admin** from `SUPERADMIN_EMAIL` / `SUPERADMIN_PASSWORD` in `backend/.env`. Businesses sign up at `/register`, or the super admin creates them.

## Multi-tenant model

| Role | Sees | Can |
|---|---|---|
| Super admin | Every business and account (`/admin`) | Create, open, suspend businesses; add or remove credits; disable accounts |
| Owner | Their business | Everything in the business: team, settings, WhatsApp connection |
| Admin | Their business | Same as owner, except changing the owner |
| Agent | Their business | Inbox, dashboard, assistant; settings are read-only |

- Each business has its own customers, conversations, AI settings, WhatsApp number, currency, language and credits.
- An incoming WhatsApp message goes to the business whose **Phone Number ID** matches. The number in `.env` is the **shared Wasell number**: businesses without a number of their own are reached there through their code (`wa.me` link / QR code). See [backend/README.md](backend/README.md#phase-8-shared-wasell-number-and-one-click-whatsapp-connection).
- Each AI reply on WhatsApp and each dashboard assistant answer costs `AI_REPLY_CREDIT_COST` credits. With no credits left, messages are still stored but the bot stops replying. A failed reply is refunded. Meta's duplicate deliveries are ignored.

## Roadmap

- [x] WhatsApp Cloud API + Gemini auto-replies, conversation memory
- [x] Dashboard foundation: layout, AI assistant, WhatsApp activity, inbox, AI settings, 4 languages, 162 currencies
- [x] Multi-tenant SaaS: businesses, accounts and roles, super admin, team, credits ledger, sign-up, per-business WhatsApp
- [x] Commerce: parties, contacts (CSV import, tags), items with stock, categories, configurable taxes, sale invoices, purchase bills, payments
- [x] Marketing: WhatsApp templates (submit/sync with Meta), broadcast campaigns (scheduled, tagged audiences), campaign and sales reports
- [x] AI: rolling conversation summary, PDF/DOCX/XLSX/CSV/TXT upload + RAG, multiple AI agents, handoff to human agents in a shared inbox
- [x] WhatsApp onboarding: shared Wasell number with a code, link and QR code per business; one-click connection of a business's own number (Meta Embedded Signup)
- [ ] Online payment for credits
- [ ] Automated tests in the repo, deployment

## Deploy on a VPS

```bash
git clone <your repository URL> wasell && cd wasell/deploy
sudo bash install.sh
```

Everything runs in Docker behind HTTPS on your domain. Details in [deploy/README.md](deploy/README.md).
