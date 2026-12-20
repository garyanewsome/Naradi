import { useState } from 'react';
import { TagChip } from './TagChip.jsx';
import { TAG_COLORS, cleanTag } from './tagColors.js';

// The tags on one note: add by typing (Enter or comma) or by picking one
// already in use. With onColor, tapping a chip opens its color choices.
// `extrasAbove` puts the suggestions and colors over the chips, for an editor
// pinned to the bottom of its box: the chips then stay put under the finger.
export function TagEditor({ value, tags, onChange, onColor, extrasAbove = false }) {
  const [text, setText] = useState('');
  const [coloring, setColoring] = useState(null);
  const [focused, setFocused] = useState(false);

  function add(raw) {
    const name = cleanTag(raw);
    setText('');
    if (!name || value.includes(name)) return;
    onChange([...value, name]);
    // A brand new tag offers its colors right away.
    if (onColor && !tags.some((t) => t.name === name)) setColoring(name);
  }

  const typed = cleanTag(text);
  const suggestions = focused ? tags.map((t) => t.name).filter((n) => !value.includes(n) && n.includes(typed)) : [];

  return (
    <div style={{ display: 'flex', flexDirection: extrasAbove ? 'column-reverse' : 'column', gap: 8 }}>
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6 }}>
        {value.map((name) => (
          <TagChip
            key={name}
            name={name}
            tags={tags}
            onClick={onColor ? () => setColoring(coloring === name ? null : name) : undefined}
            onRemove={() => onChange(value.filter((n) => n !== name))}
          />
        ))}
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onFocus={() => setFocused(true)}
          onBlur={() => {
            setFocused(false);
            add(text);
          }}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' && !e.metaKey && !e.ctrlKey) || e.key === ',') {
              e.preventDefault();
              add(text);
            }
          }}
          placeholder="+ tag"
          aria-label="Add a tag"
          style={{ width: 90, background: 'transparent', border: 'none', outline: 'none', color: 'var(--text)', fontSize: 13, padding: '4px 2px' }}
        />
      </div>

      {suggestions.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
          {suggestions.map((name) => (
            // preventDefault keeps the input focused, so this row is still
            // there when the click lands.
            <span key={name} onMouseDown={(e) => e.preventDefault()}>
              <TagChip
                name={name}
                tags={tags}
                small
                onClick={() => {
                  setText('');
                  onChange([...value, name]);
                }}
              />
            </span>
          ))}
        </div>
      )}

      {onColor && value.includes(coloring) && (
        // preventDefault: otherwise the input loses focus first, the
        // suggestions close, and this row moves before the click lands.
        <div onMouseDown={(e) => e.preventDefault()} style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 8, fontSize: 12, color: 'var(--text-dim)' }}>
          Color for every "{coloring}" note:
          {Object.entries(TAG_COLORS).map(([key, color]) => (
            <button
              key={key}
              type="button"
              aria-label={key}
              title={key}
              onClick={() => {
                onColor(coloring, key);
                setColoring(null);
              }}
              style={{
                width: 22,
                height: 22,
                padding: 0,
                borderRadius: '50%',
                background: color,
                boxShadow: `0 0 8px ${color}`,
                border: tags.find((t) => t.name === coloring)?.color === key ? '2px solid #fff' : '2px solid transparent',
              }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
