# Deploy Wasell on a VPS

One script installs everything on a fresh Ubuntu or Debian server:
- Docker;
- the configuration, with generated secrets;
- the website and dashboard;
- the API and PostgreSQL;
- the QR code gateway (Evolution API);
- HTTPS (Caddy, Let's Encrypt);
- a daily database backup.

## Before you start

- A VPS with **Ubuntu 22.04/24.04 or Debian 12**, at least **2 GB of memory** and 20 GB of disk. With less memory, the script adds swap.
- A **domain name** with an **A record** pointing to the VPS's IP, for example `wasell.example.com`.
- **Ports 80 and 443 open**. If you use a firewall: `ufw allow 22,80,443/tcp`.
- Optional: a **Gemini API key** (free at https://aistudio.google.com/apikey). The AI assistant needs it, but you can add it later.

## Install

```bash
git clone <your repository URL> wasell
cd wasell/deploy
sudo bash install.sh
```

The script asks for three things:
- the domain;
- your email, which becomes the super admin login;
- the Gemini key.

The first build takes 5 to 10 minutes. At the end, the script prints the URL, the super admin email and the super admin password. The password is also kept in `deploy/.env`.

To install without questions:

```bash
sudo bash install.sh --domain wasell.example.com --email you@example.com --gemini-key AIza... --yes
```

## What runs

| Service | Role | Reachable from the internet |
|---|---|---|
| caddy | HTTPS, routing | yes, ports 80/443 |
| frontend | website, dashboard (Next.js) | through Caddy: `https://DOMAIN/` |
| backend | API (FastAPI); runs database migrations at each start | through Caddy: `https://DOMAIN/api/` |
| postgres | databases `wasell` and `evolution` | no |
| evolution | WhatsApp gateway for "link by QR code" | no, only the backend uses it |
| redis | cache of the gateway | no |

## Everyday commands (from `deploy/`)

| What | Command |
|---|---|
| State of the services | `docker compose ps` |
| Logs of the API | `docker compose logs -f backend` |
| Apply a change made in `.env` | `docker compose up -d` |
| Update to the latest code | `sudo ./update.sh` (backs up, pulls, rebuilds, restarts) |
| Back up now | `sudo ./backup.sh` → `deploy/backups/` |
| Stop / start | `docker compose stop` / `docker compose start` |

> If you change the domain (`DOMAIN` and `PUBLIC_URL`), rebuild: `docker compose up -d --build`. The website has the API address built in.

## WhatsApp

**QR code.** This works right away, with nothing to configure. Each business scans its code under Settings → WhatsApp, or on the welcome screen after sign-up.

**Official number (Meta).** Put the `WHATSAPP_*` and `META_*` values in `.env`, then run `docker compose up -d`. In the Meta app, set:
- webhook URL: `https://DOMAIN/api/webhook`;
- verify token: `WHATSAPP_VERIFY_TOKEN` from `.env`.

## Subscriptions and credits

- **Plans.** The first deployment creates three 30-day plans: Starter (5,000 F CFA, 1,500 credits), Pro (12,500 F CFA, 5,000 credits) and Business (30,000 F CFA, 15,000 credits). Check their prices before you open: you can edit, hide or delete them, or add others, as super admin under **Subscriptions** (`/admin/plans`). Later deployments never change them. Each plan has a price in F CFA, a number of credits and a period, usually 30 days. A price of 0 means the plan is not sold online and you assign it yourself.
- **Period credits.** A subscription gives the plan's credits for one period. Credits left at the end of the period expire. Nothing is debited automatically: the business renews by paying again, and a renewal during the period is added after the current end.
- **Extra credits.** During an active subscription, a business can buy extra credit packs. These credits never expire. Plan credits are used first.
- **When a period ends.** If the business does not renew, its AI assistant pauses: no AI replies on WhatsApp, no assistant, no campaigns. Its dashboard stays available.
- **New businesses.** They start with 100 welcome credits and no subscription.
- **From a business's page, you can:**
  - assign a plan without online payment (cash, gift, trial), and record the amount received if there is one;
  - extend the period;
  - end the subscription.
- **Revenue** (`/admin/revenue`). Money collected by month and year, MRR and ARR, clients who pay, must renew or left, and a CSV export. Only live payments count: Tchin, plus the amounts you record yourself. Test payments and plans assigned without an amount are left out.

## Selling credits (Tchin)

Businesses pay for subscriptions and extra credit packs on the **Credits** page. They pay by Mobile Money (Togo, Benin, Burkina Faso, Côte d'Ivoire, Senegal) or crypto, in F CFA, in Tchin's payment window, without leaving the page.

1. In `.env`, set:
   - `TCHIN_PUBLIC_KEY` and `TCHIN_PRIVATE_KEY`;
   - your packs in `CREDIT_PACKS` (`credits:price`, for example `500:2500`).

   Then run `docker compose up -d`.
2. Try it with `TCHIN_ENV=test` (no real money), then switch to `TCHIN_ENV=live`.

Credits are added only when Tchin confirms the payment, and only once per payment. Confirmation comes either from a signed webhook (sent automatically to `https://DOMAIN/api/webhook/tchin`) or from a status check with Tchin. Payments made in test mode never add credits on a live platform.

## Backups and restore

Every night at 03:30, `backup.sh` dumps both databases to `deploy/backups/`. It keeps them `BACKUP_KEEP_DAYS` days, 14 by default. Copy that folder to another machine from time to time: a backup kept on the server itself does not protect you if you lose the server.

To restore a dump:

```bash
docker compose stop backend evolution
gunzip -c backups/wasell-YYYYMMDD-HHMMSS.sql.gz | docker compose exec -T postgres psql -U wasell -d postgres
docker compose start backend evolution
```

WhatsApp sessions linked by QR code live in the `evolution_instances` volume. After a move to a new server, businesses scan their code again.

## Security

- `deploy/.env` holds every secret. It is readable by root only and ignored by git. Never share it.
- PostgreSQL, Redis and the gateway have no public port.
- Keep the server up to date: `apt update && apt upgrade`.
