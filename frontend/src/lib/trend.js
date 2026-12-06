// A smoothed line through weigh-ins: each point leans 30% on the newest
// reading and 70% on the running value, so daily water swings flatten out and
// the direction shows. Two scales (home, Planet Fitness) are each smoothed on
// their own, never mixed.
const ALPHA = 0.3;

// points: [{ date, [key]: number | null }], oldest first. Returns [{ date, value }]
// for the points that have a reading.
export function smooth(points, key) {
  const out = [];
  let running = null;
  points.forEach((point) => {
    const value = point[key];
    if (value === null || value === undefined) return;
    running = running === null ? value : ALPHA * value + (1 - ALPHA) * running;
    out.push({ date: point.date, value: running });
  });
  return out;
}

// How far the smoothed line moved from its first point to its last, or null
// with fewer than two readings.
export function trendChange(points, key) {
  const line = smooth(points, key);
  if (line.length < 2) return null;
  return { from: line[0].value, to: line[line.length - 1].value, change: line[line.length - 1].value - line[0].value };
}
