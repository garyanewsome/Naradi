import { useEffect, useState } from 'react';
import { bumpTally, createTally, deleteTally, listTallies, renameTally } from '../api/index.js';
import { Bars, shortDate } from './Charts.jsx';
import useIsMobile from '../hooks/useIsMobile.js';

const small = { height: 28, borderRadius: 8, background: 'transparent', fontSize: 12, fontWeight: 600, padding: '0 10px' };

function Stat({ label, value }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
      <span style={{ fontSize: 16, fontWeight: 600, color: 'var(--text)' }}>{value}</span>
      <span style={{ fontSize: 11, color: 'var(--text-faint)' }}>{label}</span>
    </div>
  );
}

// One big tap target: the whole face adds one. − and details sit underneath.
function Tile({ tally, selected, onBump, onSelect }) {
  const today = tally.totals.today;
  return (
    <div
      style={{
        background: today > 0 ? 'var(--accent-wash)' : 'var(--panel)',
        border: `1px solid ${selected ? 'var(--accent)' : today > 0 ? 'var(--accent-glow)' : 'var(--border)'}`,
        boxShadow: selected ? '0 0 10px var(--accent-glow)' : 'none',
        borderRadius: 14,
        display: 'flex',
        flexDirection: 'column',
        overflow: 'hidden',
      }}
    >
      <button
        type="button"
        onClick={() => onBump(tally, 1)}
        aria-label={`${tally.name}: add one, ${today} today`}
        style={{ background: 'transparent', border: 'none', color: 'var(--text)', padding: '16px 12px 10px', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4, cursor: 'pointer', minHeight: 110 }}
      >
        <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--text-dim)', textAlign: 'center', overflowWrap: 'anywhere' }}>{tally.name}</span>
        <span style={{ fontSize: 44, fontWeight: 700, lineHeight: 1.1, color: today > 0 ? 'var(--accent)' : 'var(--text-faint)' }}>{today}</span>
        <span style={{ fontSize: 11, color: 'var(--text-faint)' }}>{tally.totals.this_week} this week</span>
      </button>
      <div style={{ display: 'flex', justifyContent: 'space-between', padding: '0 10px 10px' }}>
        <button
          type="button"
          onClick={() => onBump(tally, -1)}
          disabled={today === 0}
          aria-label={`${tally.name}: remove one`}
          style={{ ...small, width: 40, border: '1px solid var(--border-strong)', color: 'var(--text-dim)', fontSize: 16, opacity: today === 0 ? 0.35 : 1 }}
        >
          −
        </button>
        <button
          type="button"
          onClick={() => onSelect(selected ? null : tally.id)}
          aria-pressed={selected}
          style={{ ...small, border: '1px solid var(--accent-glow)', color: 'var(--accent)' }}
        >
          {selected ? 'Hide' : 'Details'}
        </button>
      </div>
    </div>
  );
}

