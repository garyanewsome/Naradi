import { useRef, useState } from 'react';
import { ConfirmDeleteNote } from './ConfirmDeleteNote.jsx';
import { notePreview, noteTitle, timeAgo } from './noteText.js';

export function GripIcon() {
  return (
    <svg width="10" height="16" viewBox="0 0 10 16" fill="currentColor" aria-hidden="true">
      <circle cx="2.5" cy="3" r="1.3" />
      <circle cx="7.5" cy="3" r="1.3" />
      <circle cx="2.5" cy="8" r="1.3" />
      <circle cx="7.5" cy="8" r="1.3" />
      <circle cx="2.5" cy="13" r="1.3" />
      <circle cx="7.5" cy="13" r="1.3" />
    </svg>
  );
}

export function NoteList({ notes, activeId, onSelect, onCreate, onDelete, onReorder, isMobile, mobileOpen, onMobileClose }) {
  const [search, setSearch] = useState('');
  const [confirmingDeleteId, setConfirmingDeleteId] = useState(null);
  // While a row is being dragged: its id, and the ids in the order the list
  // would take if it were dropped right now (the list reshuffles live).
  const [drag, setDrag] = useState(null);
  const scrollRef = useRef(null);
  const rowEls = useRef(new Map());
  const dragRef = useRef(null);
  dragRef.current = drag;

  if (isMobile && !mobileOpen) return null;

  const searching = search.trim() !== '';
  const filtered = searching
    ? notes.filter((n) => (n.content || '').toLowerCase().includes(search.trim().toLowerCase()))
    : notes;
  // The rows stay in the same DOM order for the whole drag (moving a node
  // mid-gesture can drop the pointer); the live reshuffle is CSS `order`.
  const visualIndex = drag ? new Map(drag.order.map((id, i) => [id, i])) : null;

  // Drag by the grip (not the whole row) so tapping, scrolling and swiping
  // the list keep working on a phone — the grip alone opts out of scrolling
  // (touch-action: none). Pointer events cover mouse, finger and pen alike;
  // HTML5 drag-and-drop doesn't fire from touch on iOS.
  function startDrag(e, id) {
    if (searching || e.button > 0) return;
    e.preventDefault();
    e.stopPropagation();
    const handle = e.currentTarget;
    handle.setPointerCapture?.(e.pointerId);
    const startOrder = notes.map((n) => n.id);
    let order = startOrder;
    let lastY = e.clientY;
    let raf = null;

    const reflow = () => {
      // Insertion point = how many *other* rows have their midpoint above
      // the pointer. Rows' DOM rects already reflect the live preview order.
      let above = 0;
      for (const [rid, el] of rowEls.current) {
        if (rid === id || !el) continue;
        const r = el.getBoundingClientRect();
        if (lastY > r.top + r.height / 2) above += 1;
      }
      const others = order.filter((x) => x !== id);
      const next = [...others.slice(0, above), id, ...others.slice(above)];
      if (next.join() !== order.join()) {
        order = next;
        setDrag({ id, order });
      }
    };
    // Scroll the list when the pointer nears its top/bottom edge.
    const autoScroll = () => {
      const box = scrollRef.current;
      if (box) {
        const r = box.getBoundingClientRect();
        const zone = 48;
        if (lastY < r.top + zone) box.scrollTop -= 10;
        else if (lastY > r.bottom - zone) box.scrollTop += 10;
        reflow();
      }
      raf = requestAnimationFrame(autoScroll);
    };
    const onMove = (ev) => {
      lastY = ev.clientY;
      reflow();
    };
    const finish = (commit) => {
      cancelAnimationFrame(raf);
      handle.removeEventListener('pointermove', onMove);
      handle.removeEventListener('pointerup', onUp);
      handle.removeEventListener('pointercancel', onCancel);
      window.removeEventListener('keydown', onKey);
      setDrag(null);
      if (commit && order.join() !== startOrder.join()) onReorder(order);
    };
    const onUp = () => finish(true);
    const onCancel = () => finish(false);
    const onKey = (ev) => {
      if (ev.key === 'Escape') finish(false);
    };

    setDrag({ id, order });
    handle.addEventListener('pointermove', onMove);
    handle.addEventListener('pointerup', onUp);
    handle.addEventListener('pointercancel', onCancel);
    window.addEventListener('keydown', onKey);
    raf = requestAnimationFrame(autoScroll);
  }

  return (
    <>
      {isMobile && (
        <div onClick={onMobileClose} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.55)', zIndex: 40 }} />
      )}
      <div
        style={
          isMobile
            ? {
                position: 'fixed',
                top: 0,
                right: 0,
                bottom: 0,
                width: 'min(300px, 85vw)',
                background: 'var(--panel)',
                borderLeft: '1px solid var(--border)',
                display: 'flex',
                flexDirection: 'column',
                zIndex: 41,
                paddingTop: 'env(safe-area-inset-top)',
              }
            : {
                width: 290,
                flexShrink: 0,
                background: 'var(--panel)',
                borderLeft: '1px solid var(--border)',
                display: 'flex',
                flexDirection: 'column',
              }
        }
      >
        <div style={{ padding: 12, display: 'flex', flexDirection: 'column', gap: 8 }}>
          <button
            onClick={async () => {
              const note = await onCreate();
              onSelect(note.id);
              if (isMobile) onMobileClose();
            }}
            style={{
              padding: '9px 12px',
              background: 'var(--accent)',
              color: 'var(--accent-text)',
              border: 'none',
              borderRadius: 8,
              fontSize: 13.5,
              textAlign: 'left',
              boxShadow: '0 0 14px var(--accent-glow)',
            }}
          >
            + New note
          </button>
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search notes..."
            style={{ background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '7px 10px', fontSize: 13 }}
          />
        </div>

        <div ref={scrollRef} style={{ flex: 1, overflowY: 'auto', padding: '0 8px', display: 'flex', flexDirection: 'column' }}>
          {filtered.length === 0 && (
            <div style={{ padding: '10px', fontSize: 12, color: 'var(--text-faint)' }}>
              {notes.length === 0 ? 'No notes yet.' : 'No matches.'}
            </div>
          )}
          {filtered.map((note) => (
            <div
              key={note.id}
              ref={(el) => {
                if (el) rowEls.current.set(note.id, el);
                else rowEls.current.delete(note.id);
              }}
              onClick={() => {
                if (dragRef.current) return;
                onSelect(note.id);
                if (isMobile) onMobileClose();
              }}
              style={{
                padding: '12px 12px',
                borderRadius: 10,
                cursor: 'pointer',
                marginBottom: 3,
                background: drag?.id === note.id ? 'var(--panel-2)' : note.id === activeId ? 'rgba(255,255,255,0.06)' : 'transparent',
                boxShadow:
                  drag?.id === note.id
                    ? '0 0 0 1px var(--accent), 0 6px 18px rgba(0,0,0,0.5)'
                    : note.id === activeId
                      ? 'inset 2px 0 0 var(--accent)'
                      : 'none',
                position: 'relative',
                flexShrink: 0,
                order: visualIndex ? visualIndex.get(note.id) ?? 0 : 0,
                zIndex: drag?.id === note.id ? 2 : 'auto',
                userSelect: drag ? 'none' : 'auto',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'baseline', gap: 8 }}>
                {!searching && (
                  <span
                    role="button"
                    aria-label="Drag to reorder"
                    title="Drag to reorder"
                    onPointerDown={(e) => startDrag(e, note.id)}
                    onClick={(e) => e.stopPropagation()}
                    style={{
                      flexShrink: 0,
                      alignSelf: 'center',
                      width: 22,
                      height: 28,
                      margin: '-4px 0 -4px -6px',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: drag?.id === note.id ? 'var(--accent)' : 'var(--text-faint)',
                      cursor: drag ? 'grabbing' : 'grab',
                      touchAction: 'none',
                    }}
                  >
                    <GripIcon />
                  </span>
                )}
                <div
                  style={{
                    flex: 1,
                    minWidth: 0,
                    fontSize: 16.5,
                    fontWeight: 600,
                    color: note.id === activeId ? 'var(--text)' : '#d6d7db',
                    whiteSpace: 'nowrap',
                    overflow: 'hidden',
                    textOverflow: 'ellipsis',
                    fontStyle: noteTitle(note.content) === 'Untitled note' ? 'italic' : 'normal',
                  }}
                >
                  {noteTitle(note.content)}
                </div>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    setConfirmingDeleteId(note.id);
                  }}
                  aria-label="Delete note"
                  title="Delete note"
                  style={{ flexShrink: 0, width: 24, height: 24, background: 'transparent', border: 'none', color: 'var(--text-faint)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
                >
                  <svg width="12" height="12" viewBox="0 0 14 14" fill="none">
                    <path d="M2.5 3.5H11.5M5.5 3.5V2.2C5.5 1.9 5.7 1.7 6 1.7H8C8.3 1.7 8.5 1.9 8.5 2.2V3.5M5.8 6V10M8.2 6V10M3.3 3.5L3.8 11.3C3.8 11.7 4.2 12 4.6 12H9.4C9.8 12 10.2 11.7 10.2 11.3L10.7 3.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                </button>
              </div>
              {notePreview(note.content) && (
                <div style={{ fontSize: 13.5, color: 'var(--text-faint)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', marginTop: 2 }}>
                  {notePreview(note.content)}
                </div>
              )}
              <div style={{ fontSize: 12, color: 'var(--text-faint)', marginTop: 3 }}>{timeAgo(note.updated_at)}</div>
            </div>
          ))}
        </div>
      </div>

      {confirmingDeleteId != null && (
        <ConfirmDeleteNote
          onCancel={() => setConfirmingDeleteId(null)}
          onConfirm={() => {
            onDelete(confirmingDeleteId);
            setConfirmingDeleteId(null);
          }}
        />
      )}
    </>
  );
}
