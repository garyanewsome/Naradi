// The shared fetch wrappers: every other file in this folder goes through these.

const REQUEST_TIMEOUT_MS = 15000;
// Reads are idempotent and answered in milliseconds, so a read that hasn't
// come back in a few seconds is a dead pooled connection (a phone's NAT or a
// sleeping laptop dropped it silently), not a slow server — waiting the full
// 15s before retrying on a fresh connection was most of the "lag coming back
// from idle." Writes keep the long first attempt: retrying a write that the
// server actually did receive risks applying it twice.
const READ_FIRST_ATTEMPT_TIMEOUT_MS = 4000;

// Thin wrapper around fetch so every API call reacts the same way to a
// 401 (session cookie missing or expired) — dispatching an event App.jsx
// listens for to drop back to the login screen, instead of each call site
// having to check for it individually.
//
// Also times out and retries once. Without this, a stale connection —
// browser-cached keep-alive left over from a long-idle tab, or the pod
// mid-restart during a deploy — just hangs forever with zero recovery
// short of a manual page refresh (reported live: "every page... if idle
// too long or sometimes on a restart it just seems stuck"). A timed-out
// attempt is essentially always a dead connection, not a slow server, so
// one retry on a fresh connection is the right response, not an error.
export async function apiFetch(url, opts, _attempt = 1) {
  const controller = new AbortController();
  const isRead = !opts || !opts.method || opts.method === 'GET';
  const timeoutMs = isRead && _attempt === 1 ? READ_FIRST_ATTEMPT_TIMEOUT_MS : REQUEST_TIMEOUT_MS;
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(url, { ...opts, signal: controller.signal });
    if (res.status === 401) {
      window.dispatchEvent(new Event('naradi:unauthorized'));
    }
    return res;
  } catch (err) {
    if (err.name === 'AbortError' && _attempt === 1) {
      return apiFetch(url, opts, 2);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

// login/logout/checkAuth deliberately don't go through apiFetch — a wrong
// password legitimately 401s and shouldn't fire the same
// "session expired, show login" event apiFetch dispatches for everything
// else. Same timeout+retry-once protection though: checkAuth in particular
// runs on every page load before anything else, so a hung connection here
// would otherwise show the "still checking" blank screen forever — the
// exact "every page... on idle or a restart it just seems stuck" report
// this fix addresses.
export async function fetchWithTimeout(url, opts, _attempt = 1) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    return await fetch(url, { ...opts, signal: controller.signal });
  } catch (err) {
    if (err.name === 'AbortError' && _attempt === 1) {
      return fetchWithTimeout(url, opts, 2);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

// FastAPI puts the reason in `detail`: a string, or a list of problems.
export async function failureText(res) {
  try {
    const { detail } = await res.json();
    if (Array.isArray(detail)) return detail.map((d) => (typeof d === 'string' ? d : d.message || d.msg)).join('\n');
    if (detail) return detail;
  } catch {
    // Not JSON; fall through to the status code.
  }
  return `Request failed (${res.status})`;
}

export async function apiRequest(url, opts) {
  const res = await apiFetch(url, opts);
  if (!res.ok) throw new Error(await failureText(res));
  return res.json();
}

export const jsonRequest = async (url, method, payload) => {
  const res = await apiFetch(url, { method, headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    throw new Error(typeof detail === 'string' ? detail : `That didn’t save (${res.status})`);
  }
  return res.json();
};
