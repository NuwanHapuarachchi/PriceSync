#!/bin/bash
set -eux

dnf update -y
dnf install -y docker git amazon-ssm-agent
systemctl enable --now amazon-ssm-agent
systemctl enable --now docker
usermod -aG docker ec2-user

# INF-H6 fix: install docker compose v2 as CLI plugin (not standalone v1 binary)
mkdir -p /usr/local/lib/docker/cli-plugins
curl -SL "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

# Install Docker Buildx CLI plugin (required by docker compose build)
curl -SL "https://github.com/docker/buildx/releases/download/v0.20.0/buildx-v0.20.0.linux-amd64" \
  -o /usr/local/lib/docker/cli-plugins/docker-buildx
chmod +x /usr/local/lib/docker/cli-plugins/docker-buildx

# INF-H5: add swap for browser memory headroom
dd if=/dev/zero of=/swapfile bs=1M count=4096
chmod 600 /swapfile
mkswap /swapfile
swapon /swapfile
echo "/swapfile swap swap defaults 0 0" >> /etc/fstab

mkdir -p /opt/pricesync
# INF-H1 fix: include S3_EVIDENCE_BUCKET and ENVIRONMENT=production
cat > /opt/pricesync/.env <<'ENVEOF'
POSTGRES_USER=${postgres_user}
POSTGRES_PASSWORD=${postgres_password}
POSTGRES_DB=${postgres_db}
POSTGRES_HOST=${postgres_host}
POSTGRES_PORT=${postgres_port}
REDIS_URL=${redis_url}
ENVIRONMENT=${environment}
S3_EVIDENCE_BUCKET=pricesync-evidence-${environment}
# Add Torch Labs credentials after provisioning:
# TORCH_USERNAME=your_username
# TORCH_PASSWORD=your_password
# TORCH_API_KEY=your_api_key
# SECRET_KEY=your_secret_key_32_chars_minimum
ENVEOF
chmod 600 /opt/pricesync/.env
chown ec2-user:ec2-user /opt/pricesync/.env

# Docker prune timer to prevent disk full (INF-H4)
cat > /etc/systemd/system/docker-prune.timer <<'TIMER'
[Unit]
Description=Docker system prune timer

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
TIMER

cat > /etc/systemd/system/docker-prune.service <<'SERVICE'
[Unit]
Description=Docker system prune

[Service]
Type=oneshot
ExecStart=/usr/bin/docker system prune -af --filter "until=72h"
SERVICE

systemctl enable --now docker-prune.timer

# Deploy app via CI/CD artifact or git clone, then:
#   ENV_FILE=/opt/pricesync/.env docker compose -f docker-compose.prod.yml up -d --build
echo "PriceSync EC2 bootstrap complete — managed RDS/ElastiCache env written to /opt/pricesync/.env"
