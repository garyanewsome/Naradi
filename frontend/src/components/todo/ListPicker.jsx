import { useState } from 'react';
import { dragStyle } from '../../lib/dragStyle.js';
import { ConfirmDeleteList } from './ConfirmDeleteList.jsx';
import { ITEM_DRAG_TYPE } from './constants.js';
import { OverdueMark, StarIcon, TodayIcon, TomorrowIcon } from './icons.jsx';

// "Today" and "Tomorrow" aren't lists — they're views over every list's items
// by due date. Pinned above the real lists, outside their scroll area.
export function SmartListRow({ icon, label, count, overdueCount = 0, active, onClick }) {
  return (
    <div
      onClick={onClick}
      role="button"
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 10,
        padding: '12px 12px',
        borderRadius: 10,
        fontSize: 15,
        cursor: 'pointer',
        color: active ? 'var(--text)' : 'var(--text-dim)',
        background: active ? 'rgba(255,255,255,0.06)' : 'transparent',
        boxShadow: active ? 'inset 2px 0 0 var(--accent)' : 'none',
      }}
    >
      <span style={{ display: 'flex', color: active || count > 0 ? 'var(--accent)' : 'var(--text-dim)' }}>{icon}</span>
      <div style={{ flex: 1, minWidth: 0, fontWeight: 600 }}>{label}</div>
      {overdueCount > 0 && <OverdueMark title={`${overdueCount} item${overdueCount === 1 ? '' : 's'} overdue`} />}
      {count > 0 && <div style={{ fontSize: 13, color: 'var(--text-faint)', flexShrink: 0 }}>{count}</div>}
    </div>
  );
}

