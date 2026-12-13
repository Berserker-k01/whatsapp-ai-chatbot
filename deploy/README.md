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
