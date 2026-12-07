#!/usr/bin/env bash
# Run on the homelab server (needs sudo): installs the AppArmor profile that
# lets planner-postgres signal its own processes, replacing "Unconfined".
#
#   scripts/apparmor-postgres.sh check      # list AppArmor denials on the node (all pods)
#   scripts/apparmor-postgres.sh install    # load the profile in COMPLAIN mode
#   scripts/apparmor-postgres.sh enforce    # switch the loaded profile to enforce
#   scripts/apparmor-postgres.sh remove     # unload it (set the pod back to Unconfined first)
#
# Steps are in docs/apparmor-postgres.md. The profile is not persistent across
# reboots until `install` / `enforce` also copies it into /etc/apparmor.d.
set -euo pipefail
cd "$(dirname "$0")/.."
PROFILE=k8s/apparmor/naradi-postgres
TARGET=/etc/apparmor.d/naradi-postgres

case "${1:-}" in
  check)
    sudo dmesg | grep 'apparmor=' | grep -E 'DENIED|ALLOWED' | tail -40 || echo "No AppArmor denials in dmesg."
    ;;
  install)
    sudo cp "$PROFILE" "$TARGET"
    sudo apparmor_parser -r -W "$TARGET"
    sudo aa-status | grep -n naradi-postgres
    ;;
  enforce)
    sudo sed 's/,complain)/)/' "$PROFILE" | sudo tee "$TARGET" >/dev/null
    sudo apparmor_parser -r -W "$TARGET"
    sudo aa-status | grep -n naradi-postgres
    ;;
  remove)
    sudo apparmor_parser -R "$TARGET" || true
    sudo rm -f "$TARGET"
    ;;
  *)
    sed -n '2,10p' "$0"; exit 1;;
esac
