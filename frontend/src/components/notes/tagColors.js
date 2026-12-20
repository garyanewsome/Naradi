// The color names the server hands out to tags, and what each looks like.
export const TAG_COLORS = {
  red: '#ff6b6b',
  orange: '#ff9f43',
  yellow: '#ffd93d',
  green: '#5ee075',
  teal: '#2fd4c4',
  blue: '#5aa9ff',
  purple: '#b98cff',
  pink: '#ff6fc8',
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
