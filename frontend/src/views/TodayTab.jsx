import { useEffect, useState } from 'react';
import { dailyLog, workoutCharts } from '../api/index.js';
import { shortDate } from '../components/Charts.jsx';
import { minutesText } from '../lib/activities.js';
import { balanceText, macroText } from '../lib/daily.js';
import { trendChange } from '../lib/trend.js';
import { card, cardGrid, dim, longDate, number, outline, repsText, solid } from './workoutStyles.js';

const label = { fontSize: 12, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'var(--accent)' };
const big = { fontSize: 26, fontWeight: 700, lineHeight: 1.1 };
const plural = (count, word) => `${count} ${word}${count === 1 ? '' : 's'}`;

function setText(set) {
  if (set.weight === null) return !set.reps && set.seconds ? repsText(set) : `${set.reps} reps`;
  const side = set.per_side === null ? '' : ` (${number(set.per_side)} a side)`;
  return `${number(set.weight)} ${set.unit || 'lb'}${side} × ${repsText(set)}`;
}

function Stat({ value, caption }) {
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 2, minWidth: 0 }}>
      <span style={big}>{value}</span>
      <span style={dim}>{caption}</span>
    </div>
  );
}

function Panel({ title, children, action }) {
  return (
    <section style={{ ...card, display: 'flex', flexDirection: 'column', gap: 12, minWidth: 0 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <h2 style={{ ...label, margin: 0 }}>{title}</h2>
        {action && <span style={{ marginLeft: 'auto' }}>{action}</span>}
      </div>
      {children}
    </section>
  );
}

const row = { display: 'flex', flexWrap: 'wrap', gap: '14px 28px' };

// The Fitness page's front door: today's numbers and how the week is going.
export default function TodayTab({ active, days, onLog }) {
  const [daily, setDaily] = useState(null);
  const [charts, setCharts] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!active) return undefined;
    let current = true;
    Promise.all([dailyLog(4), workoutCharts(2)])
      .then(([nextDaily, nextCharts]) => {
        if (!current) return;
        setDaily(nextDaily);
        setCharts(nextCharts);
        setError('');
      })
      .catch(() => current && setError('Couldn’t load today’s numbers.'));
    return () => {
      current = false;
    };
  }, [active]);

  if (error) return <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{error}</div>;
  if (!daily || !charts) return <div style={dim}>Loading…</div>;

  const today = daily.days.find((d) => d.date === daily.today);
  const oldest = [...daily.days].reverse();
  const weights = daily.days.find((d) => d.weight !== null || d.weight_pf !== null);
  const homeTrend = trendChange(oldest, 'weight');
  const pfTrend = trendChange(oldest, 'weight_pf');
  const [thisWeek, lastWeek] = [charts.weeks[charts.weeks.length - 1], charts.weeks[charts.weeks.length - 2]];
  const weekDays = charts.days.filter((d) => d.date >= thisWeek.start);
  const otherSeconds = weekDays.reduce((sum, d) => sum + (d.seconds || 0), 0);
  const otherCount = weekDays.reduce((sum, d) => sum + (d.activities || 0), 0);
  const lastWorkout = (days || []).find((d) => d.sets.length > 0);
  const sessions = lastWorkout ? [...new Set(lastWorkout.sets.map((s) => s.session).filter(Boolean))] : [];
  const lastVolume = lastWorkout ? Object.entries(lastWorkout.volume).map(([unit, total]) => `${number(total)} ${unit}`).join(' · ') : '';
  const bests = charts.bests.slice(0, 5);
  const changeText = (t) => (t ? `${t.change > 0 ? '+' : t.change < 0 ? '−' : ''}${number(Math.abs(Math.round(t.change * 10) / 10))} lb over 4 weeks` : 'not enough weigh-ins for a trend');

  const eaten = today && (today.calories_in !== null || today.burned_total !== null);
  return (
    <div style={cardGrid}>
      <Panel title="Today" action={<button type="button" onClick={onLog} style={today ? outline : solid}>{today ? 'Edit today' : 'Log today'}</button>}>
        {!today && <div style={dim}>Nothing logged for today yet.</div>}
        {today && (
          <>
            <div style={row}>
              {today.weight !== null && <Stat value={number(today.weight)} caption="home weigh-in (lb)" />}
              {today.weight_pf !== null && <Stat value={number(today.weight_pf)} caption="PF weigh-in (lb)" />}
              {today.calories_in !== null && <Stat value={number(today.calories_in)} caption={today.calories_partial ? 'eaten so far' : 'eaten'} />}
              {today.burned_total !== null && <Stat value={number(today.burned_total)} caption="burned" />}
              {today.balance !== null && <Stat value={balanceText(today.balance)} caption="balance" />}
            </div>
            {macroText(today) && <div style={dim}>{macroText(today)}</div>}
            {today.gym_session && <div style={{ fontSize: 14 }}>Gym: {today.gym_session}</div>}
            {!eaten && today.weight === null && today.weight_pf === null && !today.gym_session && <div style={dim}>Only notes so far.</div>}
          </>
        )}
      </Panel>

      <Panel title="Weight">
        {daily.weight_problem && <div style={{ fontSize: 13, color: '#ffb020' }}>{daily.weight_problem}</div>}
        {weights ? (
          <>
            <div style={row}>
              {daily.days.find((d) => d.weight !== null) && (
                <Stat value={number(daily.days.find((d) => d.weight !== null).weight)} caption={`home, ${shortDate(daily.days.find((d) => d.weight !== null).date)}`} />
              )}
              {daily.days.find((d) => d.weight_pf !== null) && (
                <Stat value={number(daily.days.find((d) => d.weight_pf !== null).weight_pf)} caption={`PF, ${shortDate(daily.days.find((d) => d.weight_pf !== null).date)}`} />
              )}
            </div>
            <div style={{ fontSize: 13 }}>
              Home trend: {changeText(homeTrend)}<br />
              PF trend: {changeText(pfTrend)}
            </div>
            <div style={dim}>The two scales are kept apart. The Trends tab draws both.</div>
          </>
        ) : (
          <div style={dim}>No weigh-ins in the last 4 weeks.</div>
        )}
      </Panel>

      <Panel title="This week">
        <div style={row}>
          <Stat value={thisWeek.gym_days} caption={`gym ${thisWeek.gym_days === 1 ? 'day' : 'days'}${lastWeek ? ` (last week ${lastWeek.gym_days})` : ''}`} />
          <Stat value={number(thisWeek.volume)} caption={`lb lifted${lastWeek ? ` (last week ${number(lastWeek.volume)})` : ''}`} />
          <Stat value={thisWeek.sets} caption="sets" />
        </div>
        {charts.activities_error && <div role="alert" style={{ fontSize: 13, color: '#ff6b6b' }}>{charts.activities_error}</div>}
        {otherCount > 0 && <div style={{ fontSize: 13 }}>{otherCount} other {otherCount === 1 ? 'activity' : 'activities'}, {minutesText(otherSeconds)}</div>}
      </Panel>

      <Panel title="Last workout">
        {lastWorkout ? (
          <>
            <div style={{ fontSize: 15, fontWeight: 600 }}>{[longDate(lastWorkout.date), ...sessions].join(' · ')}</div>
            <div style={dim}>{[plural(lastWorkout.sets.length, 'set'), lastVolume].filter(Boolean).join(' · ')}</div>
          </>
        ) : (
          <div style={dim}>No workouts yet. Log one in Otrera, or upload your spreadsheet on the Log tab.</div>
        )}
      </Panel>

      {bests.length > 0 && (
        <Panel title="Latest personal bests">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {bests.map((b) => (
              <div key={b.exercise} style={{ display: 'flex', gap: 10, alignItems: 'baseline', flexWrap: 'wrap', fontSize: 14 }}>
                <span style={{ fontWeight: 600 }}>{b.exercise}</span>
                <span>{setText(b)}</span>
                <span style={{ ...dim, marginLeft: 'auto' }}>{shortDate(b.date)}</span>
              </div>
            ))}
          </div>
        </Panel>
      )}
    </div>
  );
}
