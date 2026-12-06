// Only renders when something is wrong. Shown above the weather so a broken
// service is the first thing seen, not something to go looking for.
export function AlertsBanner({ alerts, onOpen }) {
  if (!alerts || alerts.length === 0) return null;
  const color = alerts.some((a) => a.level === 'bad') ? '#ff5d6c' : '#ffb02e';
  return (
    <section
      role="alert"
      style={{ background: 'var(--panel)', border: `1px solid ${color}`, borderRadius: 14, padding: '12px 16px', boxShadow: `0 0 12px ${color}33` }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <div style={{ fontSize: 15, fontWeight: 600, color }}>
          {alerts.length === 1 ? '1 thing needs attention' : `${alerts.length} things need attention`}
        </div>
        <button
          onClick={onOpen}
          style={{ marginLeft: 'auto', background: 'transparent', border: 'none', color: 'var(--text-dim)', fontSize: 13, padding: '4px 2px' }}
        >
          System ›
        </button>
      </div>
      <ul style={{ margin: '6px 0 0', paddingLeft: 18, fontSize: 14, color: 'var(--text)' }}>
        {alerts.map((a) => (
          <li key={a.id}>{a.text}</li>
        ))}
      </ul>
    </section>
  );
}
