import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { TagChip } from './TagChip.jsx';
import { tagColor } from './tagColors.js';
import { splitNote, timeAgo } from './noteText.js';

const GAP = 12;

function GripIcon() {
  return (
    <svg width="10" height="16" viewBox="0 0 10 16" fill="currentColor" aria-hidden="true">
      {[3, 8, 13].flatMap((y) => [<circle key={`l${y}`} cx="2.5" cy={y} r="1.3" />, <circle key={`r${y}`} cx="7.5" cy={y} r="1.3" />])}
    </svg>
  );
}

function NoteCard({ note, tags, dragging, onOpen, onGrab, cardRef }) {
  const { title, body } = splitNote(note.content);
  const color = note.tags.length ? tagColor(tags, note.tags[0]) : null;
  return (
    <div
      ref={cardRef}
      role="button"
      tabIndex={0}
      onClick={() => onOpen(note.id)}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onOpen(note.id);
        }
      }}
      style={{
        cursor: 'pointer',
        borderRadius: 10,
        padding: '12px 14px 8px',
        background: color ? `color-mix(in srgb, ${color} 9%, var(--panel))` : 'var(--panel)',
        border: `1px solid ${color ? `color-mix(in srgb, ${color} 85%, transparent)` : 'var(--border-strong)'}`,
        boxShadow: dragging ? '0 0 0 1px var(--accent), 0 8px 24px rgba(0,0,0,0.6)' : color ? `0 0 12px color-mix(in srgb, ${color} 35%, transparent)` : 'none',
        display: 'flex',
        flexDirection: 'column',
        gap: 6,
        userSelect: dragging ? 'none' : 'auto',
        overflowWrap: 'anywhere',
      }}
    >
      {title.trim() && <div style={{ fontSize: 15.5, fontWeight: 700 }}>{title}</div>}
      {body.trim() && (
        <div style={{ fontSize: 13.5, lineHeight: 1.5, whiteSpace: 'pre-wrap', color: '#cfd0d5', display: '-webkit-box', WebkitLineClamp: 10, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>
          {body}
        </div>
      )}
      {!title.trim() && !body.trim() && <div style={{ fontSize: 13.5, fontStyle: 'italic', color: 'var(--text-faint)' }}>Empty note</div>}
      {note.tags.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 5, marginTop: 2 }}>
          {note.tags.map((name) => (
            <TagChip key={name} name={name} tags={tags} small />
          ))}
        </div>
      )}
      <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 11.5, color: 'var(--text-faint)' }}>
        <span>{timeAgo(note.updated_at)}</span>
        {note.vault_path && <span title={note.vault_path}>· in vault</span>}
        {onGrab && (
          <span
            aria-label="Drag to reorder"
            title="Drag to reorder"
            onPointerDown={(e) => onGrab(e, note.id)}
            onClick={(e) => e.stopPropagation()}
            style={{ marginLeft: 'auto', width: 28, height: 26, marginRight: -8, display: 'flex', alignItems: 'center', justifyContent: 'center', cursor: 'grab', touchAction: 'none' }}
          >
            <GripIcon />
          </span>
        )}
      </div>
    </div>
  );
}

// Cards in columns, dealt left to right so the order reads across. With
// onReorder, a card can be dragged by its grip.
export function NoteWall({ notes, tags, onOpen, onReorder, scrollRef }) {
  const wallRef = useRef(null);
  const cardEls = useRef(new Map());
  const stopDrag = useRef(null);
  const [columns, setColumns] = useState(2);
  const [drag, setDrag] = useState(null); // { id, order }

  useLayoutEffect(() => {
    const el = wallRef.current;
    const fit = () => {
      // A hidden view measures 0; keep what we had until it's shown.
      const width = el.clientWidth;
      if (width) setColumns(Math.max(1, Math.floor((width + GAP) / ((width < 600 ? 165 : 230) + GAP))));
    };
    fit();
    const observer = new ResizeObserver(fit);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  useEffect(() => () => stopDrag.current?.(false), []);

  function grab(event, id) {
    if (event.button > 0 || stopDrag.current) return;
    event.preventDefault();
    event.stopPropagation();
    const startOrder = notes.map((n) => n.id);
    let order = startOrder;
    let point = { x: event.clientX, y: event.clientY };
    // The card last traded places with. Without it, two cards of different
    // heights can swap back and forth under a still pointer.
    let last = null;
    let frame = null;

    const reflow = () => {
      let over = null;
      for (const [cardId, el] of cardEls.current) {
        const r = el.getBoundingClientRect();
        if (point.x >= r.left && point.x <= r.right && point.y >= r.top && point.y <= r.bottom) over = cardId;
      }
      if (over === id) return;
      if (over === null || over === last) {
        last = over;
        return;
      }
      last = over;
      const next = order.filter((x) => x !== id);
      next.splice(order.indexOf(over), 0, id);
      order = next;
      setDrag({ id, order });
    };
    // Scroll when the pointer nears the top or bottom edge.
    const autoScroll = () => {
      const box = scrollRef.current;
      if (box) {
        const r = box.getBoundingClientRect();
        if (point.y < r.top + 48) box.scrollTop -= 10;
        else if (point.y > r.bottom - 48) box.scrollTop += 10;
      }
      frame = requestAnimationFrame(autoScroll);
    };
    // On the window, not the grip: a card that changes column is remounted.
    const move = (e) => {
      point = { x: e.clientX, y: e.clientY };
      reflow();
    };
    const up = () => stopDrag.current(true);
    const cancel = () => stopDrag.current(false);
    const key = (e) => e.key === 'Escape' && stopDrag.current(false);
    stopDrag.current = (commit) => {
      cancelAnimationFrame(frame);
      window.removeEventListener('pointermove', move);
      window.removeEventListener('pointerup', up);
      window.removeEventListener('pointercancel', cancel);
      window.removeEventListener('keydown', key);
      stopDrag.current = null;
      setDrag(null);
      if (commit && order.join() !== startOrder.join()) onReorder(order);
    };
    window.addEventListener('pointermove', move);
    window.addEventListener('pointerup', up);
    window.addEventListener('pointercancel', cancel);
    window.addEventListener('keydown', key);
    setDrag({ id, order });
    frame = requestAnimationFrame(autoScroll);
  }

  const shown = drag ? drag.order.map((id) => notes.find((n) => n.id === id)).filter(Boolean) : notes;

  return (
    <div ref={wallRef} style={{ display: 'flex', alignItems: 'flex-start', gap: GAP }}>
      {Array.from({ length: columns }, (_, column) => (
        <div key={column} style={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: GAP }}>
          {shown
            .filter((_, i) => i % columns === column)
            .map((note) => (
              <NoteCard
                key={note.id}
                note={note}
                tags={tags}
                dragging={drag?.id === note.id}
                onOpen={onOpen}
                onGrab={onReorder ? grab : null}
                cardRef={(el) => {
                  if (el) cardEls.current.set(note.id, el);
                  else cardEls.current.delete(note.id);
                }}
              />
            ))}
        </div>
      ))}
    </div>
  );
}
