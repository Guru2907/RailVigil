#!/usr/bin/env bash
# One-time setup of the RailVigil API on a fresh Ubuntu 24.04 EC2 server
# (arm64 t4g.small or x86 t3.small). Run as the default `ubuntu` user:
#
#   curl -fsSL https://raw.githubusercontent.com/Guru2907/RailVigil/main/deploy/aws/setup.sh -o setup.sh
#   bash setup.sh
#
# It installs Python, CPU-only PyTorch and the app, adds 4 GB of swap, and
# sets up nginx (HTTPS plus rate limits) in front of one uvicorn process.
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
sudo mkdir -p "$DATA_ROOT"/{storage,outputs,data,models,uploads}
sudo chown -R railvigil:railvigil "$DATA_ROOT"

echo "==> code"
if [ ! -d "$APP_DIR/.git" ]; then
  sudo git clone --depth 1 "$REPO_URL" "$APP_DIR"
else
  sudo git -C "$APP_DIR" pull --ff-only
fi

echo "==> Python packages (CPU-only PyTorch first, then the app)"
sudo python3 -m venv "$APP_DIR/backend/.venv"
PIP="sudo $APP_DIR/backend/.venv/bin/pip"
$PIP install --upgrade pip
$PIP install torch==2.14.1 torchvision==0.29.1 --index-url https://download.pytorch.org/whl/cpu
$PIP install -r "$APP_DIR/backend/requirements.txt"

echo "==> environment file"
if [ ! -f "$ENV_FILE" ]; then
  sudo cp "$APP_DIR/deploy/aws/railvigil.env.example" "$ENV_FILE"
  sudo chown root:railvigil "$ENV_FILE"
  sudo chmod 640 "$ENV_FILE"
fi

echo "==> service"
sudo cp "$APP_DIR/deploy/aws/railvigil.service" /etc/systemd/system/railvigil.service
sudo systemctl daemon-reload
sudo systemctl enable railvigil

if grep -q '^SECRET_KEY=$' "$ENV_FILE" || grep -q '^DATABASE_URL=$' "$ENV_FILE"; then
  echo
  echo "Stopped: fill in $ENV_FILE first (sudo nano $ENV_FILE), copy the model"
  echo "weights to $DATA_ROOT/models, then run this script again."
  exit 0
fi

echo "==> nginx with HTTPS for this server's sslip.io name"
PUBLIC_IP=$(curl -fsS https://checkip.amazonaws.com | tr -d '[:space:]')
HOST="${PUBLIC_IP//./-}.sslip.io"
sudo sed "s/__HOST__/$HOST/g" "$APP_DIR/deploy/aws/nginx.conf" | sudo tee /etc/nginx/sites-available/railvigil >/dev/null
sudo ln -sf /etc/nginx/sites-available/railvigil /etc/nginx/sites-enabled/railvigil
sudo rm -f /etc/nginx/sites-enabled/default
if [ ! -d "/etc/letsencrypt/live/$HOST" ]; then
  # Port 80 only, until the certificate exists
  sudo sed -n '/# --- http ---/,/# --- end http ---/p' /etc/nginx/sites-available/railvigil \
    | sudo tee /etc/nginx/sites-enabled/railvigil >/dev/null
  sudo nginx -t && sudo systemctl reload nginx
  sudo mkdir -p /var/www/letsencrypt
  sudo certbot certonly --webroot -w /var/www/letsencrypt -d "$HOST" \
    --non-interactive --agree-tos --register-unsafely-without-email
  sudo ln -sf /etc/nginx/sites-available/railvigil /etc/nginx/sites-enabled/railvigil
fi
sudo nginx -t && sudo systemctl reload nginx

echo "==> start"
sudo systemctl restart railvigil
sleep 5
curl -fsS "https://$HOST/api/health" && echo
echo
echo "API is live at https://$HOST/api"
echo "Put https://$HOST into frontend/vercel.json (docs/DEPLOY.md, step 7)."
