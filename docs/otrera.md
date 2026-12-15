# Lifts and activities from Otrera

Walks, rides and other activities are logged in Otrera, the workout app. Naradi
reads them through Otrera's API for the Fitness page, Trends, the weekly recap,
chat and the Claude connector. It can't add or change them. Lifting is read the
same way (below).

## Lifts

The spreadsheet is still the main record while the app is on trial, so Naradi
combines the two by date:

- A date with lifting in Otrera shows Otrera's sets only, even if Naradi also
  has some for it, once an Otrera workout that day is finished. If every
  Otrera workout that day is still in progress and Naradi has its own record,
  Naradi's shows instead, so a half-logged workout never hides a fuller one.
- Every other date shows Naradi's own: the spreadsheet import and pasted
  workouts, which work as before and keep writing to Naradi's tables. Nothing
  there is changed or removed.
- Without a token, or if Otrera can't be reached, only Naradi's own show, with
  a line saying so.

One consequence: a workout only partly logged in Otrera hides that date's fuller
record from the spreadsheet. Delete the session in Otrera to get it back.

Warm-up exercises of a day are left out. Names are matched by Otrera's names and
aliases, and by the "same as" links made in Naradi.

Naradi asks `GET /v1/sessions`, `/v1/sessions/{id}`, `/v1/exercises` and
`/v1/programs/{id}` (day names, warm-ups, rep targets), and does its own totals
and personal bests over the combined sets. Reads are reused for 30 seconds, and
an older session's sets for up to an hour unless its totals change.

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
- `OTRERA_TOKEN`: the token above. Without it, activities show as unavailable
  and lifting comes from Naradi's own records only.

If Otrera can't be reached, everything else keeps working and the places that
show activities say why they are missing.

The old `activities` table in Naradi's database is kept as a record of what was
logged before; nothing reads or writes it.
