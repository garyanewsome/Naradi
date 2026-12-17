import { useEffect, useState } from 'react';
import { listActivities } from '../api/index.js';
import FoldCard, { CardList } from '../components/FoldCard.jsx';
import { parseISODate } from '../lib/dates.js';
import { groupBy, minutesText, paceText, totalsText, weekStart } from '../lib/activities.js';
import { dim, longDate, number, outline, solid } from './workoutStyles.js';

const shortDate = (iso) => parseISODate(iso).toLocaleDateString(undefined, { month: 'short', day: 'numeric' });

function Entry({ entry, showDate }) {
  return (
    <div style={{ padding: '7px 0', borderTop: '1px solid var(--border)', overflowWrap: 'anywhere' }}>
      <div style={{ fontSize: 13 }}>
        {[showDate && shortDate(entry.date), entry.activity].filter(Boolean).join(' · ')}
      </div>
      <div style={dim}>
        {[entry.distance !== null && `${number(entry.distance)} ${entry.distance_unit}`, entry.duration_seconds && minutesText(entry.duration_seconds), paceText(entry)]
          .filter(Boolean)
          .join(' · ')}
      </div>
      {entry.note && <div style={dim}>{entry.note}</div>}
    </div>
  );
}

// A total that opens to show what's in it.
function Group({ title, subtitle, entries, children }) {
  return (
    <FoldCard title={title} subtitle={subtitle} summary={totalsText(entries)}>
      <div style={{ marginTop: 10, display: 'flex', flexDirection: 'column', gap: 8 }}>{children}</div>
    </FoldCard>
  );
}

const names = (entries) => [...new Set(entries.map((e) => e.activity))].join(' · ');

const VIEWS = [
  ['day', 'By day'],
  ['week', 'By week'],
  ['type', 'By activity'],
];

// Read-only: activities are logged in Otrera, the workout app.
export default function ActivityTab({ active }) {
  const [data, setData] = useState(null);
  const [view, setView] = useState('day');
  const [error, setError] = useState('');

  useEffect(() => {
    if (!active) return undefined;
    let current = true;
    listActivities()
      .then((next) => {
        if (!current) return;
        setData(next);
        setError(next.error || '');
      })
      .catch(() => current && setError('Couldn’t load activities.'));
    return () => {
      current = false;
    };
  }, [active]);

  if (data === null) return <div style={dim}>{error || 'Loading…'}</div>;

  const list = (entries, showDate) => entries.map((entry) => <Entry key={entry.id} entry={entry} showDate={showDate} />);
  const days = (entries) =>
    groupBy(entries, (e) => e.date).map(([date, items]) => (
      <Group key={date} title={longDate(date)} subtitle={names(items)} entries={items}>{list(items)}</Group>
    ));

  return (
    <>
      <div style={dim}>Activities are read-only here; log and edit them in Otrera.</div>
      {data.entries.length === 0 && !error && <div style={dim}>No activities yet.</div>}
      {error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>}
      {data.entries.length > 0 && (
        <div style={{ display: 'flex', gap: 6 }}>
          {VIEWS.map(([key, text]) => (
            <button key={key} type="button" onClick={() => setView(key)} aria-pressed={view === key} style={{ ...(view === key ? solid : outline), padding: '5px 12px', fontSize: 12 }}>
              {text}
            </button>
          ))}
        </div>
      )}
      {view === 'day' && <CardList key="day" items={days(data.entries)} />}
      {view === 'week' && (
        <CardList
          key="week"
          items={groupBy(data.entries, (e) => weekStart(e.date)).map(([start, items]) => (
            <Group key={start} title={`Week of ${shortDate(start)}`} subtitle={names(items)} entries={items}>{days(items)}</Group>
          ))}
        />
      )}
      {view === 'type' && (
        <CardList
          key="type"
          items={groupBy(data.entries, (e) => e.activity).map(([name, items]) => (
            <Group key={name} title={name} entries={items}>{list(items, true)}</Group>
          ))}
        />
      )}
    </>
  );
}
