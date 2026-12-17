import { useState } from 'react';
import { card, compactGrid, dim, outline } from '../views/workoutStyles.js';

// A card that shows one line until opened: title, what it was, and a total.
export default function FoldCard({ title, subtitle, summary, note, children }) {
  const [open, setOpen] = useState(false);
  return (
    <div style={card}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        style={{ width: '100%', display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', columnGap: 12, rowGap: 2, background: 'transparent', border: 'none', padding: 0, color: 'var(--text)', textAlign: 'left' }}
      >
        <span style={{ fontSize: 14, fontWeight: 600, overflowWrap: 'anywhere' }}>{title}</span>
        <span style={{ ...dim, marginLeft: 'auto', color: 'var(--accent)' }}>{summary}</span>
        {subtitle && <span style={{ ...dim, width: '100%', overflowWrap: 'anywhere' }}>{subtitle}</span>}
      </button>
      {note}
      {open && children}
    </div>
  );
}

const PAGE = 12;

// A grid of cards, newest first, a few at a time.
export function CardList({ items }) {
  const [count, setCount] = useState(PAGE);
  return (
    <>
      <div style={compactGrid}>{items.slice(0, count)}</div>
      {items.length > count && (
        <button type="button" onClick={() => setCount(count + PAGE)} style={{ ...outline, alignSelf: 'flex-start', padding: '5px 12px', fontSize: 12 }}>
          Show more ({items.length - count} older)
        </button>
      )}
    </>
  );
}
