export function StarIcon() {
  return (
    <svg width="12" height="12" viewBox="0 0 12 12" fill="currentColor">
      <path d="M6 0.5l1.64 3.53 3.86.46-2.9 2.64.79 3.87L6 9.1 2.61 11l.79-3.87-2.9-2.64 3.86-.46z" />
    </svg>
  );
}

export function OverdueMark({ title }) {
  return (
    <div
      title={title}
      style={{ flexShrink: 0, color: '#ff6b6b', fontSize: 13, fontWeight: 800, lineHeight: 1, width: 12, textAlign: 'center' }}
    >
      !
    </div>
  );
}

export function MoveIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 14 14" fill="none">
      <path d="M1.5 4.2V3a1 1 0 0 1 1-1h3l1.2 1.4h4.8a1 1 0 0 1 1 1V10a1 1 0 0 1-1 1h-9a1 1 0 0 1-1-1V4.2z" stroke="currentColor" strokeWidth="1.1" strokeLinejoin="round" />
      <path d="M5 7.2h4.2M7.6 5.6l1.6 1.6-1.6 1.6" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round" />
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

export function RepeatIcon({ size = 16 }) {
  return (
    <svg width={size} height={size} viewBox="0 0 14 14" fill="none">
      <path d="M2 6.5V5a3 3 0 0 1 3-3h5.5M12 2v3h-3M12 7.5V9a3 3 0 0 1-3 3H3.5M2 12v-3h3" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function TodayIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 16 16" fill="none">
      <circle cx="8" cy="8" r="3" stroke="currentColor" strokeWidth="1.3" />
      <path d="M8 1.5v2M8 12.5v2M1.5 8h2M12.5 8h2M3.4 3.4l1.4 1.4M11.2 11.2l1.4 1.4M3.4 12.6l1.4-1.4M11.2 4.8l1.4-1.4" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
    </svg>
  );
}

export function TomorrowIcon() {
  return (
    <svg width="17" height="17" viewBox="0 0 16 16" fill="none">
      <rect x="2" y="3" width="12" height="11" rx="2" stroke="currentColor" strokeWidth="1.3" />
      <path d="M2 6.5h12M5 1.8v2.4M11 1.8v2.4" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
      <path d="M5.8 10.2h4M8.6 8.6l1.6 1.6-1.6 1.6" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
