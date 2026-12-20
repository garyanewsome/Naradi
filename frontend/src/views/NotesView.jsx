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
  setTagColor,
} from '../api/index.js';
import { Composer } from '../components/notes/Composer.jsx';
import { NoteDialog } from '../components/notes/NoteDialog.jsx';
import { NoteWall } from '../components/notes/NoteWall.jsx';
import { TagChip } from '../components/notes/TagChip.jsx';

const SAVE_DEBOUNCE_MS = 600;

const POLL_INTERVAL_MS = 20000;

export default function NotesView({ onOpenDrawer }) {
  const [notes, setNotes] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [draft, setDraft] = useState('');
  const [tags, setTags] = useState([]);
  // Colors picked here, so a tag that isn't on a saved note yet (the server
  // doesn't list those) still shows the color chosen for it.
  const [chosenColors, setChosenColors] = useState({});
  const [filter, setFilter] = useState(null);
  const [search, setSearch] = useState('');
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
  const scrollRef = useRef(null);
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
    let fetched;
    try {
      fetched = await listNotes();
    } catch (err) {
      console.error('Loading notes failed', err);
      return;
    }
    if (editSeqRef.current !== seqAtStart || savesInFlightRef.current > 0) return;
    setNotes(fetched.notes);
    setTags(fetched.tags);

    const currentActiveId = activeIdRef.current;
    if (currentActiveId == null) return;
    const updated = fetched.notes.find((n) => n.id === currentActiveId);
    if (!updated) {
      setActiveId(null);
    } else if (!saveTimerRef.current && !dirtyRef.current) {
      // Nothing unsaved locally — safe to pick up a remote edit to the note
      // that's currently open.
      if (updated.content !== draftRef.current) setDraft(updated.content || '');
    }
  }

  function flushSave(id, content, keepalive = false) {
    if (saveTimerRef.current) {
      clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    if (id == null) return;
    const typedAt = typedSeqRef.current;
    editSeqRef.current += 1;
    savesInFlightRef.current += 1;
    updateNote(id, { content }, { keepalive })
      .then(() => {
        // Only "clean" if nothing was typed while this was in flight.
        if (typedSeqRef.current === typedAt) dirtyRef.current = false;
      })
      .catch((err) => {
        // Stay dirty (so polls can't overwrite the unsaved text) and try
        // again shortly instead of silently dropping the edit.
        console.error('Note save failed, will retry', err);
        if (!saveTimerRef.current) saveTimerRef.current = setTimeout(() => flushSave(id, activeIdRef.current === id ? draftRef.current : content), 3000);
      })
      .finally(() => {
        savesInFlightRef.current -= 1;
        editSeqRef.current += 1;
      });
    touchNote(id, content);
  }

  // Updates a note's text and "edited now" stamp in place. The order on the
  // wall is hand-arranged (drag to reorder), so editing never moves a note.
  function touchNote(id, content) {
    setNotes((prev) => prev.map((n) => (n.id === id ? { ...n, content, updated_at: new Date().toISOString() } : n)));
  }

  // Sends a change that isn't typing (order, tags, color), holding off polls
  // so one can't put the old state back while this is on the wire. Whatever
  // happens, the next refresh shows what the server really has.
  async function sendChange(request) {
    editSeqRef.current += 1;
    savesInFlightRef.current += 1;
    try {
      await request();
    } catch (err) {
      console.error('Note change failed', err);
    } finally {
      savesInFlightRef.current -= 1;
      editSeqRef.current += 1;
    }
    await refresh();
  }

  function handleReorder(ids) {
    setNotes((prev) => ids.map((id) => prev.find((n) => n.id === id)).filter(Boolean));
    sendChange(() => reorderNotes(ids));
  }

  function handleTags(next) {
    const id = activeId;
    setNotes((prev) => prev.map((n) => (n.id === id ? { ...n, tags: next } : n)));
    sendChange(() => updateNote(id, { tags: next }));
  }

  function handleTagColor(name, color) {
    setTags((prev) => prev.map((t) => (t.name === name ? { ...t, color } : t)));
    setChosenColors((prev) => ({ ...prev, [name]: color }));
    sendChange(() => setTagColor(name, color));
  }

  function handleOpen(id) {
    setDraft(notes.find((n) => n.id === id)?.content ?? '');
    setActiveId(id);
  }

  // Closing only needs to save if there's an edit that hasn't been sent yet
  // (that's what a pending save timer means). Saving unconditionally would
  // re-stamp every note you merely looked at as "just edited".
  function handleClose() {
    if (saveTimerRef.current) flushSave(activeId, draft);
    setActiveId(null);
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

  async function handleAdd(content, noteTags) {
    const note = await createNote(content, noteTags);
    setNotes((prev) => [{ ...note, vault_path: null }, ...prev]);
    // So the new card can't be hidden by what was being looked for.
    setFilter(null);
    setSearch('');
    await refresh(); // picks up colors for any new tags
  }

  async function handleDelete(id) {
    if (saveTimerRef.current && id === activeId) {
      clearTimeout(saveTimerRef.current);
      saveTimerRef.current = null;
    }
    dirtyRef.current = false;
    setNotes((prev) => prev.filter((n) => n.id !== id));
    setActiveId(null);
    await sendChange(() => deleteNote(id));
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

  // The tag being filtered on can vanish (its last note retagged or deleted).
  const activeFilter = tags.some((t) => t.name === filter) ? filter : null;
  const wanted = search.trim().toLowerCase();
  const shown = notes.filter(
    (n) =>
      (!activeFilter || n.tags.includes(activeFilter)) &&
      (!wanted || n.content.toLowerCase().includes(wanted) || n.tags.some((t) => t.includes(wanted))),
  );
  const editorTags = [
    ...tags,
    ...Object.entries(chosenColors)
      .filter(([name]) => !tags.some((t) => t.name === name))
      .map(([name, color]) => ({ name, color })),
  ];
  const narrowed = activeFilter !== null || wanted !== '';

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0, minHeight: 0 }}>
      <TopBar title="Notes" subtitle={notes.length ? `${notes.length} ${notes.length === 1 ? 'note' : 'notes'}` : undefined} onOpenDrawer={onOpenDrawer}>
        <input
          type="search"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search notes..."
          aria-label="Search notes"
          style={{ marginLeft: 'auto', width: isMobile ? '100%' : 240, background: 'var(--panel)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 8, padding: '7px 10px', fontSize: isMobile ? 16 : 13 }}
        />
      </TopBar>

      <div ref={scrollRef} style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: isMobile ? 12 : 20 }}>
        <div style={{ maxWidth: 1200, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 16 }}>
          <Composer tags={editorTags} onAdd={handleAdd} onColor={handleTagColor} />

          {tags.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'center', gap: 8 }}>
              {tags.map((t) => (
                <TagChip key={t.name} name={t.name} tags={tags} active={activeFilter === t.name} onClick={() => setFilter(activeFilter === t.name ? null : t.name)} />
              ))}
            </div>
          )}

          {shown.length === 0 && (
            <div style={{ textAlign: 'center', color: 'var(--text-faint)', fontSize: 13, padding: 24 }}>
              {notes.length === 0 ? 'No notes yet. Type one above.' : 'No matches.'}
            </div>
          )}
          {/* Reordering part of the list would be ambiguous, so no dragging while filtered. */}
          <NoteWall notes={shown} tags={tags} onOpen={handleOpen} onReorder={narrowed ? null : handleReorder} scrollRef={scrollRef} />
        </div>
      </div>

      {activeNote && (
        <NoteDialog
          key={activeNote.id}
          note={activeNote}
          draft={draft}
          tags={editorTags}
          vaultState={vaultState}
          isMobile={isMobile}
          onChange={handleChange}
          onTags={handleTags}
          onTagColor={handleTagColor}
          onSaveToVault={handleSaveToVault}
          onDelete={() => handleDelete(activeNote.id)}
          onClose={handleClose}
        />
      )}
    </div>
  );
}
