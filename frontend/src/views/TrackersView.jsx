import { useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import HabitsPanel from '../components/HabitsPanel.jsx';
import TalliesPanel from '../components/TalliesPanel.jsx';

// The Trackers page: habits and tallies on two tabs. The menu entry and the
// page's view key are still `habits`.
export default function TrackersView({ onOpenDrawer }) {
  const [reordering, setReordering] = useState(false);
  const [tab, setTab] = useState('habits'); // 'habits' | 'tally'
  const [habitCount, setHabitCount] = useState(0);
  const isMobile = useIsMobile();

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
      <TopBar title="Trackers" subtitle={tab === 'habits' ? 'habits · last 7 days' : 'tally · last 30 days'} onOpenDrawer={onOpenDrawer} />

      <div role="tablist" style={{ display: 'flex', gap: 8, padding: isMobile ? '10px 14px 0' : '12px 24px 0' }}>
        {[['habits', 'Habits'], ['tally', 'Tally']].map(([key, label]) => (
          <button
            key={key}
            role="tab"
            aria-selected={tab === key}
            onClick={() => setTab(key)}
            style={{
              height: 32,
              padding: '0 16px',
              borderRadius: 8,
              fontSize: 13,
              fontWeight: 600,
              background: tab === key ? 'var(--accent-wash)' : 'transparent',
              border: `1px solid ${tab === key ? 'var(--accent-glow)' : 'var(--border)'}`,
              color: tab === key ? 'var(--accent)' : 'var(--text-dim)',
            }}
          >
            {label}
          </button>
        ))}
        {tab === 'habits' && habitCount > 1 && (
          <button
            onClick={() => setReordering(!reordering)}
            aria-pressed={reordering}
            style={{ marginLeft: 'auto', height: 32, padding: '0 14px', borderRadius: 8, fontSize: 12, fontWeight: 600, background: 'transparent', border: '1px solid var(--border)', color: reordering ? 'var(--accent)' : 'var(--text-dim)' }}
          >
            {reordering ? 'Done' : 'Reorder'}
          </button>
        )}
      </div>

      <div style={{ flex: 1, minHeight: 0, padding: isMobile ? 14 : 24, display: 'flex', flexDirection: 'column', gap: 12, overflowY: 'auto' }}>
        {tab === 'tally' && <TalliesPanel />}
        {tab === 'habits' && <HabitsPanel reordering={reordering} onCountChange={setHabitCount} />}
      </div>
    </div>
  );
}
