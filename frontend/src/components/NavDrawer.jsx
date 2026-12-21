import { useNavOrder } from '../lib/navOrder.js';
import { otreraURL } from './OtreraLink.jsx';

export const ITEMS = [
  {
    key: 'today',
    label: 'Today',
    pinned: 'top',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <circle cx="8" cy="8" r="3" stroke={color} strokeWidth="1.4" />
        <path d="M8 1.5v1.8M8 12.7v1.8M1.5 8h1.8M12.7 8h1.8M3.4 3.4l1.3 1.3M11.3 11.3l1.3 1.3M3.4 12.6l1.3-1.3M11.3 4.7l1.3-1.3" stroke={color} strokeWidth="1.3" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    key: 'chat',
    color: '#2ee6ff',
    label: 'Chat',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M2 3h12v8H6l-3 3v-3H2z" stroke={color} strokeWidth="1.4" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    key: 'tasks',
    color: '#3bffa0',
    label: 'The Board',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <rect x="2" y="2" width="5" height="5" stroke={color} strokeWidth="1.4" />
        <rect x="9" y="2" width="5" height="5" stroke={color} strokeWidth="1.4" />
        <rect x="2" y="9" width="5" height="5" stroke={color} strokeWidth="1.4" />
        <rect x="9" y="9" width="5" height="5" stroke={color} strokeWidth="1.4" />
      </svg>
    ),
  },
  {
    key: 'todo',
    color: '#b46bff',
    label: 'Todo',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <rect x="2" y="2.5" width="3.5" height="3.5" rx="1" stroke={color} strokeWidth="1.2" />
        <path d="M2.9 4.2l0.7 0.7 1.3-1.3" stroke={color} strokeWidth="1" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M7.5 4.2H14" stroke={color} strokeWidth="1.3" strokeLinecap="round" />
        <rect x="2" y="10" width="3.5" height="3.5" rx="1" stroke={color} strokeWidth="1.2" />
        <path d="M7.5 11.7H14" stroke={color} strokeWidth="1.3" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    key: 'notes',
    color: '#39ff14',
    label: 'Notes',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <rect x="2" y="2" width="12" height="12" rx="2" stroke={color} strokeWidth="1.3" />
        <path d="M4.7 5.8h6.6M4.7 8h6.6M4.7 10.2h4" stroke={color} strokeWidth="1.1" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    key: 'habits',
    color: '#ff4fc0',
    app: true,
    label: 'Trackers',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path
          d="M8 1c1 2.5-1 3.2-1 5.2A2.8 2.8 0 0 0 8 12a2.6 2.6 0 0 0 1.6-4.7c1.4 1 1.9 2.2 1.4 3.7A4 4 0 0 1 4 9.5C4 6.7 6.5 5.5 8 1z"
          stroke={color}
          strokeWidth="1.2"
          strokeLinejoin="round"
        />
      </svg>
    ),
  },
  {
    key: 'chores',
    color: '#8c9eff',
    app: true,
    label: 'Chores',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M13.5 8a5.5 5.5 0 1 1-1.8-4.1" stroke={color} strokeWidth="1.4" strokeLinecap="round" />
        <path d="M12.2 1.5v2.7H9.5" stroke={color} strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M5.5 8.2l1.8 1.8 3.2-3.4" stroke={color} strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    key: 'workouts',
    color: '#ff5c5c',
    app: true,
    label: 'Fitness',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M4.5 4v8M11.5 4v8M2 6v4M14 6v4M4.5 8h7" stroke={color} strokeWidth="1.4" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    // The workout app, its own service: opens in a new tab like Library.
    key: 'otrera',
    color: '#c6ff3d',
    app: true,
    label: 'Otrera',
    external: otreraURL,
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M5.6 6.2C4.3 4.7 4.5 2 8 2s3.7 2.7 2.4 4.2" stroke={color} strokeWidth="1.3" strokeLinecap="round" />
        <circle cx="8" cy="9.8" r="4.4" stroke={color} strokeWidth="1.3" />
      </svg>
    ),
  },
  {
    key: 'entertainment',
    color: '#ffc247',
    app: true,
    label: 'Entertainment',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <rect x="1.8" y="4" width="12.4" height="9" rx="1.6" stroke={color} strokeWidth="1.3" />
        <path d="M5.5 1.8L8 4l2.5-2.2" stroke={color} strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M6.8 6.6l3.2 1.9-3.2 1.9z" stroke={color} strokeWidth="1.1" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    key: 'graph',
    color: '#b58cff',
    app: true,
    label: 'Graph',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <circle cx="3.5" cy="4" r="1.6" stroke={color} strokeWidth="1.3" />
        <circle cx="12.5" cy="5" r="1.6" stroke={color} strokeWidth="1.3" />
        <circle cx="7" cy="12.5" r="1.6" stroke={color} strokeWidth="1.3" />
        <path d="M5 4.4l6 .4M4.3 5.4l2 5.6M11.7 6.4L8 11.3" stroke={color} strokeWidth="1.1" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    key: 'trends',
    color: '#2fd4c4',
    app: true,
    label: 'Trends',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M2 12.5l4-4.5 3 2.5L14 4" stroke={color} strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M10.5 4H14v3.5" stroke={color} strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
    ),
  },
  {
    key: 'sketch',
    color: '#ff8a1f',
    app: true,
    label: 'Sketch',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M3 11.5l1-3.2 6-6a1.4 1.4 0 0 1 2 2l-6 6-3.2 1z" stroke={color} strokeWidth="1.2" strokeLinejoin="round" />
        <path d="M2.5 13.5h11" stroke={color} strokeWidth="1.2" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    key: 'settings',
    label: 'Settings',
    pinned: 'bottom',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M2 4.5h6.5M12 4.5h2M2 11.5h2M7.5 11.5H14" stroke={color} strokeWidth="1.4" strokeLinecap="round" />
        <circle cx="10.2" cy="4.5" r="1.8" stroke={color} strokeWidth="1.3" />
        <circle cx="5.8" cy="11.5" r="1.8" stroke={color} strokeWidth="1.3" />
      </svg>
    ),
  },
  {
    key: 'system',
    label: 'System',
    pinned: 'bottom',
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <rect x="1.8" y="2.5" width="12.4" height="8.2" rx="1.6" stroke={color} strokeWidth="1.3" />
        <path d="M4 7.6h1.7l1.1-2 1.6 3.4 1.1-1.4H12" stroke={color} strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M5.5 13.5h5M8 10.7v2.8" stroke={color} strokeWidth="1.3" strokeLinecap="round" />
      </svg>
    ),
  },
  {
    // Not a Naradi view: opens the Kavita library (books/PDFs) in a new tab.
    // Same host you reached Naradi on, so it works unchanged on the LAN and
    // over Tailscale. (The .home.local ingress name only routes Naradi
    // itself, so fall back to the server's LAN address for that one.)
    key: 'library',
    color: '#4da3ff',
    app: true,
    label: 'Library',
    external: () => {
      const host = window.location.hostname.endsWith('.home.local') ? '100.110.64.46' : window.location.hostname;
      return `http://${host}:5000`;
    },
    icon: (color) => (
      <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
        <path d="M2.5 3.2c1.9-.5 3.7-.3 5.5.8v9c-1.8-1.1-3.6-1.3-5.5-.8v-9z" stroke={color} strokeWidth="1.3" strokeLinejoin="round" />
        <path d="M13.5 3.2c-1.9-.5-3.7-.3-5.5.8v9c1.8-1.1 3.6-1.3 5.5-.8v-9z" stroke={color} strokeWidth="1.3" strokeLinejoin="round" />
      </svg>
    ),
  },
];

