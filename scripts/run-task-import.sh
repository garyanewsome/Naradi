#!/usr/bin/env bash
# Runs the nightly Obsidian -> Todo import now, instead of waiting for 23:30.
# Run on the homelab. Safe to repeat: tasks already imported are skipped.
#
#   scripts/run-task-import.sh
#
# Note the import reads Athenaeum's copy of the vault, which syncs hourly.
set -euo pipefail

export KUBECONFIG="${KUBECONFIG:-$HOME/.kube/config}"

job="vault-tasks-manual-$(date +%Y%m%d-%H%M%S)"
kubectl create job "$job" --from=cronjob/vault-tasks-import

if ! kubectl wait --for=condition=complete "job/$job" --timeout=300s; then
  echo "The import did not finish. The job is left in place for a look:" >&2
  kubectl logs "job/$job" >&2 || true
  echo "Remove it with: kubectl delete job $job" >&2
  exit 1
fi

kubectl logs "job/$job"
kubectl delete job "$job"
