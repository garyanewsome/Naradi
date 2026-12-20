// Scratch notes, and saving one into the vault.
import { apiFetch } from './http';

export async function listNotes() {
  const res = await apiFetch('/notes');
  if (!res.ok) throw new Error(`Loading notes failed (${res.status})`);
  return res.json(); // { notes, tags: [{name, color}] }
}

export async function createNote(content, tags) {
  const res = await apiFetch('/notes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content, tags }),
  });
  if (!res.ok) throw new Error(`Couldn't add the note (${res.status})`);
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
// `changes` is {content}, {tags} or both.
export async function updateNote(noteId, changes, { keepalive = false } = {}) {
  const res = await apiFetch(`/notes/${noteId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(changes),
    keepalive,
  });
  if (!res.ok) throw new Error(`Save failed (${res.status})`);
}

export async function setTagColor(name, color) {
  const res = await apiFetch('/notes/tag-color', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, color }),
  });
  if (!res.ok) throw new Error(`Couldn't change the color (${res.status})`);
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
