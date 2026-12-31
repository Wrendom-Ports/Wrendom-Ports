#!/bin/bash
set -euo pipefail

echo "=== Purple Team Labs: provisioning VM ==="

export DEBIAN_FRONTEND=noninteractive
apt-get update -y

apt-get install -y \
  python3 \
  python3-flask \
  hydra \
  curl \
  gnupg \
  apt-transport-https \
  lsb-release

if ! command -v /var/ossec/bin/wazuh-control &> /dev/null; then
  curl -s https://packages.wazuh.com/key/GPG-KEY-WAZUH | gpg --no-default-keyring --keyring gnupg-ring:/usr/share/keyrings/wazuh.gpg --import
  chmod 644 /usr/share/keyrings/wazuh.gpg
  echo "deb [signed-by=/usr/share/keyrings/wazuh.gpg] https://packages.wazuh.com/4.x/apt/ stable main" \
    > /etc/apt/sources.list.d/wazuh.list
  apt-get update -y
  apt-get install -y wazuh-manager
  systemctl daemon-reload
  systemctl enable wazuh-manager
  systemctl start wazuh-manager
fi

echo "=== Provisioning complete ==="
echo "Wazuh manager status:"
systemctl is-active wazuh-manager || true
