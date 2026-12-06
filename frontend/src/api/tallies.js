// Tallies: whole-number counts per day (coffee, glasses of water).
import { apiFetch, jsonRequest } from './http';

// Tallies: whole-number counts per day (coffee, glasses of water).
export async function listTallies() {
  const res = await apiFetch('/tallies');
  if (!res.ok) throw new Error(`Could not load tallies (${res.status})`);
  return (await res.json()).tallies;
}
export const createTally = (name) => jsonRequest('/tallies', 'POST', { name });
export const renameTally = (tallyId, name) => jsonRequest(`/tallies/${tallyId}`, 'PATCH', { name });
export const bumpTally = (tallyId, delta, date) => jsonRequest(`/tallies/${tallyId}/bump`, 'POST', { delta, date });
export async function deleteTally(tallyId) {
  await apiFetch(`/tallies/${tallyId}`, { method: 'DELETE' });
}
