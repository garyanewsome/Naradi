import { parseISODate } from '../../lib/dates.js';
import { GearIcon, WeatherIcon } from './icons.jsx';

// The API sends Fahrenheit; Celsius is worked out here and shown smaller.
const celsius = (f) => Math.round(((f - 32) * 5) / 9);

function Celsius({ children, size, block = false }) {
  return (
    <span style={{ display: block ? 'block' : 'inline', fontSize: size, fontWeight: 400, color: 'var(--text-dim)', whiteSpace: 'nowrap' }}>
      {children}
    </span>
  );
}

export function WeatherCard({ weather, error, onEditLocation }) {
  if (!weather) {
    return (
      <section style={{ background: 'var(--panel)', border: '1px solid var(--border)', borderRadius: 14, padding: 16, color: 'var(--text-faint)', fontSize: 14 }}>
        {error ? 'Weather is unavailable right now.' : 'Loading weather…'}
      </section>
    );
  }
  const { current, days, location } = weather;
  const today = days[0];
  const upcoming = days.slice(1, 4);
  return (
    <section style={{ background: 'var(--panel)', border: '1px solid var(--border)', borderRadius: 14, padding: 16 }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
        <div style={{ color: 'var(--accent)' }}>
          <WeatherIcon kind={current.icon} size={46} />
        </div>
        <div style={{ minWidth: 0 }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'baseline', columnGap: 10 }}>
            <div style={{ fontSize: 40, fontWeight: 700, lineHeight: 1, color: 'var(--text)' }}>{current.temp}°</div>
            <Celsius size={18}>{celsius(current.temp)}°C</Celsius>
          </div>
          <div style={{ fontSize: 16, color: 'var(--text)', marginTop: 6 }}>{current.label}</div>
          <div style={{ fontSize: 13, color: 'var(--text-dim)', marginTop: 6 }}>
            Feels {current.feels_like}° <Celsius size="0.85em">({celsius(current.feels_like)}°C)</Celsius> · Wind {current.wind_mph} mph
          </div>
        </div>
        <div style={{ marginLeft: 'auto', textAlign: 'right', fontSize: 13, color: 'var(--text-dim)', flexShrink: 0 }}>
          <div style={{ color: 'var(--text)', fontSize: 15, fontWeight: 600 }}>
            H {today.high}° · L {today.low}°
          </div>
          <Celsius size={12} block>{celsius(today.high)}° · {celsius(today.low)}°C</Celsius>
          <div style={{ marginTop: 4 }}>{today.precip_chance != null ? `${today.precip_chance}% rain` : ''}</div>
        </div>
      </div>

      {upcoming.length > 0 && (
        <div style={{ display: 'grid', gridTemplateColumns: `repeat(${upcoming.length}, minmax(0, 1fr))`, gap: 8, marginTop: 14, paddingTop: 12, borderTop: '1px solid var(--border)' }}>
          {upcoming.map((d) => (
            <div key={d.date} style={{ minWidth: 0, fontSize: 13 }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 6, color: 'var(--text)', fontWeight: 600 }}>
                <span style={{ color: 'var(--text-dim)', display: 'flex' }}>
                  <WeatherIcon kind={d.icon} size={20} />
                </span>
                {parseISODate(d.date).toLocaleDateString(undefined, { weekday: 'short' })}
              </div>
              <div style={{ color: 'var(--text-dim)', whiteSpace: 'nowrap', marginTop: 3 }}>
                {d.high}° / {d.low}°
              </div>
              <Celsius size={11.5} block>{celsius(d.high)}° / {celsius(d.low)}°C</Celsius>
              {d.precip_chance >= 30 && <div style={{ color: 'var(--text-faint)', marginTop: 1 }}>{d.precip_chance}% rain</div>}
            </div>
          ))}
        </div>
      )}

      <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 12, fontSize: 12.5, color: 'var(--text-faint)' }}>
        <span>{location.name}</span>
        {weather.stale && <span>· may be out of date</span>}
        <button
          type="button"
          onClick={onEditLocation}
          aria-label="Change weather location"
          title="Change location"
          style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 4, display: 'flex' }}
        >
          <GearIcon />
        </button>
      </div>
    </section>
  );
}

