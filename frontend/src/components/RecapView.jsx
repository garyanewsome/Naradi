import { dim } from '../views/workoutStyles.js';
import { shortDate } from './Charts.jsx';

// A saved recap drawn from its facts: board tasks and fitness first, todos
// just before what's slipping. The vault note stays markdown (see app/recap.py).

const heading = { margin: '0 0 8px', fontSize: 12, fontWeight: 700, letterSpacing: '0.08em', textTransform: 'uppercase', color: 'var(--accent)' };
const section = { padding: '12px 0', borderTop: '1px solid var(--border)' };
const tiles = { display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(110px, 1fr))', gap: 8, marginBottom: 8 };
const tile = { background: 'var(--bg)', border: '1px solid var(--border)', borderRadius: 10, padding: '8px 10px' };
const list = { margin: '4px 0 0', paddingLeft: 18, fontSize: 14, lineHeight: 1.5 };

const num = (n) => Number(n).toLocaleString(undefined, { maximumFractionDigits: 1 });
const plural = (n, word, many) => `${num(n)} ${n === 1 ? word : many || `${word}s`}`;
const set = (s) => {
  const held = !s.reps && s.seconds;
  const done = held ? `${s.seconds} s` : s.reps;
  if (s.weight == null) return held ? done : `${done} reps`;
  const side = s.per_side == null ? '' : ` (${s.per_side} a side)`;
  return `${s.weight} ${s.unit || 'lb'}${side} × ${done}`;
};

function Tile({ label, value, sub }) {
  return (
    <div style={tile}>
      <div style={{ fontSize: 22, fontWeight: 700, lineHeight: 1.2 }}>{value}</div>
      <div style={{ fontSize: 12, color: 'var(--text-dim)' }}>{label}</div>
      {sub && <div style={{ fontSize: 11, color: 'var(--text-dim)', marginTop: 2 }}>{sub}</div>}
    </div>
  );
}

function Section({ title, children }) {
  return (
    <div style={section}>
      <h3 style={heading}>{title}</h3>
      {children}
    </div>
  );
}

// Items grouped under their todo list's name, each group folded shut.
function Folded({ rows, noun, line }) {
  const groups = {};
  rows.forEach((row) => { (groups[row.list] ||= []).push(row); });
  return Object.entries(groups).map(([name, items]) => (
    <details key={name} style={{ marginTop: 4 }}>
      <summary style={{ cursor: 'pointer', fontSize: 14 }}>
        {name}: {items.length} {noun}
      </summary>
      <ul style={list}>{items.map((row, i) => <li key={i}>{line(row)}</li>)}</ul>
    </details>
  ));
}

function Fitness({ facts }) {
  const gym = facts.gym || [];
  const daily = facts.daily && facts.daily.week.days ? facts.daily : null;
  const avg = daily?.week.average;
  const before = daily?.previous.average;
  const hasWork = gym.length || facts.previous_volume || facts.new_bests?.length || facts.activities?.length || facts.activities_error || facts.lifts_error || avg;
  if (!hasWork) return null;
  return (
    <Section title="Fitness">
      <div style={tiles}>
        <Tile label="gym days" value={gym.length} sub={`week before: ${facts.previous_gym_days ?? 0}`} />
        <Tile label="lb lifted" value={num(facts.volume || 0)} sub={`week before: ${num(facts.previous_volume || 0)}`} />
        {avg?.calories_in != null && <Tile label="eaten a day" value={num(avg.calories_in)} sub={before?.calories_in != null ? `week before: ${num(before.calories_in)}` : null} />}
        {avg?.balance != null && (
          <Tile label={avg.balance < 0 ? 'deficit a day' : 'surplus a day'} value={num(Math.abs(avg.balance))} sub={before?.balance != null ? `week before: ${num(Math.abs(before.balance))} ${before.balance < 0 ? 'deficit' : 'surplus'}` : null} />
        )}
        {avg?.protein_g != null && <Tile label="protein a day (g)" value={num(avg.protein_g)} sub={before?.protein_g != null ? `week before: ${num(before.protein_g)}` : null} />}
      </div>
      {facts.lifts_error && <div style={dim}>{facts.lifts_error}.</div>}
      {gym.length > 0 && (
        <ul style={list}>
          {gym.map((g) => (
            <li key={g.date}>{shortDate(g.date)}{g.session ? ` ${g.session}` : ''}: {plural(g.sets, 'set')}, {num(g.volume)} lb</li>
          ))}
        </ul>
      )}
      {facts.new_bests?.length > 0 && (
        <ul style={list}>
          {facts.new_bests.map((b) => (
            <li key={b.exercise}><strong>New best, {b.exercise}:</strong> {set(b.new)} <span style={dim}>(was {set(b.old)})</span></li>
          ))}
        </ul>
      )}
      {facts.activities_error && <div style={dim}>{facts.activities_error}.</div>}
      {facts.activities?.length > 0 && (
        <ul style={list}>
          {facts.activities.map((a) => (
            <li key={a.name}>{a.name}: {plural(a.count, 'time')}, {a.minutes} min{a.miles ? `, ${a.miles} mi` : ''}</li>
          ))}
        </ul>
      )}
    </Section>
  );
}

