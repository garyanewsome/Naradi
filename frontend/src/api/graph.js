// The notes graph (Athenaeum's map of the vault).
import { apiRequest } from './http';

export const getNotesGraph = (neighbours = 3) => apiRequest(`/notes-graph?neighbours=${neighbours}`);
