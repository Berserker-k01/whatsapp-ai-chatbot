# Evolution API for Wasell (QR code connection)

Unofficial WhatsApp gateway used when a business links its own WhatsApp by QR code.
Not approved by Meta: numbers can be banned. See "Phase 9" in `backend/README.md`.

```bash
cp .env.example .env        # then put a long random AUTHENTICATION_API_KEY
docker compose up -d        # Evolution API on http://localhost:8080 (manager UI at /manager)
```

Put the same key in `backend/.env` as `EVOLUTION_API_KEY`, with `EVOLUTION_API_URL=http://localhost:8080`.
In production, run it on a server next to the API, keep port 8080 private, and set
`EVOLUTION_WEBHOOK_BASE_URL` to an address the container can reach.
