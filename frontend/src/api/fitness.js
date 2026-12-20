// Fitness: daily numbers and the daily-note import.
import { apiRequest } from './http';

export const dailyLog = (weeks) => apiRequest(`/daily?weeks=${weeks}`);
export const saveDay = (date, fields) =>
  apiRequest(`/daily/${date}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(fields),
  });
export const previewDailyImport = (days, countOld) => apiRequest(`/daily-import?days=${days}&count_old=${countOld}`);
export const autoDailyImport = () => apiRequest('/daily-import/auto', { method: 'POST' });
export const saveDailyImport = (days) =>
  apiRequest('/daily-import', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ days }),
  });
