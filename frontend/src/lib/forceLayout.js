// A small force-directed layout for the notes graph: notes push apart, joined
// notes pull together (harder when more alike), and everything drifts gently
// to the middle so unconnected notes don't fly off. Positions are in
// arbitrary units around (0, 0).

const REPEL = 700;
const REPEL_RANGE = 120;
const LOOSE_RANGE = 24;
const GRAVITY = 0.04;
const SPRING = 0.05;
const DAMPING = 0.82;

export function createLayout(nodes, edges) {
  const index = new Map(nodes.map((n, i) => [n.id, i]));
  const points = nodes.map((_, i) => {
    // A sunflower spread: no two start on the same spot.
    const angle = i * 2.399963;
    const radius = 14 * Math.sqrt(i + 1);
    return { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius, vx: 0, vy: 0 };
  });
  const links = edges
    .map((e) => ({ a: index.get(e.a), b: index.get(e.b), weight: e.weight, kind: e.kind }))
    .filter((l) => l.a !== undefined && l.b !== undefined);
  const loose = nodes.map((_, i) => !links.some((l) => l.a === i || l.b === i));
  let alpha = 1;

  function tick() {
    const n = points.length;
    for (let i = 0; i < n; i += 1) {
      const p = points[i];
      for (let j = i + 1; j < n; j += 1) {
        const q = points[j];
        const dx = p.x - q.x;
        const dy = p.y - q.y;
        const d2 = dx * dx + dy * dy + 0.01;
        // Unconnected notes only keep a little room from each other.
        const range = loose[i] && loose[j] ? LOOSE_RANGE : REPEL_RANGE;
        if (d2 > range * range) continue;
        const f = (REPEL * alpha) / d2;
        p.vx += dx * f;
        p.vy += dy * f;
        q.vx -= dx * f;
        q.vy -= dy * f;
      }
      // Notes with no connections are pulled in harder, or they'd ring the map.
      const pull = GRAVITY * (loose[i] ? 3 : 1) * alpha;
      p.vx -= p.x * pull;
      p.vy -= p.y * pull;
    }
    for (const l of links) {
      const p = points[l.a];
      const q = points[l.b];
      const dx = q.x - p.x;
      const dy = q.y - p.y;
      const d = Math.sqrt(dx * dx + dy * dy) + 0.01;
      // Alike notes sit closer; an explicit link is as close as the closest.
      const rest = 30 + (1 - l.weight) * 120;
      const f = ((d - rest) / d) * SPRING * alpha;
      p.vx += dx * f;
      p.vy += dy * f;
      q.vx -= dx * f;
      q.vy -= dy * f;
    }
    for (const p of points) {
      p.vx *= DAMPING;
      p.vy *= DAMPING;
      p.x += p.vx;
      p.y += p.vy;
    }
    alpha *= 0.985;
    return alpha > 0.015;
  }

  // Zoom and offset that fit every point in a w x h box.
  function fit(w, h, margin = 30) {
    if (!points.length) return { x: 0, y: 0, k: 1 };
    const xs = points.map((p) => p.x);
    const ys = points.map((p) => p.y);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const maxY = Math.max(...ys);
    const k = Math.min((w - margin * 2) / Math.max(maxX - minX, 1), (h - margin * 2) / Math.max(maxY - minY, 1), 4);
    return { x: -((minX + maxX) / 2) * k, y: -((minY + maxY) / 2) * k, k };
  }

  return { points, links, index, tick, fit, reheat: () => { alpha = Math.max(alpha, 0.4); } };
}
