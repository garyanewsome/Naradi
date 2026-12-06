// Chores.
import { apiRequest } from './http';

// Every change answers with the fresh list.
const choreRequest = (url, method = 'GET', payload) =>
  apiRequest(url, {
    method,
    ...(payload && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
  });

export const listChores = () => choreRequest('/chores');
export const saveChore = (chore, id) => choreRequest(id ? `/chores/${id}` : '/chores', id ? 'PUT' : 'POST', chore);

export const weekendChores = () => choreRequest('/chores/today');
export const deleteChore = (id) => choreRequest(`/chores/${id}`, 'DELETE');
export const choreHistory = async (id) => (await choreRequest(`/chores/${id}/history`)).dates;
export const logChore = (id, date) => choreRequest(`/chores/${id}/log`, 'POST', date ? { date } : {});
export const unlogChore = (id, date) => choreRequest(`/chores/${id}/log/${date}`, 'DELETE');
