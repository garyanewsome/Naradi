export function MsgActionButton({ onClick, label, children }) {
  return (
    <button
      onClick={onClick}
      aria-label={label}
      title={label}
      className="msg-action-btn"
      style={{ color: 'var(--text-dim)' }}
    >
      {children}
    </button>
  );
}
