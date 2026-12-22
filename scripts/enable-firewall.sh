#!/usr/bin/env bash
# Turns on the homelab's firewall (ufw). Run with sudo, once.
#
# It turns itself off again after 10 minutes unless you confirm, so a mistake
# can't lock you out. To undo it later: sudo ufw disable
#
# Closed to the home network afterwards: the services that run directly on the
# host (Ollama, Iris, status, CodebaseSearcher, vault-keeper, audio jobs, ...).
# Still open there: anything published by K3s or Docker (Naradi, Otrera,
# Kavita, SearXNG, Hindsight), which bypasses ufw.
set -euo pipefail

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo." >&2; exit 1; }
LAN="${LAN:-192.168.1.0/24}"

# First, so the safety net exists before anything changes.
systemd-run --unit=ufw-rollback --on-active=10min /usr/sbin/ufw disable

ufw default deny incoming
ufw default allow outgoing
ufw default allow routed                  # K3s and Docker forward traffic
ufw allow in on tailscale0
ufw allow in on cni0
ufw allow in on flannel.1
ufw allow from 10.42.0.0/16               # K3s pods
ufw allow from 10.43.0.0/16               # K3s services
ufw allow from 172.16.0.0/12              # Docker containers (Hindsight -> Ollama)
ufw allow 41641/udp                       # Tailscale direct connections

for from in "$LAN" fe80::/10; do
  ufw allow from "$from" to any port 22,139,445 proto tcp        # SSH, file sharing
done
ufw allow from "$LAN" to any port 47984,47989,48010 proto tcp    # Wolf game streaming
ufw allow from "$LAN" to any port 47999,48100,48200 proto udp

ufw --force enable
ufw status verbose

echo
echo "Now check SSH (from a NEW window), Naradi and the file share."
echo "If they work, keep the firewall with:  sudo systemctl stop ufw-rollback.timer"
