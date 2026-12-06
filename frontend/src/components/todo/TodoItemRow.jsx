import { useState } from 'react';
import useIsMobile from '../../hooks/useIsMobile.js';
import DatePickerPopover from '../DatePickerPopover.jsx';
import { DUE_COLORS, dueTone, formatDue } from '../../lib/dates.js';
import { dragStyle } from '../../lib/dragStyle.js';
import { MoveToListPopover } from './MoveToListPopover.jsx';
import { RecurrencePopover, formatRecurrence } from './RecurrencePopover.jsx';
import { MoveIcon, RepeatIcon, SkipIcon } from './icons.jsx';

export function TodoItemRow({ item, listName, otherLists, onMove, onSkip, onToggle, onUpdate, onDelete, onDragStart, onDragEnd, isDragging, isDragOver, onDragOverRow, onDragLeaveRow, onDropOnRow }) {
  const [editing, setEditing] = useState(false);
  const [editValue, setEditValue] = useState(item.text);
  const [pickingDate, setPickingDate] = useState(false);
  const [pickingRecurrence, setPickingRecurrence] = useState(false);
  const [pickingList, setPickingList] = useState(false);
  const isMobile = useIsMobile();

  function commitEdit() {
    const trimmed = editValue.trim();
    setEditing(false);
    if (trimmed && trimmed !== item.text) onUpdate(item.id, { text: trimmed });
  }

  return (
    <div
      className="todo-row"
      data-item-id={item.id}
      draggable
      onDragStart={(e) => onDragStart(e, item.id)}
      onDragEnd={onDragEnd}
      onDragOver={onDragOverRow}
      onDragLeave={onDragLeaveRow}
      onDrop={onDropOnRow}
      style={{
        display: 'flex',
        flexWrap: 'wrap',
        alignItems: 'center',
        gap: 12,
        background: 'var(--panel-2)',
        border: '1px solid var(--border)',
        ...dragStyle({ over: isDragOver, active: isDragging }),
        borderRadius: 12,
        padding: '12px 14px',
        fontSize: 15.5,
        lineHeight: 1.4,
        cursor: 'grab',
        ...(item.done && !isDragging ? { opacity: 0.7 } : {}),
      }}
    >
      <button
        onClick={() => onToggle(item.id, !item.done)}
        aria-label={item.done ? 'Mark not done' : 'Mark done'}
        style={{
          width: 22,
          height: 22,
          flexShrink: 0,
          borderRadius: 7,
          background: item.done ? 'var(--accent)' : 'transparent',
          border: `1.5px solid ${item.done ? 'var(--accent)' : 'var(--text-dim)'}`,
          padding: 0,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {item.done && (
          <svg width="14" height="14" viewBox="0 0 12 12" fill="none">
            <path d="M2.3 6.2l2.3 2.3 4.7-5" stroke="var(--accent-text)" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
        )}
      </button>
      {editing ? (
        <input
          autoFocus
          value={editValue}
          onChange={(e) => setEditValue(e.target.value)}
          onBlur={commitEdit}
          onKeyDown={(e) => {
            if (e.key === 'Enter') { e.preventDefault(); commitEdit(); }
            if (e.key === 'Escape') { e.preventDefault(); setEditValue(item.text); setEditing(false); }
          }}
          style={{
            flex: 1,
            minWidth: 120,
            background: 'var(--panel-2)',
            border: '1px solid var(--accent)',
            color: 'var(--text)',
            borderRadius: 6,
            padding: '5px 8px',
            fontSize: 15.5,
            fontFamily: 'inherit',
            outline: 'none',
          }}
        />
      ) : (
        <div
          onClick={() => { setEditValue(item.text); setEditing(true); }}
          style={{
            flex: 1,
            minWidth: 120,
            overflowWrap: 'break-word',
            cursor: 'text',
            color: item.done ? 'var(--text-faint)' : 'var(--text)',
            textDecoration: item.done ? 'line-through' : 'none',
          }}
        >
          {item.text}
          {listName && <span style={{ display: 'block', fontSize: 12.5, color: 'var(--text-faint)', marginTop: 2 }}>{listName}</span>}
        </div>
      )}

      {/* On a phone the title gets the row's full width and every control
          drops into one consistent line beneath it; on desktop this wrapper
          is invisible (display: contents) so the controls stay inline. */}
      <div
        style={
          isMobile
            ? { flex: '0 0 calc(100% - 34px)', minWidth: 0, display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginLeft: 34 }
            : { display: 'contents' }
        }
      >
      {item.due_date ? (
        <button
          onClick={() => setPickingDate(true)}
          title="Change due date"
          style={{
            flexShrink: 0,
            background: 'transparent',
            border: `1px solid ${dueTone(item.due_date) === 'later' ? 'var(--border-strong)' : DUE_COLORS[dueTone(item.due_date)]}`,
            color: DUE_COLORS[dueTone(item.due_date)],
            borderRadius: 999,
            padding: '4px 12px',
            fontSize: 13,
            fontWeight: dueTone(item.due_date) === 'later' ? 400 : 600,
          }}
        >
          {formatDue(item.due_date)}
        </button>
      ) : (
        <button
          className="icon-btn"
          onClick={() => setPickingDate(true)}
          aria-label="Set due date"
          title="Set due date"
          style={{ flexShrink: 0, width: 30, height: 30, borderRadius: 8, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
        >
          <svg width="17" height="17" viewBox="0 0 14 14" fill="none">
            <rect x="1.5" y="2.5" width="11" height="10" rx="1.5" stroke="currentColor" strokeWidth="1.1" />
            <path d="M1.5 5.5h11M4 1.3v2M10 1.3v2" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" />
          </svg>
        </button>
      )}
      {pickingDate && (
        <DatePickerPopover
          value={item.due_date || ''}
          onPick={(iso) => {
            setPickingDate(false);
            onUpdate(item.id, { due_date: iso });
          }}
          onClear={() => {
            setPickingDate(false);
            onUpdate(item.id, { due_date: '' });
          }}
          onClose={() => setPickingDate(false)}
        />
      )}

      {formatRecurrence(item) ? (
        <button
          onClick={() => setPickingRecurrence(true)}
          title="Repeats — click to change"
          style={{ flexShrink: 0, display: 'flex', alignItems: 'center', gap: 6, background: 'transparent', border: '1px solid var(--border-strong)', color: 'var(--text-dim)', borderRadius: 999, padding: '4px 12px', fontSize: 13 }}
        >
          <RepeatIcon size={14} />
          {formatRecurrence(item)}
        </button>
      ) : (
        <button
          className="icon-btn"
          onClick={() => setPickingRecurrence(true)}
          aria-label="Make recurring"
          title="Make recurring"
          style={{ flexShrink: 0, width: 30, height: 30, borderRadius: 8, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
        >
          <RepeatIcon />
        </button>
      )}
      {/* The action icons stay together: on a narrow phone they move to
          their own line as a group rather than clipping or splitting up. */}
      <div style={isMobile ? { display: 'flex', alignItems: 'center', gap: 8, marginLeft: 'auto' } : { display: 'contents' }}>
      {formatRecurrence(item) && (
        <button
          className="icon-btn"
          onClick={() => onSkip(item.id)}
          aria-label="Skip this occurrence"
          title="Skip this occurrence — move to the next one without marking this done"
          style={{ flexShrink: 0, width: 30, height: 30, borderRadius: 8, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
        >
          <SkipIcon />
        </button>
      )}
      {pickingRecurrence && (
        <RecurrencePopover
          item={item}
          onApply={(updates) => {
            setPickingRecurrence(false);
            onUpdate(item.id, updates);
          }}
          onClear={() => {
            setPickingRecurrence(false);
            onUpdate(item.id, { recurrence_days: 0, recurrence_weekdays: '' });
          }}
          onClose={() => setPickingRecurrence(false)}
        />
      )}

      {otherLists.length > 0 && (
        <button
          className="icon-btn"
          onClick={() => setPickingList(true)}
          aria-label="Move to another list"
          title="Move to another list"
          style={{ flexShrink: 0, width: 30, height: 30, borderRadius: 8, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
        >
          <MoveIcon />
        </button>
      )}
      {pickingList && (
        <MoveToListPopover
          item={item}
          lists={otherLists}
          onPick={(listId) => {
            setPickingList(false);
            onMove(item.id, listId);
          }}
          onClose={() => setPickingList(false)}
        />
      )}

      <button
        className="icon-btn danger"
        onClick={() => onDelete(item.id)}
        aria-label="Delete item"
        title="Delete item"
        style={{ flexShrink: 0, width: 30, height: 30, borderRadius: 8, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
      >
        <svg width="16" height="16" viewBox="0 0 14 14" fill="none">
          <path d="M2.5 3.5H11.5M5.5 3.5V2.2C5.5 1.9 5.7 1.7 6 1.7H8C8.3 1.7 8.5 1.9 8.5 2.2V3.5M5.8 6V10M8.2 6V10M3.3 3.5L3.8 11.3C3.8 11.7 4.2 12 4.6 12H9.4C9.8 12 10.2 11.7 10.2 11.3L10.7 3.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </button>
      </div>
      </div>
    </div>
  );
}
