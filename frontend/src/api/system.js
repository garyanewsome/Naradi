// The System page, alerts, weather, and the wake-from-idle ping.
import { apiFetch } from './http';

// Host + service status for the System page.
export async function getSystem() {
  const res = await apiFetch('/system');
  if (!res.ok) throw new Error(`System status failed (${res.status})`);
  return res.json();
}

// Problems worth interrupting Today for: services not answering, and the deep
// checks in app/health_checks.py (e.g. Hindsight can't extract memories).
export async function getAlerts() {
  const res = await apiFetch('/alerts');
  if (!res.ok) throw new Error(`Alerts failed (${res.status})`);
  return (await res.json()).alerts;
}

export async function getWeather() {
  const res = await apiFetch('/weather');
  if (!res.ok) throw new Error(`Weather failed (${res.status})`);
  return res.json();
}

export async function searchWeatherLocations(q) {
  const res = await apiFetch(`/weather/search?q=${encodeURIComponent(q)}`);
  if (!res.ok) throw new Error(`Search failed (${res.status})`);
  return (await res.json()).results;
}

export async function setWeatherLocation({ name, latitude, longitude }) {
  const res = await apiFetch('/weather/location', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, latitude, longitude }),
  });
  if (!res.ok) throw new Error(`Save failed (${res.status})`);
  return res.json();
}

// A throwaway request to /health with a short timeout, sent when the tab
// wakes from idle: if the pooled connections went stale, this one burns the
// dead connection quickly (and fails fast) so the real requests that follow
// get a fresh one instead of each hanging on its own dead socket.
export async function pingHealth() {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 3000);
  try {
    await fetch('/health', { signal: controller.signal, cache: 'no-store' });
  } catch {
    // Timed out or offline — the follow-up requests have their own retry.
  } finally {
    clearTimeout(timer);
  }
}
