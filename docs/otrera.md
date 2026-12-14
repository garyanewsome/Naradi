# Activities from Otrera

Walks, rides and other activities are logged in Otrera, the workout app. Naradi
reads them through Otrera's API for the Fitness page, Trends, the weekly recap,
chat and the Claude connector. It can't add or change them.

## Set up (once, on the homelab)

1. Make Naradi a token that can only read:

   ```bash
   kubectl exec deployment/otrera-api -- python -m otrera token create --name naradi --scopes read
   ```

2. Store it (paste the token in place of `TOKEN`):

   ```bash
   kubectl create secret generic naradi-otrera-secret --from-literal=token=TOKEN
   ```

3. Before the first deploy that reads from Otrera, copy over any activity
   logged in Naradi since the last copy (from the Otrera folder). Naradi shows
   only what is in Otrera, and the script can't see Naradi's old entries once
   the new Naradi is running:

   ```bash
   python3 scripts/copy_naradi_activities.py
   ```

   It lists what it would copy before doing it. A walk already logged in
   Otrera is skipped only if date, name, time and distance all match, so check
   the list for walks that are there under a slightly different time.

4. Deploy Naradi, then apply the manifest (from the Naradi folder). `deploy.sh`
   only replaces the image, so without this Naradi never gets the token:

   ```bash
   ./deploy.sh
   ```

   ```bash
   kubectl apply -f k8s/naradi-api.yaml
   ```

## Configuration

- `OTRERA_URL`: where Otrera is. Set in `k8s/naradi-api.yaml`; a local run
  defaults to `http://192.168.1.157:30090`.
- `OTRERA_TOKEN`: the token above. Without it, activities show as unavailable.

If Otrera can't be reached, everything else keeps working and the places that
show activities say why they are missing.

The old `activities` table in Naradi's database is kept as a record of what was
logged before; nothing reads or writes it.
