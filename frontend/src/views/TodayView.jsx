import TopBar from '../components/TopBar.jsx';
import RecapCard from '../components/RecapCard.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import AmountDialog from '../components/AmountDialog.jsx';
import { useEffect, useRef, useState } from 'react';
import {
  completeTask,
  getTodoAgenda,
  getAlerts,
  getWeather,
  listHabits,
  listTasks,
  setHabitDay,
  setWeatherLocation,
  skipTodoItem,
  updateTodoItem,
  logChore,
  unlogChore,
  weekendChores,
} from '../api/index.js';
import { parseISODate, todayISO } from '../lib/dates.js';
import { QUADRANT_BY_KEY, QUADRANTS } from '../lib/quadrants.js';
import { AlertsBanner } from '../components/today/AlertsBanner.jsx';
import { Card, DueTag, Empty, Row } from '../components/today/Card.jsx';
import { LocationPopover } from '../components/today/LocationPopover.jsx';
import { WeatherCard, WeatherHero } from '../components/today/WeatherCard.jsx';
import { CheckCircle, SkipIcon } from '../components/today/icons.jsx';
import { BOARD_COLOR, CHORE_COLOR, HABIT_COLOR, TODO_COLOR, announceChange } from '../components/today/shared.js';

const POLL_INTERVAL_MS = 60000;