export default function RecapView({ recap }) {
  const facts = recap.facts;
  const tasks = facts.tasks_done || [];
  const todos = facts.todos_done || [];
  const slipping = facts.slipping || { tasks: [], chores: [], habits: [], todos: [] };
  const slippingCount = slipping.tasks.length + slipping.chores.length + slipping.habits.length + slipping.todos.length;
  const habits = facts.habits || [];
  return (
    <div style={{ fontSize: 14, lineHeight: 1.5, overflowWrap: 'anywhere' }}>
      {!facts.complete && <p style={{ ...dim, margin: '8px 0 0' }}>Week still in progress: as of {shortDate(facts.as_of)}.</p>}
      {recap.summary && <p style={{ margin: '10px 0 4px' }}>{recap.summary}</p>}

      <Section title="Board tasks">
        <div style={tiles}>
          <Tile label="board tasks done" value={tasks.length} />
          <Tile label="todos done" value={todos.length} />
        </div>
        {tasks.length > 0 && <ul style={list}>{tasks.map((t, i) => <li key={i}>{t}</li>)}</ul>}
      </Section>

      <Fitness facts={facts} />

      {facts.dev_work?.length > 0 && (
        <Section title="Built">
          <ul style={list}>
            {facts.dev_work.map((d, i) => (
              <li key={i}>
                <span style={dim}>{shortDate(d.date)}{d.kind === 'overnight' ? ' overnight' : ''}</span> <strong>{d.title}</strong>
                {d.detail && <span style={{ color: 'var(--text-dim)' }}>. {d.detail}</span>}
              </li>
            ))}
          </ul>
        </Section>
      )}

      {habits.length > 0 && (
        <Section title="Habits">
          <ul style={{ ...list, listStyle: 'none', paddingLeft: 0 }}>
            {habits.map((h) => (
              <li key={h.name}>{h.name}: <strong>{h.days}</strong> of 7 days <span style={dim}>(week before: {h.previous})</span></li>
            ))}
          </ul>
        </Section>
      )}

      {facts.chores_done?.length > 0 && (
        <Section title="Chores">
          <ul style={list}>{facts.chores_done.map((c, i) => <li key={i}>{c.name} <span style={dim}>({shortDate(c.date)})</span></li>)}</ul>
        </Section>
      )}

      {todos.length > 0 && (
        <Section title="Todos done">
          <Folded rows={todos} noun="done" line={(t) => t.text} />
        </Section>
      )}

      {slippingCount > 0 && (
        <Section title="Slipping">
          <ul style={list}>
            {slipping.tasks.map((t, i) => <li key={`t${i}`}>Overdue task: {t.title} <span style={dim}>(due {shortDate(t.date)})</span></li>)}
            {slipping.chores.map((c) => <li key={`c${c}`}>Chore due: {c}</li>)}
            {slipping.habits.map((h) => <li key={`h${h}`}>Habit not logged this week: {h}</li>)}
          </ul>
          <Folded rows={slipping.todos} noun="overdue" line={(t) => <>{t.text} <span style={dim}>(due {shortDate(t.date)})</span></>} />
        </Section>
      )}

      {facts.upcoming?.length > 0 && (
        <Section title="Next week">
          <ul style={list}>{facts.upcoming.map((u, i) => <li key={i}>{u.title} <span style={dim}>({shortDate(u.date)})</span></li>)}</ul>
        </Section>
      )}
    </div>
  );
}
