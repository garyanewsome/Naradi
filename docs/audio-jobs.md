# Audio jobs by chat

Naradi can ask the audioforge job server (the `audio-scripts` repo) to split a
song into stems or make MIDI from it.

## Set up (once, on the homelab)

The job server must already be installed (`audio-scripts/docs/homelab.md`).
Give Naradi its token, straight from the file so it's never shown:

```bash
kubectl create secret generic naradi-audioforge-secret --from-file=token=$HOME/.config/audioforge/token
```

```bash
cd ~/Naradi && git pull && kubectl apply -f k8s/naradi-api.yaml && ./deploy.sh
```

## Use

1. Copy songs into `audio-inbox` on the storage share.
2. In chat: "split Dreams into stems", "MIDI of the bass take", "MIDI of each
   stem of Dreams", "split Dreams with a guitar stem" (the 6-stem model).
3. Ask "is my split done?". Results land in `audio-jobs/stems/<song>` or
   `audio-jobs/midi/<song>`.

- MIDI of a file as it is runs on the CPU straight away. Stem splits wait for
  the chat model to leave the GPU (a few minutes after you stop chatting), and
  run on the CPU after 10 minutes of waiting.
- Naradi doesn't message you when a job finishes.
- It starts a job only for a file you named, or the only one in the inbox.

If the job server's address differs, set `AUDIOFORGE_URL` in
`k8s/naradi-api.yaml`.
