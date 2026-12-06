import { useEffect, useState } from 'react';
import { searchTodoItems } from '../../api/index.js';

// What was typed, once it has stopped changing for a moment, and what came back.
export function useTodoSearch(query) {
  const [state, setState] = useState({ query: '', results: [], error: '' });
  const trimmed = query.trim();
  useEffect(() => {
    if (!trimmed) return undefined;
    let current = true;
    const timer = setTimeout(() => {
      searchTodoItems(trimmed)
        .then((results) => current && setState({ query: trimmed, results, error: '' }))
        .catch(() => current && setState({ query: trimmed, results: [], error: 'Couldn’t search just now.' }));
    }, 250);
    return () => {
      current = false;
      clearTimeout(timer);
    };
  }, [trimmed]);
  // Results for an older query are not shown against a newer one.
  return { ...state, loading: !!trimmed && state.query !== trimmed };
}

export function SearchBox({ value, onChange }) {
  return (
    <input
      type="search"
      value={value}
      onChange={(e) => onChange(e.target.value)}
      onKeyDown={(e) => e.key === 'Escape' && onChange('')}
      placeholder="Search all lists"
      aria-label="Search all todo lists"
      style={{
        marginLeft: 'auto',
        flex: '1 1 160px',
        maxWidth: 300,
        minWidth: 0,
        height: 34,
        background: 'var(--panel)',
        border: '1px solid var(--border-strong)',
        color: 'var(--text)',
        borderRadius: 8,
        padding: '0 12px',
        fontSize: 16,
      }}
    />
  );
}

export function SearchResults({ search, onPick, isMobile }) {
  const { results, error, loading } = search;
  let body;
  if (error) body = <div role="alert" style={{ fontSize: 14, color: '#ff6b6b' }}>{error}</div>;
  else if (loading) body = <div style={{ fontSize: 14, color: 'var(--text-faint)' }}>Searching…</div>;
  else if (results.length === 0) body = <div style={{ fontSize: 14, color: 'var(--text-faint)' }}>Nothing matches “{search.query}”.</div>;
  else {
    body = results.map((item) => (
      <button
        key={item.id}
        type="button"
        onClick={() => onPick(item)}
        style={{
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'flex-start',
          gap: 2,
          width: '100%',
          textAlign: 'left',
          background: 'var(--panel-2)',
          border: '1px solid var(--border)',
          borderRadius: 12,
          padding: '12px 14px',
          color: 'var(--text)',
          fontSize: 15.5,
          lineHeight: 1.4,
        }}
      >
        <span style={{ overflowWrap: 'anywhere', textDecoration: item.done ? 'line-through' : 'none', opacity: item.done ? 0.6 : 1 }}>
          {item.text}
        </span>
        <span style={{ fontSize: 12, color: 'var(--text-dim)' }}>{item.list_name}{item.done ? ' · done' : ''}</span>
      </button>
    ));
  }
  return (
    <div style={{ flex: 1, minHeight: 0, padding: isMobile ? 14 : 24, display: 'flex', flexDirection: 'column', gap: 10, overflowY: 'auto' }}>
      {body}
    </div>
  );
}