function Detail({ tally, onDelete, onRename }) {
  const isMobile = useIsMobile();
  const [confirming, setConfirming] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [draft, setDraft] = useState(tally.name);
  const [error, setError] = useState('');

  async function handleRename(e) {
    e.preventDefault();
    if (!draft.trim() || draft.trim() === tally.name) return setRenaming(false);
    try {
      await onRename(tally, draft.trim());
      setRenaming(false);
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }
  const { totals } = tally;
  const points = tally.last_30_days.map((day) => ({ key: day.date, label: shortDate(day.date), value: day.count, detail: `${day.count}` }));
  return (
    <div style={{ background: 'var(--panel)', border: '1px solid var(--border)', borderRadius: 12, padding: isMobile ? '14px 16px' : '16px 20px', display: 'flex', flexDirection: 'column', gap: 14 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 12, flexWrap: 'wrap' }}>
        {renaming ? (
          <form onSubmit={handleRename} style={{ display: 'flex', gap: 6, flex: 1, minWidth: 160 }}>
            <input
              autoFocus
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              aria-label="Tally name"
              style={{ flex: 1, minWidth: 0, background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '6px 10px', fontSize: 16 }}
            />
            <button type="submit" style={{ ...small, background: 'var(--accent)', color: 'var(--accent-text)', border: 'none' }}>Save</button>
            <button type="button" onClick={() => { setRenaming(false); setDraft(tally.name); setError(''); }} style={{ ...small, border: '1px solid var(--border-strong)', color: 'var(--text-dim)' }}>Cancel</button>
          </form>
        ) : (
          <>
            <div style={{ fontSize: 15, fontWeight: 600, flex: 1, minWidth: 100, overflowWrap: 'anywhere' }}>{tally.name}</div>
            <button type="button" onClick={() => setRenaming(true)} style={{ ...small, border: '1px solid var(--accent-glow)', color: 'var(--accent)' }}>
              Rename
            </button>
          </>
        )}
        {confirming ? (
          <span style={{ display: 'flex', gap: 6, alignItems: 'center', fontSize: 12 }}>
            Delete with all its history?
            <button type="button" onClick={() => onDelete(tally)} style={{ background: '#ff6b6b', border: 'none', color: '#2b0808', borderRadius: 8, padding: '4px 10px', fontSize: 12, fontWeight: 600 }}>
              Delete
            </button>
            <button type="button" onClick={() => setConfirming(false)} style={{ background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text-dim)', borderRadius: 8, padding: '4px 10px', fontSize: 12 }}>
              Cancel
            </button>
          </span>
        ) : (
          <button type="button" onClick={() => setConfirming(true)} style={{ ...small, border: '1px solid var(--border-strong)', color: 'var(--text-faint)' }}>
            Delete
          </button>
        )}
      </div>
      {error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>}
      <div style={{ display: 'flex', gap: isMobile ? 18 : 32, flexWrap: 'wrap' }}>
        <Stat label="today" value={totals.today} />
        <Stat label="this week" value={totals.this_week} />
        <Stat label="last week" value={totals.last_week} />
        <Stat label="daily average (30 days)" value={totals.average_30} />
        <Stat label="all time" value={totals.all_time} />
      </div>
      <Bars title="Last 30 days" points={points} valueHeading="Count" keyHeading="Day" />
    </div>
  );
}

export default function TalliesPanel() {
  const [tallies, setTallies] = useState(null);
  const [selectedId, setSelectedId] = useState(null);
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState('');
  const [error, setError] = useState('');

  async function refresh() {
    try {
      setTallies(await listTallies());
    } catch (err) {
      setError(err.message);
    }
  }

  useEffect(() => {
    refresh();
  }, []);

  async function handleBump(tally, delta) {
    // Show the tap at once; the server's numbers replace it a moment later.
    setTallies((prev) =>
      prev.map((t) => (t.id === tally.id ? { ...t, totals: { ...t.totals, today: Math.max(t.totals.today + delta, 0) } } : t)),
    );
    try {
      await bumpTally(tally.id, delta);
    } catch (err) {
      setError(err.message);
    }
    refresh();
  }

  async function handleAdd(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setError('');
    try {
      await createTally(name.trim());
    } catch (err) {
      setError(err.message);
      return;
    }
    setName('');
    setShowForm(false);
    refresh();
  }

  async function handleRename(tally, name) {
    await renameTally(tally.id, name);
    await refresh();
  }

  async function handleDelete(tally) {
    setSelectedId(null);
    setTallies((prev) => prev.filter((t) => t.id !== tally.id));
    await deleteTally(tally.id);
  }

  const selected = (tallies || []).find((t) => t.id === selectedId);

  return (
    <>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 12 }}>
        {(tallies || []).map((t) => (
          <Tile key={t.id} tally={t} selected={t.id === selectedId} onBump={handleBump} onSelect={setSelectedId} />
        ))}
        {showForm ? (
          <form onSubmit={handleAdd} style={{ gridColumn: '1 / -1', display: 'flex', flexDirection: 'column', gap: 10, maxWidth: 340 }}>
            <input
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Tally name, e.g. Coffee"
              style={{ background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '8px 12px', fontSize: 16 }}
            />
            <div style={{ display: 'flex', gap: 8 }}>
              <button type="submit" style={{ background: 'var(--accent)', color: 'var(--accent-text)', border: 'none', borderRadius: 8, padding: '8px 16px', fontSize: 13, fontWeight: 600 }}>
                Add tally
              </button>
              <button type="button" onClick={() => setShowForm(false)} style={{ background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text-dim)', borderRadius: 8, padding: '8px 16px', fontSize: 13 }}>
                Cancel
              </button>
            </div>
          </form>
        ) : (
          <button
            onClick={() => setShowForm(true)}
            aria-label="New tally"
            style={{ minHeight: 110, borderRadius: 14, background: 'transparent', border: '1px dashed var(--accent-glow)', color: 'var(--accent)', fontSize: 13, fontWeight: 600 }}
          >
            + New tally
          </button>
        )}
      </div>
      {tallies && tallies.length === 0 && !showForm && (
        <div style={{ fontSize: 13, color: 'var(--text-dim)' }}>Nothing counted yet. Add something like "Coffee", then tap its tile each time.</div>
      )}
      {error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>}
      {selected && <Detail key={selected.id} tally={selected} onDelete={handleDelete} onRename={handleRename} />}
    </>
  );
}
