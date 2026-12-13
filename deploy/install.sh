#!/usr/bin/env bash
# Installs Wasell on a fresh Ubuntu/Debian VPS, in one go:
#   Docker, the configuration (.env with generated secrets), the containers, HTTPS, daily backups.
#
#   sudo ./install.sh                                   # asks for the domain, email and Gemini key
#   sudo ./install.sh --domain wasell.example.com --email you@example.com --gemini-key AIza... --yes
#   ./install.sh --config-only                           # only writes .env, starts nothing
#
# Safe to run again: an existing .env is kept, containers are rebuilt and restarted.
set -euo pipefail

cd "$(dirname "$(readlink -f "$0")")"
DEPLOY_DIR="$(pwd)"
ORIG_ARGS=("$@")

DOMAIN="${DOMAIN:-}"
EMAIL="${EMAIL:-}"
GEMINI_KEY="${GEMINI_API_KEY:-}"
CONFIG_ONLY=0
ASSUME_YES=0

while [ $# -gt 0 ]; do
  case "$1" in
    --domain) DOMAIN="$2"; shift 2 ;;
    --email) EMAIL="$2"; shift 2 ;;
    --gemini-key) GEMINI_KEY="$2"; shift 2 ;;
    --config-only) CONFIG_ONLY=1; shift ;;
    --yes|-y) ASSUME_YES=1; shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
done

bold() { printf '\033[1m%s\033[0m\n' "$*"; }
info() { printf '\033[32m==>\033[0m %s\n' "$*"; }
warn() { printf '\033[33m!!\033[0m %s\n' "$*" >&2; }
die() { printf '\033[31mxx\033[0m %s\n' "$*" >&2; exit 1; }

interactive() { [ "$ASSUME_YES" -eq 0 ] && [ -t 0 ]; }

ask() { # ask VAR "Question" [default]
  local var="$1" question="$2" default="${3:-}" answer
  if interactive; then
    if [ -n "$default" ]; then read -r -p "$question [$default]: " answer; else read -r -p "$question: " answer; fi
    printf -v "$var" '%s' "${answer:-$default}"
  else
    printf -v "$var" '%s' "$default"
  fi
}

secret() { # 48 hex characters: safe in URLs and .env files
  if command -v openssl >/dev/null 2>&1; then openssl rand -hex 24; else head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n'; fi
}

password() { # 20 letters and digits, easy to type
  local p=""
  while [ "${#p}" -lt 20 ]; do p="$p$(head -c 64 /dev/urandom | tr -dc 'A-HJ-NP-Za-km-z2-9')"; done
  printf '%s' "${p:0:20}"
}

set_key() { # set_key KEY value  -> replaces KEY=... in .env (or appends it)
  if grep -q "^$1=" .env; then
    K="$1" V="$2" awk '{ if (index($0, ENVIRON["K"] "=") == 1) print ENVIRON["K"] "=" ENVIRON["V"]; else print }' .env > .env.tmp
    mv .env.tmp .env
  else
    printf '%s=%s\n' "$1" "$2" >> .env
  fi
}

get_key() { grep -E "^$1=" .env | tail -n1 | cut -d= -f2- || true; }

# ---------------------------------------------------------------- configuration
write_config() {
  if [ -f .env ]; then
    info "Existing configuration kept: $DEPLOY_DIR/.env"
    return
  fi
  bold "Wasell configuration"
  [ -n "$DOMAIN" ] || ask DOMAIN "Domain name pointing to this server (e.g. wasell.example.com)"
  DOMAIN="${DOMAIN#http://}"; DOMAIN="${DOMAIN#https://}"; DOMAIN="${DOMAIN%%/*}"; DOMAIN="${DOMAIN,,}"
  [[ "$DOMAIN" =~ ^[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?(\.[A-Za-z0-9]([A-Za-z0-9-]*[A-Za-z0-9])?)+$ ]] \
    || die "A domain name is required (e.g. wasell.example.com). Pass it with --domain."
  [ -n "$EMAIL" ] || ask EMAIL "Your email (super admin login and HTTPS notices)"
  [[ "$EMAIL" =~ ^[^@[:space:]]+@[^@[:space:]]+\.[^@[:space:]]+$ ]] || die "A valid email is required. Pass it with --email."
  [ -n "$GEMINI_KEY" ] || ask GEMINI_KEY "Gemini API key (https://aistudio.google.com/apikey, Enter to add it later)"

  umask 077
  cp .env.example .env
  set_key DOMAIN "$DOMAIN"
  set_key PUBLIC_URL "https://$DOMAIN"
  set_key ACME_EMAIL "$EMAIL"
  set_key SUPERADMIN_EMAIL "$EMAIL"
  set_key SUPERADMIN_PASSWORD "$(password)"
  set_key POSTGRES_PASSWORD "$(secret)"
  set_key JWT_SECRET_KEY "$(secret)$(secret)"
  set_key EVOLUTION_API_KEY "$(secret)"
  set_key WHATSAPP_VERIFY_TOKEN "$(secret)"
  set_key GEMINI_API_KEY "$GEMINI_KEY"
  chmod 600 .env
  info "Configuration written to $DEPLOY_DIR/.env (secrets generated)"
}

# ---------------------------------------------------------------- server preparation
install_docker() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    info "Docker already installed: $(docker --version)"
    return
  fi
  info "Installing Docker…"
  command -v curl >/dev/null 2>&1 || { apt-get update -y && apt-get install -y curl ca-certificates; }
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker >/dev/null 2>&1 || true
  docker compose version >/dev/null 2>&1 || die "Docker Compose is missing after installing Docker."
}

