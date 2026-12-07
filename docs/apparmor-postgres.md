# AppArmor profile for planner-postgres

`k8s/planner-postgres.yaml` used to set `appArmorProfile: Unconfined` on the
pod. It now uses a profile that is the containerd default plus the one signal
rule Postgres needs. **Done 2026-12-06:** installed, tried in complain mode (no
ALLOWED lines), then enforced; Postgres came back Running in 6 seconds after
two forced deletes. The steps below are how it was done, and how to redo it on
a new server.

The profile is `k8s/apparmor/naradi-postgres`; the helper is
`scripts/apparmor-postgres.sh`. Run both on the homelab server, from the repo.

1. **Look first.** `scripts/apparmor-postgres.sh check` lists AppArmor denials
   on the node for every pod. If other pods show denials, tell Claude: they
   would need their own rule (none known today).
2. **Load it in complain mode.** `scripts/apparmor-postgres.sh install`.
   Complain mode blocks nothing; it only logs.
3. **Try it on the pod.** Edit `k8s/planner-postgres.yaml`: replace
   `type: Unconfined` with
   `type: Localhost` and `localhostProfile: naradi-postgres`, then
   `kubectl apply -f k8s/planner-postgres.yaml`. Once it is Running 1/1, run
   `scripts/apparmor-postgres.sh check`: any `ALLOWED` lines for
   `naradi-postgres` are things enforce mode would block. Then the real test:
   `kubectl delete pod -l app=planner-postgres --grace-period=0 --force` (an
   unclean stop) and confirm it comes back Running 1/1 with no
   "could not signal for checkpoint" in `kubectl logs`.
4. **Enforce.** If the log is clean: `scripts/apparmor-postgres.sh enforce`,
   repeat the forced-delete test, then commit the manifest change.

Back out at any time: set the pod back to `type: Unconfined`, apply, then
`scripts/apparmor-postgres.sh remove`.

Note the profile has to exist on the node before the pod starts, or the pod
will not start (`kubectl describe pod` says so). That is why `install` comes
first and why a reboot is safe: the profile is copied into `/etc/apparmor.d`
and loaded at boot.