// The Apps entry itself: always last in the menu, above Settings and System.
const APPS_ITEM = {
  key: 'apps',
  label: 'Apps',
  icon: (color) => (
    <svg width="16" height="16" viewBox="0 0 16 16" fill={color}>
      {[3, 8, 13].flatMap((y) => [3, 8, 13].map((x) => <circle key={`${x}-${y}`} cx={x} cy={y} r="1.5" />))}
    </svg>
  ),
};

// The movable views in their saved order, split into those in the menu and
// those on the Apps page.
export function splitItems({ order, apps }) {
  const items = arrange(ITEMS.filter((item) => !item.pinned), order);
  // A view added after the choice was saved (so it's in neither list) still
  // starts out where it belongs.
  const onApps = (item) => (apps ? apps.includes(item.key) || (!!item.app && !order.includes(item.key)) : !!item.app);
  return { menu: items.filter((item) => !onApps(item)), apps: items.filter(onApps) };
}

// Saved keys first, in their order; anything newer than the saved order
// follows in its default place at the end.
export function arrange(items, order) {
  const rank = (item) => {
    const index = order.indexOf(item.key);
    return index === -1 ? order.length : index;
  };
  return [...items].sort((a, b) => rank(a) - rank(b));
}

function StarIcon({ color }) {
  return (
    <svg width="11" height="11" viewBox="0 0 12 12" fill={color}>
      <path d="M6 0.5l1.64 3.53 3.86.46-2.9 2.64.79 3.87L6 9.1 2.61 11l.79-3.87-2.9-2.64 3.86-.46z" />
    </svg>
  );
}

