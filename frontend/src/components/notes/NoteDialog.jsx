import { useEffect, useState } from 'react';
import { ConfirmDeleteNote } from './ConfirmDeleteNote.jsx';
import { NoteEditor } from './NoteEditor.jsx';
import { TagEditor } from './TagEditor.jsx';
import { VaultBar } from './VaultBar.jsx';
import { tagColor } from './tagColors.js';
import { timeAgo } from './noteText.js';

// One sticky, opened up to edit.
export function NoteDialog({ note, draft, tags, vaultState, isMobile, onChange, onTags, onTagColor, onSaveToVault, onDelete, onClose }) {
  const [confirming, setConfirming] = useState(false);
  const color = note.tags.length ? tagColor(tags, note.tags[0]) : null;

  useEffect(() => {
    const onKey = (e) => {
      if (e.key !== 'Escape') return;
      if (confirming) setConfirming(false);
      else onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  });

  return (
    <>
      <div
        // mousedown, not click: selecting text and letting go outside the
        // box shouldn't close it.
        onMouseDown={(e) => e.target === e.currentTarget && onClose()}
        style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.65)', display: 'flex', alignItems: 'center', justifyContent: 'center', zIndex: 45 }}
      >
        <div
          role="dialog"
          aria-label="Note"
          style={{
            width: isMobile ? '100%' : 640,
            maxWidth: '100%',
            height: isMobile ? '100%' : 'min(640px, 85vh)',
            display: 'flex',
            flexDirection: 'column',
            background: 'var(--bg)',
            border: `1px solid ${color || 'var(--border-strong)'}`,
            boxShadow: color ? `0 0 22px color-mix(in srgb, ${color} 45%, transparent)` : 'none',
            borderRadius: isMobile ? 0 : 14,
            overflow: 'hidden',
            paddingTop: isMobile ? 'env(safe-area-inset-top)' : 0,
            paddingBottom: isMobile ? 'env(safe-area-inset-bottom)' : 0,
          }}
        >
          <VaultBar note={note} state={vaultState} onSave={onSaveToVault} />
          <NoteEditor noteId={note.id} value={draft} onChange={onChange} isMobile={isMobile} />
          <div style={{ padding: '10px 16px', borderTop: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: 10 }}>
            <TagEditor value={note.tags} tags={tags} onChange={onTags} onColor={onTagColor} extrasAbove />
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontSize: 12, color: 'var(--text-faint)' }}>
              <span>Edited {timeAgo(note.updated_at)}</span>
              <button type="button" onClick={() => setConfirming(true)} style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: '#ff6b6b', fontSize: 13 }}>
                Delete
              </button>
              <button type="button" onClick={onClose} style={{ background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text)', borderRadius: 8, padding: '6px 14px', fontSize: 13 }}>
                Close
              </button>
            </div>
          </div>
        </div>
      </div>
      {confirming && <ConfirmDeleteNote onCancel={() => setConfirming(false)} onConfirm={onDelete} />}
    </>
  );
}
