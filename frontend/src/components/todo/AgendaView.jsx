export function AgendaView({ sections, emptyText, renderRow, isMobile }) {
  const nonEmpty = sections.filter((section) => section.items.length > 0);
  if (nonEmpty.length === 0) {
    return (
      <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-faint)', fontSize: 15, padding: 24, textAlign: 'center' }}>
        {emptyText}
      </div>
    );
  }
  return (
    <div style={{ flex: 1, minHeight: 0, padding: isMobile ? 14 : 24, display: 'flex', flexDirection: 'column', gap: 24, overflowY: 'auto' }}>
      {nonEmpty.map((section) => (
        <div key={section.key} style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
          {nonEmpty.length > 1 && (
            <div style={{ fontSize: 13, fontWeight: 700, letterSpacing: '0.06em', textTransform: 'uppercase', color: section.color || 'var(--text-dim)' }}>
              {section.title}
              <span style={{ marginLeft: 8, fontWeight: 400, color: 'var(--text-faint)', letterSpacing: 0 }}>{section.items.length}</span>
            </div>
          )}
          {section.items.map(renderRow)}
        </div>
      ))}
    </div>
  );
}
