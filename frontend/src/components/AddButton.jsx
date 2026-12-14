// The floating + on the Fitness page: today's numbers, from any tab.
export default function AddButton({ onDaily }) {
  const corner = { position: 'fixed', right: 'calc(20px + env(safe-area-inset-right))', bottom: 'calc(20px + env(safe-area-inset-bottom))' };
  return (
    <button
      type="button"
      onClick={onDaily}
      aria-label="Add today’s numbers"
      title="Add today’s numbers"
      style={{ ...corner, zIndex: 30, width: 64, height: 64, borderRadius: '50%', border: 'none', background: 'var(--accent)', color: 'var(--accent-text)', boxShadow: '0 4px 20px var(--accent-glow)', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 0 }}
    >
      <svg width="30" height="30" viewBox="0 0 30 30" aria-hidden="true">
        <path d="M15 4v22M4 15h22" stroke="currentColor" strokeWidth="4" strokeLinecap="round" />
      </svg>
    </button>
  );
}