// Wide-screen version of the weather card: current conditions on the left,
// the next days as tiles on the right. Phones keep WeatherCard.
export function WeatherHero({ weather, error, onEditLocation }) {
  if (!weather) return <WeatherCard weather={weather} error={error} onEditLocation={onEditLocation} />;
  const { current, days, location } = weather;
  const today = days[0];
  const upcoming = days.slice(1, 4);
  return (
    <section
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'stretch',
        justifyContent: 'space-between',
        gap: 24,
        padding: 24,
        borderRadius: 16,
        border: '1px solid var(--border-strong)',
        background: 'linear-gradient(120deg, var(--accent-wash), var(--panel) 55%)',
        boxShadow: '0 0 40px -18px var(--accent-glow)',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 22, minWidth: 0 }}>
        <div style={{ color: 'var(--accent)', filter: 'drop-shadow(0 0 10px var(--accent-glow))' }}>
          <WeatherIcon kind={current.icon} size={76} />
        </div>
        <div>
          <div style={{ display: 'flex', alignItems: 'baseline', gap: 14 }}>
            <div style={{ fontSize: 64, fontWeight: 700, lineHeight: 1, color: 'var(--text)' }}>{current.temp}°</div>
            <Celsius size={24}>{celsius(current.temp)}°C</Celsius>
            <div style={{ fontSize: 20, color: 'var(--text)' }}>{current.label}</div>
          </div>
          <div style={{ fontSize: 14, color: 'var(--text-dim)', marginTop: 10 }}>
            Feels {current.feels_like}° <Celsius size="0.85em">({celsius(current.feels_like)}°C)</Celsius> · Wind {current.wind_mph} mph
          </div>
          <div style={{ fontSize: 15, color: 'var(--text)', fontWeight: 600, marginTop: 6 }}>
            H {today.high}° · L {today.low}° <Celsius size={12.5}>({celsius(today.high)}° · {celsius(today.low)}°C)</Celsius>
            {today.precip_chance != null && <span style={{ color: 'var(--text-dim)', fontWeight: 400 }}> · {today.precip_chance}% rain</span>}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 6, marginTop: 10, fontSize: 13, color: 'var(--text-faint)' }}>
            <span>{location.name}</span>
            {weather.stale && <span>· may be out of date</span>}
            <button
              type="button"
              onClick={onEditLocation}
              aria-label="Change weather location"
              title="Change location"
              style={{ background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 4, display: 'flex' }}
            >
              <GearIcon />
            </button>
          </div>
        </div>
      </div>

      <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap', alignItems: 'stretch' }}>
        {upcoming.map((d) => (
          <div
            key={d.date}
            style={{
              minWidth: 112,
              padding: '14px 16px',
              borderRadius: 12,
              background: 'rgba(0,0,0,0.28)',
              border: '1px solid var(--border)',
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              gap: 6,
            }}
          >
            <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--text)' }}>{parseISODate(d.date).toLocaleDateString(undefined, { weekday: 'short' })}</div>
            <div style={{ color: 'var(--accent)' }}>
              <WeatherIcon kind={d.icon} size={32} />
            </div>
            <div style={{ fontSize: 15, fontWeight: 600, color: 'var(--text)' }}>
              {d.high}° <span style={{ color: 'var(--text-dim)', fontWeight: 400 }}>/ {d.low}°</span>
            </div>
            <Celsius size={12}>{celsius(d.high)}° / {celsius(d.low)}°C</Celsius>
            <div style={{ fontSize: 12.5, color: d.precip_chance >= 30 ? 'var(--text-dim)' : 'var(--text-faint)' }}>{d.precip_chance}% rain</div>
          </div>
        ))}
      </div>
    </section>
  );
}
