// Fitness: the workout sheet upload, daily numbers, workouts, exercises and activities.
import { apiRequest } from './http';

function sheetUpload(url, file) {
  const body = new FormData();
  body.append('file', file);
  return apiRequest(url, { method: 'POST', body });
}

export const previewWorkoutSheet = (file) => sheetUpload('/workouts/import/preview', file);
export const importWorkoutSheet = (file) => sheetUpload('/workouts/import', file);
export const setWarningDismissed = (warning, dismissed) =>
  apiRequest('/workouts/import/warnings', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ warning, dismissed }),
  });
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
export const listWorkouts = async () => (await apiRequest('/workouts')).days;
export const listExercises = async () => (await apiRequest('/workouts/exercises')).exercises;

async function postExercise(url, payload) {
  const options = { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) };
  return (await apiRequest(url, options)).exercises;
}

export const exerciseHistory = (name) => apiRequest(`/workouts/exercises/history?name=${encodeURIComponent(name)}`);
export const workoutCharts = (weeks) => apiRequest(`/workouts/charts?weeks=${weeks}`);
export const linkExercise = (name, sameAs) => postExercise('/workouts/exercises/link', { name, same_as: sameAs });
export const unlinkExercise = (name) => postExercise('/workouts/exercises/unlink', { name });

export const listActivities = () => apiRequest('/activities');
export const saveActivity = (entry, id) =>
  apiRequest(id ? `/activities/${id}` : '/activities', {
    method: id ? 'PUT' : 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(entry),
  });
export const deleteActivity = (id) => apiRequest(`/activities/${id}`, { method: 'DELETE' });
