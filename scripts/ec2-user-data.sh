#!/bin/bash
# EC2 user data for Amazon Linux 2023: installs Docker, the Compose plugin and git,
# and prepares the EBS-backed data directory owned by the API container user (UID 10001).
set -euxo pipefail

dnf install -y docker git
systemctl enable --now docker
usermod -aG docker ec2-user

COMPOSE_VERSION=v2.29.7
mkdir -p /usr/local/lib/docker/cli-plugins
curl -fsSL "https://github.com/docker/compose/releases/download/${COMPOSE_VERSION}/docker-compose-linux-x86_64" \
  -o /usr/local/lib/docker/cli-plugins/docker-compose
chmod +x /usr/local/lib/docker/cli-plugins/docker-compose

mkdir -p /data
chown 10001:10001 /data
chmod 700 /data
