// Habits: the list, history, logging a day, ordering and settings.
import { apiFetch, jsonRequest } from './http';

export async function listHabits() {
  const res = await apiFetch('/habits');
  const data = await res.json();
  return data.habits;
}

// Every logged date for one habit ({id, name, today, dates: ['YYYY-MM-DD']}).
export async function getHabitHistory(habitId) {
  const res = await apiFetch(`/habits/${habitId}/history`);
  if (!res.ok) throw new Error(`History failed (${res.status})`);
  return res.json();
}

export async function logHabit(name) {
  const res = await apiFetch('/habits/log', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  });
  return res.json();
}

export async function setHabitDay(habitId, date, logged) {
  await apiFetch(`/habits/${habitId}/log`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ date, logged }),
  });
}

export const setHabitOrder = (ids) => jsonRequest('/habits/order', 'PUT', { ids });
export const createHabit = (habit) => jsonRequest('/habits', 'POST', habit);
export const updateHabit = (habitId, settings) => jsonRequest(`/habits/${habitId}`, 'PATCH', settings);
export const putHabitAmount = (habitId, date, amount, mode) =>
  jsonRequest(`/habits/${habitId}/amount`, 'PUT', { date, amount, mode });

export async function deleteHabit(habitId) {
  await apiFetch(`/habits/${habitId}`, { method: 'DELETE' });
}
