#!/bin/bash
set -eux

dnf update -y
dnf install -y docker git
systemctl enable --now docker
usermod -aG docker ec2-user
curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" \
  -o /usr/local/bin/docker-compose
chmod +x /usr/local/bin/docker-compose

mkdir -p /opt/pricesync
cat > /opt/pricesync/.env <<'ENVEOF'
POSTGRES_USER=${postgres_user}
POSTGRES_PASSWORD=${postgres_password}
POSTGRES_DB=${postgres_db}
POSTGRES_HOST=${postgres_host}
POSTGRES_PORT=${postgres_port}
REDIS_URL=${redis_url}
ENVIRONMENT=${environment}
ENVEOF
chmod 600 /opt/pricesync/.env
chown ec2-user:ec2-user /opt/pricesync/.env

# Deploy app via CI/CD artifact or git clone, then:
#   ENV_FILE=/opt/pricesync/.env docker compose -f docker-compose.prod.yml up -d --build
echo "PriceSync EC2 bootstrap complete — managed RDS/ElastiCache env written to /opt/pricesync/.env"
