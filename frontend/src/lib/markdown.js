function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

// Minimal, dependency-free markdown -> safe HTML. Escapes first, so nothing
// in the input (model output or vault content) can inject real markup —
// only the tags this function itself adds are real.
export function renderMarkdown(raw) {
  return renderLines(escapeHtml(raw).split('\n'));
}

// `lines` are already escaped. A "> [!note]- Title" callout (the Obsidian
// syntax for a folded block) becomes a closed <details>; "+" instead of "-"
// starts it open.
function renderLines(lines) {
  const blocks = [];
  let listBuffer = [];
  let listType = null;

  function flushList() {
    if (listBuffer.length) {
      const tag = listType === 'ol' ? 'ol' : 'ul';
      blocks.push(`<${tag}>${listBuffer.map((li) => `<li>${li}</li>`).join('')}</${tag}>`);
      listBuffer = [];
      listType = null;
    }
  }

  function inline(text) {
    return text
      .replace(/!\[([^\]]*)\]\(([^)]+)\)/g, '<img src="$2" alt="$1">')
      .replace(/`([^`]+)`/g, '<code>$1</code>')
      .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
      .replace(/(?<!\*)\*([^*]+)\*(?!\*)/g, '<em>$1</em>')
      // _like this_, only at word edges so snake_case names stay as typed.
      .replace(/(?<![\w_])_([^_]+)_(?![\w_])/g, '<em>$1</em>');
  }

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const trimmed = line.trim();
    if (trimmed === '') continue;

    const callout = trimmed.match(/^&gt;\s*\[!\w+\]([-+])?\s*(.*)/);
    if (callout) {
      flushList();
      const inner = [];
      while (i + 1 < lines.length && lines[i + 1].trim().startsWith('&gt;')) {
        i += 1;
        inner.push(lines[i].trim().replace(/^&gt;\s?/, ''));
      }
      const open = callout[1] === '+' ? ' open' : '';
      blocks.push(`<details${open}><summary>${inline(callout[2])}</summary>${renderLines(inner)}</details>`);
      continue;
    }

    const bulletMatch = trimmed.match(/^[-*]\s+(.*)/);
    const numberedMatch = trimmed.match(/^\d+\.\s+(.*)/);
    const headerMatch = trimmed.match(/^(#{1,3})\s+(.*)/);

    if (bulletMatch) {
      if (listType !== 'ul') flushList();
      listType = 'ul';
      listBuffer.push(inline(bulletMatch[1]));
    } else if (numberedMatch) {
      if (listType !== 'ol') flushList();
      listType = 'ol';
      listBuffer.push(inline(numberedMatch[1]));
    } else {
      flushList();
      if (headerMatch) {
        const level = headerMatch[1].length + 3;
        blocks.push(`<h${level}>${inline(headerMatch[2])}</h${level}>`);
      } else {
        blocks.push(`<p>${inline(line)}</p>`);
      }
    }
  }
  flushList();

  return blocks.join('');
}
