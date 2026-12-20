// Settings kept on the server: the persona switch and the menu order.
import { apiRequest } from './http';

export const getPersona = async () => (await apiRequest('/persona')).enabled;
export const setPersona = (enabled) =>
  apiRequest('/persona', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ enabled }) });
export const getNavOrder = () => apiRequest('/nav-order'); // { order, apps }
export const saveNavOrder = (order) =>
  apiRequest('/nav-order', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ order }) });
export const saveNavApps = (apps) =>
  apiRequest('/nav-apps', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ apps }) });
