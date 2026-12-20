// The color names the server hands out to tags, and what each looks like.
// Neon, to match the accents each view has in theme.css.
export const TAG_COLORS = {
  red: '#ff3b5c',
  orange: '#ff8a1f',
  yellow: '#ffe81a',
  green: '#39ff14',
  teal: '#1affd5',
  blue: '#2ee6ff',
  purple: '#b46bff',
  pink: '#ff4fc0',
};

const UNKNOWN = '#8b8d94';

// `tags` is [{name, color}] from the server. A tag typed a moment ago and not
// saved yet isn't in it, and shows grey until it is.
export function tagColor(tags, name) {
  const found = tags.find((t) => t.name === name);
  return TAG_COLORS[found?.color] || UNKNOWN;
}

// The same tidying the server does, so a chip doesn't change once saved.
export function cleanTag(text) {
  return text
    .trim()
    .toLowerCase()
    .replace(/[^\p{L}\p{N}_/-]+/gu, '-')
    .replace(/^[-/]+|[-/]+$/g, '')
    .slice(0, 30);
}
