// The Trends page.
import { apiRequest } from './http';

export const getTrends = (weeks) => apiRequest(`/trends?weeks=${weeks}`);
