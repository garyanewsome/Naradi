// One line above the editor: copy this scratch note into the Obsidian vault.
// A copy, so the note stays here; once copied it says where it went.
export function VaultBar({ note, state, onSave }) {
  const small = { background: 'transparent', border: 'none', color: 'var(--text-dim)', fontSize: 12.5, padding: '2px 4px' };
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 10, padding: '6px 16px', borderBottom: '1px solid var(--border)', fontSize: 13, color: 'var(--text-dim)', minHeight: 34 }}>
      {note.vault_path ? (
        <>
          <span style={{ color: 'var(--accent)' }}>In your vault</span>
          <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', minWidth: 0 }} title={note.vault_path}>{note.vault_path}</span>
          <button type="button" disabled={state.saving} onClick={() => onSave(true)} style={{ ...small, marginLeft: 'auto', flexShrink: 0 }}>
            Save another copy
          </button>
        </>
      ) : (
        <button
          type="button"
          disabled={state.saving || !note.content?.trim()}
          onClick={() => onSave(false)}
          style={{ background: 'transparent', border: '1px solid var(--accent-glow)', color: 'var(--accent)', borderRadius: 8, padding: '4px 10px', fontSize: 13 }}
        >
          {state.saving ? 'Saving…' : 'Save to vault'}
        </button>
      )}
      {state.error && <span style={{ color: '#ff5d6c' }}>{state.error}</span>}
    </div>
  );
}
