#!/usr/bin/env bash
# Provisions a fresh Ubuntu 22.04+ VM for the Real-Time Energy Monitor.
#
# Idempotent — safe to re-run. Does NOT clone the repo or fill in .env.
#
# Usage (on the VM, as root or a sudoer):
#   curl -fsSL https://raw.githubusercontent.com/<you>/<repo>/main/deploy/setup-vm.sh | bash
# or, if you've already cloned:
#   sudo bash deploy/setup-vm.sh

set -euo pipefail

log() { printf '\033[1;36m▶ %s\033[0m\n' "$*"; }

require_root() {
  if [ "$(id -u)" -ne 0 ]; then
    echo "This script needs sudo." >&2
    exit 1
  fi
}

install_docker() {
  if command -v docker >/dev/null 2>&1; then
    log "Docker already installed: $(docker --version)"
    return
  fi
  log "Installing Docker via get.docker.com"
  curl -fsSL https://get.docker.com | sh
  systemctl enable --now docker
}

configure_swap() {
  if swapon --show | grep -q .; then
    log "Swap already configured"
    return
  fi
  log "Creating 4 GB swap file (cushion for Spark spikes)"
  fallocate -l 4G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
}

configure_firewall() {
  if ! command -v ufw >/dev/null 2>&1; then
    log "Installing ufw"
    apt-get update -y && apt-get install -y ufw
  fi
  log "Configuring firewall (allow 22, 80, 443)"
  ufw --force reset
  ufw default deny incoming
  ufw default allow outgoing
  ufw allow 22/tcp comment 'SSH'
  ufw allow 80/tcp comment 'HTTP (Caddy auto-redirects to HTTPS)'
  ufw allow 443/tcp comment 'HTTPS'
  ufw --force enable
  ufw status verbose
}

configure_unattended_upgrades() {
  log "Enabling unattended security upgrades"
  apt-get install -y unattended-upgrades
  dpkg-reconfigure -fnoninteractive unattended-upgrades
}

create_app_user() {
  if id energy >/dev/null 2>&1; then
    log "User 'energy' already exists"
  else
    log "Creating non-root user 'energy'"
    useradd -m -s /bin/bash -G docker energy
  fi
}

require_root
log "Updating apt cache"
apt-get update -y
apt-get install -y curl ca-certificates git make jq

install_docker
configure_swap
configure_firewall
configure_unattended_upgrades
create_app_user

cat <<'EOF'

────────────────────────────────────────────────────────────────────────────
✅ VM provisioned.

Next steps (run as 'energy' or with `sudo -u energy bash`):

  1. Clone the repo:
       sudo -u energy git clone https://github.com/<you>/<repo>.git /home/energy/app

  2. Generate a basic-auth password hash:
       docker run --rm caddy:2-alpine caddy hash-password
     (it'll prompt for a password and print the bcrypt hash)

  3. Create .env at /home/energy/app/.env  (copy from .env.example):
       ENTSOE_SECURITY_TOKEN=...
       PUBLIC_HOSTNAME=yourname.duckdns.org
       ADMIN_USERNAME=admin
       ADMIN_PASSWORD_HASH='$2a$14$...'   ← use single quotes
       ACME_EMAIL=you@example.com

  4. Point your DuckDNS subdomain at this VM's public IP.
     (Set the A record on duckdns.org, then wait a minute.)

  5. Bring it up:
       cd /home/energy/app && make deploy-up

  6. Verify:
       make health

  7. Open: https://yourname.duckdns.org
────────────────────────────────────────────────────────────────────────────
EOF
