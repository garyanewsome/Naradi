// Login, logout and the session check.
import { fetchWithTimeout } from './http';

export async function login(password) {
  const res = await fetchWithTimeout('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ password }),
  });
  return res.ok;
}

export async function logout() {
  await fetchWithTimeout('/logout', { method: 'POST' });
}

export async function checkAuth() {
  const res = await fetchWithTimeout('/auth/check');
  return res.ok;
}