function OverdueMark({ color }) {
  return (
    <span aria-hidden="true" style={{ color, fontSize: 13, fontWeight: 800, lineHeight: 1, width: 11, textAlign: 'center' }}>
      !
    </span>
  );
}

export default function NavDrawer({ open, activeView, onNavigate, onClose, todoAttention }) {
  // Loaded as soon as the app is, then again on each opening, so a change
  // made on another device shows up.
  const [layout] = useNavOrder(open);

  if (!open) return null;

  const { menu, apps } = splitItems(layout);
  // In Apps, the menu marks Apps as where you are.
  const inApps = apps.some((item) => item.key === activeView);

  const renderItem = (item) => {
      const active = item.key === activeView || (item.key === 'apps' && inApps);
      // Todo's due marks move to the Apps entry if Todo lives there.
      const marksTodo = item.key === 'todo' || (item.key === 'apps' && apps.some((a) => a.key === 'todo'));
      const color = active ? 'var(--accent)' : '#c7c8cc';
      return (
        <button
          key={item.key}
          onClick={() => {
            if (item.external) {
              window.open(item.external(), '_blank', 'noopener');
            } else {
              onNavigate(item.key);
            }
            onClose();
          }}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 12,
            padding: '12px 20px',
            background: active ? 'var(--accent-wash)' : 'transparent',
            borderLeft: active ? '2px solid var(--accent)' : '2px solid transparent',
            borderTop: 'none',
            borderRight: 'none',
            borderBottom: 'none',
            color,
            fontSize: 14,
            fontWeight: active ? 600 : 400,
            textAlign: 'left',
          }}
        >
          {item.icon(color)}
          {item.label}
          {item.external && (
            <svg width="11" height="11" viewBox="0 0 12 12" fill="none" aria-hidden="true" style={{ marginLeft: -4, opacity: 0.6 }}>
              <path d="M4.5 2.5H2.5v7h7v-2M6.5 2.5h3v3M9.5 2.5L5.5 6.5" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          )}
          {marksTodo && todoAttention.overdue > 0 && (
            <span
              title={`${todoAttention.overdue} item${todoAttention.overdue === 1 ? '' : 's'} overdue`}
              style={{ display: 'flex', marginLeft: -4 }}
            >
              <OverdueMark color="#ff6b6b" />
            </span>
          )}
          {marksTodo && todoAttention.dueToday > 0 && (
            <span
              title={`${todoAttention.dueToday} item${todoAttention.dueToday === 1 ? '' : 's'} due today`}
              style={{ display: 'flex', marginLeft: todoAttention.overdue > 0 ? -6 : -4 }}
            >
              {/* Hardcoded to Todo's own accent (not the `color` var
                  above, which tracks whichever view is currently
                  active) so it reads as "Todo" branded regardless of
                  what you're looking at right now. */}
              <StarIcon color="#b46bff" />
            </span>
          )}
        </button>
      );
  };

  return (
    <>
      <div onClick={onClose} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.55)', zIndex: 40 }} />
      <div
        style={{
          position: 'fixed',
          top: 0,
          left: 0,
          bottom: 0,
          width: 'min(280px, 85vw)',
          background: 'var(--panel)',
          borderRight: '1px solid var(--border)',
          padding: 'max(20px, env(safe-area-inset-top)) 0 20px',
          display: 'flex',
          flexDirection: 'column',
          gap: 2,
          zIndex: 41,
          // A short screen scrolls rather than cutting items off.
          overflowY: 'auto',
        }}
      >
        <div style={{ padding: '0 20px 16px', fontSize: 12, color: 'var(--text-dim)', textTransform: 'uppercase', letterSpacing: '0.08em' }}>
          Views
        </div>
        {ITEMS.filter((item) => item.pinned === 'top').map(renderItem)}
        {menu.map(renderItem)}
        {apps.length > 0 && renderItem(APPS_ITEM)}

        {/* Pinned to the bottom, like a settings link: marginTop:auto pushes
            it to the end of the drawer, below a thin divider. */}
        <div style={{ marginTop: 'auto', display: 'flex', flexDirection: 'column', flexShrink: 0, borderTop: '1px solid var(--border)', paddingTop: 8, paddingBottom: 'env(safe-area-inset-bottom)' }}>
          {ITEMS.filter((item) => item.pinned === 'bottom').map(renderItem)}
        </div>
      </div>
    </>
  );
}
