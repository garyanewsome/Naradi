import { useEffect, useRef, useState } from 'react';
import TopBar from '../components/TopBar.jsx';
import useIsMobile from '../hooks/useIsMobile.js';
import {
  listTodoLists,
  createTodoList,
  updateTodoList,
  deleteTodoList,
  listTodoItems,
  createTodoItem,
  updateTodoItem,
  deleteTodoItem,
  skipTodoItem,
  getTodoAgenda,
} from '../api/index.js';
import { AddItemModal } from '../components/todo/AddItemModal.jsx';
import { AgendaView } from '../components/todo/AgendaView.jsx';
import { ListPicker } from '../components/todo/ListPicker.jsx';
import { SearchBox, SearchResults, useTodoSearch } from '../components/todo/TodoSearch.jsx';
import { TodoItemRow } from '../components/todo/TodoItemRow.jsx';
import { ITEM_DRAG_TYPE } from '../components/todo/constants.js';

const TODO_POLL_INTERVAL_MS = 30000;

export default function TodoView({ onOpenDrawer, onAttentionChange }) {
  const [lists, setLists] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [items, setItems] = useState([]);
  const [addingItem, setAddingItem] = useState(false);
  const [pickerOpen, setPickerOpen] = useState(false);
  const [hideDone, setHideDone] = useState(true);
  const [dragOverItemId, setDragOverItemId] = useState(null);
  const [draggingItemId, setDraggingItemId] = useState(null);
  const [agenda, setAgenda] = useState({ overdue: [], due_today: [], tomorrow: [] });
  const [query, setQuery] = useState('');
  const [focusItem, setFocusItem] = useState(null); // an item to scroll to once its list has loaded
  const search = useTodoSearch(query);
  const isMobile = useIsMobile();
  const activeIdRef = useRef(null);
  activeIdRef.current = activeId;

  useEffect(() => {
    refreshLists();
    // TodoView stays mounted even when another view is active (see
    // App.jsx's comment on why), so this is also what keeps the nav
    // drawer's "due today" star fresh while you're looking at Chat/Notes/
    // whatever else — not just when Todo happens to be the active view.
    const interval = setInterval(refreshLists, TODO_POLL_INTERVAL_MS);
    // Refresh immediately when the tab wakes from idle (see App.jsx).
    window.addEventListener('naradi:wake', refreshLists);
    // The Today page can complete/skip items; pick that up, including the
    // open list's own items (the poll above only refreshes lists + agenda).
    const onChanged = () => {
      refreshLists();
      if (typeof activeIdRef.current === 'number') refreshItems(activeIdRef.current);
    };
    window.addEventListener('naradi:data-changed', onChanged);
    return () => {
      clearInterval(interval);
      window.removeEventListener('naradi:wake', refreshLists);
      window.removeEventListener('naradi:data-changed', onChanged);
    };
  }, []);

  useEffect(() => {
    // 'today' / 'tomorrow' are views over all lists, not a list to fetch.
    if (typeof activeId === 'number') refreshItems(activeId);
  }, [activeId]);

  // Numbers, not an object, as the effect's dependencies — the 30s poll
  // replaces `lists` every time, and depending on `lists` itself would
  // re-render App every poll even when nothing changed.
  const dueToday = lists.reduce((sum, l) => sum + (l.due_today_count || 0), 0);
  const overdue = lists.reduce((sum, l) => sum + (l.overdue_count || 0), 0);
  useEffect(() => {
    onAttentionChange?.({ dueToday, overdue });
  }, [dueToday, overdue, onAttentionChange]);

  useEffect(() => {
    if (focusItem === null) return;
    const row = document.querySelector(`[data-item-id="${focusItem}"]`);
    if (!row) return;
    row.scrollIntoView({ block: 'center', behavior: 'smooth' });
    row.animate?.([{ boxShadow: '0 0 0 3px var(--accent)' }, { boxShadow: '0 0 0 0 transparent' }], { duration: 1600 });
    setFocusItem(null);
  }, [focusItem, items]);

  function openSearchHit(item) {
    setQuery('');
    if (item.done) setHideDone(false);
    setActiveId(item.list_id);
    setFocusItem(item.id);
  }

  async function refreshAgenda() {
    try {
      setAgenda(await getTodoAgenda());
    } catch {
      // The lists themselves still work without the Today/Tomorrow views.
    }
  }

  // Anything that moves an item between due-date buckets also changes the
  // sidebar counts, and the places that already call this after a mutation
  // are exactly those — so the agenda refreshes alongside them.
  async function refreshLists() {
    refreshAgenda();
    const fetched = await listTodoLists();
    setLists(fetched);
    setActiveId((current) => {
      if (current === 'today' || current === 'tomorrow') return current;
      if (current != null && fetched.some((l) => l.id === current)) return current;
      return fetched[0]?.id ?? null;
    });
  }

  async function refreshItems(listId) {
    setItems(await listTodoItems(listId));
  }

  async function handleCreateList(name) {
    const list = await createTodoList(name);
    setLists((prev) => [...prev, list]);
    return list;
  }

  async function handleRenameList(listId, name) {
    setLists((prev) => prev.map((l) => (l.id === listId ? { ...l, name } : l)));
    await updateTodoList(listId, { name });
  }

  async function handleReorderList(listId, position) {
    setLists((prev) =>
      prev.map((l) => (l.id === listId ? { ...l, position } : l)).sort((a, b) => a.position - b.position)
    );
    await updateTodoList(listId, { position });
  }

  async function handleDeleteList(listId) {
    setLists((prev) => prev.filter((l) => l.id !== listId));
    if (activeId === listId) setActiveId(null);
    await deleteTodoList(listId);
  }

  async function handleAddItem(listId, fields) {
    const item = await createTodoItem(listId, fields);
    // Append after the other open items, before any done ones — matches the
    // server's own ORDER BY (done, position). Added to some other list, it
    // only shows up in that list's counts.
    if (activeIdRef.current === listId) {
      setItems((prev) => [...prev.filter((i) => !i.done), item, ...prev.filter((i) => i.done)]);
    }
    refreshLists();
  }

  async function handleToggle(itemId, done) {
    const prevItem = items.find((i) => i.id === itemId);
    setItems((prev) => {
      const next = prev.map((i) => (i.id === itemId ? { ...i, done } : i));
      return [...next.filter((i) => !i.done), ...next.filter((i) => i.done)];
    });
    const updated = await updateTodoItem(itemId, { done });
    // Reconcile with what actually happened, not what was asked for — a
    // recurring item's "mark done" silently turns into "stays open,
    // due_date pushed out" server-side, so the optimistic flip above can
    // be wrong. Confirmed live: without this, a recurring item visually
    // stayed checked off forever instead of resetting for its next cycle.
    setItems((prev) => {
      const next = prev.map((i) => (i.id === itemId ? updated : i));
      return [...next.filter((i) => !i.done), ...next.filter((i) => i.done)];
    });
    if (prevItem && prevItem.done !== updated.done) {
      const delta = updated.done ? -1 : 1;
      setLists((prev) =>
        prev.map((l) => (l.id === activeId ? { ...l, open_count: Math.max(0, (l.open_count || 0) + delta) } : l))
      );
    }
    // done and due_date both feed the sidebar's "due today" marker
    // (recurring items also move due_date here) — an optimistic patch
    // would need to know the old due_date too to get right, so just
    // refetch rather than trying to diff it client-side.
    if (prevItem && (prevItem.done !== updated.done || prevItem.due_date !== updated.due_date)) {
      refreshLists();
    }
  }

  async function handleUpdateItem(itemId, updates) {
    setItems((prev) => prev.map((i) => (i.id === itemId ? { ...i, ...updates } : i)));
    const updated = await updateTodoItem(itemId, updates);
    setItems((prev) => prev.map((i) => (i.id === itemId ? updated : i)));
    if ('due_date' in updates) refreshLists();
  }

  async function handleSkipItem(itemId) {
    try {
      const updated = await skipTodoItem(itemId);
      setItems((prev) => prev.map((i) => (i.id === itemId ? updated : i)));
    } catch (err) {
      console.error('Skip failed', err);
    }
    // due-today/overdue counts depend on the due date that just moved.
    refreshLists();
  }

  async function handleDeleteItem(itemId) {
    const item = items.find((i) => i.id === itemId);
    setItems((prev) => prev.filter((i) => i.id !== itemId));
    if (item && !item.done) {
      setLists((prev) => prev.map((l) => (l.id === activeId ? { ...l, open_count: Math.max(0, (l.open_count || 0) - 1) } : l)));
    }
    await deleteTodoItem(itemId);
    // After the delete completes, not before — refetching too early would
    // still see the item server-side and get a stale due-today count.
    if (item && item.due_date) refreshLists();
  }

  async function handleReorderItem(itemId, position) {
    setItems((prev) => {
      const next = prev.map((i) => (i.id === itemId ? { ...i, position } : i));
      // Same shape as the server's own ORDER BY (done, position).
      return [...next].sort((a, b) => (a.done !== b.done ? (a.done ? 1 : -1) : a.position - b.position));
    });
    await updateTodoItem(itemId, { position });
  }

  // Rows on the Today/Tomorrow views each belong to some other list, so these
  // change the item on the server and then re-fetch, rather than patching
  // list-local state: a new due date, a completion, or a move can shift an
  // item to a different section or off the view entirely.
  function patchAgenda(itemId, fn) {
    setAgenda((prev) => ({
      overdue: fn(prev.overdue),
      due_today: fn(prev.due_today),
      tomorrow: fn(prev.tomorrow),
    }));
  }
  const dropFromAgenda = (itemId) => patchAgenda(itemId, (rows) => rows.filter((i) => i.id !== itemId));

  async function handleAgendaToggle(itemId, done) {
    if (done) dropFromAgenda(itemId);
    await updateTodoItem(itemId, { done });
    refreshLists();
  }

  async function handleAgendaUpdate(itemId, updates) {
    patchAgenda(itemId, (rows) => rows.map((i) => (i.id === itemId ? { ...i, ...updates } : i)));
    await updateTodoItem(itemId, updates);
    refreshLists();
  }

  async function handleAgendaDelete(itemId) {
    dropFromAgenda(itemId);
    await deleteTodoItem(itemId);
    refreshLists();
  }

  async function handleAgendaSkip(itemId) {
    try {
      await skipTodoItem(itemId);
    } catch (err) {
      console.error('Skip failed', err);
    }
    refreshLists();
  }

  async function handleMoveItem(itemId, targetListId) {
    // The row leaves this list, so its own dragend never arrives.
    setDraggingItemId(null);
    setDragOverItemId(null);
    if (activeId === 'today' || activeId === 'tomorrow') {
      await updateTodoItem(itemId, { list_id: targetListId });
      refreshLists();
      return;
    }
    if (targetListId === activeId) return;
    const item = items.find((i) => i.id === itemId);
    if (!item) return;
    setItems((prev) => prev.filter((i) => i.id !== itemId));
    if (!item.done) {
      setLists((prev) =>
        prev.map((l) => {
          if (l.id === activeId) return { ...l, open_count: Math.max(0, (l.open_count || 0) - 1) };
          if (l.id === targetListId) return { ...l, open_count: (l.open_count || 0) + 1 };
          return l;
        })
      );
    }
    let moved = false;
    try {
      moved = (await updateTodoItem(itemId, { list_id: targetListId })).list_id === targetListId;
    } catch {
      // fall through to the resync below
    }
    // A failed move (network error, or the destination list vanished) must
    // not leave the item looking gone — put the view back to server truth.
    if (!moved) refreshItems(activeId);
    // due-today/overdue markers are per list, so both lists' counts moved.
    refreshLists();
  }

  function handleItemDragStart(e, itemId) {
    setDraggingItemId(itemId);
    e.dataTransfer.setData(ITEM_DRAG_TYPE, String(itemId));
    e.dataTransfer.setData('text/plain', String(itemId));
    e.dataTransfer.effectAllowed = 'move';
  }

  function handleDropOnItem(e, targetItem) {
    e.preventDefault();
    e.stopPropagation();
    setDragOverItemId(null);
    const draggedId = Number(e.dataTransfer.getData('text/plain'));
    if (draggedId === targetItem.id) return;

    const siblings = items.filter((i) => i.id !== draggedId);
    const targetIndex = siblings.findIndex((i) => i.id === targetItem.id);
    const prevSibling = siblings[targetIndex - 1];
    const newPosition =
      prevSibling && prevSibling.done === targetItem.done
        ? (prevSibling.position + targetItem.position) / 2
        : targetItem.position - 1;
    handleReorderItem(draggedId, newPosition);
  }

  function handleDropAtEndOfItems(e) {
    e.preventDefault();
    setDragOverItemId(null);
    const draggedId = Number(e.dataTransfer.getData('text/plain'));
    const last = items[items.length - 1];
    if (!last || draggedId === last.id) return;
    handleReorderItem(draggedId, last.position + 1);
  }

  const activeList = lists.find((l) => l.id === activeId);
  const isAgenda = activeId === 'today' || activeId === 'tomorrow';
  const agendaCounts = {
    today: agenda.overdue.length + agenda.due_today.length,
    overdue: agenda.overdue.length,
    tomorrow: agenda.tomorrow.length,
  };
  const renderAgendaRow = (item) => (
    <TodoItemRow
      key={item.id}
      item={item}
      listName={item.list_name}
      otherLists={lists.filter((l) => l.id !== item.list_id)}
      onMove={handleMoveItem}
      onToggle={handleAgendaToggle}
      onSkip={handleAgendaSkip}
      onUpdate={handleAgendaUpdate}
      onDelete={handleAgendaDelete}
      onDragStart={handleItemDragStart}
      isDragOver={false}
      onDragOverRow={(e) => e.preventDefault()}
      onDragLeaveRow={() => {}}
      onDropOnRow={(e) => {
        // No manual ordering on a view that spans lists.
        e.preventDefault();
        e.stopPropagation();
      }}
    />
  );

  return (
    <div className="todo-surface" style={{ flex: 1, display: 'flex', minWidth: 0 }}>
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        <TopBar title="Todo" subtitle={isAgenda ? (activeId === 'today' ? 'Today' : 'Tomorrow') : activeList ? activeList.name : undefined} onOpenDrawer={onOpenDrawer}>
          <SearchBox value={query} onChange={setQuery} />
          {isMobile && (
            <button
              onClick={() => setPickerOpen(true)}
              aria-label="Open lists"
              style={{
                width: 34,
                height: 34,
                flexShrink: 0,
                borderRadius: 8,
                background: 'transparent',
                border: '1px solid var(--accent-glow)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none">
                <path d="M2 4h12M2 8h12M2 12h8" stroke="var(--accent)" strokeWidth="1.4" strokeLinecap="round" />
              </svg>
            </button>
          )}
        </TopBar>

        {query.trim() ? (
          <SearchResults search={search} onPick={openSearchHit} isMobile={isMobile} />
        ) : isAgenda ? (
          <AgendaView
            isMobile={isMobile}
            renderRow={renderAgendaRow}
            emptyText={activeId === 'today' ? "Nothing due today — you're clear." : 'Nothing due tomorrow.'}
            sections={
              activeId === 'today'
                ? [
                    { key: 'overdue', title: 'Overdue', color: '#ff6b6b', items: agenda.overdue },
                    { key: 'today', title: 'Due today', items: agenda.due_today },
                  ]
                : [{ key: 'tomorrow', title: 'Tomorrow', items: agenda.tomorrow }]
            }
          />
        ) : !activeList ? (
          <div style={{ flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--text-faint)', fontSize: 13, padding: 24, textAlign: 'center' }}>
            {lists.length === 0 ? 'No lists yet — create one to get started.' : 'Pick a list.'}
          </div>
        ) : (
          <div style={{ flex: 1, minHeight: 0, padding: isMobile ? 14 : 24, display: 'flex', flexDirection: 'column', gap: 12, overflowY: 'auto' }}>
            <button
              type="button"
              onClick={() => setAddingItem(true)}
              style={{ flexShrink: 0, background: 'var(--accent)', color: 'var(--accent-text)', border: 'none', borderRadius: 12, padding: '14px 16px', fontSize: 16, fontWeight: 600, boxShadow: '0 0 14px var(--accent-glow)' }}
            >
              + Add item
            </button>

            {items.some((i) => i.done) && (
              <label style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: 14, color: 'var(--text-dim)', alignSelf: 'flex-start' }}>
                <input type="checkbox" checked={hideDone} onChange={(e) => setHideDone(e.target.checked)} />
                Hide done
              </label>
            )}

            {items.length === 0 && <div style={{ fontSize: 14, color: 'var(--text-faint)' }}>Nothing on this list yet.</div>}
            <div
              style={{ display: 'flex', flexDirection: 'column', gap: 10, minHeight: 0 }}
              onDragOver={(e) => e.preventDefault()}
              onDrop={handleDropAtEndOfItems}
            >
              {(hideDone ? items.filter((i) => !i.done) : items).map((item) => (
                <TodoItemRow
                  key={item.id}
                  item={item}
                  otherLists={lists.filter((l) => l.id !== activeId)}
                  onMove={handleMoveItem}
                  onToggle={handleToggle}
                  onSkip={handleSkipItem}
                  onUpdate={handleUpdateItem}
                  onDelete={handleDeleteItem}
                  onDragStart={handleItemDragStart}
                  onDragEnd={() => {
                    setDraggingItemId(null);
                    setDragOverItemId(null);
                  }}
                  isDragging={draggingItemId === item.id}
                  isDragOver={dragOverItemId === item.id}
                  onDragOverRow={(e) => {
                    e.preventDefault();
                    if (dragOverItemId !== item.id) setDragOverItemId(item.id);
                  }}
                  onDragLeaveRow={() => setDragOverItemId((id) => (id === item.id ? null : id))}
                  onDropOnRow={(e) => handleDropOnItem(e, item)}
                />
              ))}
            </div>
          </div>
        )}
      </div>

      {addingItem && activeList && (
        <AddItemModal
          lists={lists}
          initialListId={activeList.id}
          onAdd={handleAddItem}
          onClose={() => setAddingItem(false)}
        />
      )}

      <ListPicker
        agendaCounts={agendaCounts}
        lists={lists}
        activeId={activeId}
        onSelect={setActiveId}
        onCreate={handleCreateList}
        onRename={handleRenameList}
        onReorder={handleReorderList}
        onMoveItem={handleMoveItem}
        onDelete={handleDeleteList}
        isMobile={isMobile}
        mobileOpen={pickerOpen}
        onMobileClose={() => setPickerOpen(false)}
      />
    </div>
  );
}
