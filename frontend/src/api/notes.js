// Scratch notes, and saving one into the vault.
import { apiFetch } from './http';

export async function listNotes() {
  const res = await apiFetch('/notes');
  const data = await res.json();
  return data.notes;
}

export async function createNote() {
  const res = await apiFetch('/notes', { method: 'POST' });
  return res.json();
}

// `ids` is every note id in its new top-to-bottom order.
export async function reorderNotes(ids) {
  const res = await apiFetch('/notes/order', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ids }),
  });
  if (!res.ok) throw new Error(`Reorder failed (${res.status})`);
}

// keepalive lets the request outlive the page — used when flushing a pending
// edit as the tab is being hidden or closed, where a normal fetch can be
// cancelled with the last few typed words still unsent.
export async function updateNote(noteId, content, { keepalive = false } = {}) {
  await apiFetch(`/notes/${noteId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content }),
    keepalive,
  });
}

// Copies a scratch note into the Obsidian vault (the scratch note stays).
// `force` files another copy of a note that was already exported.
export async function saveNoteToVault(noteId, force = false) {
  const res = await apiFetch(`/notes/${noteId}/to-vault`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ force }),
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || `Saving to the vault failed (${res.status})`);
  return data;
}

export async function deleteNote(noteId) {
  await apiFetch(`/notes/${noteId}`, { method: 'DELETE' });
}
