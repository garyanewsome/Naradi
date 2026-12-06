// Tallies: whole-number counts per day (coffee, glasses of water).
import { apiFetch, jsonRequest } from './http';

// Tallies: whole-number counts per day (coffee, glasses of water).
export async function listTallies() {
  const res = await apiFetch('/tallies');
  if (!res.ok) throw new Error(`Could not load tallies (${res.status})`);
  return (await res.json()).tallies;
}
export const createTally = (name, groupName) => jsonRequest('/tallies', 'POST', { name, group_name: groupName || null });
export const renameTally = (tallyId, name) => jsonRequest(`/tallies/${tallyId}`, 'PATCH', { name });
// An empty group takes the tally out of its group.
export const setTallyGroup = (tallyId, groupName) => jsonRequest(`/tallies/${tallyId}`, 'PATCH', { group_name: groupName || null });
export const bumpTally = (tallyId, delta, date) => jsonRequest(`/tallies/${tallyId}/bump`, 'POST', { delta, date });
export async function deleteTally(tallyId) {
  await apiFetch(`/tallies/${tallyId}`, { method: 'DELETE' });
}
