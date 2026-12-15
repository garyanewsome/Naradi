import { useEffect, useState } from 'react';
import { bumpTally, createTally, deleteTally, listTallies, renameTally, setTallyGroup } from '../api/index.js';
import { Bars, shortDate } from './Charts.jsx';
import useIsMobile from '../hooks/useIsMobile.js';

const UNGROUPED = '\u0000ungrouped'; // a filter value no real group name can equal

const inputStyle = { background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '8px 12px', fontSize: 16 };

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

// Fixes a mistake on a day that has passed: pick the day, then add or remove one.
function FixDay({ tally, onBumpDay, setError }) {
  const today = tally.last_30_days[tally.last_30_days.length - 1].date; // the server's today
  const [day, setDay] = useState(today);
  const [seen, setSeen] = useState(null); // the count a change just returned
  const known = tally.last_30_days.find((d) => d.date === day);
  const count = seen && seen.day === day ? seen.count : known ? known.count : null;

  async function change(delta) {
    try {
      setSeen({ day, count: await onBumpDay(tally, delta, day) });
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
      <label style={{ fontSize: 12, color: 'var(--text-dim)' }} htmlFor={`fix-${tally.id}`}>Fix a day</label>
      <input
        id={`fix-${tally.id}`}
        type="date"
        value={day}
        max={today}
        onChange={(e) => e.target.value && setDay(e.target.value)}
        style={{ ...inputStyle, padding: '6px 10px' }}
      />
      <button type="button" onClick={() => change(-1)} disabled={count === 0} aria-label={`${tally.name}: remove one on ${day}`} style={{ ...small, width: 40, border: '1px solid var(--border-strong)', color: 'var(--text-dim)', fontSize: 16, opacity: count === 0 ? 0.35 : 1 }}>
        −
      </button>
      <span aria-live="polite" style={{ minWidth: 28, textAlign: 'center', fontSize: 16, fontWeight: 600 }}>{count ?? '·'}</span>
      <button type="button" onClick={() => change(1)} aria-label={`${tally.name}: add one on ${day}`} style={{ ...small, width: 40, border: '1px solid var(--accent-glow)', color: 'var(--accent)', fontSize: 16 }}>
        +
      </button>
    </div>
  );
}

function Detail({ tally, groups, onDelete, onRename, onSetGroup, onBumpDay }) {
  const isMobile = useIsMobile();
  const [confirming, setConfirming] = useState(false);
  const [renaming, setRenaming] = useState(false);
  const [draft, setDraft] = useState(tally.name);
  const [error, setError] = useState('');
  const [groupDraft, setGroupDraft] = useState(tally.group_name || '');

  async function handleGroup(e) {
    e.preventDefault();
    if (groupDraft.trim() === (tally.group_name || '')) return;
    try {
      await onSetGroup(tally, groupDraft.trim());
      setError('');
    } catch (err) {
      setError(err.message);
    }
  }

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
      <form onSubmit={handleGroup} style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
        <label style={{ fontSize: 12, color: 'var(--text-dim)' }} htmlFor={`group-${tally.id}`}>Group</label>
        <input
          id={`group-${tally.id}`}
          list="tally-groups"
          value={groupDraft}
          onChange={(e) => setGroupDraft(e.target.value)}
          placeholder="None"
          maxLength={100}
          style={{ ...inputStyle, padding: '6px 10px', fontSize: 16, flex: 1, minWidth: 140, maxWidth: 240 }}
        />
        <datalist id="tally-groups">{groups.map((g) => <option key={g} value={g} />)}</datalist>
        <button type="submit" disabled={groupDraft.trim() === (tally.group_name || '')} style={{ ...small, border: '1px solid var(--accent-glow)', color: 'var(--accent)', opacity: groupDraft.trim() === (tally.group_name || '') ? 0.4 : 1 }}>
          Set group
        </button>
      </form>
      <FixDay tally={tally} onBumpDay={onBumpDay} setError={setError} />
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
  const [newGroup, setNewGroup] = useState('');
  const [filter, setFilter] = useState('all'); // 'all', a group's name, or UNGROUPED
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

  // A change to another day: the server's count for it comes back.
  async function handleBumpDay(tally, delta, day) {
    const { count } = await bumpTally(tally.id, delta, day);
    refresh();
    return count;
  }

  async function handleAdd(e) {
    e.preventDefault();
    if (!name.trim()) return;
    setError('');
    try {
      await createTally(name.trim(), newGroup.trim());
    } catch (err) {
      setError(err.message);
      return;
    }
    setName('');
    setNewGroup('');
    setShowForm(false);
    refresh();
  }

  async function handleRename(tally, name) {
    await renameTally(tally.id, name);
    await refresh();
  }

  async function handleSetGroup(tally, groupName) {
    await setTallyGroup(tally.id, groupName);
    await refresh();
  }

  async function handleDelete(tally) {
    setSelectedId(null);
    setTallies((prev) => prev.filter((t) => t.id !== tally.id));
    await deleteTally(tally.id);
  }

  const selected = (tallies || []).find((t) => t.id === selectedId);
  const named = [...new Set((tallies || []).map((t) => t.group_name).filter(Boolean))].sort((a, b) => a.localeCompare(b));
  // Ungrouped tallies show as "Other". If a group of yours is already called
  // that, they join it: a second "Other" would repeat its chip and section key.
  const ownOther = named.find((g) => g.toLowerCase() === 'other');
  const groups = ownOther ? [...named.filter((g) => g !== ownOther), ownOther] : named;
  const groupOf = (t) => t.group_name || ownOther;
  const hasUngrouped = (tallies || []).some((t) => !groupOf(t));
  // A filter whose group has emptied (the last tally moved out) falls back to all.
  const activeFilter = filter === 'all' || (filter === UNGROUPED && hasUngrouped) || groups.includes(filter) ? filter : 'all';
  const chips = groups.length > 0 ? [['all', 'All'], ...groups.map((g) => [g, g]), ...(hasUngrouped ? [[UNGROUPED, 'Other']] : [])] : [];
  const shown = (tallies || []).filter((t) =>
    activeFilter === 'all' ? true : activeFilter === UNGROUPED ? !groupOf(t) : groupOf(t) === activeFilter,
  );
  // Under "All", tallies sit under their group's heading; a group's own tab needs none.
  const sections = activeFilter === 'all' && groups.length > 0
    ? [...groups.map((g) => [g, shown.filter((t) => groupOf(t) === g)]), ...(hasUngrouped ? [['Other', shown.filter((t) => !groupOf(t))]] : [])]
    : [[null, shown]];
  const gridStyle = { display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(150px, 1fr))', gap: 12 };

  return (
    <>
      {chips.length > 0 && (
        <div role="tablist" aria-label="Tally groups" style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {chips.map(([key, label]) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={activeFilter === key}
              onClick={() => setFilter(key)}
              style={{
                ...small,
                height: 30,
                border: `1px solid ${activeFilter === key ? 'var(--accent-glow)' : 'var(--border)'}`,
                background: activeFilter === key ? 'var(--accent-wash)' : 'transparent',
                color: activeFilter === key ? 'var(--accent)' : 'var(--text-dim)',
              }}
            >
              {label}
            </button>
          ))}
        </div>
      )}
      {sections.map(([heading, members]) => (
        <div key={heading || 'tiles'} style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {heading && <div style={{ fontSize: 12, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: 'var(--text-dim)' }}>{heading}</div>}
          <div style={gridStyle}>
            {members.map((t) => (
              <Tile key={t.id} tally={t} selected={t.id === selectedId} onBump={handleBump} onSelect={setSelectedId} />
            ))}
          </div>
        </div>
      ))}
      <div style={gridStyle}>
        {showForm ? (
          <form onSubmit={handleAdd} style={{ gridColumn: '1 / -1', display: 'flex', flexDirection: 'column', gap: 10, maxWidth: 340 }}>
            <input
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="Tally name, e.g. Coffee"
              style={{ background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '8px 12px', fontSize: 16 }}
            />
            <input
              list="tally-groups"
              value={newGroup}
              onChange={(e) => setNewGroup(e.target.value)}
              placeholder="Group (optional), e.g. Drinks"
              maxLength={100}
              style={{ background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '8px 12px', fontSize: 16 }}
            />
            <datalist id="tally-groups">{groups.map((g) => <option key={g} value={g} />)}</datalist>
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
            onClick={() => {
              setNewGroup(groups.includes(activeFilter) ? activeFilter : '');
              setShowForm(true);
            }}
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
      {selected && <Detail key={selected.id} tally={selected} groups={groups} onDelete={handleDelete} onRename={handleRename} onSetGroup={handleSetGroup} onBumpDay={handleBumpDay} />}
    </>
  );
}
