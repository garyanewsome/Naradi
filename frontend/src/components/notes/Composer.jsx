import { useEffect, useState } from 'react';
import { TagEditor } from './TagEditor.jsx';

const DRAFT_KEY = 'naradi:noteDraft';

function savedDraft() {
  try {
    const draft = JSON.parse(localStorage.getItem(DRAFT_KEY));
    if (typeof draft?.content === 'string' && Array.isArray(draft.tags)) return draft;
  } catch {
    // No storage, or nothing readable in it.
  }
  return { content: '', tags: [] };
}

// The "take a note" box above the wall. What's typed is kept in the browser
// until it's added, so a reload or a locked phone doesn't lose it.
export function Composer({ tags, onAdd, onColor }) {
  const [draft, setDraft] = useState(savedDraft);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);
  const { content, tags: picked } = draft;

  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_KEY, JSON.stringify(draft));
    } catch {
      // Not being able to keep a draft shouldn't stop note taking.
    }
  }, [draft]);

  async function submit() {
    if (!content.trim() || saving) return;
    setSaving(true);
    setError(null);
    try {
      await onAdd(content, picked);
      setDraft({ content: '', tags: [] });
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  const open = content !== '' || picked.length > 0;
  return (
    <div
      onKeyDown={(e) => {
        if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
          e.preventDefault();
          submit();
        }
      }}
      style={{ width: '100%', maxWidth: 600, margin: '0 auto', background: 'var(--panel)', border: '1px solid var(--border-strong)', borderRadius: 12, padding: '10px 14px', display: 'flex', flexDirection: 'column', gap: 8 }}
    >
      <textarea
        value={content}
        onChange={(e) => setDraft({ content: e.target.value, tags: picked })}
        rows={open ? Math.min(12, Math.max(3, content.split('\n').length)) : 1}
        placeholder="Take a note…"
        aria-label="New note"
        // 16px keeps phones from zooming in on focus.
        style={{ width: '100%', resize: 'none', background: 'transparent', border: 'none', outline: 'none', color: 'var(--text)', fontSize: 16, lineHeight: 1.5, fontFamily: 'inherit', padding: 0 }}
      />
      {open && (
        // Top-aligned: the tag suggestions close on the way to Add, and a
        // button pinned to the bottom would move out from under the click.
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10 }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            <TagEditor value={picked} tags={tags} onChange={(next) => setDraft((d) => ({ ...d, tags: next }))} onColor={onColor} />
          </div>
          <button
            type="button"
            onClick={submit}
            disabled={saving || !content.trim()}
            style={{ background: 'var(--accent)', color: 'var(--accent-text)', border: 'none', borderRadius: 8, padding: '7px 16px', fontSize: 13.5, fontWeight: 600, opacity: content.trim() ? 1 : 0.5 }}
          >
            {saving ? 'Adding…' : 'Add'}
          </button>
        </div>
      )}
      {error && <div style={{ color: '#ff5d6c', fontSize: 13 }}>{error}</div>}
    </div>
  );
}
