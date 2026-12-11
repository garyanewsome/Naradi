// The watch list.
import { apiRequest } from './http';

// Every change answers with the fresh list.
export const listEntertainment = () => apiRequest('/entertainment');
const entertainmentWrite = (url, method, payload) =>
  apiRequest(url, {
    method,
    ...(payload && { headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) }),
  });
export const saveEntertainment = (entry, id) =>
  entertainmentWrite(id ? `/entertainment/${id}` : '/entertainment', id ? 'PUT' : 'POST', entry);
export const renameEntertainmentGroup = (from, to) =>
  entertainmentWrite('/entertainment/groups/rename', 'POST', { old: from, new: to });
export const deleteEntertainment = (id) => entertainmentWrite(`/entertainment/${id}`, 'DELETE');
