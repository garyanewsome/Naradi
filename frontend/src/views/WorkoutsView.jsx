import { useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import AddButton from '../components/AddButton.jsx';
import DailyCharts from '../components/DailyCharts.jsx';
import OtreraLink from '../components/OtreraLink.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import DailyTab from './DailyTab.jsx';
import { cardGrid, outline, solid } from './workoutStyles.js';

// Calories and macros. Training and weigh-ins are in Otrera.
const TABS = [
  ['daily', 'Daily'],
  ['charts', 'Charts'],
];
const RANGES = [
  [4, '4 weeks'],
  [13, '3 months'],
  [52, 'Year'],
];

export default function WorkoutsView({ onOpenDrawer, active }) {
  const [tab, setTab] = useState('daily');
  const [weeks, setWeeks] = useState(13);
  const [focus, setFocus] = useState(0);
  const isMobile = useIsMobile();
  const button = (on) => ({ ...(on ? solid : outline), padding: isMobile ? '6px 9px' : '6px 12px', fontSize: 12 });

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
      <TopBar title="Fitness" onOpenDrawer={onOpenDrawer}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {TABS.map(([key, label]) => (
            <button key={key} type="button" onClick={() => setTab(key)} aria-pressed={tab === key} style={button(tab === key)}>
              {label}
            </button>
          ))}
        </div>
      </TopBar>
      <div style={{ flex: 1, minHeight: 0, overflowY: 'auto', padding: isMobile ? 14 : 24 }}>
        {/* The bottom padding lets the last card scroll clear of the + button. */}
        <div style={{ maxWidth: 1240, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: 12, paddingBottom: 88 }}>
          <div style={{ alignSelf: 'flex-end' }}>
            <OtreraLink />
          </div>
          {/* The entry form stays mounted so half-typed numbers aren't lost. */}
          <div style={{ display: tab === 'daily' ? 'block' : 'none' }}>
            <DailyTab active={active && tab === 'daily'} focus={focus} />
          </div>
          {tab === 'charts' && (
            <>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                {RANGES.map(([key, text]) => (
                  <button key={key} type="button" onClick={() => setWeeks(key)} aria-pressed={weeks === key} style={button(weeks === key)}>
                    {text}
                  </button>
                ))}
              </div>
              <div style={cardGrid}>
                <DailyCharts active={active} weeks={weeks} />
              </div>
            </>
          )}
        </div>
      </div>
      <AddButton
        onDaily={() => {
          setTab('daily');
          setFocus((n) => n + 1);
        }}
      />
    </div>
  );
}
