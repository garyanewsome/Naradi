import TopBar from '../components/TopBar.jsx';
import { splitItems } from '../components/NavDrawer.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import { useNavOrder } from '../lib/navOrder.js';

// The app drawer: a card for each view that isn't in the menu.
export default function AppsView({ onOpenDrawer, onNavigate, active }) {
  const [layout] = useNavOrder(active);
  const isMobile = useIsMobile();
  const { apps } = splitItems(layout);

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
      <TopBar title="Apps" onOpenDrawer={onOpenDrawer} />
      <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: isMobile ? 14 : 24 }}>
        <div style={{ maxWidth: 820, margin: '0 auto', display: 'grid', gridTemplateColumns: `repeat(auto-fill, minmax(${isMobile ? 100 : 150}px, 1fr))`, gap: isMobile ? 12 : 18 }}>
          {apps.map((item) => (
            <button
              key={item.key}
              type="button"
              onClick={() => (item.external ? window.open(item.external(), '_blank', 'noopener') : onNavigate(item.key))}
              style={{
                aspectRatio: '1',
                display: 'flex',
                flexDirection: 'column',
                alignItems: 'center',
                justifyContent: 'center',
                gap: 12,
                borderRadius: 16,
                color: item.color,
                background: `color-mix(in srgb, ${item.color} 9%, var(--panel))`,
                border: `1px solid color-mix(in srgb, ${item.color} 80%, transparent)`,
                boxShadow: `0 0 14px color-mix(in srgb, ${item.color} 30%, transparent)`,
                fontSize: 14,
                fontWeight: 600,
              }}
            >
              <span style={{ display: 'flex', transform: 'scale(2.2)', margin: 10 }}>{item.icon(item.color)}</span>
              {item.label}
            </button>
          ))}
        </div>
        {apps.length === 0 && <div style={{ textAlign: 'center', color: 'var(--text-faint)', fontSize: 13 }}>Everything is in the menu. Move views here in Settings.</div>}
      </div>
    </div>
  );
}
