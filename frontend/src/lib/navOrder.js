import { useEffect, useState } from 'react';
import { getNavOrder, saveNavApps, saveNavOrder } from '../api/index.js';

// The menu layout ({order, apps}) lives on the server. `apps` lists the views
// on the Apps page, null meaning the default choice.
// A copy is kept in this browser so the
// menu is already right after a refresh, instead of drawing the default order
// and then shifting once the request comes back.
const CACHE_KEY = 'naradi:navOrder';
const CHANGED = 'naradi:nav-order';

function readCache() {
  try {
    const saved = JSON.parse(localStorage.getItem(CACHE_KEY));
    // A browser from before the Apps page cached just the order.
    if (Array.isArray(saved)) return { order: saved, apps: null };
    if (Array.isArray(saved?.order)) return saved;
  } catch {
    // Nothing readable: fall through to the defaults.
  }
  return { order: [], apps: null };
}

let latest = null; // survives even when storage is blocked

function publish(layout) {
  latest = layout;
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify(layout));
  } catch {
    // Private browsing: the order still applies until the page is reloaded.
  }
  window.dispatchEvent(new Event(CHANGED));
}

// Saves run one after another, so quick moves can't land out of order.
let saving = Promise.resolve();
let changes = 0;

function refresh() {
  const seen = changes;
  return saving.then(getNavOrder).then(({ order, apps }) => {
    // A move made while this was in flight is newer than the answer.
    if (seen === changes) publish({ order, apps: apps ?? null });
  });
}

function change(part, save) {
  changes += 1;
  publish({ ...(latest ?? readCache()), ...part });
  const result = saving.then(save);
  saving = result.catch(() => {});
  return result;
}

export const setNavOrder = (order) => change({ order }, () => saveNavOrder(order));
export const setNavApps = (apps) => change({ apps }, () => saveNavApps(apps));

// [{order, apps}, loadFailed]. Fetches again whenever refreshKey changes.
export function useNavOrder(refreshKey) {
  const [layout, setLayout] = useState(() => latest ?? readCache());
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const onChange = () => setLayout(latest);
    window.addEventListener(CHANGED, onChange);
    return () => window.removeEventListener(CHANGED, onChange);
  }, []);

  useEffect(() => {
    // If this fails the last known order stays, and the menu still works.
    refresh().then(
      () => setFailed(false),
      () => setFailed(true)
    );
  }, [refreshKey]);

  return [layout, failed];
}