ensure_swap() {
  # Building the website needs ~2 GB of memory: small VPS get a swap file.
  local mem_mb swap_mb
  mem_mb=$(awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo)
  swap_mb=$(awk '/SwapTotal/ {print int($2/1024)}' /proc/meminfo)
  if [ "$mem_mb" -lt 3500 ] && [ "$swap_mb" -lt 1024 ] && [ ! -f /swapfile ]; then
    info "Adding a 2 GB swap file (the server has ${mem_mb} MB of memory)…"
    fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048 status=none
    chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  fi
}

check_dns() {
  local domain resolved
  domain="$(get_key DOMAIN)"
  resolved="$(getent ahostsv4 "$domain" 2>/dev/null | awk 'NR==1 {print $1}')"
  if [ -z "$resolved" ]; then
    warn "$domain does not resolve yet. Create an A record to this server's IP, or HTTPS will fail."
  elif ! hostname -I 2>/dev/null | tr ' ' '\n' | grep -qx "$resolved"; then
    warn "$domain points to $resolved, which is not an address of this server (fine behind a NAT or proxy; otherwise fix the A record)."
  else
    info "$domain points to this server ($resolved)"
  fi
}

wait_healthy() {
  local service="$1" id status i
  for i in $(seq 1 90); do
    id="$(docker compose ps -q "$service" 2>/dev/null || true)"
    status="$( [ -n "$id" ] && docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id" 2>/dev/null || echo starting)"
    case "$status" in
      healthy|running) return 0 ;;
      unhealthy|exited|dead) break ;;
    esac
    sleep 4
  done
  docker compose logs --tail 40 "$service" >&2 || true
  die "The $service service did not start ($status). Logs are above."
}

install_backups() {
  chmod +x "$DEPLOY_DIR/backup.sh" "$DEPLOY_DIR/update.sh"
  cat > /etc/cron.d/wasell-backup <<CRON
# Daily Wasell database backup, written by install.sh
30 3 * * * root $DEPLOY_DIR/backup.sh >> /var/log/wasell-backup.log 2>&1
CRON
  chmod 644 /etc/cron.d/wasell-backup
  info "Daily backup scheduled at 03:30 in $DEPLOY_DIR/backups"
}

# ---------------------------------------------------------------- main
[ -f .env.example ] || die "Run this script from the deploy folder of the Wasell repository."

if [ "$CONFIG_ONLY" -eq 0 ] && [ "$(id -u)" -ne 0 ]; then
  exec sudo -E bash "$0" ${ORIG_ARGS[@]+"${ORIG_ARGS[@]}"}
fi

write_config
[ "$CONFIG_ONLY" -eq 1 ] && exit 0

install_docker
ensure_swap
check_dns

info "Building and starting Wasell (the first build takes a few minutes)…"
docker compose up -d --build --remove-orphans
wait_healthy postgres
wait_healthy backend
wait_healthy frontend
wait_healthy caddy
install_backups

URL="$(get_key PUBLIC_URL)"
echo
bold "Wasell is running at $URL"
echo "  Super admin:   $(get_key SUPERADMIN_EMAIL)"
echo "  Password:      $(get_key SUPERADMIN_PASSWORD)   (stored in $DEPLOY_DIR/.env)"
echo "  Meta webhook:  $URL/api/webhook   verify token: WHATSAPP_VERIFY_TOKEN in .env"
[ -n "$(get_key GEMINI_API_KEY)" ] || warn "No Gemini key yet: add GEMINI_API_KEY to .env, then run: docker compose up -d"
echo "  The HTTPS certificate is issued on the first visit (a few seconds)."
echo "  Update later with: $DEPLOY_DIR/update.sh"
