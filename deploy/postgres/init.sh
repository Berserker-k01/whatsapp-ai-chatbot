#!/bin/sh
# Runs once, when the PostgreSQL volume is created: the QR gateway gets its own database.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -c "CREATE DATABASE evolution;"
