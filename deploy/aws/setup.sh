#!/usr/bin/env bash
# One-time setup of the RailVigil API on a fresh Ubuntu 24.04 EC2 server
# (arm64 t4g.small or x86 t3.small). Run as the default `ubuntu` user:
#
#   curl -fsSL https://raw.githubusercontent.com/Guru2907/RailVigil/main/deploy/aws/setup.sh -o setup.sh
#   bash setup.sh
#
# It installs Python, CPU-only PyTorch, the app and PostgreSQL 17 + PostGIS,
# adds 4 GB of swap, sets up nginx (HTTPS plus rate limits) in front of one
# uvicorn process, and a nightly database backup.
# Secrets are NOT in this script: it creates /etc/railvigil.env from the
# example and stops, and you fill in the values (docs/DEPLOY.md, step 5).
# Safe to run again; it skips what is already done.
set -euo pipefail

REPO_URL="https://github.com/Guru2907/RailVigil.git"
APP_DIR=/opt/railvigil
DATA_ROOT=/var/lib/railvigil
ENV_FILE=/etc/railvigil.env

echo "==> swap (4 GB) so the models never run the 2 GB server out of memory"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 4G /swapfile
  sudo chmod 600 /swapfile
  sudo mkswap /swapfile
  sudo swapon /swapfile
  echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

echo "==> system packages"
sudo apt-get update -y
sudo apt-get install -y python3-venv python3-pip git nginx certbot python3-certbot-nginx \
  libgl1 libglib2.0-0 unattended-upgrades

echo "==> app user and folders"
id railvigil >/dev/null 2>&1 || sudo useradd --system --home "$DATA_ROOT" --shell /usr/sbin/nologin railvigil
sudo mkdir -p "$DATA_ROOT"/{storage,outputs,data,models,uploads,.config}
sudo chown -R railvigil:railvigil "$DATA_ROOT"

echo "==> code"
if [ ! -d "$APP_DIR/.git" ]; then
  sudo git clone --depth 1 "$REPO_URL" "$APP_DIR"
else
  sudo git -C "$APP_DIR" pull --ff-only
fi

echo "==> database on this server"
bash "$APP_DIR/deploy/aws/postgres.sh"

echo "==> Python packages (CPU-only PyTorch first, then the app)"
sudo python3 -m venv "$APP_DIR/backend/.venv"
PIP="sudo $APP_DIR/backend/.venv/bin/pip"
$PIP install --upgrade pip
$PIP install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cpu
$PIP install -r "$APP_DIR/backend/requirements.txt"

echo "==> environment file"
if ! sudo test -f "$ENV_FILE"; then
  sudo cp "$APP_DIR/deploy/aws/railvigil.env.example" "$ENV_FILE"
fi
sudo chown root:railvigil "$ENV_FILE"
sudo chmod 640 "$ENV_FILE"
sudo sed -i 's/\r$//' "$ENV_FILE"   # a file written on Windows breaks values that end a line

echo "==> services (API and nightly backup)"
sudo cp "$APP_DIR/deploy/aws/railvigil.service" /etc/systemd/system/railvigil.service
sudo cp "$APP_DIR/deploy/aws/railvigil-backup.service" "$APP_DIR/deploy/aws/railvigil-backup.timer" /etc/systemd/system/
sudo chmod 755 "$APP_DIR/deploy/aws/backup.sh"
sudo systemctl daemon-reload
sudo systemctl enable railvigil
sudo systemctl enable --now railvigil-backup.timer

# The file is readable by root only, so check it with sudo.
if sudo grep -qE '^(SECRET_KEY|CORS_ORIGINS)=$' "$ENV_FILE"; then
  echo
  echo "Stopped: fill in $ENV_FILE first (sudo nano $ENV_FILE), copy the model"
  echo "weights to $DATA_ROOT/models, then run this script again."
  exit 0
fi

echo "==> nginx with HTTPS for this server's sslip.io name"
PUBLIC_IP=$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')
HOST="${PUBLIC_IP//./-}.sslip.io"
SITE=/etc/nginx/sites-available/railvigil
ENABLED=/etc/nginx/sites-enabled/railvigil
sudo rm -f /etc/nginx/sites-enabled/default
sudo sed "s/__HOST__/$HOST/g" "$APP_DIR/deploy/aws/nginx.conf" | sudo tee "$SITE" >/dev/null
if ! sudo test -d "/etc/letsencrypt/live/$HOST"; then
  # Until the certificate exists, serve only the port-80 part. Remove the link
  # first: writing through it would overwrite the full config.
  sudo rm -f "$ENABLED"
  sudo sed -n '/# --- http ---/,/# --- end http ---/p' "$SITE" | sudo tee "$ENABLED" >/dev/null
  sudo nginx -t && sudo systemctl reload nginx
  sudo mkdir -p /var/www/letsencrypt
  sudo certbot certonly --webroot -w /var/www/letsencrypt -d "$HOST" \
    --non-interactive --agree-tos --register-unsafely-without-email
fi
sudo rm -f "$ENABLED"
sudo ln -s "$SITE" "$ENABLED"
sudo nginx -t && sudo systemctl reload nginx

echo "==> start"
sudo systemctl restart railvigil
for _ in $(seq 1 30); do
  curl -fsS "https://$HOST/api/health" && break
  sleep 3
done
echo
echo "API is live at https://$HOST/api"
echo "Put $HOST into frontend/vercel.json (docs/DEPLOY.md, step 7)."
