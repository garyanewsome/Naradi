// Todo lists and items, and the Today/Tomorrow agenda.
import { apiFetch } from './http';

export async function listTodoLists() {
  const res = await apiFetch('/todo-lists');
  const data = await res.json();
  return data.lists;
}

export async function createTodoList(name) {
  const res = await apiFetch('/todo-lists', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
  return res.json();
}

export async function updateTodoList(listId, updates) {
  await apiFetch(`/todo-lists/${listId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
  });
}

export async function deleteTodoList(listId) {
  await apiFetch(`/todo-lists/${listId}`, { method: 'DELETE' });
}

export async function listTodoItems(listId) {
  const res = await apiFetch(`/todo-lists/${listId}/items`);
  const data = await res.json();
  return data.items;
}

// fields: text, plus optional due_date / recurrence_days / recurrence_weekdays.
export async function createTodoItem(listId, fields) {
  const res = await apiFetch(`/todo-lists/${listId}/items`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(fields),
  });
  if (!res.ok) throw new Error(`Add failed (${res.status})`);
  return res.json();
}

export async function updateTodoItem(itemId, updates) {
  // Returns the real resulting item — a recurring item's "mark done" can
  // turn into "reset to open, due_date advanced" server-side, so callers
  // need the actual outcome, not just an ack.
  const res = await apiFetch(`/todo-items/${itemId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
  });
  return res.json();
}

export async function deleteTodoItem(itemId) {
  await apiFetch(`/todo-items/${itemId}`, { method: 'DELETE' });
}

// Open items from every list that are overdue, due today, or due tomorrow —
// the data behind the Today and Tomorrow views.
export async function getTodoAgenda() {
  const res = await apiFetch('/todo-items/agenda');
  return res.json();
}

// Moves a recurring item on to its next occurrence without marking this one
// done. Returns the updated item (its due date is now the next occurrence).
export async function skipTodoItem(itemId) {
  const res = await apiFetch(`/todo-items/${itemId}/skip`, { method: 'POST' });
  if (!res.ok) throw new Error(`Skip failed (${res.status})`);
  return res.json();
}

// Items on any list whose text has every word typed. Each carries list_name.
export async function searchTodoItems(query) {
  const res = await apiFetch(`/todo-items/search?q=${encodeURIComponent(query)}`);
  if (!res.ok) throw new Error(`Search failed (${res.status})`);
  return res.json();
}
