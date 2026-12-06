import { useEffect, useRef, useState } from 'react';
import { searchWeatherLocations } from '../../api/index.js';

export function LocationPopover({ current, onPick, onClose }) {
  const [query, setQuery] = useState('');
  const [results, setResults] = useState(null);
  const [failed, setFailed] = useState(false);
  const seq = useRef(0);

  useEffect(() => {
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [onClose]);

  // Search as you type (debounced); a stale response never overwrites a newer one.
  useEffect(() => {
    if (query.trim().length < 2) {
      setResults(null);
      setFailed(false);
      return undefined;
    }
    const mine = ++seq.current;
    const t = setTimeout(async () => {
      try {
        const found = await searchWeatherLocations(query.trim());
        if (seq.current === mine) {
          setResults(found);
          setFailed(false);
        }
      } catch {
        if (seq.current === mine) setFailed(true);
      }
    }, 300);
    return () => clearTimeout(t);
  }, [query]);

  return (
    <div
      onClick={onClose}
      style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 60 }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        role="dialog"
        aria-label="Weather location"
        style={{
          width: 360,
          maxWidth: '94vw',
          maxHeight: '80vh',
          background: 'var(--bg)',
          border: '1px solid var(--accent)',
          boxShadow: '0 0 20px var(--accent-glow)',
          borderRadius: 14,
          padding: 16,
          display: 'flex',
          flexDirection: 'column',
          gap: 12,
          color: 'var(--text)',
        }}
      >
        <div style={{ fontSize: 16, fontWeight: 600 }}>Weather location</div>
        <div style={{ fontSize: 13, color: 'var(--text-dim)' }}>Currently {current}. Search by city or zip code.</div>
        <input
          autoFocus
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="e.g. 15650 or Pittsburgh"
          aria-label="Search for a location"
          style={{ background: 'var(--panel)', border: '1px solid var(--border-strong)', color: 'var(--text)', borderRadius: 8, padding: '10px 12px', fontSize: 16 }}
        />
        <div style={{ overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: 4, minHeight: 0 }}>
          {failed && <div style={{ fontSize: 13, color: '#ff6b6b' }}>Search is unavailable right now.</div>}
          {results && results.length === 0 && <div style={{ fontSize: 13, color: 'var(--text-faint)' }}>No matches.</div>}
          {results?.map((r) => (
            <button
              key={`${r.latitude},${r.longitude}`}
              type="button"
              onClick={() => onPick(r)}
              style={{ textAlign: 'left', background: 'var(--panel)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '10px 12px', fontSize: 14.5 }}
            >
              <div>{r.name}</div>
              {r.detail && <div style={{ fontSize: 12.5, color: 'var(--text-faint)', marginTop: 2 }}>{r.detail}</div>}
            </button>
          ))}
        </div>
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button
            type="button"
            onClick={onClose}
            style={{ background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text-dim)', borderRadius: 8, padding: '7px 16px', fontSize: 14 }}
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
