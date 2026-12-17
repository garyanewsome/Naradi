import { outline } from '../views/workoutStyles.js';

// Otrera, the workout app, is served from the same machine as Naradi: over
// HTTPS by `tailscale serve` on 8443, on the LAN on port 30090 (Otrera's
// docs/deploy.md). So it is found from the address Naradi was opened at.
export function otreraURL() {
  const { protocol, hostname } = window.location;
  return protocol === 'https:' ? `https://${hostname}:8443` : `http://${hostname}:30090`;
}

export default function OtreraLink({ style }) {
  return (
    <a href={otreraURL()} target="_blank" rel="noreferrer" style={{ ...outline, textDecoration: 'none', padding: '5px 12px', fontSize: 12, ...style }}>
      Open Otrera ↗
    </a>
  );
}