export function ListPicker({ agendaCounts, lists, activeId, onSelect, onCreate, onRename, onReorder, onMoveItem, onDelete, isMobile, mobileOpen, onMobileClose }) {
  const [adding, setAdding] = useState(false);
  const [newName, setNewName] = useState('');
  const [renamingId, setRenamingId] = useState(null);
  const [renameValue, setRenameValue] = useState('');
  const [confirmingDelete, setConfirmingDelete] = useState(null);
  const [dragOverId, setDragOverId] = useState(null);
  const [draggingListId, setDraggingListId] = useState(null);
  const [itemDropId, setItemDropId] = useState(null);

  if (isMobile && !mobileOpen) return null;

  async function submitCreate(e) {
    e.preventDefault();
    const trimmed = newName.trim();
    if (!trimmed) return;
    setNewName('');
    setAdding(false);
    const list = await onCreate(trimmed);
    onSelect(list.id);
    if (isMobile) onMobileClose();
  }

  async function commitRename(list) {
    const trimmed = renameValue.trim();
    setRenamingId(null);
    if (trimmed && trimmed !== list.name) {
      onRename(list.id, trimmed);
    }
  }

  async function confirmDelete() {
    const list = confirmingDelete;
    setConfirmingDelete(null);
    onDelete(list.id);
  }

  function handleDragStart(e, listId) {
    setDraggingListId(listId);
    e.dataTransfer.setData('text/plain', String(listId));
    e.dataTransfer.effectAllowed = 'move';
  }

  function handleDropOnList(e, targetList) {
    e.preventDefault();
    e.stopPropagation(); // don't also fire the container's own onDrop (append-to-end) for this same drop
    setDragOverId(null);
    setItemDropId(null);
    if (e.dataTransfer.types.includes(ITEM_DRAG_TYPE)) {
      onMoveItem(Number(e.dataTransfer.getData(ITEM_DRAG_TYPE)), targetList.id);
      return;
    }
    const draggedId = Number(e.dataTransfer.getData('text/plain'));
    if (draggedId === targetList.id) return;

    // Insert immediately before the target — fractional position between
    // it and its current previous sibling, same approach already used for
    // reordering task cards (see TasksView.jsx's handleDropOnTask).
    const siblings = lists.filter((l) => l.id !== draggedId);
    const targetIndex = siblings.findIndex((l) => l.id === targetList.id);
    const prevSibling = siblings[targetIndex - 1];
    const newPosition = prevSibling ? (prevSibling.position + targetList.position) / 2 : targetList.position - 1;
    onReorder(draggedId, newPosition);
  }

  function handleDropAtEnd(e) {
    e.preventDefault();
    if (e.dataTransfer.types.includes(ITEM_DRAG_TYPE)) return; // an item dropped on blank space isn't a list reorder
    const draggedId = Number(e.dataTransfer.getData('text/plain'));
    const last = lists[lists.length - 1];
    if (!last || draggedId === last.id) return;
    onReorder(draggedId, last.position + 1);
  }

  const newListControl = (
adding ? (
            <form onSubmit={submitCreate} style={{ display: 'flex', gap: 6 }}>
              <input
                autoFocus
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
                onKeyDown={(e) => {
                  // Explicit, not just relying on native "Enter submits a
                  // single-input form" — every other commit-on-Enter field
                  // in this app already does this explicitly, and it's the
                  // one that's actually reliable across input methods.
                  if (e.key === 'Enter') { e.preventDefault(); submitCreate(e); }
                  if (e.key === 'Escape') {
                    setAdding(false);
                    setNewName('');
                  }
                }}
                onBlur={() => {
                  if (!newName.trim()) setAdding(false);
                }}
                placeholder="List name"
                style={{ flex: 1, background: 'var(--bg)', border: '1px solid var(--border)', color: 'var(--text)', borderRadius: 6, padding: '6px 10px', fontSize: 13 }}
              />
            </form>
          ) : (
            <button
              onClick={() => setAdding(true)}
              style={{
                width: '100%',
                padding: '9px 12px',
                background: 'var(--accent)',
                color: 'var(--accent-text)',
                border: 'none',
                borderRadius: 8,
                fontSize: 13.5,
                textAlign: 'left',
                boxShadow: '0 0 14px var(--accent-glow)',
              }}
            >
              + New list
            </button>
          )
  );

  return (
    <>
      {isMobile && (
        <div onClick={onMobileClose} style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.55)', zIndex: 40 }} />
      )}
      <div
        style={
          isMobile
            ? {
                position: 'fixed',
                top: 0,
                right: 0,
                bottom: 0,
                width: 'min(280px, 85vw)',
                background: 'var(--panel)',
                borderLeft: '1px solid var(--border)',
                display: 'flex',
                flexDirection: 'column',
                zIndex: 41,
                paddingTop: 'env(safe-area-inset-top)',
              }
            : {
                width: 220,
                flexShrink: 0,
                background: 'var(--panel)',
                borderLeft: '1px solid var(--border)',
                display: 'flex',
                flexDirection: 'column',
              }
        }
      >
        <div style={{ padding: '12px 8px 8px', borderBottom: '1px solid var(--border)', marginBottom: 8 }}>
          <SmartListRow
            icon={<TodayIcon />}
            label="Today"
            count={agendaCounts.today}
            overdueCount={agendaCounts.overdue}
            active={activeId === 'today'}
            onClick={() => {
              onSelect('today');
              if (isMobile) onMobileClose();
            }}
          />
          <SmartListRow
            icon={<TomorrowIcon />}
            label="Tomorrow"
            count={agendaCounts.tomorrow}
            active={activeId === 'tomorrow'}
            onClick={() => {
              onSelect('tomorrow');
              if (isMobile) onMobileClose();
            }}
          />
        </div>

        <div
          style={{ flex: 1, overflowY: 'auto', padding: '0 8px' }}
          onDragOver={(e) => e.preventDefault()}
          onDrop={handleDropAtEnd}
        >
          {lists.map((list) => (
            <div key={list.id} style={{ marginBottom: 2 }}>
              {renamingId === list.id ? (
                <input
                  autoFocus
                  value={renameValue}
                  onChange={(e) => setRenameValue(e.target.value)}
                  onBlur={() => commitRename(list)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter') { e.preventDefault(); commitRename(list); }
                    if (e.key === 'Escape') { e.preventDefault(); setRenamingId(null); }
                  }}
                  style={{
                    width: '100%',
                    background: 'var(--bg)',
                    color: 'var(--text)',
                    border: '1px solid var(--accent)',
                    borderRadius: 5,
                    padding: '7px 8px',
                    fontSize: 13,
                    fontFamily: 'inherit',
                    outline: 'none',
                  }}
                />
              ) : (
                <div
                  draggable
                  onDragStart={(e) => handleDragStart(e, list.id)}
                  onDragEnd={() => {
                    setDraggingListId(null);
                    setDragOverId(null);
                    setItemDropId(null);
                  }}
                  onDragOver={(e) => {
                    e.preventDefault();
                    if (e.dataTransfer.types.includes(ITEM_DRAG_TYPE)) {
                      if (itemDropId !== list.id) setItemDropId(list.id);
                    } else if (dragOverId !== list.id) {
                      setDragOverId(list.id);
                    }
                  }}
                  onDragLeave={() => {
                    setDragOverId((id) => (id === list.id ? null : id));
                    setItemDropId((id) => (id === list.id ? null : id));
                  }}
                  onDrop={(e) => handleDropOnList(e, list)}
                  onClick={() => {
                    onSelect(list.id);
                    if (isMobile) onMobileClose();
                  }}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                    padding: '12px 12px',
                    borderRadius: 10,
                    fontSize: 15,
                    color: list.id === activeId ? 'var(--text)' : 'var(--text-dim)',
                    cursor: 'grab',
                    background: itemDropId === list.id ? 'var(--accent-glow)' : list.id === activeId ? 'rgba(255,255,255,0.06)' : 'transparent',
                    boxShadow: list.id === activeId ? 'inset 2px 0 0 var(--accent)' : 'none',
                    ...dragStyle({ over: dragOverId === list.id, active: draggingListId === list.id }),
                  }}
                >
                  {list.due_today_count > 0 && (
                    <div
                      title={`${list.due_today_count} item${list.due_today_count === 1 ? '' : 's'} due today`}
                      style={{ flexShrink: 0, color: 'var(--accent)', display: 'flex' }}
                    >
                      <StarIcon />
                    </div>
                  )}
                  <div style={{ flex: 1, minWidth: 0, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {list.name}
                  </div>
                  {list.open_count > 0 && (
                    <div style={{ fontSize: 13, color: 'var(--text-faint)', flexShrink: 0 }}>{list.open_count}</div>
                  )}
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setRenamingId(list.id);
                      setRenameValue(list.name);
                    }}
                    aria-label="Rename list"
                    title="Rename list"
                    style={{ flexShrink: 0, width: 18, height: 18, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
                  >
                    <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                      <path d="M8.5 1.5l2 2-6 6-2.4.4.4-2.4 6-6z" stroke="currentColor" strokeWidth="1" strokeLinejoin="round" />
                    </svg>
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      setConfirmingDelete(list);
                    }}
                    aria-label="Delete list"
                    title="Delete list"
                    style={{ flexShrink: 0, width: 18, height: 18, background: 'transparent', border: 'none', color: 'var(--text-dim)', padding: 0, display: 'flex', alignItems: 'center', justifyContent: 'center' }}
                  >
                    <svg width="13" height="13" viewBox="0 0 14 14" fill="none">
                      <path d="M2.5 3.5H11.5M5.5 3.5V2.2C5.5 1.9 5.7 1.7 6 1.7H8C8.3 1.7 8.5 1.9 8.5 2.2V3.5M5.8 6V10M8.2 6V10M3.3 3.5L3.8 11.3C3.8 11.7 4.2 12 4.6 12H9.4C9.8 12 10.2 11.7 10.2 11.3L10.7 3.5" stroke="currentColor" strokeWidth="1.1" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>

        {/* At the bottom of the column (desktop and the phone drawer) so the
            pinned Today/Tomorrow views and the lists start at the top; the
            extra padding keeps it clear of a phone's home-indicator area. */}
        <div style={{ padding: 12, paddingBottom: 'calc(12px + env(safe-area-inset-bottom))', borderTop: '1px solid var(--border)', flexShrink: 0 }}>
          {newListControl}
        </div>
      </div>

      {confirmingDelete && (
        <ConfirmDeleteList list={confirmingDelete} onCancel={() => setConfirmingDelete(null)} onConfirm={confirmDelete} />
      )}
    </>
  );
}
