"""Todo: everyday checklists (groceries, errands) in named lists, with optional
due dates and repeats, a Today/Tomorrow agenda across all lists, and a history
of check-offs. Deliberately separate from the quadrant task board (tasks.py).

One package, one router:
  schema.py      tables (init_tables)
  lists.py       the lists
  items.py       the items, including update_todo_item
  recurrence.py  repeat maths, skip, the check-off history
  agenda.py      the Today/Tomorrow agenda
Everything callers used from the old single todo.py is re-exported here."""

from fastapi import APIRouter

from app.planner.todo import agenda, items, lists, recurrence
from app.planner.todo.agenda import get_todo_agenda, get_todo_search, list_agenda_items, search_items  # noqa: F401
from app.planner.todo.items import (  # noqa: F401
    TodoItemRequest,
    TodoItemUpdateRequest,
    create_todo_item,
    delete_todo_item,
    find_open_todo_items_by_text,
    get_todo_items,
    list_all_open_todo_items,
    list_todo_items,
    patch_todo_item,
    post_todo_item,
    remove_todo_item,
    update_todo_item,
)
from app.planner.todo.lists import (  # noqa: F401
    TodoListRequest,
    TodoListUpdateRequest,
    create_todo_list,
    delete_todo_list,
    find_todo_list_by_name,
    get_or_create_todo_list,
    get_todo_lists,
    list_todo_lists,
    patch_todo_list,
    post_todo_list,
    remove_todo_list,
    update_todo_list,
)
from app.planner.todo.recurrence import post_skip_todo_item, skip_todo_item  # noqa: F401
from app.planner.todo.schema import init_tables  # noqa: F401

router = APIRouter()
router.include_router(lists.router)
router.include_router(items.router)
router.include_router(agenda.router)
router.include_router(recurrence.router)
