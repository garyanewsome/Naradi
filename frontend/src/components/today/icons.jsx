export function WeatherIcon({ kind, size = 30 }) {
  const common = { width: size, height: size, viewBox: '0 0 32 32', fill: 'none', stroke: 'currentColor', strokeWidth: 1.8, strokeLinecap: 'round', strokeLinejoin: 'round' };
  const cloud = 'M9 22a5 5 0 0 1-.6-9.96A7 7 0 0 1 22 11.5a5.25 5.25 0 0 1-.5 10.5z';
  switch (kind) {
    case 'clear':
      return (
        <svg {...common}>
          <circle cx="16" cy="16" r="5.5" />
          <path d="M16 3.5v3M16 25.5v3M3.5 16h3M25.5 16h3M7.2 7.2l2.1 2.1M22.7 22.7l2.1 2.1M7.2 24.8l2.1-2.1M22.7 9.3l2.1-2.1" />
        </svg>
      );
    case 'partly':
      return (
        <svg {...common}>
          <circle cx="12" cy="11" r="4" />
          <path d="M12 3.5v1.6M4.5 11h1.6M6.7 5.7l1.1 1.1M17.3 5.7l-1.1 1.1" />
          <path d="M11 26a4.5 4.5 0 0 1-.4-8.98A6 6 0 0 1 22 18a4.5 4.5 0 0 1-.3 8z" />
        </svg>
      );
    case 'rain':
      return (
        <svg {...common}>
          <path d={cloud} transform="translate(0 -3)" />
          <path d="M11 24.5l-1.2 3M16.5 24.5l-1.2 3M22 24.5l-1.2 3" />
        </svg>
      );
    case 'snow':
      return (
        <svg {...common}>
          <path d={cloud} transform="translate(0 -3)" />
          <path d="M11 25v.01M16 27v.01M21 25v.01M13.5 28.5v.01M18.5 28.5v.01" strokeWidth="2.6" />
        </svg>
      );
    case 'thunder':
      return (
        <svg {...common}>
          <path d={cloud} transform="translate(0 -3)" />
          <path d="M17 20l-3.5 5h4l-2.5 4.5" />
        </svg>
      );
    case 'fog':
      return (
        <svg {...common}>
          <path d="M5 11h22M8 16h18M5 21h22M10 26h14" />
        </svg>
      );
    default:
      return (
        <svg {...common}>
          <path d={cloud} />
        </svg>
      );
  }
}

export function GearIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="8" cy="8" r="2.2" />
      <path d="M8 1.5v1.7M8 12.8v1.7M1.5 8h1.7M12.8 8h1.7M3.4 3.4l1.2 1.2M11.4 11.4l1.2 1.2M3.4 12.6l1.2-1.2M11.4 4.6l1.2-1.2" />
    </svg>
  );
}

export function SkipIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 14 14" fill="none">
      <path d="M2.5 3.2v7.6L8 7 2.5 3.2z" stroke="currentColor" strokeWidth="1.1" strokeLinejoin="round" />
      <path d="M10.5 3v8" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
    </svg>
  );
}

export function CheckCircle({ checked, color, onClick, label }) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      aria-pressed={checked}
      style={{
        width: 28,
        height: 28,
        flexShrink: 0,
        borderRadius: '50%',
        border: `2px solid ${color}`,
        background: checked ? color : 'transparent',
        color: 'var(--bg)',
        padding: 0,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      {checked && (
        <svg width="14" height="14" viewBox="0 0 14 14" fill="none">
          <path d="M2.5 7.2l3 3L11.5 4" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      )}
    </button>
  );
}
