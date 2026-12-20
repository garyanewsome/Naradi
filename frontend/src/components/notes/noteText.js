export function timeAgo(isoString) {
  if (!isoString) return '';
  const seconds = Math.max(0, Math.floor((Date.now() - new Date(isoString).getTime()) / 1000));
  if (seconds < 60) return 'just now';
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) return `${minutes}m ago`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  return `${days}d ago`;
}

// A note is still one string whose first line is its title (cards, search
// and saving all rely on that) — this just edits it as two fields so the
// title can be styled larger, which a single <textarea> can't do for one line.
export function splitNote(content) {
  const i = content.indexOf('\n');
  return i === -1
    ? { title: content, body: '', hasBody: false }
    : { title: content.slice(0, i), body: content.slice(i + 1), hasBody: true };
}
