export function MoveToListPopover({ item, lists, onPick, onClose }) {
  return (
    <div
      onClick={onClose}
      style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.6)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 50, cursor: 'default' }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: 320,
          maxWidth: '90vw',
          maxHeight: '70vh',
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
        <div style={{ fontSize: 14, color: 'var(--text)', overflowWrap: 'anywhere' }}>
          Move "{item.text.length > 60 ? item.text.slice(0, 57) + '...' : item.text}" to:
        </div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6, overflowY: 'auto', minHeight: 0 }}>
          {lists.map((l) => (
            <button
              key={l.id}
              onClick={() => onPick(l.id)}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                textAlign: 'left',
                background: 'var(--panel-2)',
                border: '1px solid var(--border)',
                color: 'var(--text)',
                borderRadius: 8,
                padding: '9px 12px',
                fontSize: 13,
              }}
            >
              <span style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{l.name}</span>
              {l.open_count > 0 && <span style={{ fontSize: 11, color: 'var(--text-faint)' }}>{l.open_count}</span>}
            </button>
          ))}
        </div>
        <button
          onClick={onClose}
          style={{ alignSelf: 'flex-end', background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text-dim)', borderRadius: 8, padding: '7px 14px', fontSize: 13 }}
        >
          Cancel
        </button>
      </div>
    </div>
  );
}
