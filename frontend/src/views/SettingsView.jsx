import { useEffect, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import { splitItems } from '../components/NavDrawer.jsx';
import SortableList from '../components/SortableList.jsx';
import { setNavApps, setNavOrder, useNavOrder } from '../lib/navOrder.js';
import { getPersona, setPersona } from '../api/index.js';
import { card, dim, outline } from './workoutStyles.js';

function MenuOrder({ active }) {
  const [layout, loadFailed] = useNavOrder(active);
  const [saveError, setSaveError] = useState('');
  const { menu, apps } = splitItems(layout);
  const error = saveError || (loadFailed && 'Couldn’t reach Naradi; this may not be the latest order.');

  function run(...saves) {
    setSaveError('');
    Promise.all(saves).catch(() => setSaveError('Couldn’t save the menu.'));
  }

  const keys = (items) => items.map((item) => item.key);

  // Moves a view between the menu and Apps, at the end of where it lands.
  function move(item, toApps) {
    const inMenu = keys(menu).filter((k) => k !== item.key);
    const inApps = keys(apps).filter((k) => k !== item.key);
    (toApps ? inApps : inMenu).push(item.key);
    run(setNavOrder([...inMenu, ...inApps]), setNavApps(inApps));
  }

  const row = (toApps) => (item) => (
    <div style={{ flex: 1, display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
      {item.icon('#c7c8cc')}
      <span style={{ fontSize: 14, marginLeft: 4 }}>{item.label}</span>
      <button
        type="button"
        onClick={() => move(item, toApps)}
        aria-label={`Move ${item.label} to ${toApps ? 'Apps' : 'the menu'}`}
        style={{ ...outline, marginLeft: 'auto', padding: '6px 10px', fontSize: 12.5 }}
      >
        {toApps ? 'To Apps' : 'To menu'}
      </button>
    </div>
  );

  const heading = { fontSize: 13, fontWeight: 600, margin: '6px 0 0' };
  return (
    <section style={{ ...card, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <h2 style={{ fontSize: 15, fontWeight: 600, margin: 0 }}>Menu and Apps</h2>
      <div style={dim}>Drag by the handle to reorder. Today stays at the top; Apps, Settings and System at the bottom. Saved for all your devices.</div>
      {error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>}
      <h3 style={heading}>In the menu</h3>
      <SortableList items={menu} onReorder={(next) => run(setNavOrder([...keys(next), ...keys(apps)]))} renderRow={row(true)} />
      <h3 style={heading}>In Apps</h3>
      {apps.length === 0 && <div style={dim}>Nothing here, so Apps is hidden from the menu.</div>}
      <SortableList items={apps} onReorder={(next) => run(setNavOrder([...keys(menu), ...keys(next)]))} renderRow={row(false)} />
      {(layout.order.length > 0 || layout.apps) && (
        <button type="button" onClick={() => run(setNavOrder([]), setNavApps(null))} style={{ ...outline, alignSelf: 'flex-start', marginTop: 4 }}>
          Reset to default
        </button>
      )}
    </section>
  );
}

function Personality({ active }) {
  const [enabled, setEnabled] = useState(null); // null until loaded
  const [error, setError] = useState('');

  useEffect(() => {
    if (!active) return;
    getPersona()
      .then((value) => {
        setEnabled(value);
        setError('');
      })
      .catch(() => setError('Couldn’t load this setting.'));
  }, [active]);

  function toggle(next) {
    setEnabled(next);
    setError('');
    setPersona(next).catch(() => {
      setEnabled(!next);
      setError('Couldn’t save this setting.');
    });
  }

  return (
    <section style={{ ...card, display: 'flex', flexDirection: 'column', gap: 8 }}>
      <h2 style={{ fontSize: 15, fontWeight: 600, margin: 0 }}>Personality</h2>
      <div style={dim}>A composed assistant with a dry wit. Chat only, from your next message, on all your devices.</div>
      {error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>}
      <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 14 }}>
        <input type="checkbox" checked={!!enabled} disabled={enabled === null} onChange={(e) => toggle(e.target.checked)} />
        Use personality
      </label>
    </section>
  );
}

export default function SettingsView({ onOpenDrawer, active }) {
  const isMobile = useIsMobile();
  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
      <TopBar title="Settings" onOpenDrawer={onOpenDrawer} />
      <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: isMobile ? 14 : 24 }}>
        <div style={{ maxWidth: 480, display: 'flex', flexDirection: 'column', gap: 12 }}>
          <Personality active={active} />
          <MenuOrder active={active} />
        </div>
      </div>
    </div>
  );
}
