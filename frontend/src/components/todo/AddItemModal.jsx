import { useEffect, useState } from 'react';
import useIsMobile from '../../hooks/useIsMobile.js';
import DatePickerPopover from '../DatePickerPopover.jsx';
import { formatDue } from '../../lib/dates.js';
import { RecurrencePopover, formatRecurrence } from './RecurrencePopover.jsx';

// Everything an item can be given, set once while creating it. The date and
// repeat pickers are the same ones an existing row opens.
export function AddItemModal({ lists, initialListId, onAdd, onClose }) {
  const [text, setText] = useState('');
  const [listId, setListId] = useState(initialListId);
  const [dueDate, setDueDate] = useState('');
  const [recurrence, setRecurrence] = useState({}); // recurrence_days or recurrence_weekdays
  const [picking, setPicking] = useState(null); // 'date' | 'repeat'
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const isMobile = useIsMobile();
  const repeats = formatRecurrence(recurrence);
  const canAdd = Boolean(text.trim()) && !busy;

  // Escape backs out one level: an open picker first, then the modal.
  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      if (picking) setPicking(null);
      else onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [picking, onClose]);

  async function submit(e) {
    e.preventDefault();
    if (!canAdd) return;
    setBusy(true);
    setError('');
    try {
      await onAdd(listId, { text: text.trim(), due_date: dueDate || null, ...recurrence });
      onClose();
    } catch {
      setError('Couldn’t add that. Try again.');
      setBusy(false);
    }
  }

  const field = { background: 'var(--panel-2)', border: '1px solid var(--border-strong)', color: 'var(--text)', borderRadius: 8, padding: '10px 12px', fontSize: 16, fontFamily: 'inherit', minWidth: 0 };
  const choice = (set) => ({ ...field, flex: 1, textAlign: 'left', fontSize: 15, color: set ? 'var(--text)' : 'var(--text-dim)' });
  const label = { width: 56, flexShrink: 0, fontSize: 14, color: 'var(--text-dim)' };
  const row = { display: 'flex', alignItems: 'center', gap: 8 };
  const clear = { width: 34, height: 34, flexShrink: 0, borderRadius: 8, background: 'transparent', border: 'none', color: 'var(--text-dim)', fontSize: 20, padding: 0, lineHeight: 1 };

  return (
    <>
      <div
        onClick={onClose}
        style={{
          position: 'fixed',
          inset: 0,
          background: 'rgba(0,0,0,0.6)',
          display: 'flex',
          // Near the top on a phone, so the on-screen keyboard doesn't cover it.
          alignItems: isMobile ? 'flex-start' : 'center',
          justifyContent: 'center',
          padding: 14,
          paddingTop: 'calc(14px + env(safe-area-inset-top))',
          zIndex: 50,
        }}
      >
        <form
          role="dialog"
          aria-modal="true"
          aria-label="New item"
          onClick={(e) => e.stopPropagation()}
          onSubmit={submit}
          style={{
            width: 400,
            maxWidth: '100%',
            maxHeight: '100%',
            overflowY: 'auto',
            background: 'var(--bg)',
            border: '1px solid var(--accent)',
            boxShadow: '0 0 20px var(--accent-glow)',
            borderRadius: 12,
            padding: 18,
            display: 'flex',
            flexDirection: 'column',
            gap: 12,
          }}
        >
          <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--text)' }}>New item</div>
          <input
            autoFocus
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="What needs doing?"
            aria-label="Item"
            style={field}
          />

          <div style={row}>
            <span style={label}>Due</span>
            <button type="button" onClick={() => setPicking('date')} style={choice(dueDate)}>
              {dueDate ? formatDue(dueDate) : 'No date'}
            </button>
            {dueDate && (
              <button type="button" className="icon-btn" onClick={() => setDueDate('')} aria-label="Clear due date" style={clear}>
                ×
              </button>
            )}
          </div>

          <div style={row}>
            <span style={label}>Repeat</span>
            <button type="button" onClick={() => setPicking('repeat')} style={choice(repeats)}>
              {repeats || 'Doesn’t repeat'}
            </button>
            {repeats && (
              <button type="button" className="icon-btn" onClick={() => setRecurrence({})} aria-label="Stop repeating" style={clear}>
                ×
              </button>
            )}
          </div>

          <label style={row}>
            <span style={label}>List</span>
            <select value={listId} onChange={(e) => setListId(Number(e.target.value))} style={{ ...field, flex: 1, fontSize: 15 }}>
              {lists.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.name}
                </option>
              ))}
            </select>
          </label>

          {error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>}

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8, marginTop: 4 }}>
            <button type="button" onClick={onClose} style={{ background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text-dim)', borderRadius: 8, padding: '9px 16px', fontSize: 14 }}>
              Cancel
            </button>
            <button
              type="submit"
              disabled={!canAdd}
              style={{ background: 'var(--accent)', color: 'var(--accent-text)', border: 'none', borderRadius: 8, padding: '9px 22px', fontSize: 14, fontWeight: 600, opacity: canAdd ? 1 : 0.5 }}
            >
              Add
            </button>
          </div>
        </form>
      </div>

      {/* Siblings of the overlay, not children, so a tap on a picker's own
          backdrop closes just the picker. */}
      {picking === 'date' && (
        <DatePickerPopover
          value={dueDate}
          onPick={(iso) => {
            setDueDate(iso);
            setPicking(null);
          }}
          onClear={() => {
            setDueDate('');
            setPicking(null);
          }}
          onClose={() => setPicking(null)}
        />
      )}
      {picking === 'repeat' && (
        <RecurrencePopover
          item={recurrence}
          onApply={(updates) => {
            setRecurrence(updates);
            setPicking(null);
          }}
          onClear={() => {
            setRecurrence({});
            setPicking(null);
          }}
          onClose={() => setPicking(null)}
        />
      )}
    </>
  );
}
