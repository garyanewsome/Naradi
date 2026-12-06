import TopBar from '../components/TopBar.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import { useEffect, useRef, useState } from 'react';
import {
  listNotes,
  createNote,
  updateNote,
  deleteNote,
  reorderNotes,
  saveNoteToVault,
} from '../api/index.js';
import { NoteEditor } from '../components/notes/NoteEditor.jsx';
import { NoteList } from '../components/notes/NoteList.jsx';
import { VaultBar } from '../components/notes/VaultBar.jsx';
import { timeAgo } from '../components/notes/noteText.js';

const SAVE_DEBOUNCE_MS = 600;

const POLL_INTERVAL_MS = 20000;

export default function NotesView({ onOpenDrawer }) {
  const [notes, setNotes] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [draft, setDraft] = useState('');
  const [pickerOpen, setPickerOpen] = useState(false);
  const [vaultState, setVaultState] = useState({ saving: false, error: null });
  const isMobile = useIsMobile();
  const saveTimerRef = useRef(null);
  // A ref mirror of activeId — refresh() is called from a setInterval set
  // up once on mount, so its closure would otherwise see activeId frozen
  // at whatever it was on that first render (the classic stale-closure
  // trap for interval callbacks in React), never noticing which note is
  // actually open by the time a later poll fires.
  const activeIdRef = useRef(null);
  activeIdRef.current = activeId;
  // Guards against a poll overwriting what's being typed. The old check
  // ("no save timer pending") ran only AFTER the poll's network round trip,
  // and a save that had already fired but not finished leaves the timer
  // null — so a poll that read the note before that save landed came back
  // with the previous text and replaced the textarea with it, dropping the
  // last few words typed. Now: editSeqRef bumps on every keystroke and on
  // every save start/finish, so any poll that overlapped local activity is
  // thrown away; savesInFlightRef/dirtyRef cover a save still on the wire
  // or one that failed and hasn't been retried.
  const editSeqRef = useRef(0);
  const savesInFlightRef = useRef(0);
  const dirtyRef = useRef(false);
  const typedSeqRef = useRef(0);
  const draftRef = useRef('');
  draftRef.current = draft;

  useEffect(() => {
    refresh();
    // Poll for changes made elsewhere (another device, another tab) —
    // notes jotted down on the phone at the gym used to need a manual
    // page refresh here to show up at all.
    const interval = setInterval(refresh, POLL_INTERVAL_MS);
    // Coming back from idle: refresh right away instead of showing whatever
    // was on screen until the next 20s tick.
    window.addEventListener('naradi:wake', refresh);

    // Push out an unsaved edit the moment the tab is hidden or closed —
    // otherwise a refresh/discard inside the 600ms debounce loses it.
    const flushPending = () => {
      if (saveTimerRef.current && activeIdRef.current != null) {
        flushSave(activeIdRef.current, draftRef.current, true);
      }
    };
    const onVisibility = () => {
      if (document.visibilityState === 'hidden') flushPending();
    };
    document.addEventListener('visibilitychange', onVisibility);
    window.addEventListener('pagehide', flushPending);
    return () => {
      clearInterval(interval);
      window.removeEventListener('naradi:wake', refresh);
      document.removeEventListener('visibilitychange', onVisibility);
      window.removeEventListener('pagehide', flushPending);
    };
  }, []);

  async function refresh() {
    const seqAtStart = editSeqRef.current;
    const fetched = await listNotes();
    if (editSeqRef.current !== seqAtStart || savesInFlightRef.current > 0) return;
    setNotes(fetched);

    const currentActiveId = activeIdRef.current;
    const stillExists = currentActiveId != null && fetched.some((n) => n.id === currentActiveId);
    if (!stillExists) {
      setActiveId(fetched[0]?.id ?? null);
    } else if (!saveTimerRef.current && !dirtyRef.current) {
      // Nothing unsaved locally — safe to pick up a remote edit to the note
      // that's currently open.
      const updated = fetched.find((n) => n.id === currentActiveId);
      if (updated && updated.content !== draftRef.current) setDraft(updated.content || '');
    }
  }

  useEffect(() => {
    const note = notes.find((n) => n.id === activeId);
    setDraft(note ? note.content : '');
  }, [activeId]); // eslint-disable-line react-hooks/exhaustive-deps

  function flushSave(id, content, keepalive = false) {
    if (saveTimerRef.current) {
      clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    if (id == null) return;
    const typedAt = typedSeqRef.current;
    editSeqRef.current += 1;
    savesInFlightRef.current += 1;
    updateNote(id, content, { keepalive })
      .then(() => {
        // Only "clean" if nothing was typed while this was in flight.
        if (typedSeqRef.current === typedAt) dirtyRef.current = false;
      })
      .catch((err) => {
        // Stay dirty (so polls can't overwrite the unsaved text) and try
        // again shortly instead of silently dropping the edit.
        console.error('Note save failed, will retry', err);
        if (!saveTimerRef.current) saveTimerRef.current = setTimeout(() => flushSave(id, draftRef.current), 3000);
      })
      .finally(() => {
        savesInFlightRef.current -= 1;
        editSeqRef.current += 1;
      });
    touchNote(id, content);
  }

  // Updates a note's text and "edited now" stamp in place. The list order is
  // hand-arranged (drag to reorder), so editing never moves a note.
  function touchNote(id, content) {
    setNotes((prev) => prev.map((n) => (n.id === id ? { ...n, content, updated_at: new Date().toISOString() } : n)));
  }

  async function handleReorder(ids) {
    setNotes((prev) => ids.map((id) => prev.find((n) => n.id === id)).filter(Boolean));
    // Keep polls from putting the old order back while this is on the wire.
    editSeqRef.current += 1;
    savesInFlightRef.current += 1;
    try {
      await reorderNotes(ids);
    } catch (err) {
      console.error('Note reorder failed', err);
    } finally {
      savesInFlightRef.current -= 1;
      editSeqRef.current += 1;
    }
  }

  // Switching notes (or starting a new one) only needs to save the note
  // you're leaving if it has an edit that hasn't been sent yet (that's what
  // a pending save timer means). Saving unconditionally re-stamped every
  // note you merely looked at as "just edited".
  function handleSelect(id) {
    if (saveTimerRef.current) flushSave(activeId, draft);
    setActiveId(id);
  }

  function handleChange(content) {
    setDraft(content);
    dirtyRef.current = true;
    typedSeqRef.current += 1;
    editSeqRef.current += 1;
    // Refresh the list's title/preview as you type, not ~600ms later when
    // the debounced save fires.
    touchNote(activeId, content);
    if (saveTimerRef.current) clearTimeout(saveTimerRef.current);
    saveTimerRef.current = setTimeout(() => flushSave(activeId, content), SAVE_DEBOUNCE_MS);
  }

  async function handleCreate() {
    if (saveTimerRef.current) flushSave(activeId, draft);
    const note = await createNote();
    setNotes((prev) => [note, ...prev]);
    return note;
  }

  async function handleDelete(id) {
    if (saveTimerRef.current && id === activeId) {
      clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    setNotes((prev) => prev.filter((n) => n.id !== id));
    if (activeId === id) setActiveId(null);
    await deleteNote(id);
  }

  const activeNote = notes.find((n) => n.id === activeId);

  // An error about one note shouldn't follow you to the next.
  useEffect(() => {
    setVaultState({ saving: false, error: null });
  }, [activeId]);

  async function handleSaveToVault(force) {
    const id = activeId;
    setVaultState({ saving: true, error: null });
    // The server copies what is stored, so get any pending keystrokes saved
    // first and wait for them to land.
    if (saveTimerRef.current) flushSave(id, draft);
    for (let i = 0; i < 30 && savesInFlightRef.current > 0; i += 1) {
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    try {
      const { vault_path: vaultPath } = await saveNoteToVault(id, force);
      setNotes((prev) => prev.map((n) => (n.id === id ? { ...n, vault_path: vaultPath } : n)));
      setVaultState({ saving: false, error: null });
    } catch (err) {
      setVaultState({ saving: false, error: err.message });
    }
  }

  return (
    <div style={{ flex: 1, display: 'flex', minWidth: 0 }}>
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        <TopBar title="Notes" subtitle={activeNote ? timeAgo(activeNote.updated_at) : undefined} onOpenDrawer={onOpenDrawer}>
          {isMobile && (
            <button
              onClick={() => setPickerOpen(true)}
              aria-label="Open notes list"
              style={{
                marginLeft: 'auto',
                width: 34,
                height: 34,
                flexShrink: 0,
                borderRadius: 8,
                background: 'transparent',
                border: '1px solid var(--accent-glow)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <rect x="2" y="2" width="12" height="12" rx="2" stroke="var(--accent)" strokeWidth="1.4" />
                <path d="M4.5 5.5h7M4.5 8h7M4.5 10.5h4" stroke="var(--accent)" strokeWidth="1.2" strokeLinecap="round" />
              </svg>
            </button>
          )}
        </TopBar>

        {!activeNote ? (
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-faint)', fontSize: 13, padding: 24, textAlign: 'center' }}>
            {notes.length === 0 ? 'No notes yet — create one to get started.' : 'Pick a note.'}
          </div>
        ) : (
          <>
            <VaultBar note={activeNote} state={vaultState} onSave={handleSaveToVault} />
            <NoteEditor noteId={activeNote.id} value={draft} onChange={handleChange} isMobile={isMobile} />
          </>
        )}
      </div>

      <NoteList
        notes={notes}
        activeId={activeId}
        onSelect={handleSelect}
        onCreate={handleCreate}
        onDelete={handleDelete}
        onReorder={handleReorder}
        isMobile={isMobile}
        mobileOpen={pickerOpen}
        onMobileClose={() => setPickerOpen(false)}
      />
    </div>
  );
}
