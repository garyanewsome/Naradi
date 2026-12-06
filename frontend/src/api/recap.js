// The weekly recap.
import { failureText, apiRequest } from './http';

export const latestRecap = async () => (await apiRequest('/recaps/latest')).recap;

// Writing the summary waits on the chat model, so these get longer than the
// usual timeout and are never retried (a retry could save two vault notes).
async function slowRecapRequest(url) {
  const res = await fetch(url, { method: 'POST', signal: AbortSignal.timeout(300000) });
  if (res.status === 401) window.dispatchEvent(new Event('naradi:unauthorized'));
  if (!res.ok) throw new Error(await failureText(res));
  return (await res.json()).recap;
}

export const updateRecap = (week) => slowRecapRequest(`/recaps/${week}`);
export const saveRecapToVault = (week) => slowRecapRequest(`/recaps/${week}/vault`);
