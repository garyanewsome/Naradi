import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import { getNotesGraph } from '../api/index.js';
import { createLayout } from '../lib/forceLayout.js';
import { card, dim, outline } from './workoutStyles.js';

// Notes drawn as dots, joined to the notes closest to them in meaning (grey
// lines) and the ones they link to (bright lines). Colour is the top folder.
const PALETTE = ['#f5c542', '#ff6b9d', '#5ec8f2', '#8bd450', '#b58cff', '#ff9f5a', '#4fd1b5', '#e06c75'];
const radius = (node) => 3 + Math.sqrt(node.degree) * 1.6;
const topFolder = (node) => (node.folder.split('/')[0] || 'Vault root');

export default function GraphView({ onOpenDrawer, active }) {
  const isMobile = useIsMobile();
  const [graph, setGraph] = useState(null);
  const [error, setError] = useState('');
  const [neighbours, setNeighbours] = useState(3);
  const [selected, setSelected] = useState(null);
  const [query, setQuery] = useState('');
  const [folder, setFolder] = useState(null);
  const canvasRef = useRef(null);
  const wrapRef = useRef(null);
  const state = useRef({ layout: null, view: { x: 0, y: 0, k: 1 }, size: { w: 600, h: 500 }, selected: null, folder: null, frame: 0 });

  useEffect(() => {
    if (!active) return;
    let stale = false;
    setError('');
    getNotesGraph(neighbours)
      .then((data) => { if (!stale) setGraph(data); })
      .catch((err) => { if (!stale) setError(err.message); });
    return () => { stale = true; };
  }, [active, neighbours]);

  const folders = useMemo(() => {
    const names = [...new Set((graph?.nodes || []).map(topFolder))].sort();
    return new Map(names.map((name, i) => [name, PALETTE[i % PALETTE.length]]));
  }, [graph]);

  const related = useMemo(() => {
    const map = new Map();
    (graph?.edges || []).forEach((e) => {
      if (!map.has(e.a)) map.set(e.a, []);
      if (!map.has(e.b)) map.set(e.b, []);
      map.get(e.a).push({ id: e.b, kind: e.kind, weight: e.weight });
      map.get(e.b).push({ id: e.a, kind: e.kind, weight: e.weight });
    });
    map.forEach((list) => list.sort((x, y) => (x.kind === y.kind ? y.weight - x.weight : x.kind === 'link' ? -1 : 1)));
    return map;
  }, [graph]);

  const nodesById = useMemo(() => new Map((graph?.nodes || []).map((n) => [n.id, n])), [graph]);

  const draw = useCallback(() => {
    const canvas = canvasRef.current;
    const s = state.current;
    if (!canvas || !s.layout || !graph) return;
    const ratio = window.devicePixelRatio || 1;
    const { w, h } = s.size;
    canvas.width = w * ratio;
    canvas.height = h * ratio;
    const ctx = canvas.getContext('2d');
    ctx.scale(ratio, ratio);
    const css = getComputedStyle(document.documentElement);
    const text = css.getPropertyValue('--text').trim() || '#eee';
    const accent = css.getPropertyValue('--accent').trim() || '#f5c542';
    const { x, y, k } = s.view;
    const at = (p) => [w / 2 + (p.x * k) + x, h / 2 + (p.y * k) + y];
    const named = new Set(s.selected ? [s.selected, ...(related.get(s.selected) || []).slice(0, 8).map((r) => r.id)] : []);
    const near = s.selected ? new Set([s.selected, ...(related.get(s.selected) || []).map((r) => r.id)]) : null;

    for (const link of s.layout.links) {
      const [x1, y1] = at(s.layout.points[link.a]);
      const [x2, y2] = at(s.layout.points[link.b]);
      const a = graph.nodes[link.a].id;
      const b = graph.nodes[link.b].id;
      if (s.folder && (topFolder(nodesById.get(a)) !== s.folder || topFolder(nodesById.get(b)) !== s.folder)) continue;
      const lit = s.selected && (a === s.selected || b === s.selected);
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      if (link.kind === 'link') {
        ctx.strokeStyle = lit ? accent : 'rgba(245,197,66,0.45)';
        ctx.lineWidth = lit ? 2 : 1.2;
      } else {
        ctx.strokeStyle = lit ? 'rgba(255,255,255,0.7)' : near ? 'rgba(255,255,255,0.05)' : 'rgba(255,255,255,0.14)';
        ctx.lineWidth = lit ? 1.6 : 1;
      }
      ctx.stroke();
    }
    const labelled = [];
    graph.nodes.forEach((node, i) => {
      const [px, py] = at(s.layout.points[i]);
      if (px < -20 || py < -20 || px > w + 20 || py > h + 20) return;
      const outside = s.folder && topFolder(node) !== s.folder;
      const dimmed = outside || (near && !near.has(node.id));
      ctx.globalAlpha = outside ? 0.06 : dimmed ? 0.18 : 1;
      ctx.beginPath();
      ctx.arc(px, py, radius(node) * Math.min(Math.max(k, 0.7), 2), 0, Math.PI * 2);
      ctx.fillStyle = folders.get(topFolder(node)) || accent;
      ctx.fill();
      if (node.id === s.selected) {
        ctx.lineWidth = 2;
        ctx.strokeStyle = text;
        ctx.stroke();
      }
      ctx.globalAlpha = 1;
      if (!outside && ((near ? named.has(node.id) : k > 2.2 && node.degree > 1) || node.id === s.hover)) labelled.push([node, px, py]);
    });
    ctx.font = '12px system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.lineJoin = 'round';
    labelled.forEach(([node, px, py]) => {
      ctx.strokeStyle = 'rgba(0,0,0,0.75)';
      ctx.lineWidth = 3;
      const label = node.title.length > 28 ? `${node.title.slice(0, 27)}…` : node.title;
      ctx.strokeText(label, px, py - radius(node) - 5);
      ctx.fillStyle = text;
      ctx.fillText(label, px, py - radius(node) - 5);
    });
  }, [graph, folders, related, nodesById]);

  // Build the layout when the graph arrives, then let it settle.
  useEffect(() => {
    const s = state.current;
    cancelAnimationFrame(s.frame);
    if (!graph) return undefined;
    s.layout = createLayout(graph.nodes, graph.edges);
    s.view = { x: 0, y: 0, k: 1 };
    const step = () => {
      let moving = false;
      for (let i = 0; i < 3; i += 1) moving = s.layout.tick();
      draw();
      s.view = s.layout.fit(s.size.w, s.size.h);
      if (moving) s.frame = requestAnimationFrame(step);
    };
    s.frame = requestAnimationFrame(step);
    return () => cancelAnimationFrame(s.frame);
  }, [graph, draw]);

  useEffect(() => {
    state.current.selected = selected;
    state.current.folder = folder;
    draw();
  }, [selected, folder, draw]);

  const reset = () => {
    const s = state.current;
    setSelected(null);
    setQuery('');
    setFolder(null);
    if (s.layout) s.view = s.layout.fit(s.size.w, s.size.h);
    s.selected = null;
    s.folder = null;
    draw();
  };

  const counts = useMemo(() => {
    const found = new Map();
    (graph?.nodes || []).forEach((n) => found.set(topFolder(n), (found.get(topFolder(n)) || 0) + 1));
    return found;
  }, [graph]);

  useEffect(() => {
    const wrap = wrapRef.current;
    if (!wrap) return undefined;
    const observer = new ResizeObserver(() => {
      const { width, height } = wrap.getBoundingClientRect();
      if (width > 0 && height > 0) {
        state.current.size = { w: width, h: height };
        draw();
      }
    });
    observer.observe(wrap);
    return () => observer.disconnect();
  }, [draw, graph]);

  // Pan by dragging, zoom with the wheel, tap a dot to select it.
  const pointer = useRef(null);
  const nodeAt = (clientX, clientY) => {
    const s = state.current;
    const rect = canvasRef.current.getBoundingClientRect();
    const { x, y, k } = s.view;
    const wx = (clientX - rect.left - s.size.w / 2 - x) / k;
    const wy = (clientY - rect.top - s.size.h / 2 - y) / k;
    let best = null;
    let bestDistance = Infinity;
    s.layout.points.forEach((p, i) => {
      const d = Math.hypot(p.x - wx, p.y - wy) * k;
      if (d < bestDistance) { bestDistance = d; best = i; }
    });
    return best !== null && bestDistance <= Math.max(radius(graph.nodes[best]) * k, 12) ? graph.nodes[best] : null;
  };
  const onPointerDown = (e) => {
    pointer.current = { x: e.clientX, y: e.clientY, moved: false };
    e.currentTarget.setPointerCapture(e.pointerId);
  };
  const onPointerMove = (e) => {
    const s = state.current;
    const p = pointer.current;
    if (p) {
      const dx = e.clientX - p.x;
      const dy = e.clientY - p.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) p.moved = true;
      if (p.moved) {
        s.view = { ...s.view, x: s.view.x + dx, y: s.view.y + dy };
        p.x = e.clientX;
        p.y = e.clientY;
        draw();
      }
    } else if (s.layout) {
      const hit = nodeAt(e.clientX, e.clientY);
      if ((hit?.id || null) !== (s.hover || null)) { s.hover = hit?.id || null; draw(); }
    }
  };
  const onPointerUp = (e) => {
    const p = pointer.current;
    pointer.current = null;
    if (p && !p.moved) setSelected(nodeAt(e.clientX, e.clientY)?.id || null);
  };
  const zoom = (factor) => {
    const s = state.current;
    s.view = { x: s.view.x * factor, y: s.view.y * factor, k: Math.min(Math.max(s.view.k * factor, 0.3), 6) };
    draw();
  };
  const onWheel = (e) => { zoom(e.deltaY < 0 ? 1.12 : 1 / 1.12); };

  const choose = (id) => {
    setSelected(id);
    const s = state.current;
    const i = s.layout?.index.get(id);
    if (i !== undefined) {
      s.view = { ...s.view, x: -s.layout.points[i].x * s.view.k, y: -s.layout.points[i].y * s.view.k };
      draw();
    }
  };

  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q || !graph) return [];
    return graph.nodes.filter((n) => n.title.toLowerCase().includes(q)).slice(0, 8);
  }, [query, graph]);

  const node = selected ? nodesById.get(selected) : null;
  const list = selected ? related.get(selected) || [] : [];
  const field = { background: 'var(--panel-2)', border: '1px solid var(--border-strong)', color: 'var(--text)', borderRadius: 8, padding: '8px 10px', fontSize: 16, minWidth: 0, flex: 1 };

  return (
    <div style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', height: '100%' }}>
      <TopBar title="Graph" subtitle={graph ? `${graph.nodes.length} notes` : ''} onOpenDrawer={onOpenDrawer}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flex: 1, minWidth: 0, justifyContent: 'flex-end' }}>
          <label style={{ ...dim, display: 'flex', alignItems: 'center', gap: 6 }}>
            Links each
            <select value={neighbours} onChange={(e) => setNeighbours(Number(e.target.value))} style={{ ...field, flex: 'none', padding: '6px 8px', fontSize: 14 }}>
              {[1, 2, 3, 5, 8].map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          </label>
        </div>
      </TopBar>
      <div style={{ flex: 1, minHeight: 0, display: 'flex', flexDirection: isMobile ? 'column' : 'row', gap: 12, padding: isMobile ? 10 : 16, overflow: 'auto' }}>
        <div ref={wrapRef} style={{ ...card, padding: 0, position: 'relative', flex: 1, minHeight: isMobile ? 380 : 0, overflow: 'hidden', touchAction: 'none' }}>
          {error && <div role="alert" style={{ position: 'absolute', top: 12, left: 12, right: 12, color: '#ff6b6b', fontSize: 14 }}>{error}</div>}
          {!graph && !error && <div style={{ ...dim, padding: 16 }}>Drawing the graph…</div>}
          <canvas
            ref={canvasRef}
            onPointerDown={onPointerDown}
            onPointerMove={onPointerMove}
            onPointerUp={onPointerUp}
            onPointerCancel={() => { pointer.current = null; }}
            onWheel={onWheel}
            style={{ width: '100%', height: '100%', display: 'block', cursor: 'grab' }}
          />
          <div style={{ position: 'absolute', right: 10, bottom: 10, display: 'flex', gap: 6 }}>
            <button type="button" onClick={() => { state.current.view = state.current.layout.fit(state.current.size.w, state.current.size.h); draw(); }} style={{ ...outline, padding: '4px 12px', fontSize: 13 }}>Fit</button>
            <button type="button" aria-label="Zoom in" onClick={() => zoom(1.3)} style={{ ...outline, padding: '4px 12px', fontSize: 16 }}>+</button>
            <button type="button" aria-label="Zoom out" onClick={() => zoom(1 / 1.3)} style={{ ...outline, padding: '4px 12px', fontSize: 16 }}>−</button>
          </div>
        </div>
        <aside style={{ ...card, width: isMobile ? 'auto' : 300, flexShrink: 0, overflow: 'auto', display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ display: 'flex', gap: 8 }}>
            <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Find a note" style={field} />
            <button type="button" onClick={reset} style={{ ...outline, flexShrink: 0 }}>Reset</button>
          </div>
          {matches.length > 0 && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
              {matches.map((m) => (
                <button key={m.id} type="button" onClick={() => { choose(m.id); setQuery(''); }} style={{ ...outline, textAlign: 'left', fontSize: 13, padding: '5px 10px' }}>{m.title}</button>
              ))}
            </div>
          )}
          {node ? (
            <>
              <div>
                <div style={{ fontSize: 16, fontWeight: 700, overflowWrap: 'anywhere' }}>{node.title}</div>
                <div style={{ ...dim, overflowWrap: 'anywhere' }}>{node.id}</div>
              </div>
              <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'var(--accent)' }}>
                {list.length ? `Connected to ${list.length}` : 'Not connected to anything yet'}
              </div>
              {list.map((r) => {
                const other = nodesById.get(r.id);
                return (
                  <button key={r.id} type="button" onClick={() => choose(r.id)} style={{ background: 'transparent', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '6px 10px', textAlign: 'left', fontSize: 14 }}>
                    <span style={{ display: 'inline-block', width: 8, height: 8, borderRadius: 4, background: folders.get(topFolder(other)), marginRight: 8 }} />
                    {other.title}
                    <span style={{ ...dim, display: 'block', marginLeft: 16 }}>
                      {r.kind === 'link' ? 'linked' : `${Math.round(r.weight * 100)}% alike`}{other.folder ? ` · ${other.folder}` : ''}
                    </span>
                  </button>
                );
              })}
            </>
          ) : (
            <div style={dim}>
              Each dot is a note. Grey lines join notes that are alike in meaning; bright lines are links you wrote. Tap a dot to see what it's connected to, tap a folder below to show only that folder, drag to move, scroll or use + and − to zoom.
            </div>
          )}
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '4px 12px', marginTop: 'auto' }}>
            {[...folders].map(([name, color]) => (
              <button
                key={name}
                type="button"
                aria-pressed={folder === name}
                onClick={() => setFolder(folder === name ? null : name)}
                style={{ ...dim, display: 'inline-flex', alignItems: 'center', gap: 5, background: folder === name ? 'var(--accent-wash)' : 'transparent', border: `1px solid ${folder === name ? 'var(--accent-glow)' : 'transparent'}`, borderRadius: 6, padding: '3px 6px', opacity: folder && folder !== name ? 0.5 : 1 }}
              >
                <span style={{ width: 8, height: 8, borderRadius: 4, background: color }} />{name} <span>({counts.get(name)})</span>
              </button>
            ))}
          </div>
        </aside>
      </div>
    </div>
  );
}
