// The quadrant task board.
import { apiFetch } from './http';

export async function listTasks(status = 'open') {
  const res = await apiFetch('/tasks?status=' + status);
  const data = await res.json();
  return data.tasks;
}

export async function createTask({ title, quadrant, dueDate, notes }) {
  const res = await apiFetch('/tasks', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, quadrant, due_date: dueDate || null, notes: notes || null }),
  });
  return res.json();
}

export async function updateTask(id, updates) {
  await apiFetch(`/tasks/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(updates),
  });
}

export async function completeTask(id) {
  await apiFetch(`/tasks/${id}/complete`, { method: 'PATCH' });
}

export async function reopenTask(id) {
  await apiFetch(`/tasks/${id}/reopen`, { method: 'PATCH' });
}

export async function deleteTask(id) {
  await apiFetch(`/tasks/${id}`, { method: 'DELETE' });
}
