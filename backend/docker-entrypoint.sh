#!/bin/sh
# Brings the database schema up to date, then serves the API.
# One worker only: the QR sending limits and the campaign runner live in this process's memory.
set -e
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1 --proxy-headers --forwarded-allow-ips '*'
