import { tagColor } from './tagColors.js';

export function TagChip({ name, tags, active = false, onClick, onRemove, small = false }) {
  const color = tagColor(tags, name);
  const style = {
    display: 'inline-flex',
    alignItems: 'center',
    gap: 4,
    padding: small ? '1px 8px' : '4px 10px',
    borderRadius: 999,
    fontSize: small ? 11.5 : 12.5,
    fontWeight: 600,
    fontFamily: 'inherit',
    whiteSpace: 'nowrap',
    border: `1px solid ${color}`,
    background: active ? color : `color-mix(in srgb, ${color} 16%, transparent)`,
    color: active ? '#0b0b0d' : color,
    boxShadow: active ? `0 0 12px ${color}` : `0 0 6px color-mix(in srgb, ${color} 40%, transparent)`,
  };
  const Tag = onClick ? 'button' : 'span';
  return (
    <Tag type={onClick ? 'button' : undefined} onClick={onClick} aria-pressed={onClick ? active : undefined} style={style}>
      {name}
      {onRemove && (
        <span
          role="button"
          aria-label={`Remove tag ${name}`}
          onClick={(e) => {
            e.stopPropagation();
            onRemove();
          }}
          style={{ cursor: 'pointer', fontSize: 14, lineHeight: 1 }}
        >
          ×
        </span>
      )}
    </Tag>
  );
}
