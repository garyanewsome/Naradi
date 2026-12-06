// Browser MediaRecorder output varies (webm/opus in Chrome/Firefox, mp4/aac
// in Safari) — pick whatever the browser actually supports and use a
// matching extension so the backend's extension-based upload classifier
// (see main.py's _UPLOAD_KINDS) recognizes it correctly.
export function pickAudioMimeType() {
  const candidates = [
    ['audio/webm;codecs=opus', 'webm'],
    ['audio/webm', 'webm'],
    ['audio/mp4', 'm4a'],
    ['audio/ogg;codecs=opus', 'ogg'],
  ];
  for (const [mime, ext] of candidates) {
    if (window.MediaRecorder?.isTypeSupported?.(mime)) return { mime, ext };
  }
  return { mime: '', ext: 'webm' };
}
