import { useState } from 'react';
import { DUE_COLORS, dueTone, formatDue } from '../../lib/dates.js';

// A collapsible card is one line until opened, like the weekly recap, and
// takes a full row of its own rather than a place in the columns.
export function Card({ title, color, count, onOpen, desktop, collapsible, children }) {
  const [expanded, setExpanded] = useState(false);
  const open = !collapsible || expanded;
  const heading = (
    <>
      <span style={{ fontSize: desktop ? 14 : 13, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color }}>{title}</span>
      {count != null && <span style={{ fontSize: 13, color: 'var(--text-dim)' }}>{count}</span>}
    </>
  );
  return (
    <section
      style={{
        background: 'var(--panel)',
        border: '1px solid var(--border)',
        borderRadius: 14,
        padding: desktop ? `18px 18px ${open ? 8 : 18}px` : `14px 14px ${open ? 6 : 14}px`,
        // Desktop: a neon rule along the top edge in the section's own color.
        boxShadow: desktop ? `inset 0 2px 0 0 ${color}, 0 0 24px -12px ${color}` : undefined,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10, marginBottom: open ? 6 : 0, padding: '0 2px' }}>
        {collapsible ? (
          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            aria-expanded={expanded}
            style={{ flex: 1, display: 'flex', alignItems: 'baseline', gap: 10, background: 'transparent', border: 'none', padding: 0, textAlign: 'left' }}
          >
            {heading}
            <span style={{ marginLeft: 'auto', fontSize: 13, color: 'var(--text-dim)' }}>{expanded ? 'Close' : 'Show'}</span>
          </button>
        ) : (
          heading
        )}
        {open && onOpen && (
          <button
            type="button"
            onClick={onOpen}
            style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: 'var(--text-dim)', fontSize: 13, padding: '4px 2px' }}
          >
            Open &rarr;
          </button>
        )}
      </div>
      {open && children}
    </section>
  );
}

export function Empty({ children }) {
  return <div style={{ padding: '8px 4px 14px', fontSize: 14, color: 'var(--text-faint)' }}>{children}</div>;
}

export function DueTag({ iso }) {
  if (!iso) return null;
  return <span style={{ fontSize: 12.5, fontWeight: 600, color: DUE_COLORS[dueTone(iso)] }}>{formatDue(iso)}</span>;
}

export function Row({ left, children, last }) {
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        padding: '11px 4px',
        borderTop: '1px solid var(--border)',
        borderBottom: last ? 'none' : undefined,
        minHeight: 52,
      }}
    >
      {left}
      {children}
    </div>
  );
}