export default function TodayView({ onOpenDrawer, onNavigate, active }) {
  const isMobile = useIsMobile();
  const [agenda, setAgenda] = useState(null);
  const [tasks, setTasks] = useState(null);
  const [enteringHabit, setEnteringHabit] = useState(null); // a habit with a unit
  const [habits, setHabits] = useState(null);
  const [chores, setChores] = useState(null);
  const [weather, setWeather] = useState(null);
  const [weatherError, setWeatherError] = useState(false);
  const [alerts, setAlerts] = useState(null);
  const [editingLocation, setEditingLocation] = useState(false);

  // Each source loads on its own, so a slow or failing one (weather is the
  // only call that leaves the house) never holds up the rest of the page.
  async function refreshLocal() {
    const [a, t, h, c] = await Promise.allSettled([getTodoAgenda(), listTasks('open'), listHabits(), weekendChores()]);
    if (c.status === 'fulfilled') setChores(c.value);
    if (a.status === 'fulfilled') setAgenda(a.value);
    if (t.status === 'fulfilled') setTasks(t.value);
    if (h.status === 'fulfilled') setHabits(h.value);
  }

  async function refreshWeather() {
    try {
      setWeather(await getWeather());
      setWeatherError(false);
    } catch {
      setWeatherError(true);
    }
  }

  // A failure to fetch alerts is itself left silent here: this banner is
  // for the services Naradi watches, and the page is already unusable if
  // Naradi's own API is down.
  async function refreshAlerts() {
    try {
      setAlerts(await getAlerts());
    } catch {
      /* keep the last known list */
    }
  }

  function refreshAll() {
    refreshLocal();
    refreshWeather();
    refreshAlerts();
  }

  useEffect(() => {
    refreshAll();
    const interval = setInterval(refreshAll, POLL_INTERVAL_MS);
    window.addEventListener('naradi:wake', refreshAll);
    return () => {
      clearInterval(interval);
      window.removeEventListener('naradi:wake', refreshAll);
    };
  }, []);

  // Views stay mounted, so coming back to Today needs its own refresh —
  // things get changed on the other pages in between.
  const wasActive = useRef(active);
  useEffect(() => {
    if (active && !wasActive.current) refreshAll();
    wasActive.current = active;
  }, [active]);

  const today = agenda?.today || todayISO();

  // Todo items: overdue first, then today's (the agenda is already ordered).
  const todoItems = agenda ? [...agenda.overdue, ...agenda.due_today] : null;

  // Board tasks worth seeing today: everything in the TODO quadrant (that's
  // the "doing now" list, and most of its tasks never get a due date), plus
  // a task from any quadrant that's due today or overdue. Overdue first,
  // then due today, then the rest of the TODO quadrant in board order.
  const boardTasks = tasks
    ? tasks
        .filter((t) => t.quadrant === 'do' || (t.due_date && t.due_date <= today))
        .map((t, i) => ({ t, i, rank: t.due_date && t.due_date < today ? 0 : t.due_date === today ? 1 : 2 }))
        .sort((a, b) => a.rank - b.rank || (a.rank === 0 && a.t.due_date !== b.t.due_date ? (a.t.due_date < b.t.due_date ? -1 : 1) : a.i - b.i))
        .map((x) => x.t)
    : null;

  async function handleTodoDone(item) {
    setAgenda((prev) => prev && { ...prev, overdue: prev.overdue.filter((i) => i.id !== item.id), due_today: prev.due_today.filter((i) => i.id !== item.id) });
    try {
      await updateTodoItem(item.id, { done: true });
    } catch (err) {
      console.error('Complete failed', err);
    }
    await refreshLocal();
    announceChange();
  }

  async function handleTodoSkip(item) {
    setAgenda((prev) => prev && { ...prev, overdue: prev.overdue.filter((i) => i.id !== item.id), due_today: prev.due_today.filter((i) => i.id !== item.id) });
    try {
      await skipTodoItem(item.id);
    } catch (err) {
      console.error('Skip failed', err);
    }
    await refreshLocal();
    announceChange();
  }

  async function handleTaskDone(task) {
    setTasks((prev) => prev && prev.filter((t) => t.id !== task.id));
    try {
      await completeTask(task.id);
    } catch (err) {
      console.error('Complete failed', err);
    }
    await refreshLocal();
    announceChange();
  }

  async function handleHabitToggle(habit) {
    const day = habit.last_7_days[habit.last_7_days.length - 1];
    // A habit with a unit asks for its number.
    if (habit.unit) {
      setEnteringHabit(habit);
      return;
    }
    const next = !day.logged;
    setHabits((prev) =>
      prev.map((h) =>
        h.id === habit.id ? { ...h, last_7_days: h.last_7_days.map((d, i) => (i === h.last_7_days.length - 1 ? { ...d, logged: next } : d)) } : h
      )
    );
    try {
      await setHabitDay(habit.id, day.date, next);
    } catch (err) {
      console.error('Habit toggle failed', err);
    }
    await refreshLocal();
    announceChange();
  }

  async function handleChoreToggle(chore) {
    const done = chore.last_done === chores.today;
    try {
      await (done ? unlogChore(chore.id, chores.today) : logChore(chore.id));
    } catch (err) {
      console.error('Chore toggle failed', err);
    }
    await refreshLocal();
  }

  async function handlePickLocation(loc) {
    setEditingLocation(false);
    try {
      await setWeatherLocation(loc);
    } catch (err) {
      console.error('Saving location failed', err);
    }
    setWeather(null);
    refreshWeather();
  }

  const habitsDone = habits ? habits.filter((h) => h.last_7_days[h.last_7_days.length - 1]?.logged).length : 0;
  const subtitle = parseISODate(today).toLocaleDateString(undefined, { weekday: 'long', month: 'long', day: 'numeric' });
  const pad = isMobile ? 14 : 24;
  // The date is the page's headline, not a caption: accent-colored and
  // sized up so it reads as part of the title.
  const dateStyle = { fontSize: 16, fontWeight: 600, color: 'var(--accent)', textShadow: '0 0 10px var(--accent-glow)' };

  return (
    <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
      {/* Phone: the date sits on its own line under the title. Wide screen:
          it's pushed to the far side of the header, same size as the title. */}
      <TopBar title="Today" onOpenDrawer={onOpenDrawer}>
        <div style={isMobile ? dateStyle : { ...dateStyle, fontSize: 18, letterSpacing: '0.02em', textShadow: '0 0 12px var(--accent-glow)' }}>{subtitle}</div>
      </TopBar>

      <div style={{ flex: 1, overflowY: 'auto', padding: `${pad}px ${pad}px calc(${pad}px + env(safe-area-inset-bottom))` }}>
        <div className="today-container" style={{ maxWidth: isMobile ? 720 : 1240, margin: '0 auto', display: 'flex', flexDirection: 'column', gap: isMobile ? 14 : 18 }}>
          <AlertsBanner alerts={alerts} onOpen={() => onNavigate('system')} />

          {isMobile ? (
            <WeatherCard weather={weather} error={weatherError} onEditLocation={() => setEditingLocation(true)} />
          ) : (
            <WeatherHero weather={weather} error={weatherError} onEditLocation={() => setEditingLocation(true)} />
          )}

          <RecapCard active={active} />

          {/* The server sends chores only on weekends, and only due ones. It
              sits outside the columns so opening it doesn't reshuffle them. */}
          {chores && chores.chores.length > 0 && (
          <Card collapsible desktop={!isMobile} title="Chores" color={CHORE_COLOR} count={chores.chores.filter((c) => c.last_done !== chores.today).length} onOpen={() => onNavigate('chores')}>
            {chores.chores.map((chore) => {
              const done = chore.last_done === chores.today;
              return (
                <Row key={chore.id} left={<CheckCircle checked={done} color={CHORE_COLOR} label={done ? `Undo: ${chore.name}` : `Did it: ${chore.name}`} onClick={() => handleChoreToggle(chore)} />}>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontSize: 16, lineHeight: 1.3, color: done ? 'var(--text-dim)' : 'var(--text)', overflowWrap: 'anywhere' }}>{chore.name}</div>
                    <div style={{ fontSize: 12.5, color: 'var(--text-faint)', marginTop: 2 }}>
                      {done ? 'done today' : chore.days_ago === null ? 'never done' : `last done ${chore.days_ago} days ago`}
                    </div>
                  </div>
                </Row>
              );
            })}
          </Card>
          )}

          {/* On a wide screen each section keeps its own column (.today-columns
              in theme.css), however long one gets; on a phone they stack. */}
          <div className={isMobile ? undefined : 'today-columns'} style={isMobile ? { display: 'flex', flexDirection: 'column', gap: 14 } : undefined}>
          <Card desktop={!isMobile} title="Todo" color={TODO_COLOR} count={todoItems ? todoItems.length : null} onOpen={() => onNavigate('todo')}>
            {!todoItems ? (
              <Empty>Loading…</Empty>
            ) : todoItems.length === 0 ? (
              <Empty>Nothing due today.</Empty>
            ) : (
              todoItems.map((item) => {
                const recurring = Boolean(item.recurrence_days || item.recurrence_weekdays);
                return (
                  <Row key={item.id} left={<CheckCircle checked={false} color={TODO_COLOR} label={`Mark done: ${item.text}`} onClick={() => handleTodoDone(item)} />}>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <div style={{ fontSize: 16, lineHeight: 1.3, color: 'var(--text)', overflowWrap: 'anywhere' }}>{item.text}</div>
                      <div style={{ display: 'flex', gap: 10, alignItems: 'baseline', marginTop: 2, flexWrap: 'wrap' }}>
                        {item.due_date < today && <DueTag iso={item.due_date} />}
                        <span style={{ fontSize: 12.5, color: 'var(--text-faint)' }}>{item.list_name}</span>
                      </div>
                    </div>
                    {recurring && (
                      <button
                        type="button"
                        onClick={() => handleTodoSkip(item)}
                        aria-label="Skip this occurrence"
                        title="Skip this occurrence"
                        style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 8, display: 'flex' }}
                      >
                        <SkipIcon />
                      </button>
                    )}
                  </Row>
                );
              })
            )}
          </Card>

          {/* Nothing to show means no card at all — an empty "nothing here"
              box is just noise on a page meant for a quick read. */}
          {boardTasks && boardTasks.length > 0 && (
          <Card desktop={!isMobile} title="The Board" color={BOARD_COLOR} count={boardTasks.length} onOpen={() => onNavigate('tasks')}>
            {boardTasks.map((task) => {
                const q = QUADRANT_BY_KEY[task.quadrant] || QUADRANTS[0];
                return (
                  <Row key={task.id} left={<CheckCircle checked={false} color={q.color} label={`Complete: ${task.title}`} onClick={() => handleTaskDone(task)} />}>
                    <div style={{ flex: 1, minWidth: 0, borderLeft: `3px solid ${q.color}`, paddingLeft: 10 }}>
                      <div style={{ fontSize: 16, lineHeight: 1.3, color: 'var(--text)', overflowWrap: 'anywhere' }}>{task.title}</div>
                      <div style={{ display: 'flex', gap: 10, alignItems: 'baseline', marginTop: 2 }}>
                        <DueTag iso={task.due_date} />
                        {/* The quadrant only needs naming when it isn't the
                            TODO one (the color bar already says it). */}
                        {task.quadrant !== 'do' && <span style={{ fontSize: 12.5, color: 'var(--text-faint)' }}>{q.label}</span>}
                      </div>
                    </div>
                  </Row>
                );
              })}
          </Card>
          )}

          <Card desktop={!isMobile} title="Habits" color={HABIT_COLOR} count={habits ? `${habitsDone}/${habits.length}` : null} onOpen={() => onNavigate('habits')}>
            {!habits ? (
              <Empty>Loading…</Empty>
            ) : habits.length === 0 ? (
              <Empty>No habits yet.</Empty>
            ) : (
              habits.map((habit) => {
                const logged = Boolean(habit.last_7_days[habit.last_7_days.length - 1]?.logged);
                return (
                  <Row key={habit.id} left={<CheckCircle checked={logged} color={HABIT_COLOR} label={`${logged ? 'Unlog' : 'Log'} ${habit.name} today`} onClick={() => handleHabitToggle(habit)} />}>
                    <div style={{ flex: 1, minWidth: 0, fontSize: 16, color: logged ? 'var(--text-dim)' : 'var(--text)', overflowWrap: 'anywhere' }}>{habit.name}</div>
                    {habit.unit && habit.last_7_days[habit.last_7_days.length - 1]?.amount !== null && (
                      <div style={{ fontSize: 12.5, color: 'var(--text-faint)', flexShrink: 0 }}>
                        {habit.last_7_days[habit.last_7_days.length - 1].amount} {habit.unit}
                      </div>
                    )}
                    {habit.streak > 0 && !habit.hide_streak && (
                      <div style={{ fontSize: 12.5, color: 'var(--text-faint)', flexShrink: 0 }}>
                        {habit.streak} day{habit.streak === 1 ? '' : 's'}
                      </div>
                    )}
                  </Row>
                );
              })
            )}
          </Card>
          </div>
        </div>
      </div>

      {enteringHabit && (
        <AmountDialog
          habit={enteringHabit}
          date={enteringHabit.last_7_days[enteringHabit.last_7_days.length - 1].date}
          today={enteringHabit.last_7_days[enteringHabit.last_7_days.length - 1].date}
          day={enteringHabit.last_7_days[enteringHabit.last_7_days.length - 1]}
          onClose={() => setEnteringHabit(null)}
          onSaved={async () => {
            await refreshLocal();
            announceChange();
          }}
        />
      )}

      {editingLocation && (
        <LocationPopover current={weather?.location?.name || 'Latrobe, PA'} onPick={handlePickLocation} onClose={() => setEditingLocation(false)} />
      )}
    </div>
  );
}
